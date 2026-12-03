"""Explicit bulk action; native effects and panel have independent transactions."""
from .engine import SUPPORTED, MotionError, atomic
import json
from .scroll_cursor import CapsuleController, ScrollCursorError
from .fast_shake import FastShakeController
from .wind_shift import WindController


def all_effects(engine, enabled, *, migrate=False, controllers=None, gear_style=None, palette=None, wave_style=None, launcher_style=None, control_style=None,terminal_style=None):
    """Apply every supported effect. Missing optional panel widgets are skipped.

    Existing native binaries are reused. New libraries are never auto-started
    before testing. Report every failure instead of claiming all-or-nothing.
    """
    info=engine.status()
    if info.get('version')!=SUPPORTED or info.get('session')!='wayland':
        raise MotionError('All effects require Plasma 6.3.6 on Wayland.')
    if any(info.get(key) for key in ('drift','pending','error')):
        raise MotionError('Resolve the panel recovery or external changes before applying all effects.')
    active=set(info.get('features',()))
    desired={k for k,v in info.get('available',{}).items() if v} if enabled else set()
    problems=[]
    font=bool(info.get('google'))
    font_pref=engine.config_dir/'pars-motion-bulk-clock.json'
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
            prefs={}
            if enabled and gear_style is not None:prefs['gear_style']=gear_style
            if enabled and palette is not None:prefs['palette']=palette
            if enabled and wave_style is not None:prefs['wave_style']=wave_style
            if enabled and launcher_style is not None:prefs['launcher_style']=launcher_style
            if enabled and control_style is not None:prefs['control_style']=control_style
            if enabled and terminal_style is not None:prefs['terminal_style']=terminal_style
            engine.apply_live(desired,google=font,migrate=bool(enabled and migrate and info.get('legacy')),**prefs)
            if enabled and 'clock' in desired:font_pref.unlink(missing_ok=True)
            print('Panel effects updated.',flush=True)
        except (MotionError,OSError,ValueError,RuntimeError) as exc:
            problems.append('Panel: '+str(exc))
    if controllers is None:
        controllers=[CapsuleController(home=engine.home,config_dir=engine.config_dir),FastShakeController(home=engine.home,config_dir=engine.config_dir)]
        if not enabled:controllers.append(WindController(home=engine.home,config_dir=engine.config_dir))
        else:print("Wind Shift is opt-in: install and enable it separately under Desktop effects.",flush=True)
    for controller in controllers:
        try:
            state=controller.status()
            if state.error:raise ScrollCursorError(state.error)
            if enabled:
                if not state.compatible:raise ScrollCursorError('KWin 6.3.6 Wayland required.')
                if not state.installed and not state.available:
                    controller.install(); state=controller.status()
                if not state.available:
                    raise ScrollCursorError('Installed; log out and back in, then use the bulk action again.' if state.installed else state.error or 'Not installed.')
                result=controller.set_loaded(True)
                if not result.loaded or result.error:raise ScrollCursorError(result.error or 'Load could not be verified.')
                print(controller.effect+': active.',flush=True)
            elif state.loaded or state.startup:
                result=controller.set_loaded(False)
                if result.loaded or result.startup or result.error:raise ScrollCursorError(result.error or 'Disable could not be verified.')
                print(controller.effect+': off.',flush=True)
        except (ScrollCursorError,OSError,ValueError,RuntimeError) as exc:
            problems.append(controller.effect+': '+str(exc))
    return problems
