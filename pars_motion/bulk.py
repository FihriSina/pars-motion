"""Explicit bulk action; native effects and panel have independent transactions."""
from .engine import Engine, SUPPORTED, MotionError, atomic
import json
import os
import tempfile
from dataclasses import asdict
from pathlib import Path
from .scroll_cursor import enable_persistent, CapsuleController, ScrollCursorError
from .fast_shake import FastShakeController
from .wind_shift import WindController, DEFAULTS as WIND_DEFAULTS


def recommended_effects(engine, wind):
    """Only named design defaults; leave all custom colors and toggles alone."""
    previous=wind.settings()
    values={**previous,**{k:WIND_DEFAULTS[k] for k in ('style','position','size','intensity')}}
    transaction=engine.apply_preferences(control_style='magnet',terminal_style='dock')
    print('Panel preference transaction:',transaction,flush=True)
    try:wind.save_settings(values)
    except (OSError,ValueError,RuntimeError) as exc:
        raise MotionError('Panel preferences saved separately; Wind settings failed: '+str(exc)) from exc
    print('Recommended design settings applied; all colors preserved.',flush=True)


def default_controllers(engine,scope):
    controllers=[]
    if scope=='all':controllers.extend([CapsuleController(home=engine.home,config_dir=engine.config_dir),FastShakeController(home=engine.home,config_dir=engine.config_dir)])
    if scope in ('all','desktop'):controllers.append(WindController(home=engine.home,config_dir=engine.config_dir))
    return controllers


def write_audit(engine,record):
    """A unique, private journal for manual, drift-aware recovery (not a transaction)."""
    state=getattr(engine,'state',None)
    if state is None:return None
    root=Path(state)/'bulk-operations'
    if root.resolve()!=root.absolute() or (root.exists() and (not root.is_dir() or root.stat().st_uid!=os.geteuid())):
        raise MotionError('Unsafe bulk audit directory.')
    root.mkdir(parents=True,exist_ok=True,mode=0o700)
    with tempfile.NamedTemporaryFile(mode='w',dir=root,prefix='bulk-',suffix='.json',delete=False,encoding='utf-8') as file:
        try:
            json.dump(record,file,indent=2,ensure_ascii=False);file.write('\n');file.flush();os.fsync(file.fileno())
        except BaseException:
            Path(file.name).unlink(missing_ok=True);raise
    return Path(file.name)


