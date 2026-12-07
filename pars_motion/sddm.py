"""Unprivileged SDDM chooser; privileged changes require explicit confirmation."""
import os, re, sys, subprocess, shutil
from pathlib import Path
from .engine import run, MotionError

BUNDLE=Path(__file__).resolve().parent/'sddm_bundle'
THEMES={'pars-glass':'Pars Glass','pars-neon':'Pars Neon','pars-anadolu':'Anadolu Ufku','pars-minimal':'Pars Minimal','pars-fluent':'Pardus Fluent','pars-flow':'Pardus Flow','pars-flow-signature':'Pardus Flow Signature','pars-flow-pure':'Pardus Flow Pure','pars-flow-pure-slim':'Pardus Flow Pure Slim'}

class SddmManager:
    def __init__(self,root=Path('/'),lockscreen=None):
        self.root=Path(root)
        self.lockscreen=lockscreen
    def current(self):
        current='';directory='/usr/share/sddm/themes'
        paths=[]
        for p in ('usr/lib/sddm/sddm.conf.d','etc/sddm.conf.d'):paths.extend(sorted((self.root/p).glob('*.conf')))
        paths.append(self.root/'etc/sddm.conf')
        for p in paths:
            try:text=p.read_text(encoding='utf-8')
            except (OSError,UnicodeError):continue
            section=''
            for line in text.splitlines():
                if line.strip().startswith('['):section=line.strip()
                elif section=='[Theme]' and '=' in line:
                    key,value=line.split('=',1)
                    if key.strip()=='Current':current=value.strip()
                    elif key.strip()=='ThemeDir':directory=value.strip()
        return current,directory
    def installed(self,slug):
        import hashlib,json
        if slug not in THEMES or self.current()[1]!='/usr/share/sddm/themes':return False
        base=self.root/'usr/share/sddm/themes'/slug
        try:
            payload=json.loads((BUNDLE/'payload.json').read_text());prefix='themes/'+slug+'/'
            if base.is_symlink() or not base.is_dir():return False
            for key,expected in payload.items():
                if not key.startswith(prefix):continue
                path=base/key[len(prefix):]
                if path.is_symlink() or not path.is_file() or path.parent.is_symlink():return False
                if hashlib.sha256(path.read_bytes()).hexdigest()!=expected:return False
            return True
        except (OSError,ValueError,KeyError):return False
    def preview_path(self,slug):
        if slug not in THEMES: raise ValueError('Unknown theme')
        return BUNDLE/'themes'/slug
    def operation(self,action,slug=None):
        if action not in ('install','activate','restore','rollback') or (action=='activate' and slug not in THEMES):raise ValueError('Invalid SDDM operation.')
        if os.geteuid()==0: raise MotionError('Run Pars Motion as the normal desktop user.')
        if action=='install':
            # Full local Qt checks, before the only privileged write step.
            try:result=subprocess.run([sys.executable,str(BUNDLE/'preflight.py')],cwd=BUNDLE,timeout=480)
            except (OSError,subprocess.TimeoutExpired) as e:raise MotionError('SDDM preflight could not finish: '+str(e)) from e
            if result.returncode:raise MotionError('SDDM preflight failed; no installation attempted.')
        args=['sudo','-A' if os.environ.get('PARS_MOTION_GUI_AUTH')=='1' else '-v']
        if args[-1]=='-v':run(args,capture=False,timeout=180);args=['sudo','-n']
        result=run([*args,'--','/usr/bin/python3',str(BUNDLE/'install_manager.py'),action,*([slug] if slug else [])],capture=False,timeout=180)
        if result.returncode == 0:
            try:
                from .lockscreen import LockScreenWallpaperManager
                lockscreen = self.lockscreen or LockScreenWallpaperManager()
                if action == 'activate':
                    synced = lockscreen.sync(slug)
                    print('Lock-screen wallpaper synchronized:', synced['theme'])
                elif action == 'install':
                    current, _ = self.current()
                    if current in THEMES:
                        synced = lockscreen.sync(current)
                        print('Lock-screen wallpaper synchronized:', synced['theme'])
                elif action in ('restore', 'rollback'):
                    restored = lockscreen.restore()
                    if restored['restored']:
                        print('Previous lock-screen wallpaper settings restored.')
                    else:
                        print(restored['message'])
            except (OSError, ValueError, RuntimeError) as error:
                print('WARNING: SDDM operation succeeded, but lock-screen wallpaper synchronization failed:', error, file=sys.stderr)
        return result.returncode
