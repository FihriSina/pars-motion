#!/usr/bin/env python3
"""User-level app installer; never patches Plasma or requests root."""
from pathlib import Path
import importlib.util
import os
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
with tempfile.TemporaryDirectory(dir=app.parent,prefix='install-') as tmp:
    stage=Path(tmp)/'app';stage.mkdir()
    shutil.copytree(root/'pars_motion',stage/'pars_motion',ignore=shutil.ignore_patterns('__pycache__','*.pyc'))
    (stage/'pars_motion/askpass').chmod(0o755)
    shutil.copytree(root/'assets',stage/'assets');shutil.copy2(root/'launch.py',stage/'launch.py')
    previous=Path(tmp)/'previous'
    if app.exists():app.rename(previous)
    try:stage.rename(app)
    except BaseException:
        if previous.exists():previous.rename(app)
        raise
wrapper=bin_dir/'pars-motion'
wrapper.write_text('#!/bin/sh\nexec /usr/bin/python3 '+shlex.quote(str(app/'launch.py'))+' "$@"\n')
wrapper.chmod(0o755)
shutil.copy2(root/'assets/pars-motion.svg',icons/'pars-motion.svg')
def desktop_quote(path):
    s=str(path).replace('\\','\\\\').replace('"','\\"').replace('$','\\$').replace('`','\\`').replace('%','%%')
    return '"'+s+'"'
(desktop/'pars-motion.desktop').write_text('[Desktop Entry]\nType=Application\nName=Pars Motion\nGenericName=Plasma animation manager\nGenericName[tr]=Plasma animasyon yoneticisi\nComment=Manage state-aware KDE panel animations\nComment[tr]=KDE panel animasyonlarini yonet\nExec='+desktop_quote(wrapper)+' gui\nIcon=pars-motion\nTerminal=false\nCategories=Settings;DesktopSettings;Qt;\nStartupNotify=true\n')
print('Pars Motion installed for your account. Open it from the application menu.\nCommand:',wrapper)
if not importlib.util.find_spec('PyQt6'):print('GUI dependency missing: sudo apt install python3-pyqt6 sudo\nThe command-line interface is available without PyQt6.')