def all_effects(engine, enabled, *, migrate=False, controllers=None, gear_style=None, palette=None, wave_style=None, launcher_style=None, control_style=None,terminal_style=None,scope='all'):
    """Apply compatible effects; never claim atomic rollback across native and panel.

    Missing optional panel widgets are skipped. New native libraries are never
    auto-started before runtime verification. A replacement can require a new login.
    """
    if isinstance(engine,Engine) and os.geteuid()==0:raise MotionError('Run as the normal desktop user, not root.')
    if scope not in ('all','panel','desktop'):raise ValueError('Unknown effect scope.')
    info=engine.status()
    if info.get('version')!=SUPPORTED or info.get('session')!='wayland':
        raise MotionError('All effects require Plasma 6.3.6 on Wayland.')
    if any(info.get(key) for key in ('drift','pending','error')):
        raise MotionError('Resolve the panel recovery or external changes before applying all effects.')
    active=set(info.get('features',()))
    desired={k for k,v in info.get('available',{}).items() if v} if enabled else set()
    problems=[]
    preference_keys=('palette','gear_style','wave_style','launcher_style','control_style','terminal_style','google')
    audit={'scope':scope,'enabled':enabled,'panel':{'before':sorted(active),'preferences_before':{k:info.get(k) for k in preference_keys},'transaction':None},'native':{}}
    if scope in ('all','panel'):
        font=bool(info.get('google'))
        font_pref=engine.config_dir/'pars-motion-bulk-clock.json'
        if font_pref.is_symlink():raise MotionError('Symlinked bulk clock preference is unsupported.')
        if enabled and 'clock' not in active and font_pref.is_file():
            try:font=bool(json.loads(font_pref.read_text())['google'])
            except (OSError,ValueError,KeyError,TypeError):pass
        if not enabled and 'clock' in active:
            atomic(font_pref,json.dumps({'google':font}).encode())
        if enabled:
            missing=sorted(k for k,v in info.get('available',{}).items() if not v)
            if missing:print('Unavailable optional panel components skipped: '+', '.join(missing),flush=True)
        if (desired!=active or (desired and (not info.get('live') or not desired<=set(info.get('prepared',()))))
                or (enabled and (info.get('icon_update_available') or gear_style is not None or palette is not None or wave_style is not None or launcher_style is not None or control_style is not None or terminal_style is not None))):
            try:
                prefs={k:v for k,v in {'gear_style':gear_style,'palette':palette,'wave_style':wave_style,'launcher_style':launcher_style,'control_style':control_style,'terminal_style':terminal_style}.items() if enabled and v is not None}
                tx=engine.apply_live(desired,google=font,migrate=bool(enabled and migrate and info.get('legacy')),**prefs)
                audit['panel']['transaction']=str(tx) if tx and tx!='No changes needed.' else None
                verified=engine.status()
                if any(verified.get(k) for k in ('error','pending','drift')) or set(verified.get('features',()))!=desired or (desired and (not verified.get('live') or not desired<=set(verified.get('prepared',())))):
                    raise MotionError('Panel readback did not confirm requested effects.')
                if enabled and 'clock' in desired:font_pref.unlink(missing_ok=True)
                print('Panel effects updated. Transaction:',tx,flush=True)
                if tx and tx!='No changes needed.':print('Panel undo (only this transaction if still latest): pars-motion undo --yes',flush=True)
            except (MotionError,OSError,ValueError,RuntimeError) as exc:
                problems.append('Panel: '+str(exc))
        after=engine.status();actual=set(after.get('features',()))
        audit['panel'].update(after=sorted(actual),preferences_after={k:after.get(k) for k in preference_keys},verified=not any(after.get(k) for k in ('error','pending','drift')) and actual==desired)
        for name in sorted(set(info.get('available',{}))|active):
            if not info.get('available',{}).get(name) and name not in active:state='skipped (unavailable)'
            elif any(after.get(k) for k in ('error','pending','drift')):state='not verified'
            elif name in actual:state='already active' if name in active else 'active'
            else:state='off'
            print(f'Panel {name}: {state}',flush=True)
    if controllers is None:
        controllers=default_controllers(engine,scope)
    elif scope=='panel':controllers=[]
    elif scope=='desktop':controllers=[c for c in controllers if c.effect=='parswindshift']
    if enabled and scope=='all':
        # The bulk action already has explicit native upgrade consent. Only update
        # existing user-local cursor libraries; never guess about third-party ones.
        shake=next((c for c in controllers if isinstance(c,FastShakeController)),None)
        capsule=next((c for c in controllers if type(c) is CapsuleController),None)
        if shake is not None and capsule is not None:
            from .cursor_scroll_upgrade import compatible_binary,upgrade_cursor_scroll
            try:
                outdated=False
                for c in (shake,capsule):
                    state=c.status()
                    if not state.error and state.compatible and (state.installed or state.available):
                        path=c.plugin_path()
                        if path.is_file() and not compatible_binary(path.read_bytes(),c.effect):outdated=True
                if outdated:upgrade_cursor_scroll(shake,capsule,require_shake=False)
            except (ScrollCursorError,OSError,ValueError,RuntimeError) as exc:
                problems.append('Cursor upgrade: '+str(exc))
    for controller in controllers:
        entry=audit['native'][controller.effect]={}
        try:
            state=controller.status()
            entry['before']=asdict(state)
            print(f'{controller.effect}: before loaded={state.loaded}, startup={state.startup}',flush=True)
            if state.error and (enabled or controller.effect!='parswindshift'):raise ScrollCursorError(state.error)
            if enabled:
                if not state.compatible:raise ScrollCursorError('KWin 6.3.6 Wayland required.')
                if getattr(state,'update_required',False) or (not state.installed and not state.available):
                    # Bulk is not consent to download optional cursor art or themes.
                    if isinstance(controller,FastShakeController):CapsuleController.install(controller)
                    else:controller.install()
                    state=controller.status()
                if state.error:raise ScrollCursorError(state.error)
                if getattr(state,'pending_login',False) or not state.available:
                    raise ScrollCursorError('Installed on disk; log out and back in, then use the bulk action again.' if state.installed else 'Not installed.')
                if getattr(state,'update_required',False):raise ScrollCursorError('Native update required.')
                if isinstance(controller,(CapsuleController,FastShakeController)) and controller.effect in ('capsulescroll','parsfastshake'):
                    from .cursor_scroll_upgrade import compatible_binary, runtime_current
                    path=controller.plugin_path()
                    if not path.is_file() or not compatible_binary(path.read_bytes(),controller.effect):
                        raise ScrollCursorError('Magnified scroll capability not verified on disk. Run upgrade-cursor-scroll (for existing user-local libraries) before enabling; a new login may be required.')
                    if state.loaded and not runtime_current(controller):
                        raise ScrollCursorError('A previous cursor effect revision is still loaded. Log out and back in; activation preferences unchanged.')
                result=enable_persistent(controller,True)
                if not result.loaded or result.error or getattr(result,'pending_login',False) or getattr(result,'update_required',False):raise ScrollCursorError(result.error or 'Load could not be verified.')
                print(controller.effect+(': already active and persistent.' if state.loaded and state.startup else ': active; starts at login.'),flush=True)
            elif state.loaded or state.startup or state.error:
                result=enable_persistent(controller,False)
                if result.loaded or result.startup or result.error:raise ScrollCursorError(result.error or 'Disable could not be verified.')
                print(controller.effect+': off.',flush=True)
            else:print(controller.effect+': already off.',flush=True)
        except (ScrollCursorError,OSError,ValueError,RuntimeError) as exc:
            entry['error']=str(exc);problems.append(controller.effect+': '+str(exc))
        finally:
            try:entry['after']=asdict(controller.status())
            except (OSError,ValueError,RuntimeError) as exc:entry['after_error']=str(exc)
    audit['problems']=list(problems)
    try:
        path=write_audit(engine,audit)
        if path:print('Bulk operation record:',path,flush=True)
    except (MotionError,OSError,ValueError) as exc:problems.append('Bulk audit: '+str(exc))
    print('Panel and native effects are independent operations; undo only reverses the latest panel/preference transaction. Native toggles and Wind Shift rollback are separate.',flush=True)
    return problems
