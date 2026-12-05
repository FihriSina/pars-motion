"""Control the independently installed Capsule Scroll KWin effect, not cursor themes."""
from __future__ import annotations
from dataclasses import dataclass
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

EFFECT = 'capsulescroll'
SUPPORTED = '6.3.6'
KEY = EFFECT + 'Enabled'

class ScrollCursorError(RuntimeError):
    pass

@dataclass(frozen=True)
class CapsuleState:
    compatible: bool = False
    available: bool = False
    loaded: bool = False
    startup: bool = False
    installed: bool = False
    error: str = ''


def enable_persistent(controller, enabled):
    """User-facing toggle: load/verify first, then persist in KWin's own config.

    Do not schedule unverified plugins or launch the management GUI at login.
    A failure saving startup is reported, not disguised as successful activation.
    """
    result = controller.set_loaded(enabled)
    if not enabled:
        if result.loaded or result.startup or result.error:
            raise ScrollCursorError(result.error or 'Disable could not be verified.')
        return result
    if (not result.loaded or result.error or getattr(result, 'pending_login', False)
            or getattr(result, 'update_required', False)):
        raise ScrollCursorError(result.error or 'Load could not be verified; startup unchanged.')
    if not result.startup:
        result = controller.set_startup(True)
    if not result.startup or not result.loaded or result.error:
        raise ScrollCursorError(result.error or 'Effect loaded, but startup could not be verified.')
    return result

