#!/usr/bin/env python3
"""User-level app installer; never patches Plasma or requests root."""
from pathlib import Path
import importlib.util
import os
import re
import shlex
import shutil
import sys
import tempfile

if os.geteuid()==0:
    raise SystemExit('Run as your ordinary desktop user, not sudo.')
if sys.version_info<(3,10):raise SystemExit('Python 3.10+ required.')
root=Path(__file__).resolve().parent
home=Path.home();data=Path(os.environ.get('XDG_DATA_HOME',str(home/'.local/share')))
app=data/'pars-motion/app';bin_dir=home/'.local/bin';desktop=data/'applications';icons=data/'icons/hicolor/scalable/apps'
for directory in (app.parent,bin_dir,desktop,icons):directory.mkdir(parents=True,exist_ok=True)
if app.is_symlink():raise SystemExit('Refusing a symlinked app installation path.')
from pars_motion import __version__
backup=app.parent/('app.before-'+__version__)
if backup.is_symlink() or (backup.exists() and not backup.is_dir()):
    raise SystemExit('Unsafe app backup path.')
if sys.argv[1:]==['--rollback']:
    if not backup.is_dir() or not app.is_dir():raise SystemExit('No previous app installation to restore.')
    current_version=(app/'pars_motion/__init__.py').read_text(encoding='utf-8')
    if f'__version__ = "{__version__}"' not in current_version:raise SystemExit('Current app does not match this installer; no changes made.')
    with tempfile.TemporaryDirectory(dir=app.parent,prefix='rollback-') as tmp:
        current=Path(tmp)/'current';app.rename(current)
        try:backup.rename(app)
        except BaseException:current.rename(app);raise
    print('Previous application restored; user settings untouched.');raise SystemExit(0)
if sys.argv[1:]:raise SystemExit('Unknown installer arguments.')
with tempfile.TemporaryDirectory(dir=app.parent,prefix='install-') as tmp:
    stage=Path(tmp)/'app';stage.mkdir()
    shutil.copytree(root/'pars_motion',stage/'pars_motion',ignore=shutil.ignore_patterns('__pycache__','*.pyc'))
    (stage/'pars_motion/askpass').chmod(0o755)
    shutil.copytree(root/'assets',stage/'assets');shutil.copy2(root/'launch.py',stage/'launch.py')
    shutil.copy2(root/'pars-grub-vm-test.sh',stage/'pars-grub-vm-test.sh')
    shutil.copytree(root/'tests',stage/'tests',ignore=shutil.ignore_patterns('__pycache__','*.pyc'))
    for filename in ('verify.py','verify.sh'):shutil.copy2(root/filename,stage/filename)
    previous=Path(tmp)/'previous'
    if app.exists():app.rename(previous)
    try:
        stage.rename(app)
        if previous.exists() and not backup.exists():
            previous.rename(backup)
    except BaseException:
        if app.exists():shutil.rmtree(app)
        if previous.exists():previous.rename(app)
        raise
wrapper=bin_dir/'pars-motion'
wrapper.write_text('#!/bin/sh\nexec /usr/bin/python3 '+shlex.quote(str(app/'launch.py'))+' "$@"\n')
wrapper.chmod(0o755)
shutil.copy2(root/'assets/pars-motion.svg',icons/'pars-motion.svg')
for size in (16,22,24,32,48,64,128,256):
    source=root/'assets/icons'/f'pars-motion-{size}.png'
    if source.is_file():
        target=data/'icons/hicolor'/f'{size}x{size}/apps/pars-motion.png'
        target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(source,target)
def desktop_quote(path):
    s=str(path).replace('\\','\\\\').replace('"','\\"').replace('$','\\$').replace('`','\\`').replace('%','%%')
    return '"'+s+'"'
