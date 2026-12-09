"""Opt-in KDecoration3 titlebar. Build separately; never touch boot or layout settings."""
from __future__ import annotations
import configparser
import fcntl
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shlex
import tempfile
import time
from contextlib import contextmanager
from .scroll_cursor import CapsuleController, ScrollCursorError
from .engine import atomic

PLUGIN = 'org.pars.motion.titlebar'
GROUP = 'org.kde.kdecoration2'
MISSING = '__PARS_TITLEBAR_ABSENT_5e98__'
DEFAULTS = {'duration':240, 'delay':750, 'only_maximized':True, 'exceptions':''}

class TitlebarError(RuntimeError): pass


def validated(duration=240, delay=750, only_maximized=True, exceptions=''):
    if type(duration) is not int or not 100 <= duration <= 600:
        raise TitlebarError('Animation duration must be 100–600 ms.')
    if type(delay) is not int or not 250 <= delay <= 4000:
        raise TitlebarError('Hide delay must be 250–4000 ms.')
    if type(only_maximized) is not bool or not isinstance(exceptions, str) or len(exceptions)>1000:
        raise TitlebarError('Invalid titlebar settings.')
    if any(not re.fullmatch(r'[A-Za-z0-9_.?* -]{1,120}', x.strip()) for x in exceptions.split(';') if x.strip()):
        raise TitlebarError('Use semicolon-separated window class patterns (letters, digits, dot, dash, underscore, * or ?).')
    return {'duration':duration, 'delay':delay, 'only_maximized':only_maximized,
            'exceptions':';'.join(x.strip() for x in exceptions.split(';') if x.strip())}