class CapsuleController:
    effect = EFFECT
    native_dir = "capsule_native"
    env_name = "pars-capsule-scroll.sh"
    def __init__(self, home=None, config_dir=None, runner=None, env=None):
        self.home = Path(home or Path.home())
        self.config = Path(config_dir or os.environ.get('XDG_CONFIG_HOME', self.home/'.config'))
        self.run = runner or subprocess.run
        self.env = os.environ if env is None else env

    def command(self, *args, timeout=5):
        try:
            p = self.run(list(map(str,args)), text=True, capture_output=True, timeout=timeout, check=False)
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise ScrollCursorError(f'{args[0]}: {exc}') from exc
        if p.returncode:
            raise ScrollCursorError(p.stderr.strip() or p.stdout.strip() or f'{args[0]}: exit {p.returncode}')
        return p.stdout.strip()

    def dbus(self, method, *args):
        return self.command('qdbus6','org.kde.KWin','/Effects','org.kde.kwin.Effects.'+method,*args)

    def compatible(self):
        if self.env.get('XDG_SESSION_TYPE','').lower() != 'wayland':
            return False
        version = self.command('kwin_wayland','--version')
        return bool(re.search(r'^kwin\s+6\.3\.6\s*$',version,re.M))

    def plugin_root(self):
        multiarch = self.command('dpkg-architecture','-qDEB_HOST_MULTIARCH')
        if not re.fullmatch(r'[a-zA-Z0-9_-]+',multiarch):
            raise ScrollCursorError('Invalid multiarch path.')
        return self.home/'.local/lib'/multiarch/'qt6/plugins'

    def plugin_path(self):
        return self.plugin_root()/'kwin/effects/plugins'/f'{self.effect}.so'

    def read_startup(self):
        return self.command('kreadconfig6','--file',self.config/'kwinrc','--group','Plugins','--key',self.effect+'Enabled','--default','false').lower() == 'true'

    def write_startup(self, enabled):
        self.command('kwriteconfig6','--file',self.config/'kwinrc','--group','Plugins','--key',self.effect+'Enabled','true' if enabled else 'false')
        if self.read_startup() != enabled:
            raise ScrollCursorError('KWin startup preference could not be verified.')

    def loaded(self):
        value = self.dbus('isEffectLoaded',self.effect).lower()
        if value not in ('true','false'):
            raise ScrollCursorError('Unexpected KWin loaded-state response: '+value)
        return value == 'true'

    def status(self):
        compatible = available = loaded = startup = installed = False
        try:
            startup = self.read_startup()
            compatible = self.compatible()
            # Do not query an X11 compositor or try to load any library on refresh.
            if not compatible:
                return CapsuleState(startup=startup)
            available = self.effect in self.dbus('listOfEffects').split()
            loaded = self.loaded() if available else False
            installed = available or self.plugin_path().is_file()
            return CapsuleState(compatible,available,loaded,startup,installed)
        except ScrollCursorError as exc:
            return CapsuleState(compatible,available,loaded,startup,installed,str(exc))

    def set_loaded(self, enabled):
        state = self.status()
        if enabled:
            if state.error or not state.compatible or not state.available:
                raise ScrollCursorError(state.error or f'{self.effect} requires a discovered KWin 6.3.6 Wayland effect.')
            if not state.loaded:
                if self.dbus('loadEffect',self.effect).lower() != 'true' or not self.loaded():
                    raise ScrollCursorError(f'KWin refused to load {self.effect}.')
        else:
            # Clear persistence even if the current compositor is unavailable.
            self.write_startup(False)
            if state.error:
                raise ScrollCursorError('Startup disabled; current runtime state could not be confirmed: '+state.error)
            if state.loaded:
                self.dbus('unloadEffect',self.effect)
                if self.loaded():
                    raise ScrollCursorError(f'KWin still reports {self.effect} as loaded.')
        return self.status()

    def set_startup(self, enabled):
        if enabled:
            state = self.status()
            if state.error or not state.compatible or not state.available or not state.loaded:
                raise ScrollCursorError(state.error or f'Enable and test {self.effect} before enabling startup.')
        self.write_startup(enabled)
        return self.status()

    def install(self):
        """Optional fresh-user setup. Never replace an existing or loaded library."""
        if os.geteuid() == 0:
            raise ScrollCursorError('Run as the normal desktop user, not root.')
        state = self.status()
        if state.error or not state.compatible:
            raise ScrollCursorError(state.error or 'Only KWin 6.3.6 Wayland is supported.')
        if state.available or state.installed:
            raise ScrollCursorError('An installation already exists. No file was replaced.')
        if state.startup:
            raise ScrollCursorError('Disable the old startup preference before installing.')
        kwin = self.command('dpkg-query','-W','-f=${Version}','kwin-wayland')
        dev = self.command('dpkg-query','-W','-f=${Version}','kwin-dev')
        if kwin != dev:
            raise ScrollCursorError('kwin-dev and kwin-wayland package versions must match.')
        root = self.plugin_root()
        plugin = self.plugin_path()
        envfile = self.config/'plasma-workspace/env'/self.env_name
        # Preserve the exact same plugin-path convention used by the independent setup.
        import shlex
        envtext = 'export QT_PLUGIN_PATH='+shlex.quote(str(root))+'${QT_PLUGIN_PATH:+:$QT_PLUGIN_PATH}\n'
        if envfile.exists() and envfile.read_text().strip() != envtext.strip():
            raise ScrollCursorError('An existing Capsule Scroll environment file differs. It was not modified.')
        source = Path(__file__).resolve().parent/self.native_dir
        with tempfile.TemporaryDirectory(prefix='pars-capsule-build-') as tmp:
            build = Path(tmp)/'build'
            print(f'Configuring {self.effect} (KWin 6.3.6)...',flush=True)
            print(self.command('cmake','-S',source,'-B',build,'-DCMAKE_BUILD_TYPE=Release','-DQT_NO_CREATE_VERSIONLESS_TARGETS=ON',timeout=120),flush=True)
            print(self.command('cmake','--build',build,'--parallel','2',timeout=600),flush=True)
            candidates = list(build.rglob(self.effect+'.so'))
            if len(candidates)!=1:
                raise ScrollCursorError('Expected exactly one compiled effect library.')
            if 'not found' in self.command('ldd',candidates[0]):
                raise ScrollCursorError('Compiled effect has unresolved dependencies.')
            plugin.parent.mkdir(parents=True,exist_ok=True)
            envfile.parent.mkdir(parents=True,exist_ok=True)
            # Exclusive creation prevents overwriting an independently installed effect.
            with tempfile.NamedTemporaryFile(dir=plugin.parent,prefix='.capsule-',delete=False) as out:
                staged=Path(out.name)
            created=False
            try:
                shutil.copyfile(candidates[0],staged)
                staged.chmod(0o755)
                os.link(staged,plugin)
                created=True
                if not envfile.exists():
                    with envfile.open('x') as out:
                        out.write(envtext)
            except BaseException:
                if created: plugin.unlink(missing_ok=True)
                raise
            finally:
                staged.unlink(missing_ok=True)
        print(f'{self.effect} installed but not enabled. Log out and back in if KWin does not discover it.')
