"""Command line and graphical entry points."""
from __future__ import annotations
import argparse
import json
import sys
from . import __version__
from . import patches, i18n
from .engine import Engine,MotionError
from .theme_manager import ThemeManager,ThemeError
from .scroll_cursor import enable_persistent, CapsuleController
from .fast_shake import FastShakeController
from .bulk import all_effects, recommended_effects
from .wind_shift import WindController, STYLES as WIND_STYLES, SIZES as WIND_SIZES


def features(value):
    items=set(x.strip() for x in value.split(',') if x.strip())
    if not items<=set(patches.FEATURES):raise argparse.ArgumentTypeError('Unknown feature: '+', '.join(items-set(patches.FEATURES)))
    return items

def confirm(args,message):
    if getattr(args,'yes',False):return True
    if not sys.stdin.isatty():raise MotionError('Use --yes only after reviewing the plan.')
    return input(message+' [y/N] ').strip().lower() in ('y','yes','e','evet')

def parser():
    p=argparse.ArgumentParser(prog='pars-motion',description='Pars Motion — KDE Plasma 6.3.6 animation manager')
    p.add_argument('--version',action='version',version=__version__)
    sub=p.add_subparsers(dest='command')
    gui=sub.add_parser('gui',help='Launch the graphical manager');gui.add_argument('--lang',choices=i18n.MODES)
    sub.add_parser('grub-preview',help='Print the local read-only GRUB preview HTML path; no boot changes')
    grub=sub.add_parser('grub-theme',help='Stage, explicitly select, or restore a Pardus GRUB theme');grub.add_argument('action',choices=['list','stage','activate','restore']);grub.add_argument('slug',nargs='?');grub.add_argument('--resolution',choices=['standard','fullhd'],default='standard');grub.add_argument('--yes',action='store_true')
    splash=sub.add_parser('boot-splash',help='Check, enable Pars Progress or the native spinner, manage console visibility, or restore Plymouth');splash.add_argument('action',choices=['status','activate','progress','restore','diagnose','display']);splash.add_argument('--yes',action='store_true');splash.add_argument('--artwork-dir',help='Validated generated progress artwork directory');splash.add_argument('--mode',choices=['quiet','normal'],help='Kernel/systemd console visibility for the display action')
    status=sub.add_parser('status',help='Read installed components and checksums');status.add_argument('--json',action='store_true')
    for name in ('plan','apply'):
        a=sub.add_parser(name,help='Preview source changes' if name=='plan' else 'Apply selected animations')
        a.add_argument('--features',type=features,required=True,help='Comma-separated feature IDs: '+','.join(patches.FEATURES))
        a.add_argument('--no-google',action='store_true',help='Retain existing clock font')
        a.add_argument('--migrate-legacy',action='store_true',help='Use known backups from earlier manual scripts')
        a.add_argument('--pin-settings',action='store_true',help='Pin System Settings to a single identifiable existing task manager')
        a.add_argument('--arrange-tray',action='store_true',help='Experimental preferred tray configuration; sizes are preserved')
        a.add_argument('--live',action='store_true',help='Prepare native animation components once, then change user settings without root')
        if name=='apply':
            a.add_argument('--yes',action='store_true')
            a.add_argument('--palette',choices=list(patches.PALETTES),help='Save the folder palette in the same reversible transaction (requires --live)')
            a.add_argument('--wave-style',choices=patches.WAVE_STYLES,help='Dock indicator style (requires --live)')
            a.add_argument('--gear-style',choices=patches.GEAR_STYLES,help='Save Settings artwork in the same transaction (requires --live)')
            a.add_argument('--launcher-style',choices=patches.LAUNCHER_STYLES,help='Launcher Motion design (requires --live)')
            a.add_argument('--control-style',choices=patches.CONTROL_STYLES,help='Control Station design (requires --live)')
            a.add_argument('--terminal-style',choices=patches.TERMINAL_STYLES,help='Konsole design (requires --live)')
    for name in ('restore','recover','undo'):
        a=sub.add_parser(name,help={'restore':'Restore all managed QML files','recover':'Recover an interrupted transaction','undo':'Undo the latest transaction'}[name]);a.add_argument('--yes',action='store_true')
        if name!='restore':a.add_argument('--restore-panel',action='store_true',help='Explicitly allow restoring the complete saved panel layout')
    refresh=sub.add_parser('refresh-icons',help='Update the managed icon artworks without changing preferences');refresh.add_argument('--yes',action='store_true')
    glass=sub.add_parser('control-glass',help='Apply or restore the Control Station popup glass skin');glass.add_argument('action',choices=['on','off','status']);glass.add_argument('--yes',action='store_true');glass.add_argument('--profile',choices=['cupertino','native','v10','modular','rounded'],default='native',help='Rounded Glass V17 (local native helper), Modular Glass V16 (Control Station 2.11.0), Cupertino Glass V12, Native Glass V11 (default) or legacy V10 optical glass')
    refract=sub.add_parser('glass-refraction',help='Opt-in experimental KWin glass rim refraction; not included in bulk updates');refract.add_argument('action',choices=['status','install','on','off','startup-on','startup-off']);refract.add_argument('--yes',action='store_true')
    wave=sub.add_parser('dock-wave',help='Enable or disable persistent Dock Wave without changing other effects');wave.add_argument('action',choices=['on','off','status']);wave.add_argument('--yes',action='store_true')
    size=sub.add_parser('normal-tray-size',help='Restore normal KDE tray sizing without changing other panel settings');size.add_argument('--yes',action='store_true')
    pal=sub.add_parser('palette',help='Read or change the folder palette');pal.add_argument('value',nargs='?',choices=list(patches.PALETTES));pal.add_argument('--transaction',action='store_true',help='Save as a reversible user-only transaction')
    gear=sub.add_parser('gear-style',help='Read or save the Settings icon style');gear.add_argument('value',nargs='?',choices=patches.GEAR_STYLES)
    prefs=sub.add_parser('preferences',help='Save artwork preferences together, with undo');prefs.add_argument('--gear-style',choices=patches.GEAR_STYLES);prefs.add_argument('--palette',choices=list(patches.PALETTES))
    prefs.add_argument('--wave-style',choices=patches.WAVE_STYLES)
    prefs.add_argument('--launcher-style',choices=patches.LAUNCHER_STYLES)
    prefs.add_argument('--control-style',choices=patches.CONTROL_STYLES)
    prefs.add_argument('--terminal-style',choices=patches.TERMINAL_STYLES)
    wstyle=sub.add_parser('wave-style',help='Read or save the Dock Wave indicator style');wstyle.add_argument('value',nargs='?',choices=patches.WAVE_STYLES)
    assets=sub.add_parser('install-assets',help='Install recommended user-scoped icon and GTK themes');assets.add_argument('--yes',action='store_true');assets.add_argument('--no-tela',action='store_true');assets.add_argument('--no-graphite',action='store_true')
    capsule=sub.add_parser('capsule',help='Control the native Capsule Scroll effect'); capsule.add_argument('action',choices=['status','on','off','startup-on','startup-off'])
    cap_install=sub.add_parser('install-capsule',help='Compile and install Capsule Scroll without activating it'); cap_install.add_argument('--yes',action='store_true')
    shake=sub.add_parser('shake',help='Control Fast Shake Vector'); shake.add_argument('action',choices=['status','on','off','startup-on','startup-off','settings','trigger-ms']); shake.add_argument('milliseconds',nargs='?',type=int)
    shake_install=sub.add_parser('install-shake',help='Compile the Vector effect and optional private SVG assets'); shake_install.add_argument('--yes',action='store_true')
    shake_upgrade=sub.add_parser('upgrade-shake',help='Build the trigger-duration update and back up the existing user-local library'); shake_upgrade.add_argument('--yes',action='store_true')
    scroll_upgrade=sub.add_parser('upgrade-cursor-scroll',help='Build and back up the compatible user-local cursor effects together');scroll_upgrade.add_argument('--yes',action='store_true')
    sub.add_parser('cursor-scroll-status',help='Read both on-disk and live magnified-scroll capability revisions')
    sub.add_parser('native-report',help='Report app path, all wind styles, disk/live native revisions and event counters')
    native_update=sub.add_parser('native-update',help='Upgrade existing user-local native plugins, preserving activation preferences');native_update.add_argument('--yes',action='store_true')
    vectors=sub.add_parser('install-shake-vectors',help='Generate private 256 px Material Cursors assets'); vectors.add_argument('--yes',action='store_true')
    wind=sub.add_parser('wind',help='Control the optional desktop swipe wind effect');wind.add_argument('action',choices=['status','on','off','startup-on','startup-off','settings','configure','demo']);wind.add_argument('--style',choices=tuple(WIND_STYLES));wind.add_argument('--color');wind.add_argument('--intensity',type=int);wind.add_argument('--position',type=int,choices=range(1,10));wind.add_argument('--size',choices=tuple(WIND_SIZES));wind.add_argument('--organic',action=argparse.BooleanOptionalAction,default=None);wind.add_argument('--direction',choices=('left','right'),default='right')
    wind_install=sub.add_parser('install-wind',help='Compile and install Wind Shift without activating it');wind_install.add_argument('--yes',action='store_true')
    wind_rollback=sub.add_parser('rollback-wind',help='Restore the last verified Wind Shift native backup');wind_rollback.add_argument('--yes',action='store_true')
    recommended=sub.add_parser('recommended-effects',help='Apply named design defaults without changing colors or activation');recommended.add_argument('--yes',action='store_true')
    allfx=sub.add_parser('all-effects',help='Apply all compatible effects'); allfx.add_argument('action',choices=['on','off']); allfx.add_argument('--yes',action='store_true');allfx.add_argument('--scope',choices=['all','panel','desktop'],default='all'); allfx.add_argument('--migrate-legacy',action='store_true');allfx.add_argument('--gear-style',choices=patches.GEAR_STYLES);allfx.add_argument('--palette',choices=list(patches.PALETTES));allfx.add_argument('--wave-style',choices=patches.WAVE_STYLES);allfx.add_argument('--launcher-style',choices=patches.LAUNCHER_STYLES);allfx.add_argument('--control-style',choices=patches.CONTROL_STYLES);allfx.add_argument('--terminal-style',choices=patches.TERMINAL_STYLES)
    sd=sub.add_parser('sddm-themes',help='Install, select or restore Pars SDDM themes');sd.add_argument('action',choices=['install','activate','restore','rollback']);sd.add_argument('slug',nargs='?');sd.add_argument('--yes',action='store_true')
    lock=sub.add_parser('lockscreen-theme',help='Sync, inspect or restore the KDE lock-screen wallpaper for the active Pars SDDM theme');lock.add_argument('action',choices=['status','sync','restore']);lock.add_argument('slug',nargs='?',help='Optional Pars SDDM theme slug; sync uses the current SDDM theme when omitted');lock.add_argument('--yes',action='store_true')
    titlebar=sub.add_parser('titlebar',help='Experimental Aurorae titlebar reveal');titlebar.add_argument('action',choices=['status','inspect','install','on','off','configure']);titlebar.add_argument('--duration',type=int,default=240);titlebar.add_argument('--delay',type=int,default=750);titlebar.add_argument('--only-maximized',action=argparse.BooleanOptionalAction,default=True);titlebar.add_argument('--exceptions',default='');titlebar.add_argument('--collapse-header',action=argparse.BooleanOptionalAction,default=True);titlebar.add_argument('--yes',action='store_true')
    layout=sub.add_parser('window-layout',help='Save and restore KDE window layouts');layout.add_argument('action',choices=['save','apply','status','inspect','restore','restore-session','repair-autostart']);layout.add_argument('--mode',choices=['session','rules'],default='session',help='Session mode restores saved geometry once; KDE launches applications; rules mode remembers positions for matching windows');layout.add_argument('--skip-duplicate-windows',action='store_true',help='Do not save multiple windows sharing the same application identity');layout.add_argument('--launch-missing-apps',action='store_true',help='Legacy option (disabled to prevent duplicate launches)');layout.add_argument('--yes',action='store_true')
    return p

