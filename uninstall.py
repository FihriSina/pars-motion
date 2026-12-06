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
if app.is_dir():shutil.rmtree(app)
for path in [wrapper,data/'applications/pars-motion.desktop',data/'icons/hicolor/scalable/apps/pars-motion.svg']:
    path.unlink(missing_ok=True)
print('Pars Motion manager removed. Backups and preferences retained:',state)
