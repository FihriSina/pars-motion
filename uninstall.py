#!/usr/bin/env python3
from pathlib import Path
import json
import os
import shutil
import subprocess

if os.geteuid()==0:raise SystemExit('Run as your ordinary desktop user, not sudo.')
home=Path.home();data=Path(os.environ.get('XDG_DATA_HOME',str(home/'.local/share')));state=Path(os.environ.get('XDG_STATE_HOME',str(home/'.local/state')))/'pars-motion'
wrapper=home/'.local/bin/pars-motion';app=data/'pars-motion/app'
if (state/'pending.json').exists():raise SystemExit('Run pars-motion recover first.')
manifest=state/'manifest.json'
if manifest.exists() and json.loads(manifest.read_text()).get('files'):
    raise SystemExit('Restore originals in Pars Motion or run pars-motion restore before uninstalling the manager.')
if app.is_symlink():raise SystemExit('Refusing a symlinked app directory.')
# Only remove the independently owned sidebar launcher when it still matches.
sidebar_entry='pars-motion-dolphin-sidebar.desktop'
sidebar_target=data/'applications'/sidebar_entry
sidebar_source=app/'assets'/sidebar_entry
if sidebar_target.exists() or sidebar_target.is_symlink():
    if sidebar_source.is_file() and not sidebar_target.is_symlink() and sidebar_target.is_file():
        quoted='"'+str(wrapper).replace('\\','\\\\').replace('"','\\"').replace('$','\\$').replace('`','\\`').replace('%','%%')+'"'
        expected=sidebar_source.read_text(encoding='utf-8').replace('Exec=pars-motion dolphin-sidebar launch','Exec='+quoted+' dolphin-sidebar launch')
        if sidebar_target.read_text(encoding='utf-8')==expected:sidebar_target.unlink()
        else:print('Leaving modified Dolphin sidebar launcher:',sidebar_target)
    else:print('Leaving unverified Dolphin sidebar launcher:',sidebar_target)
if app.is_dir():shutil.rmtree(app)
for path in [wrapper,data/'applications/pars-motion.desktop',data/'icons/hicolor/scalable/apps/pars-motion.svg']:
    path.unlink(missing_ok=True)
print('Pars Motion manager removed. Backups and preferences retained:',state)