def show_plan(engine,args):
    planner=engine.live_plan if args.live else engine.plan
    plan=planner(args.features,google=not args.no_google,migrate=args.migrate_legacy)
    print('Plasma:',engine.version(),'| supported:', '6.3.6')
    print('Selected:',', '.join(sorted(plan.selected)) or '(none)')
    for key,value in sorted(plan.changed.items()):print(('Remove' if value is None else 'Create' if plan.before[key] is None else 'Modify')+': '+key)
    if args.pin_settings or args.arrange_tray:
        _,_,notes=engine.panel_plan(args.migrate_legacy,pin=args.pin_settings and 'settings' in plan.selected,arrange_tray=args.arrange_tray)
        for note in notes:print(note)
    for note in plan.notes:print(note)
    print(f'{len(plan.changed)} QML file changes. Dry run: no files modified.')
    return plan

def main(argv=None):
    args=parser().parse_args(argv)
    if args.command in (None,'gui'):
        try:from .gui import main as gui_main
        except ImportError as e:
            print('Qt GUI requires PyQt6 (Debian/Pardus: sudo apt install python3-pyqt6).',file=sys.stderr);return 2
        return gui_main(getattr(args,'lang',None))
    if args.command=='grub-preview':
        from .grub_preview_path import preview_path
        path=preview_path()
        if not path.is_file():
            print('GRUB preview not found.',file=sys.stderr);return 1
        print(path);return 0
    if args.command=='grub-theme':
        from .grub_native import profiles, operation
        try:
            if args.action=='list':
                for slug,p in profiles().items():print(slug+' — '+p['name'])
                return 0
            if confirm(args,'Perform only the requested GRUB theme action? No reboot or bootloader installation.'):
                return operation(args.action,args.slug,args.resolution)
            return 0
        except (RuntimeError,ValueError,OSError) as e:
            print('GRUB: '+str(e),file=sys.stderr);return 1
    if args.command=='boot-splash':
        from .boot_splash import operation
        try:
            if args.action=='display' and args.mode not in ('quiet','normal'):
                raise MotionError('Choose --mode quiet or --mode normal for the display action.')
            if args.action!='display' and args.mode is not None:
                raise MotionError('--mode is only valid with the display action.')
            if args.action=='display':
                prompt=('Hide kernel and systemd status messages on screen? Their records remain in the system journal. No reboot now.' if args.mode=='quiet' else 'Show kernel error and systemd failure messages on screen again? Journal logging remains unchanged. No reboot now.')
            else:
                prompt=('Enable Pars Progress and quiet compatibility arguments for normal GRUB Linux entries? Verified backup; no EFI changes or reboot.' if args.action=='progress' else 'Change or restore Plymouth with a verified backup? Restoration of Pars Progress removes its GRUB compatibility arguments. No reboot or EFI changes.')
            if args.action in ('status','diagnose') or confirm(args,prompt):
                kwargs={}
                if args.artwork_dir is not None:kwargs['artwork_dir']=args.artwork_dir
                if args.mode is not None:kwargs['display_mode']=args.mode
                return operation(args.action,**kwargs)
            return 0
        except (RuntimeError,ValueError,OSError) as e:
            print('Plymouth: '+str(e),file=sys.stderr);return 1
    if args.command=='titlebar':
        from .aurorae_reveal import AuroraeRevealManager
        try:
            manager=AuroraeRevealManager()
            if args.action=='status':result=manager.status()
            elif args.action=='inspect':
                from .reveal_diagnostics import inspect_windows
                result=inspect_windows()
            elif not confirm(args,'Experimental Aurorae titlebar reveal. Proceed with the explicit action?'):
                return 0
            elif args.action=='install':result=manager.install()
            elif args.action=='off':result=manager.disable()
            else:
                settings={'duration':args.duration,'delay':args.delay,'only_maximized':args.only_maximized,'exceptions':args.exceptions,'collapse_header':args.collapse_header}
                result=manager.enable(**settings) if args.action=='on' else manager.configure(**settings)
            print(json.dumps(result,ensure_ascii=False,indent=2));return 0
        except (RuntimeError,OSError,ValueError) as e:
            print('Titlebar: '+str(e),file=sys.stderr);return 1
    if args.command=='window-layout':
        try:
            if __import__('os').geteuid()==0:raise MotionError('Run Pars Motion as the normal desktop user, not sudo.')
            from .window_layout import WindowLayoutManager
            manager=WindowLayoutManager()
            if args.action=='status':
                print(json.dumps(manager.status(),indent=2,ensure_ascii=False));return 0
            if args.action=='inspect':
                print(json.dumps(manager.capture(),indent=2,ensure_ascii=False));return 0
            if args.action=='save':
                message = ('Save all current application windows for one-time restoration after KDE restores the previous session? KDE launches applications; each app remains responsible for restoring its additional windows, documents and browser tabs.'
                           if args.mode == 'session' else
                           'Create persistent KWin Remember rules for unique application identities? Every matching window opened later may use the saved position and size until this mode is disabled. Separate windows of the same browser cannot be distinguished in this mode.')
                if not confirm(args, message):
                    return 0
                result=manager.save(mode=args.mode, include_duplicate_windows=not args.skip_duplicate_windows, launch_missing_apps=args.launch_missing_apps)
                print(json.dumps(result,indent=2,ensure_ascii=False));return 0
            if args.action=='apply':
                if not confirm(args,'Apply the saved positions, sizes and virtual desktops to matching windows that are open right now? This is a one-time action.'):
                    return 0
                print(json.dumps(manager.apply(),indent=2,ensure_ascii=False));return 0
            if args.action=='repair-autostart':
                if not confirm(args,'Repair the Pars Motion-owned autostart entry while preserving the saved snapshot?'):
                    return 0
                print(json.dumps(manager.repair_autostart(),indent=2,ensure_ascii=False));return 0
            if args.action=='restore-session':
                print(json.dumps(manager.restore_session(),indent=2,ensure_ascii=False));return 0
            if args.action=='restore':
                if not confirm(args,'Disable automatic session restoration and remove the saved layout? Any old Pars Motion per-app rules will also be removed; unrelated KWin rules are preserved.'):
                    return 0
                print(json.dumps(manager.restore(),indent=2,ensure_ascii=False));return 0
        except (MotionError,RuntimeError,ValueError,OSError) as e:
            print('Window layout: '+str(e),file=sys.stderr);return 1
    engine=Engine()
    try:
        if args.command=='sddm-themes':
            from .sddm import SddmManager
            if confirm(args,'Change only the requested SDDM theme setting? No service restart.'):SddmManager().operation(args.action,args.slug)
        elif args.command=='lockscreen-theme':
            if __import__('os').geteuid()==0:raise MotionError('Run Pars Motion as the normal desktop user, not sudo.')
            if args.action!='sync' and args.slug is not None:raise ValueError('A theme slug is only valid with lockscreen-theme sync.')
            from .lockscreen import LockScreenWallpaperManager
            from .sddm import SddmManager, THEMES
            manager=LockScreenWallpaperManager()
            if args.action=='status':
                print(json.dumps(manager.status(),indent=2,ensure_ascii=False))
            elif args.action=='sync':
                slug=args.slug or SddmManager().current()[0]
                if slug not in THEMES:raise MotionError('The current SDDM theme is not a Pars Motion theme. Select a Pars theme or supply its slug.')
                if confirm(args,f'Sync the KDE lock-screen wallpaper with {THEMES[slug]}? Authentication and lock timing remain unchanged.'):
                    result=manager.sync(slug)
                    print('Lock-screen wallpaper synchronized:',result['theme'])
                    print('Image:',result['image'])
            elif args.action=='restore':
                if confirm(args,'Restore the lock-screen wallpaper settings saved before Pars Motion synchronization?'):
                    result=manager.restore()
                    print(json.dumps(result,indent=2,ensure_ascii=False))
        elif args.command=='all-effects':
            if not confirm(args,'Apply the requested compatible Pars Motion effects? Verified enabled native effects start at login. Missing native effects may be compiled or upgraded; panel changes may require authentication.'):return 0
            problems=all_effects(engine,args.action=='on',migrate=args.migrate_legacy,gear_style=args.gear_style,palette=args.palette,wave_style=args.wave_style,launcher_style=args.launcher_style,control_style=args.control_style,terminal_style=args.terminal_style,scope=args.scope)
            if problems:
                print('Some operations could not be completed:\n'+'\n'.join(problems),file=sys.stderr)
                return 1
        elif args.command=='recommended-effects':
            if confirm(args,'Set Magnetic Lock, Cursor Dock, Aero Drift, bottom middle, medium and 65% intensity? All colors and activation states are preserved.'):
                recommended_effects(engine,WindController(home=engine.home,config_dir=engine.config_dir))
        elif args.command in ('wind','install-wind','rollback-wind'):
            from dataclasses import asdict
            controller=WindController(home=engine.home,config_dir=engine.config_dir)
            if args.command=='install-wind':
                if confirm(args,'Compile/install or safely upgrade the user-local KWin 6.3.6 effect? A new login is required; startup preference is unchanged.'):controller.install()
            elif args.command=='rollback-wind':
                if confirm(args,'Restore the last verified Wind Shift library backup? A new login is required.'):controller.rollback_native()
            elif args.action=='settings':print(json.dumps(controller.settings(),indent=2))
            elif args.action=='demo':print(controller.demo(args.direction))
            elif args.action=='configure':
                values=controller.settings();values.update({k:v for k,v in {'style':args.style,'color':args.color,'intensity':args.intensity,'position':args.position,'size':args.size,'organic':args.organic}.items() if v is not None});print(json.dumps(controller.save_settings(values),indent=2))
            else:
                action=args.action;state=controller.status() if action=='status' else enable_persistent(controller,action=='on') if action in ('on','off') else controller.set_startup(action=='startup-on')
                print(json.dumps(asdict(state),indent=2));
                if state.error:return 1
        elif args.command in ('native-report','native-update'):
            from .native_update import report, update_existing
            controllers=(FastShakeController(home=engine.home,config_dir=engine.config_dir),CapsuleController(home=engine.home,config_dir=engine.config_dir),WindController(home=engine.home,config_dir=engine.config_dir))
            if args.command=='native-report':print(json.dumps(report(*controllers),indent=2,ensure_ascii=False))
            elif confirm(args,'Update existing user-local native effects? No new effects are installed or activated; log out and back in before testing.'):
                errors=update_existing(*controllers)
                if errors:
                    print('Native updates incomplete:\n'+'\n'.join(errors),file=sys.stderr);return 1
                print('Native maintenance finished. Log out and back in if libraries changed; then run pars-motion native-report.',flush=True)
        elif args.command=='cursor-scroll-status':
            from .cursor_scroll_upgrade import scroll_pair_status
            result=scroll_pair_status(FastShakeController(home=engine.home,config_dir=engine.config_dir),CapsuleController(home=engine.home,config_dir=engine.config_dir))
            print(json.dumps(result,indent=2,ensure_ascii=False))
            if not result['ready']:return 1
        elif args.command=='upgrade-cursor-scroll':
            from .cursor_scroll_upgrade import upgrade_cursor_scroll
            if confirm(args,'Update existing Fast Shake and Capsule Scroll libraries? Both builds are checked before replacement. Log out and back in afterwards.'):
                upgrade_cursor_scroll(FastShakeController(home=engine.home,config_dir=engine.config_dir), CapsuleController(home=engine.home,config_dir=engine.config_dir),require_shake=False)
        elif args.command in ('shake','install-shake','install-shake-vectors','upgrade-shake'):
            from dataclasses import asdict
            controller=FastShakeController(home=engine.home,config_dir=engine.config_dir)
            if args.command=='install-shake':
                if confirm(args,'Compile and install Fast Shake Vector, including optional SVG assets?'):controller.install()
            elif args.command=='upgrade-shake':
                if confirm(args,'Build and back up Fast Shake, then replace its user-local library? A new login is required.'):controller.upgrade()
            elif args.command=='install-shake-vectors':
                if confirm(args,'Download Material Cursors SVG data and build private cursor assets?'):controller.install_vectors()
            elif args.action!='trigger-ms' and args.milliseconds is not None:raise ValueError('Milliseconds are only valid with shake trigger-ms.')
            elif args.action=='trigger-ms':
                if args.milliseconds is None:print(controller.settings()['TriggerDuration'])
                else:
                    print('TriggerDuration:',controller.set_trigger_duration(args.milliseconds),'ms')
                    print('After a native upgrade, log out and back in before testing the new setting.')
            elif args.action=='settings':print(json.dumps(controller.settings(),indent=2))
            else:
                action=args.action
                state=controller.status() if action=='status' else enable_persistent(controller,action=='on') if action in ('on','off') else controller.set_startup(action=='startup-on')
                print(json.dumps(asdict(state),indent=2,ensure_ascii=False))
                if state.error:return 1
        elif args.command in ('capsule','install-capsule'):
            from dataclasses import asdict
            controller=CapsuleController(home=engine.home,config_dir=engine.config_dir)
            if args.command=='install-capsule':
                if confirm(args,'Compile and install the optional KWin 6.3.6 effect (no activation)?'):controller.install()
            else:
                action=args.action
                state=controller.status() if action=='status' else enable_persistent(controller,action=='on') if action in ('on','off') else controller.set_startup(action=='startup-on')
                print(json.dumps(asdict(state),indent=2,ensure_ascii=False))
                if state.error:return 1
        elif args.command=='status':
            info=engine.status()
            print(json.dumps(info,indent=2,ensure_ascii=False) if args.json else '\n'.join(f'{k}: {v}' for k,v in info.items()))
        elif args.command=='gear-style':
            if args.value:engine.set_gear_style(args.value)
            print('Settings icon style:',engine.gear_style())
        elif args.command=='wave-style':
            if args.value is not None:engine.apply_preferences(wave_style=args.value)
            print('Dock Wave indicator:',engine.wave_style())
        elif args.command=='preferences':
            if args.gear_style is None and args.palette is None and args.wave_style is None and args.launcher_style is None and args.control_style is None and args.terminal_style is None:raise MotionError('Select at least one preference.')
            print('Completed:',engine.apply_preferences(palette=args.palette,gear_style=args.gear_style,wave_style=args.wave_style,launcher_style=args.launcher_style,control_style=args.control_style,terminal_style=args.terminal_style))
        elif args.command=='palette':
            if args.value:
                if args.transaction:engine.apply_palette(args.value)
                else:engine.set_palette(args.value)
            print('Folder palette:',engine.palette())
        elif args.command=='install-assets':
            if not confirm(args,'Download and install Tela icons and Graphite GTK theme into your user account?'):return 0
            manager=ThemeManager(home=engine.home,config_dir=engine.config_dir,state_dir=engine.state.parent)
            print('Completed:',manager.install_github_recommendations(tela=not args.no_tela,graphite=not args.no_graphite))
        elif args.command=='plan':show_plan(engine,args)
        elif args.command=='apply':
            show_plan(engine,args)
            if not confirm(args,'Apply these system QML changes and restart Plasma?'):return 0
            if (args.palette is not None or args.gear_style is not None or args.wave_style is not None or args.launcher_style is not None or args.control_style is not None or args.terminal_style is not None) and not args.live:raise MotionError('Artwork preferences require --live.')
            apply=engine.apply_live if args.live else engine.apply
            extra={'palette':args.palette,'gear_style':args.gear_style,'wave_style':args.wave_style,'launcher_style':args.launcher_style,'control_style':args.control_style,'terminal_style':args.terminal_style} if args.live else {}
            print('Completed:',apply(args.features,google=not args.no_google,migrate=args.migrate_legacy,pin=args.pin_settings,arrange_tray=args.arrange_tray,**extra))
        elif args.command=='refresh-icons':
            if not confirm(args,'Update installed Dolphin, Settings, Konsole, Dock Wave, Launcher Motion, Control Station and clipboard artwork and restart the Plasma panel?'):return 0
            print('Completed:',engine.refresh_icons())
        elif args.command=='glass-refraction':
            from .glass_refraction import GlassRefractionController
            controller=GlassRefractionController(home=engine.home,config_dir=engine.config_dir)
            action=args.action
            if action=='install':
                if confirm(args,'Compile the EXPERIMENTAL KWin 6.3.6 refraction effect? It will NOT be loaded or enabled at login.'):
                    controller.install()
            elif action=='status':
                result=controller.report();print(json.dumps(result,indent=2));return int(bool(result['error']))
            else:
                if action in ('on','startup-on'):
                    info=engine.control_glass_status()
                    if info['state']!='on' or info['revision']!='V10':raise MotionError('Install and verify Control Station Glass V10 first.')
                    if not confirm(args,'Enable EXPERIMENTAL compositor refraction? V10 skin works without it; save your work first.'):
                        return 0
                if action in ('on','off'):
                    controller.set_loaded(action=='on')
                else:controller.set_startup(action=='startup-on')
                result=controller.report();print(json.dumps(result,indent=2));return int(bool(result['error']))
        elif args.command=='control-glass':
            if args.action=='status':print(json.dumps(engine.control_glass_status(),indent=2))
            elif confirm(args,'Change only the user-local Control Station popup skin? The Plasma panel briefly restarts; layout selection and settings are preserved; Modular redesigns Default.'):
                print('Completed:',engine.set_control_glass(args.action=='on',profile=args.profile))
        elif args.command=='dock-wave':
            if args.action=='status':
                info=engine.status()
                if info.get('error'):raise MotionError(info['error'])
                print('Indicator style:',info.get('wave_style','follow'))
                print('Launcher Motion style:',info.get('launcher_style','pars-paw'))
                print('Dock Wave:', 'on' if 'hover' in info.get('features',()) else 'off')
                print('Panel widget support:', 'prepared' if info.get('panel_wave_prepared') else 'update required' if info.get('panel_wave_available') else 'panel source unavailable')
                if info.get('icon_update_available'):print('Managed artwork update available: run pars-motion dock-wave on to update.')
            else:
                if not confirm(args,'Change Dock Wave while preserving your other effects and panel layout?'):return 0
                print('Completed:',engine.set_dock_wave(args.action=='on'))
        elif args.command=='normal-tray-size':
            if not confirm(args,'Restore normal KDE system tray sizing?'):return 0
            print('Completed:',engine.normalize_tray())
        elif args.command=='restore':
            if not confirm(args,'Restore managed QML files? Existing panel layout and pinned apps will be retained.'):return 0
            print('Completed:',engine.restore())
        elif args.command=='recover':
            if not confirm(args,'Recover the interrupted transaction?'):return 0
            print(engine.recover(args.restore_panel))
        elif args.command=='undo':
            if not confirm(args,'Undo the latest successful transaction?'):return 0
            print(engine.undo(args.restore_panel))
        return 0
    except (MotionError,ThemeError,OSError,ValueError,KeyError,RuntimeError) as e:
        print('Pars Motion:',e,file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print('\nCancelled. If needed, run pars-motion recover.',file=sys.stderr);return 130

if __name__=='__main__':raise SystemExit(main())
