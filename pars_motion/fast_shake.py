"""Manage Fast Shake Vector; native upgrades require explicit consent."""
from __future__ import annotations
from pathlib import Path
import json
import fcntl
import math
import shutil
import sys
import tempfile
import os
from .scroll_cursor import CapsuleController, ScrollCursorError

# Values match the native plugin's exact ranges and defaults.
SETTINGS = {
    'TriggerDuration': (120, 50, 600),
    'Sensitivity': (2.5, 1.5, 8.0),
    'GrowDuration': (110, 50, 500),
    'ShrinkDuration': (200, 50, 500),
    'HoldDuration': (2000, 250, 5000),
    'Magnification': (3.0, 1.2, 6.0),
}
MISSING = '__pars_missing__'
TRIGGER_MARKER = b'PARS_FAST_SHAKE_TRIGGER_V1'

class FastShakeController(CapsuleController):
    effect = 'parsfastshake'
    native_dir = 'shake_native'
    env_name = 'pars-fast-shake.sh'
    builtin = 'shakecursor'

    @property
    def state_dir(self):
        return self.home/'.local/share/pars-fast-shake'

    @property
    def builtin_backup(self):
        return self.state_dir/'pars-motion-builtin.json'

    def read_key(self, group, key, default=MISSING):
        return self.command('kreadconfig6','--file',self.config/'kwinrc','--group',group,'--key',key,'--default',default)

    def write_key(self, group, key, value):
        args=['kwriteconfig6','--file',self.config/'kwinrc','--group',group,'--key',key]
        self.command(*args,*(['--delete'] if value==MISSING else [value]))
        if self.read_key(group,key) != str(value):
            raise ScrollCursorError(f'KWin setting {key} could not be verified.')

    def builtin_loaded(self):
        v=self.dbus('isEffectLoaded',self.builtin).lower()
        if v not in ('true','false'):raise ScrollCursorError('Could not verify KDE Shake Cursor.')
        return v=='true'

    def set_builtin_runtime(self, enabled):
        if self.builtin_loaded() != enabled:
            if enabled:
                if self.dbus('loadEffect',self.builtin).lower()!='true':
                    raise ScrollCursorError('KWin refused to restore Shake Cursor.')
            else:self.dbus('unloadEffect',self.builtin)
            if self.builtin_loaded()!=enabled:raise ScrollCursorError('Could not verify KDE Shake Cursor runtime.')

    def set_loaded(self, enabled):
        state=self.status()
        if enabled:
            if state.error or not state.compatible or not state.available:
                raise ScrollCursorError(state.error or 'Fast Shake requires KWin 6.3.6 Wayland and a discovered plugin.')
            old=self.read_key('Plugins','shakecursorEnabled')
            was=self.builtin_loaded()
            # Save only when this app is actually taking ownership of the built-in effect.
            created=False
            if not self.builtin_backup.exists() and (was or old.lower()!='false'):
                self.state_dir.mkdir(parents=True,exist_ok=True)
                with self.builtin_backup.open('x') as f:json.dump({'startup':old,'loaded':was},f)
                created=True
            try:
                self.set_builtin_runtime(False)
                self.write_key('Plugins','shakecursorEnabled','false')
                return super().set_loaded(True)
            except (ScrollCursorError,OSError):
                # Roll back the conflict switch only if the custom effect is not running.
                if not self.loaded():
                    self.write_key('Plugins','shakecursorEnabled',old)
                    self.set_builtin_runtime(was)
                    if created:self.builtin_backup.unlink(missing_ok=True)
                raise
        result=super().set_loaded(False)
        # Restore only a preference that Pars Motion itself changed. An independently
        # installed Fast Shake with stock already disabled is left alone.
        if state.compatible and not state.error and self.builtin_backup.is_file():
            saved=json.loads(self.builtin_backup.read_text())
            if self.read_key('Plugins','shakecursorEnabled').lower()=='false':
                self.write_key('Plugins','shakecursorEnabled',saved['startup'])
                self.set_builtin_runtime(bool(saved['loaded']))
            self.builtin_backup.unlink()
        return result

    def set_startup(self, enabled):
        if enabled:
            state=self.status()
            if state.error or not state.loaded:raise ScrollCursorError(state.error or 'Test Fast Shake before enabling it at login.')
            # Repair a possible stock effect conflict before persisting.
            self.set_loaded(True)
        return super().set_startup(enabled)

    def vector_ready(self):
        root=self.state_dir/'vector-0.1.2'
        return (root/'.complete').is_file() and all((root/'material_cursors/cursors'/s).is_file() for s in ('default','pointer','text'))

    def install_vectors(self):
        if self.vector_ready():return True
        if os.geteuid()==0:raise ScrollCursorError('Run as the desktop user, not root.')
        self.state_dir.mkdir(parents=True,exist_ok=True)
        root=self.state_dir/'vector-0.1.2'
        if root.exists():raise ScrollCursorError('Existing incomplete vector directory preserved: '+str(root))
        missing=[cmd for cmd in ('git','xcursorgen') if not shutil.which(cmd)]
        if not (shutil.which('rsvg-convert') or shutil.which('inkscape')):missing.append('rsvg-convert or inkscape')
        if missing:raise ScrollCursorError('Missing vector tools: '+', '.join(missing))
        with tempfile.TemporaryDirectory(prefix='vector-',dir=self.state_dir) as tmp:
            tmp=Path(tmp)
            print('Downloading Material Cursors SVG data (no upstream scripts executed)...',flush=True)
            self.command('git','clone','--quiet','--depth','1','https://github.com/varlesh/material-cursors.git',tmp/'repo',timeout=120)
            render=Path(__file__).resolve().parent/self.native_dir/'render_vectors.py'
            print(self.command(sys.executable,render,tmp/'repo',tmp/'assets',timeout=600),flush=True)
            if root.exists():raise ScrollCursorError('Vector directory appeared during setup; not replaced.')
            (tmp/'assets').rename(root)
        return self.vector_ready()

    def install(self):
        super().install()
        # The source is the exact verified Vector revision; assets are optional and
        # are never a requirement to use other cursor themes.
        try:self.install_vectors()
        except (ScrollCursorError,OSError) as exc:print('Vector assets unavailable; using raster fallback:',exc,flush=True)

    def local_upgrade_path(self):
        """Only the user-local plugin; never replace a distro-managed library."""
        plugin = self.plugin_path()
        if not plugin.is_file() or plugin.resolve() != plugin.absolute():
            raise ScrollCursorError('No regular user-local Fast Shake library found; system or symlinked plugins are not replaced.')
        if plugin.stat().st_uid != os.geteuid():
            raise ScrollCursorError('The Fast Shake library is not owned by the desktop user.')
        return plugin

    def trigger_supported(self):
        """On-disk capability. A running KWin may still have the old inode mapped."""
        try:
            data=self.local_upgrade_path().read_bytes()
            return data.startswith(b'\x7fELF') and TRIGGER_MARKER in data
        except (OSError, ScrollCursorError):return False

    def upgrade_available(self):
        try:
            data=self.local_upgrade_path().read_bytes()
            return data.startswith(b'\x7fELF') and TRIGGER_MARKER not in data
        except (OSError, ScrollCursorError):return False

    def _compile_upgrade(self, build):
        source = Path(__file__).resolve().parent/self.native_dir
        print('Building Fast Shake Vector 0.1.6 (KWin 6.3.6)...', flush=True)
        print(self.command('cmake','-S',source,'-B',build,'-DCMAKE_BUILD_TYPE=Release','-DQT_NO_CREATE_VERSIONLESS_TARGETS=ON',timeout=120),flush=True)
        print(self.command('cmake','--build',build,'--parallel','2',timeout=600),flush=True)
        candidates = list(build.rglob(self.effect+'.so'))
        if len(candidates)!=1 or not candidates[0].is_file():
            raise ScrollCursorError('Expected exactly one built Fast Shake library.')
        candidate = candidates[0]
        data = candidate.read_bytes()
        if not data.startswith(b'\x7fELF') or TRIGGER_MARKER not in data:
            raise ScrollCursorError('Compiled library is missing trigger-duration support.')
        if 'not found' in self.command('ldd',candidate):
            raise ScrollCursorError('Compiled effect has unresolved dependencies.')
        return candidate

    def upgrade(self):
        """Build first; atomically replace the on-disk inode, never reload KWin.

        Preserve the original library in a private backup and leave all runtime,
        startup, stock-effect and cursor artwork settings untouched. A new login
        is required because Qt/KWin may cache an already-loaded plugin factory.
        """
        if os.geteuid()==0:raise ScrollCursorError('Run as the desktop user, not root.')
        state=self.status()
        if state.error or not state.compatible:
            raise ScrollCursorError(state.error or 'Only KWin 6.3.6 Wayland is supported.')
        plugin=self.local_upgrade_path()
        if self.trigger_supported():
            print('Fast Shake trigger support already installed on disk. Log out and back in if not done since upgrading.',flush=True)
            return None
        kwin=self.command('dpkg-query','-W','-f=${Version}','kwin-wayland')
        dev=self.command('dpkg-query','-W','-f=${Version}','kwin-dev')
        if kwin!=dev:raise ScrollCursorError('kwin-dev and kwin-wayland package versions must match.')
        self.state_dir.mkdir(parents=True,exist_ok=True)
        with (self.state_dir/'upgrade.lock').open('a') as lock:
            fcntl.flock(lock,fcntl.LOCK_EX)
            plugin=self.local_upgrade_path()
            original=plugin.read_bytes()
            if TRIGGER_MARKER in original:return None
            if not original.startswith(b'\x7fELF'):raise ScrollCursorError('Existing plugin is not an ELF library.')
            with tempfile.TemporaryDirectory(prefix='pars-shake-build-') as tmp:
                candidate=self._compile_upgrade(Path(tmp)/'build')
                if self.local_upgrade_path()!=plugin or plugin.read_bytes()!=original:
                    raise ScrollCursorError('Fast Shake changed during the build; no library replaced.')
                backup_dir=Path(tempfile.mkdtemp(prefix='plugin-backup-',dir=self.state_dir))
                backup=backup_dir/plugin.name
                shutil.copy2(plugin,backup)
                if backup.read_bytes()!=original:raise ScrollCursorError('Could not verify the original plugin backup.')
                with tempfile.NamedTemporaryFile(dir=plugin.parent,prefix='.pars-shake-',delete=False) as out:
                    staged=Path(out.name)
                try:
                    shutil.copyfile(candidate,staged)
                    staged.chmod(0o755)
                    if staged.read_bytes()!=candidate.read_bytes():raise ScrollCursorError('Staged library verification failed.')
                    if self.local_upgrade_path()!=plugin or plugin.read_bytes()!=original:
                        raise ScrollCursorError('Fast Shake changed during staging; no library replaced.')
                    os.replace(staged,plugin)
                finally:staged.unlink(missing_ok=True)
        print('Previous library backup:',backup,flush=True)
        print('Fast Shake upgraded on disk. Log out and back in to use the new native code. Startup preference unchanged.',flush=True)
        return backup

    def set_trigger_duration(self, ms):
        default,lo,hi=SETTINGS['TriggerDuration']
        if type(ms) is not int or not lo<=ms<=hi:raise ValueError('Trigger duration must be an integer from 50 to 600 ms.')
        if not self.trigger_supported():raise ScrollCursorError('Upgrade Fast Shake before setting its trigger duration.')
        state=self.status()
        if state.error or not state.compatible or not state.installed:raise ScrollCursorError(state.error or 'Fast Shake is not installed.')
        group='Effect-parsfastshake'; key='TriggerDuration'; before=self.read_key(group,key)
        try:
            self.write_key(group,key,str(ms))
            if state.loaded:self.dbus('reconfigureEffect',self.effect)
        except (ScrollCursorError,OSError):
            self.write_key(group,key,before)
            if state.loaded:self.dbus('reconfigureEffect',self.effect)
            raise
        return ms

    def settings(self):
        result={}
        for key,(default,lo,hi) in SETTINGS.items():
            raw=self.read_key('Effect-parsfastshake',key,str(default))
            try:value=type(default)(raw)
            except ValueError:value=default
            result[key]=max(lo,min(hi,value)) if math.isfinite(value) else default
        return result

    def save_settings(self, values):
        state=self.status()
        if state.error or not state.compatible or not state.installed:raise ScrollCursorError(state.error or 'Fast Shake is not installed.')
        if set(values)!=set(SETTINGS):raise ValueError('Unknown or missing Fast Shake settings.')
        for key,(default,lo,hi) in SETTINGS.items():
            v=values[key]
            if not isinstance(v,(int,float)) or isinstance(v,bool) or not math.isfinite(v) or not lo<=v<=hi or (type(default)==int and int(v)!=v):
                raise ValueError('Invalid setting: '+key)
        group='Effect-parsfastshake'
        before={key:self.read_key(group,key) for key in SETTINGS}
        try:
            for key,value in values.items():self.write_key(group,key,str(type(SETTINGS[key][0])(value)))
            if state.loaded:self.dbus('reconfigureEffect',self.effect)
        except (ScrollCursorError,OSError):
            for key,value in before.items():self.write_key(group,key,value)
            if state.loaded:self.dbus('reconfigureEffect',self.effect)
            raise
        return self.settings()