desktop_text=(root/'assets/pars-motion.desktop').read_text(encoding='utf-8')
(desktop/'pars-motion.desktop').write_text(desktop_text.replace('Exec=pars-motion gui','Exec='+desktop_quote(wrapper)+' gui'),encoding='utf-8')
# One-time migration from 0.1.79/0.1.80. Only generated Pars Sidebar artifacts.
def remove_retired_sidebar(data, config, wrapper):
    target=data/'applications/pars-motion-dolphin-sidebar.desktop'
    expected=LEGACY_LAUNCHER.replace('Exec=pars-motion dolphin-sidebar launch','Exec='+desktop_quote(wrapper)+' dolphin-sidebar launch')
    if target.is_symlink():
        print('Leaving linked retired launcher:',target,file=sys.stderr)
    elif target.is_file():
        if target.stat().st_size<=16384 and target.read_text(encoding='utf-8',errors='replace') in (expected,LEGACY_LAUNCHER):
            target.unlink()
        else:
            print('Leaving modified retired launcher:',target,file=sys.stderr)
    folder=config/'pars-motion-dolphin-sidebar'
    if folder.is_symlink() or (folder.exists() and not folder.is_dir()):
        print('Leaving unsafe retired preference directory:',folder,file=sys.stderr)
        return
    if not folder.is_dir():return
    pref=folder/'profile.json'
    if pref.is_file() and not pref.is_symlink():pref.unlink()
    styles=folder/'styles'
    if styles.is_dir() and not styles.is_symlink():
        for item in styles.iterdir():
            if item.is_file() and not item.is_symlink() and re.fullmatch(r'[a-z-]+-[a-z-]+-[0-9a-f]{16}\.qss',item.name):
                item.unlink()
        if not any(styles.iterdir()):styles.rmdir()
    if not any(folder.iterdir()):folder.rmdir()
    else:print('Leaving unrecognized retired theme files:',folder,file=sys.stderr)

LEGACY_LAUNCHER = '[Desktop Entry]\nType=Application\nName=Dolphin — Pars Sidebar\nGenericName=File Manager\nGenericName[tr]=Dosya Yöneticisi\nGenericName[de]=Dateimanager\nGenericName[fr]=Gestionnaire de fichiers\nGenericName[es]=Gestor de archivos\nComment=Open Dolphin with the saved Pars Motion sidebar appearance\nComment[tr]=Dolphin’i kaydedilmiş Pars Motion sol panel görünümüyle aç\nExec=pars-motion dolphin-sidebar launch %U\nIcon=org.kde.dolphin\nTerminal=false\nCategories=Qt;KDE;System;FileTools;FileManager;\nStartupNotify=true\nDBusActivatable=false\n'
try:
    remove_retired_sidebar(data,Path(os.environ.get('XDG_CONFIG_HOME',str(home/'.config'))),wrapper)
except OSError as error:
    print('Retired Dolphin theme cleanup incomplete:',error,file=sys.stderr)
for command in (['gtk-update-icon-cache','-f','-t',str(data/'icons/hicolor')], ['update-desktop-database','-q',str(desktop)], ['kbuildsycoca6','--noincremental']):
    if shutil.which(command[0]):
        try:__import__('subprocess').run(command,stdout=__import__('subprocess').DEVNULL,stderr=__import__('subprocess').DEVNULL,timeout=15,check=False)
        except Exception:pass
print('Pars Motion installed for your account. Open it from the application menu.\nCommand:',wrapper)
if backup.exists():print('Previous application backup:',backup)
if not importlib.util.find_spec('PyQt6'):print('GUI dependency missing: sudo apt install python3-pyqt6 sudo\nThe command-line interface is available without PyQt6.')

# Import optional source wallpapers outside the app directory: upgrades and
# rollbacks must never remove the user's library or active slideshow links.
try:
    from pars_motion.wallpapers import WallpaperManager
    manager=WallpaperManager(home=home)
    folder=manager.ensure_library()
    source=root/'wallpapers'
    if source.is_dir():
        added,duplicates,errors=manager.import_paths([source])
        print(f'Wallpapers imported: {len(added)}; duplicates: {duplicates}; errors: {len(errors)}')
        for error in errors: print(error,file=sys.stderr)
    print('Wallpaper library:',folder)
except (OSError,RuntimeError) as error:
    print('Application installed; optional wallpaper import failed:',error,file=sys.stderr)