class TitlebarManager(CapsuleController):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.state = self.config / 'pars-motion-titlebar'
        self.settings_path = self.config / 'pars-motion-titlebar.ini'
        self.record = self.state / 'previous.json'
        self.receipt = self.state / 'build.json'
        self.envfile = self.config / 'plasma-workspace/env/pars-titlebar.sh'
        self.kwinrc = self.config / 'kwinrc'

    def safe(self, path):
        path=Path(path)
        # Refuse symlinks in the feature's own paths and their parents below home.
        p=path
        while p != p.parent:
            if p.is_symlink(): raise TitlebarError('Refusing symlink: '+str(p))
            if p==self.home:break
            p=p.parent
        return path

    @contextmanager
    def lock(self):
        if os.geteuid()==0: raise TitlebarError('Run as the ordinary desktop user, not root.')
        self.safe(self.state).mkdir(mode=0o700,parents=True,exist_ok=True)
        with self.safe(self.state/'lock').open('a') as f:
            fcntl.flock(f,fcntl.LOCK_EX)
            yield

    def plugin_path(self):
        return self.plugin_root()/'org.kde.kdecoration3'/(PLUGIN+'.so')

    def _read_json(self,path):
        self.safe(path)
        if not path.exists():return None
        try:return json.loads(path.read_text())
        except (ValueError,OSError) as e:raise TitlebarError('Invalid titlebar record: '+str(path)) from e

    def _read_key(self,key,default=MISSING):
        self.safe(self.kwinrc)
        return self.command('kreadconfig6','--file',self.kwinrc,'--group',GROUP,'--key',key,'--default',default)

    def _write_library(self,value):
        self.safe(self.kwinrc)
        args=['kwriteconfig6','--file',self.kwinrc,'--group',GROUP,'--key','library']
        self.command(*args, '--delete' if value==MISSING else value)
        if self._read_key('library')!=value:raise TitlebarError('Decoration configuration readback failed.')

    def runtime(self):
        info=self.command('qdbus6','org.kde.KWin','/KWin','org.kde.KWin.supportInformation',timeout=8)
        match=re.search(r'^Plugin:\s*([^\s]+)\s*$',info,re.M)
        return match.group(1) if match else ''

    def _reload(self,expected=None):
        self.command('qdbus6','org.kde.KWin','/KWin','org.kde.KWin.reconfigure',timeout=15)
        if expected:
            for _ in range(15):
                if self.runtime()==expected:return
                time.sleep(.15)
            raise TitlebarError('KWin did not report the expected decoration. Restore the previous theme.')

    def preferences(self):
        self.safe(self.settings_path)
        if not self.settings_path.exists():return DEFAULTS.copy()
        c=configparser.ConfigParser(interpolation=None)
        try:
            c.read(self.settings_path,encoding='utf-8');s=c['Reveal']
            return validated(s.getint('duration',240),s.getint('delay',750),s.getboolean('only_maximized',True),s.get('exceptions','').strip('"'))
        except (ValueError,KeyError,configparser.Error) as e:raise TitlebarError('Invalid titlebar preferences.') from e

    def _write_preferences(self,settings):
        c=configparser.ConfigParser(interpolation=None);c['Reveal']={**{k:str(v).lower() if type(v) is bool else str(v) for k,v in settings.items()},'enabled':'true'}
        c['Reveal']['exceptions']='"'+settings['exceptions']+'"'
        buf=io.StringIO();c.write(buf,space_around_delimiters=False)
        atomic(self.safe(self.settings_path),buf.getvalue().encode())

    def _installed(self):
        r=self._read_json(self.receipt);p=self.safe(self.plugin_path())
        if not r or not p.is_file():return False
        return isinstance(r,dict) and r.get('sha256')==hashlib.sha256(p.read_bytes()).hexdigest()

    def _plugin_path_live(self):
        pid=self.command('qdbus6','org.freedesktop.DBus','/org/freedesktop/DBus','org.freedesktop.DBus.GetConnectionUnixProcessID','org.kde.KWin')
        if not pid.isdigit():return False
        try:data=(Path('/proc')/pid/'environ').read_bytes().split(b'\0')
        except PermissionError:return None  # KWin may be non-dumpable; not evidence of a missing path.
        except OSError:return False
        prefix=b'QT_PLUGIN_PATH='
        return any(str(self.plugin_root()) in os.fsdecode(line[len(prefix):]).split(':')
                   for line in data if line.startswith(prefix))

    def _path_readiness(self):
        live=self._plugin_path_live()
        if live is not None:return 'kwin-process' if live else 'missing'
        # Session environment is only indirect evidence. An explicit activation
        # still requires the existing KWin runtime readback and rollback.
        try:
            env=self.command('systemctl','--user','show-environment')
        except RuntimeError:return 'unverified'
        for line in env.splitlines():
            if line.startswith('QT_PLUGIN_PATH=') and str(self.plugin_root()) in line.partition('=')[2].split(':'):
                return 'session-environment-only'
        return 'unverified'

    def status(self):
        out={'compatible':False,'installed':False,'configured':False,'active':False,'pending_login':False,'plugin_path_verification':'not-checked','recoverable':False,'settings':DEFAULTS.copy(),'error':''}
        try:
            out['settings']=self.preferences()
            out['recoverable']=self._read_json(self.record) is not None
            out['compatible']=self.compatible()
            if not out['compatible']:return out
            out['installed']=self._installed()
            out['configured']=self._read_key('library')==PLUGIN
            out['active']=self.runtime()==PLUGIN
            if out['installed']:
                out['plugin_path_verification']=self._path_readiness()
                out['pending_login']=out['plugin_path_verification'] not in ('kwin-process','session-environment-only')
        except (OSError,RuntimeError,ValueError) as e:out['error']=str(e)
        return out

    def install(self):
        with self.lock():
            if not self.compatible():raise TitlebarError('KWin 6.3.6 Wayland required.')
            if self._read_key('library')==PLUGIN:raise TitlebarError('Disable Pars Reveal before installing.')
            p=self.safe(self.plugin_path())
            if p.exists():
                if self._installed():return self.status()
                raise TitlebarError('An unknown decoration library already exists; not overwritten.')
            runtime=self.command('dpkg-query','-W','-f=${Version}','libkdecorations3-6')
            dev=self.command('dpkg-query','-W','-f=${Version}','libkdecorations3-dev')
            if runtime!=dev:raise TitlebarError('Installed KDecoration runtime and development packages must match.')
            envtext='export QT_PLUGIN_PATH='+shlex.quote(str(self.plugin_root()))+'${QT_PLUGIN_PATH:+:$QT_PLUGIN_PATH}\n'
            self.safe(self.envfile)
            if self.envfile.exists() and self.envfile.read_text()!=envtext:raise TitlebarError('Existing plugin environment differs; not overwritten.')
            source=Path(__file__).resolve().parent/'titlebar_native'
            with tempfile.TemporaryDirectory(prefix='pars-titlebar-build-') as tmp:
                b=Path(tmp)/'build'
                print(self.command('cmake','-S',source,'-B',b,'-DCMAKE_BUILD_TYPE=Release',timeout=120),flush=True)
                print(self.command('cmake','--build',b,'--parallel','2',timeout=600),flush=True)
                files=list(b.rglob(PLUGIN+'.so'))
                if len(files)!=1:raise TitlebarError('Expected one decoration library.')
                data=files[0].read_bytes()
                if not data.startswith(b'\x7fELF'):raise TitlebarError('Invalid decoration library.')
                deps=self.command('ldd','-r',files[0],timeout=15)
                if 'not found' in deps or 'undefined symbol' in deps:raise TitlebarError('Decoration dependencies are unresolved.')
                probes=list(b.rglob('parstitlebar-probe'))
                if len(probes)!=1:raise TitlebarError('Missing decoration factory probe.')
                self.command(probes[0],files[0],timeout=15)
                p.parent.mkdir(parents=True,exist_ok=True)
                fd,stage=tempfile.mkstemp(dir=p.parent,prefix='.pars-titlebar-')
                staged=Path(stage);created=False;created_env=False
                try:
                    with os.fdopen(fd,'wb') as f:f.write(data)
                    staged.chmod(0o755);os.link(staged,p);created=True
                    if not self.envfile.exists():
                        self.envfile.parent.mkdir(parents=True,exist_ok=True)
                        with self.envfile.open('x') as f:f.write(envtext)
                        created_env=True
                    elif self.envfile.read_text()!=envtext:raise TitlebarError('Plugin environment changed during installation.')
                    atomic(self.safe(self.receipt),json.dumps({'sha256':hashlib.sha256(data).hexdigest(),'version':1}).encode())
                except BaseException:
                    if created:p.unlink(missing_ok=True)
                    if created_env:self.envfile.unlink(missing_ok=True)
                    raise
                finally:staged.unlink(missing_ok=True)
            print('Decoration built and installed; not enabled. Log out/in if pending_login is true.',flush=True)
            return self.status()

    def configure(self,**settings):
        settings=validated(**settings)
        with self.lock():
            self._write_preferences(settings)
            if self.compatible() and self.runtime()==PLUGIN:self._reload(PLUGIN)
            return self.status()

    def enable(self,**settings):
        settings=validated(**settings)
        with self.lock():
            if not self.compatible() or not self._installed():raise TitlebarError('Build the verified decoration first (KWin 6.3.6 Wayland).')
            if self._path_readiness() not in ('kwin-process','session-environment-only'):raise TitlebarError('The KWin plugin path could not be established. Log out and back in before enabling.')
            if self._read_key('NoPlugin','false').lower()=='true':raise TitlebarError('KWin window decorations are disabled; no change made.')
            original=self._read_key('library');live=self.runtime()
            if original==PLUGIN:
                if live!=PLUGIN or not self._read_json(self.record):raise TitlebarError('Unmanaged or failed activation. Restore first.')
                self._write_preferences(settings);self._reload(PLUGIN);return self.status()
            if self._read_json(self.record):raise TitlebarError('Previous recovery record exists. Disable/restore first.')
            if not live or (original!=MISSING and live!=original):raise TitlebarError('Current decoration differs from saved configuration; no change made.')
            self._write_preferences(settings)
            record={'library':original,'runtime':live}
            atomic(self.safe(self.record),json.dumps(record).encode())
            try:
                self._write_library(PLUGIN);self._reload(PLUGIN)
            except BaseException:
                # Never overwrite an unrelated concurrent theme change.
                if self._read_key('library')==PLUGIN:
                    self._write_library(original);self._reload(live)
                self.record.unlink(missing_ok=True)
                raise
            return self.status()

    def disable(self):
        with self.lock():
            r=self._read_json(self.record)
            if not r:
                if self._read_key('library')==PLUGIN:raise TitlebarError('No previous theme receipt. Choose another decoration in KDE System Settings.')
                return self.status()
            if not isinstance(r,dict) or not isinstance(r.get('library'),str) or not isinstance(r.get('runtime'),str) or r['library']==PLUGIN:
                raise TitlebarError('Invalid previous decoration receipt.')
            current=self._read_key('library')
            if current==PLUGIN:self._write_library(r['library'])
            elif current!=r['library']:
                # User chose a different theme; preserve it and discard only our ownership.
                self.record.unlink();return self.status()
            # Can restore config from a TTY when KWin is not running.
            if self.compatible():self._reload(r['runtime'])
            self.record.unlink()
            return self.status()
