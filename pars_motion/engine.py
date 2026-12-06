"""Version-gated, reversible patch transactions; no root GUI or network access."""
from __future__ import annotations
from dataclasses import dataclass, field
from pathlib import Path
from contextlib import contextmanager
import fcntl
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
import uuid
from . import __version__
from . import patches, control_glass
from .panel import pin_settings, arrange_system_tray, normal_tray_size

SERVICE='plasma-plasmashell.service'
SUPPORTED='6.3.6'
LEGACY=re.compile(r'PARS_DOCK_V[2-8]|PARS_SOFT_GEAR|PARS_DYNAMIC_TRAY_V1|smoothDockEnabled|PARS_FOLDER_STATE_V6|AccentPanelIcon')

class MotionError(RuntimeError): pass


def sha(data: bytes|None) -> str|None:
    return hashlib.sha256(data).hexdigest() if data is not None else None


def atomic(path:Path,data:bytes):
    path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent,prefix='.pars-',delete=False) as f:
        tmp=Path(f.name)
        try:
            f.write(data);f.flush();os.fsync(f.fileno())
            if path.exists(): os.chmod(tmp,path.stat().st_mode&0o777)
            os.replace(tmp,path)
        finally:
            tmp.unlink(missing_ok=True)


def run(args, *, check=True, capture=True, timeout=30):
    try:
        result=subprocess.run([str(a) for a in args],text=True,stdout=subprocess.PIPE if capture else None,stderr=subprocess.PIPE if capture else None,timeout=timeout,check=False)
    except (OSError,subprocess.TimeoutExpired) as e:
        raise MotionError(f'{args[0]}: {e}') from e
    if check and result.returncode:
        raise MotionError(f'{args[0]} exited {result.returncode}: {(result.stderr or result.stdout or "").strip()}')
    return result

@dataclass
class Plan:
    selected:set[str]
    desired:dict[str,bytes|None]
    before:dict[str,bytes|None]
    bases:dict[str,bytes|None]
    google:bool=False
    notes:list[str]=field(default_factory=list)
    active:set[str]|None=None
    live_google:bool=False
    preserve_runtime:bool=False
    @property
    def changed(self): return {k:v for k,v in self.desired.items() if v!=self.before[k]}

class Engine:
    def __init__(self,home:Path|None=None,system:Path|None=None,state:Path|None=None,config_dir:Path|None=None,local:Path|None=None,compact:Path|None=None):
        self.home=home or Path.home()
        self.system=system or Path('/usr/share/plasma/plasmoids')
        self.local=local or Path(os.environ.get('XDG_DATA_HOME',str(self.home/'.local/share')))/'plasma/plasmoids'
        self.config_dir=config_dir or Path(os.environ.get('XDG_CONFIG_HOME',str(self.home/'.config')))
        self.state=state or Path(os.environ.get('XDG_STATE_HOME',str(self.home/'.local/state')))/'pars-motion'
        self.compact=compact or Path('/usr/share/plasma/shells/org.kde.plasma.desktop/contents/applet/DefaultCompactRepresentation.qml')
        self.panel=self.config_dir/'plasma-org.kde.plasma.desktop-appletsrc'
        self.manifest=self.state/'manifest.json';self.pending=self.state/'pending.json'
        self.live_config=self.config_dir/'pars-motion-live.rc'
        self.gear_config=self.config_dir/'pars-motion-gear.rc'
        self.wave_config=self.config_dir/'pars-motion-wave.rc'
        self.launcher_config=self.config_dir/'pars-motion-launcher.rc'
        self.control_config=self.config_dir/'pars-motion-control.rc'
        self.terminal_config=self.config_dir/'pars-motion-terminal.rc'
    def target(self,key:str)->Path:
        if key not in patches.allowed_keys(): raise MotionError('Unexpected target path: '+key)
        scope,rel=key.split('/',1);root=self.system if scope=='system' else self.local
        target=root/rel
        # Never write through a symlink or through a symlinked package subdirectory.
        if target.is_symlink() or any(p.is_symlink() for p in target.parents if p!=root.parent and p.is_relative_to(root)):
            raise MotionError('Symlinked package path is unsupported: '+str(target))
        return target
    def read_target(self,key):
        p=self.target(key)
        if p.exists() and not p.is_file(): raise MotionError('Not a regular file: '+str(p))
        return p.read_bytes() if p.is_file() else None
    def version(self):
        if not shutil.which('plasmashell'): return 'not found'
        try:
            out=run(['plasmashell','--version'],check=False,timeout=6).stdout
            m=re.search(r'\b\d+\.\d+\.\d+\b',out or '')
            return m.group(0) if m else 'unknown'
        except MotionError: return 'unknown'
    def google_available(self):
        if not shutil.which('fc-match'):return False
        try:return run(['fc-match','-f','%{family}|%{style}','Google Sans:style=Regular'],check=False,timeout=6).stdout.split('|',1)[0].strip()=='Google Sans'
        except MotionError:return False
    def available(self):
        out={f:(self.system/patches.TASK/'Task.qml').is_file() for f in patches.TASK_FEATURES}
        for k,p in patches.TRAY.items():out[k]=(self.system/p/'contents/ui/main.qml').is_file() and (k!='wifi' or bool(shutil.which('nmcli')))
        out['clock']=(self.system/patches.CLOCK/'DigitalClock.qml').is_file()
        kickoff=('org.kde.plasma.kickoff','org.kde.plasma.kicker','org.kde.plasma.kickerdash')
        out['launcher']=(self.system/patches.PANEL/'main.qml').is_file() and any((self.system/p/'contents/ui/main.qml').is_file() for p in kickoff)
        out['control']=(self.local/patches.CONTROL/'CompactRepresentation.qml').is_file()
        return out
    def load(self):
        if not self.manifest.exists():return {'schema':1,'files':{},'features':[],'google':False}
        try: data=json.loads(self.manifest.read_text())
        except (ValueError,OSError) as e:raise MotionError('Manifest is unreadable; do not modify system files manually.') from e
        if data.get('schema')!=1 or not isinstance(data.get('files'),dict):raise MotionError('Unknown manifest version.')
        for key in data['files']: self.target(key)
        return data
    def base_bytes(self,key,record):
        if record['base_sha'] is None:return None
        path=self.state/'base'/key
        if not path.is_file():raise MotionError('Missing backup for '+key)
        data=path.read_bytes()
        if sha(data)!=record['base_sha']:raise MotionError('Backup checksum mismatch: '+key)
        return data
    def source_keys(self):
        return ['system/'+patches.TASK+'Task.qml','system/'+patches.TASK+'main.qml','system/'+patches.PANEL+'main.qml']+['system/'+p+'/contents/ui/main.qml' for p in patches.TRAY.values()]+['system/'+patches.CLOCK+'DigitalClock.qml','user/'+patches.CONTROL+'CompactRepresentation.qml']
    def legacy_sources(self):
        found=[]
        for key in self.source_keys():
            data=self.read_target(key)
            if data and LEGACY.search(data.decode('utf-8',errors='replace')):found.append(key)
        return found
    def legacy_backup(self,key):
        scope,rel=key.split('/',1);name=Path(rel).name;candidates=[]
        if rel.startswith(patches.TASK):
            for d in self.home.glob('KDE-Dock-Fix-*'):candidates.append(d/(name+'.original'))
        elif scope=='system':
            for d in self.home.glob('KDE-DynamicTray-Yedek-*'):candidates.append(d/'original'/rel)
        else:
            for d in self.home.glob('KDE-Animasyon-Yedek-*'):
                candidates.extend(d.rglob('CompactRepresentation.qml'))
        valid=sorted((p for p in candidates if p.is_file() and not p.is_symlink()),key=lambda p:p.stat().st_mtime)
        for p in valid:
            data=p.read_bytes();text=data.decode('utf-8',errors='replace')
            if not LEGACY.search(text) and patches.MARK not in text:
                return data,p
        raise MotionError('No original legacy backup for '+key+'. Run the old rollback script or deselect this component.')
    def check_session(self):
        if os.geteuid()==0:raise MotionError('Do not run Pars Motion as root. Launch it as your desktop user.')
        if self.version()!=SUPPORTED:raise MotionError(f'Only Plasma {SUPPORTED} is accepted by this release. Detected: {self.version()}.')
        for cmd in ('sudo','systemctl','kreadconfig6','kwriteconfig6'):
            if not shutil.which(cmd):raise MotionError('Required command missing: '+cmd)
        if run(['systemctl','--user','show',SERVICE,'-p','LoadState','--value'],check=False).stdout.strip()!='loaded':raise MotionError('The Plasma user systemd service is not available.')
    def check_overrides(self,selected):
        plugins=set()
        if selected & patches.TASK_FEATURES:plugins.update(('org.kde.plasma.taskmanager','org.kde.plasma.icontasks'))
        plugins.update(p for k,p in patches.TRAY.items() if k in selected)
        if 'clock' in selected:plugins.add('org.kde.plasma.digitalclock')
        if selected & {'hover','launcher'} and (self.system/patches.PANEL/'main.qml').is_file():plugins.add('org.kde.panel')
        for plugin in sorted(plugins):
            if (self.local/plugin).exists():raise MotionError('A local override would shadow the system patch: '+plugin)
    def plan(self,selected:set[str],*,google:bool=True,migrate:bool=False,preserve_glass:bool=True)->Plan:
        if not selected <= set(patches.FEATURES):raise MotionError('Unknown animation selection.')
        if self.pending.exists():raise MotionError('An interrupted transaction exists. Run pars-motion recover first.')
        data=self.load();records=data['files'];notes=[];bases={};before={}
        self.check_overrides(selected)
        available=self.available()
        missing=sorted(f for f in selected if not available[f])
        if missing:raise MotionError('Unavailable components: '+', '.join(missing))
        for key,rec in records.items():
            current=self.read_target(key)
            if sha(current)!=rec['installed_sha']:
                raise MotionError('A managed file changed outside Pars Motion (possibly a KDE upgrade): '+key+'. Refusing to overwrite it.')
            before[key]=current;bases[key]=self.base_bytes(key,rec)
        def baseline(key):
            if key in bases:return bases[key]
            current=self.read_target(key);before[key]=current
            if current and LEGACY.search(current.decode('utf-8',errors='replace')):
                if not migrate:raise MotionError('Earlier hand-installed animation detected: '+key+'. Enable legacy migration.')
                base,path=self.legacy_backup(key);notes.append('Legacy baseline: '+str(path));bases[key]=base
            else:
                if current and patches.MARK in current.decode('utf-8',errors='replace'):
                    raise MotionError('Managed patch without matching manifest: '+key)
                bases[key]=current
            return bases[key]
        def read(key):
            val=baseline(key)
            if val is None:raise MotionError('Missing source: '+key)
            return val.decode('utf-8')
        use_google=bool(google and 'clock' in selected and self.google_available())
        if google and 'clock' in selected and not use_google:notes.append('Google Sans not installed: retain the existing clock font.')
        try:
            panel_source='system/'+patches.PANEL+'main.qml'
            has_panel=bool(selected & {'hover','launcher'}) and self.read_target(panel_source) is not None
            if 'hover' in selected and not has_panel:
                notes.append('Panel containment source not found: Dock Wave remains task-only.')
            desired=patches.build(selected,read,lambda:self.compact.read_text(),use_google,panel_wave=has_panel)
        except (patches.PatchError,OSError,UnicodeError,ValueError) as e:raise MotionError(str(e)) from e
        for key in list(desired):
            if key not in bases:
                original=baseline(key)
                if original is not None and key not in records:
                    raise MotionError('New component filename already exists: '+key)
        # Restore disabled managed modules. Legacy modules not selected remain untouched.
        for key in records:
            if key not in desired:
                # The popup skin is an independent appearance choice, not an icon animation.
                desired[key]=before[key] if preserve_glass and key in control_glass.managed_keys() else bases[key]
        if migrate:
            unused=[k for k in self.legacy_sources() if k not in desired]
            if unused:notes.append('Unselected legacy components remain as before: '+', '.join(unused))
        return Plan(selected,desired,before,bases,use_google,notes)
    def runtime_value(self):
        if self.live_config.is_symlink():raise MotionError('Symlinked live settings are unsupported.')
        if not self.live_config.exists():return None
        raw=self.live_config.read_text()
        match=re.fullmatch(r'\[Runtime\]\nEnabled=([a-z,]+)\n',raw)
        if not match or not set(match[1].split(','))<=set(patches.FEATURES)|{'none','all','clockfont'}:
            raise MotionError('Invalid live settings file.')
        return match[1]
    def write_runtime(self,value):
        if self.live_config.is_symlink():raise MotionError('Symlinked live settings are unsupported.')
        if value is None:self.live_config.unlink(missing_ok=True)
        else:atomic(self.live_config,('[Runtime]\nEnabled='+value+'\n').encode())
    def live_plan(self,selected,*,google=True,migrate=False):
        selected=set(selected)
        if not selected<=set(patches.FEATURES):raise MotionError('Unknown animation selection.')
        available=self.available(); previous=self.load(); prepared=set(previous['features'])|selected
        # Prepare the available native components in one privileged transaction.
        # Control Station is third-party and is prepared only if explicitly selected.
        if prepared and ('active' not in previous or not previous['features']):prepared|={key for key in patches.FEATURES if key!='control' and available.get(key)}
        plan=self.plan(prepared,google=True,migrate=migrate)
        plan.active=selected;plan.live_google=bool(google and plan.google and 'clock' in selected)
        plan.notes.append('Prepared components: '+', '.join(sorted(prepared)))
        plan.notes.append('Enabled animations: '+(', '.join(sorted(selected)) or '(none)'))
        return plan
    def apply_live(self,selected,*,google=True,migrate=False,pin=False,arrange_tray=False,palette=None,gear_style=None,wave_style=None,launcher_style=None,control_style=None,terminal_style=None):
        self.check_session()
        with self.lock():
            plan=self.live_plan(selected,google=google,migrate=migrate)
            return self.commit(plan,pin=pin and 'settings' in selected,arrange_tray=arrange_tray,migrate=migrate,palette=palette,gear_style=gear_style,wave_style=wave_style,launcher_style=launcher_style,control_style=control_style,terminal_style=terminal_style)
    def set_dock_wave(self,enabled):
        """Toggle/upgrade only the existing hover feature; retain all other choices."""
        self.check_session()
        with self.lock():
            previous=self.load()
            selected=set(previous.get('active',previous['features']))
            if not enabled and 'hover' not in selected:
                return 'Dock Wave is already off.'
            if enabled:selected.add('hover')
            else:selected.discard('hover')
            google=previous.get('live_google',previous.get('google',False))
            plan=self.live_plan(selected,google=google)
            return self.commit(plan,pin=False,arrange_tray=False,migrate=False)
    def apply_palette(self,value):
        return self.apply_preferences(palette=value)
    def apply_preferences(self,*,palette=None,gear_style=None,wave_style=None,launcher_style=None,control_style=None,terminal_style=None):
        # Preference-only changes never install QML or restart Plasma.
        self.check_session()
        with self.lock():
            if self.pending.exists():raise MotionError('An interrupted transaction exists. Recover first.')
            data=self.load();before={};bases={}
            for key,rec in data['files'].items():
                before[key]=self.read_target(key)
                if sha(before[key])!=rec['installed_sha']:raise MotionError('A managed file changed outside Pars Motion: '+key)
                bases[key]=self.base_bytes(key,rec)
            plan=Plan(set(data['features']),before.copy(),before,bases,data.get('google',False),active=set(data['active']) if 'active' in data else None,live_google=data.get('live_google',False),preserve_runtime=True)
            return self.commit(plan,pin=False,arrange_tray=False,migrate=False,palette=palette,gear_style=gear_style,wave_style=wave_style,launcher_style=launcher_style,control_style=control_style,terminal_style=terminal_style)
    def normalize_tray(self):
        self.check_session()
        with self.lock():
            if self.pending.exists():raise MotionError('An interrupted transaction exists. Recover first.')
            data=self.load();before={};bases={}
            for key,rec in data['files'].items():
                before[key]=self.read_target(key)
                if sha(before[key])!=rec['installed_sha']:raise MotionError('A managed file changed outside Pars Motion: '+key)
                bases[key]=self.base_bytes(key,rec)
            plan=Plan(set(data['features']),before.copy(),before,bases,data.get('google',False),active=set(data['active']) if 'active' in data else None,live_google=data.get('live_google',False),preserve_runtime=True)
            return self.commit(plan,pin=False,arrange_tray=False,migrate=False,normal_size=True)
    @staticmethod
    def icon_refresh_keys():
        # Refresh every *managed* artwork/preference reader, not just clipboard.
        # No unprepared module is installed by this operation.
        keys=patches.allowed_keys()
        return tuple(sorted((k for k in keys if k.rsplit('/',1)[-1].startswith('ParsMotion')
            and k.endswith('.qml') and k.rsplit('/',1)[-1]!='ParsMotionCompact.qml'), key=lambda k:(not k.startswith('system/'+patches.TASK),k)))
    def refresh_icons(self):
        """Update the prepared icon artworks without changing any selection or layout."""
        self.check_session()
        with self.lock():
            if self.pending.exists():raise MotionError('An interrupted transaction exists. Recover first.')
            data=self.load(); before={}; bases={}
            for key,rec in data['files'].items():
                before[key]=self.read_target(key)
                if sha(before[key])!=rec['installed_sha']:
                    raise MotionError('A managed file changed outside Pars Motion: '+key)
                bases[key]=self.base_bytes(key,rec)
            managed=[key for key in self.icon_refresh_keys() if key in before]
            if not managed:
                raise MotionError('No managed icon artwork is installed. Install the desired panel effects first.')
            desired=before.copy()
            for key in managed:desired[key]=patches.qml(key.rsplit('/',1)[1])
            # Artwork and the native startup/click hooks must be upgraded together.
            # Recreate only the managed Task.qml from its verified baseline.
            task_key='system/'+patches.TASK+'Task.qml'
            main_key='system/'+patches.TASK+'main.qml'
            if task_key in before and main_key in before:
                terminal_key='system/'+patches.TASK+'ParsMotionTerminal.qml'
                if terminal_key not in before:
                    current=self.read_target(terminal_key)
                    if current is not None:raise MotionError('Unmanaged terminal artwork: '+terminal_key)
                    before[terminal_key]=bases[terminal_key]=current
                desired[terminal_key]=patches.qml('ParsMotionTerminal.qml')
                bridge_key='system/'+patches.TASK+'ParsMotionBridge.qml'
                if bridge_key not in before:
                    current=self.read_target(bridge_key)
                    if current is not None:raise MotionError('Unmanaged task bridge source: '+bridge_key)
                    before[bridge_key]=bases[bridge_key]=current
                desired[bridge_key]=patches.qml('ParsMotionBridge.qml')
                try:
                    task,_=patches.task_patch(bases[task_key].decode(),bases[main_key].decode(),set(data['features']))
                    desired[task_key]=task.encode()
                except (patches.PatchError,UnicodeError,AttributeError) as e:raise MotionError(str(e)) from e
            # Add only dependencies of already managed renderers.
            renderers={'ParsMotionTask.qml','ParsMotionLauncher.qml','ParsMotionTray.qml','ParsMotionControl.qml'}
            for prefix in {key.rsplit('/',1)[0]+'/' for key in before if key.rsplit('/',1)[-1] in renderers}:
                key=prefix+'ParsMotionCustomIcon.qml'
                if key not in before:
                    current=self.read_target(key)
                    if current is not None:raise MotionError('Unmanaged custom icon source: '+key)
                    before[key]=bases[key]=None
                desired[key]=patches.qml('ParsMotionCustomIcon.qml')
            control_key='user/'+patches.CONTROL+'CompactRepresentation.qml'
            if control_key in before:
                try:desired[control_key]=patches.control_patch(bases[control_key].decode()).encode()
                except (patches.PatchError,UnicodeError,AttributeError) as e:raise MotionError(str(e)) from e
            clock_key='system/'+patches.CLOCK+'DigitalClock.qml'
            if clock_key in before:
                try: desired[clock_key]=patches.clock_patch(bases[clock_key].decode(),data.get('google',False)).encode()
                except (patches.PatchError,UnicodeError,AttributeError) as e:raise MotionError(str(e)) from e
            if set(data['features']) & {'hover','launcher'}:
                panel_key='system/'+patches.PANEL+'main.qml'
                if self.read_target(panel_key) is not None:
                    self.check_overrides({'hover'})
                    for key in (panel_key,'system/'+patches.PANEL+'ParsMotionPanelWave.qml','system/'+patches.PANEL+'ParsMotionPrefs.qml','system/'+patches.PANEL+'ParsMotionBridge.qml','system/'+patches.PANEL+'ParsMotionLauncher.qml','system/'+patches.PANEL+'ParsMotionTray.qml','system/'+patches.PANEL+'ParsMotionControl.qml','system/'+patches.PANEL+'ParsMotionCustomIcon.qml'):
                        if key not in before:
                            current=self.read_target(key)
                            if current is not None and (key != panel_key or patches.MARK.encode() in current or LEGACY.search(current.decode('utf-8',errors='replace'))):
                                raise MotionError('Unmanaged panel wave source: '+key)
                            before[key]=bases[key]=current
                        try:
                            desired[key]=patches.panel_wave_patch(bases[key].decode()).encode() if key==panel_key else patches.qml(key.rsplit('/',1)[1])
                        except (patches.PatchError,UnicodeError,AttributeError) as e:raise MotionError(str(e)) from e
            plan=Plan(set(data['features']),desired,before,bases,data.get('google',False),
                      active=set(data['active']) if 'active' in data else None,
                      live_google=data.get('live_google',False),preserve_runtime=True)
            return self.commit(plan,pin=False,arrange_tray=False,migrate=False)
    def control_glass_status(self, data=None):
        """Disk/manifest state, not a claim that the popup has been rendered."""
        data=self.load() if data is None else data
        managed=set(data['files']) & set(control_glass.managed_keys())
        try:
            available=all(self.target(key).is_file() for key in control_glass.SOURCE_KEYS)
            ui=self.target(control_glass.KEYS[0]).parent
            available=available and all((ui/name).is_file() and not (ui/name).is_symlink() and not (ui/name).parent.is_symlink() for name in control_glass.LAYOUT_FILES)
            package=self.target(control_glass.KEYS[0]).parent.parent.parent
            metadata=package/'metadata.json'
            widget_version=None
            if not metadata.is_symlink() and metadata.is_file():
                plugin=json.loads(metadata.read_text(encoding='utf-8')).get('KPlugin',{})
                widget_version=plugin.get('Version')
                available=available and plugin.get('Id')=='KdeControlStation'
            else:available=False
        except (MotionError,OSError,ValueError,AttributeError):
            available=False;widget_version=None  # An optional unmanaged widget cannot block other effects.
        current={key:self.read_target(key) for key in managed}
        drift=[key for key in sorted(managed) if sha(current[key])!=data['files'][key]['installed_sha']]
        required=set(control_glass.KEYS)-{control_glass.SHADER_KEY}
        modular_v13_keys=set(control_glass.SOURCE_KEYS)|{control_glass.MODULAR_KEY}
        modular_v14_keys=modular_v13_keys|set(control_glass.MODULAR_SLIDER_KEYS)
        rounded_keys=modular_v14_keys|set(control_glass.ROUNDED_KEYS)
        supported=(rounded_keys,modular_v14_keys,modular_v13_keys,set(control_glass.KEYS),required,set(control_glass.LEGACY_KEYS),set(control_glass.PREVIOUS_KEYS),set(control_glass.V8_KEYS))
        state='drift' if drift else 'on' if managed in supported else 'partial' if managed else 'off'
        native=(state=='on' and managed==set(control_glass.SOURCE_KEYS) and
                all(control_glass.NATIVE_MARKER.encode() in (current[key] or b'') for key in managed))
        cupertino=(state=='on' and managed==set(control_glass.SOURCE_KEYS) and
                   all(control_glass.CUPERTINO_MARKER.encode() in (current[key] or b'') for key in managed))
        rounded=(state=='on' and managed==rounded_keys and
                 all(control_glass.control_rounded.MARKER.encode() in (current[key] or b'') for key in modular_v14_keys) and
                 control_glass.control_rounded.MARKER.encode() in (current.get(control_glass.ROUNDED_KEYS[0]) or b'') and
                 (current.get(control_glass.ROUNDED_KEYS[-1]) or b'').startswith(b'\x7fELF'))
        modular_current=(state=='on' and managed==modular_v14_keys and
                 all(control_glass.MODULAR_MARKER.encode() in (current[key] or b'') for key in managed))
        modular_v15=(state=='on' and managed==modular_v14_keys and
                 all(control_glass.control_modular.V15_MARKER.encode() in (current[key] or b'') for key in managed))
        modular_v14=(state=='on' and managed==modular_v14_keys and
                 all(control_glass.control_modular.PREVIOUS_MARKER.encode() in (current[key] or b'') for key in managed))
        modular_v13=(state=='on' and managed==modular_v13_keys and
                 all(control_glass.control_modular.LEGACY_MARKER.encode() in (current[key] or b'') for key in managed))
        modular=modular_current or modular_v15 or modular_v14 or modular_v13
        v10=(state=='on' and required.issubset(managed) and
             all(control_glass.MARKER.encode() in (current[key] or b'') for key in managed if key!=control_glass.SHADER_KEY))
        outdated=state=='on' and not (native or v10 or cupertino or modular_current or rounded)
        return {'state':state,'available':available,'managed':len(managed),'drift':drift,'widget_version':widget_version,
                'revision':('V17' if rounded else control_glass.control_modular.REVISION if modular_current else 'V15' if modular_v15 else 'V14' if modular_v14 else 'V13' if modular_v13 else control_glass.CUPERTINO_REVISION if cupertino else control_glass.NATIVE_REVISION if native else control_glass.REVISION if v10 else 'legacy') if state=='on' else None,
                'profile':('rounded' if rounded else 'modular' if modular else 'cupertino' if cupertino else 'native' if native else 'v10' if v10 else 'legacy') if state=='on' else None,
                'update_available':outdated,
                'native_update_available':state=='on' and not (native or cupertino or modular or rounded),
                'layouts':list(control_glass.LAYOUT_NAMES),
                'gpu_material': 'qtquick-native-aa' if native or cupertino or modular or rounded else 'baked-shader-on-disk' if control_glass.SHADER_KEY in managed and control_glass.SHADER_KEY not in drift else 'static-canvas-fallback',
                'blur':('native Plasma/KWin; scoped rounded mask and matching native shadow adapter on disk; V16 fallback; live readback required.' if rounded else 'native Plasma/KWin; theme-owned frame, mask and shadow; Qt Quick antialiased cards, no added optical shader or Canvas.' if native or cupertino or modular else 'native Plasma/KWin; legacy V10 mask and optional optical material. Experimental Pars Glass Refraction is separate. No global settings changed.')}


    def set_control_glass(self, enabled, profile="native"):
        """Install or restore just the Control Station popup, never its compact icon."""
        if profile not in control_glass.PROFILES:raise MotionError("Unknown Control Station glass profile.")
        self.check_session()
        with self.lock():
            if self.pending.exists():raise MotionError('An interrupted transaction exists. Recover first.')
            data=self.load(); before={}; bases={}
            for key,rec in data['files'].items():
                current=self.read_target(key)
                if sha(current)!=rec['installed_sha']:raise MotionError('A managed file changed outside Pars Motion: '+key)
                before[key]=current; bases[key]=self.base_bytes(key,rec)
            desired=before.copy()
            if enabled:
                ui=self.target(control_glass.KEYS[0]).parent
                metadata=ui.parent.parent/'metadata.json'
                if metadata.is_symlink() or not metadata.is_file():raise MotionError('Control Station metadata is missing or linked. Install the original widget first.')
                try:
                    if json.loads(metadata.read_text(encoding='utf-8')).get('KPlugin',{}).get('Id')!='KdeControlStation':
                        raise MotionError('Unexpected Control Station package identity.')
                    native_main=ui/'main.qml'
                    if native_main.is_symlink() or not native_main.is_file():raise MotionError('Control Station main.qml is missing or linked.')
                    root_source=native_main.read_text(encoding='utf-8')
                    control_glass.check_root(root_source)
                    if profile in ("cupertino","modular","rounded") and not re.search(r"\bproperty\s+color\s+themeHighlightColor\s*:",root_source):
                        raise patches.PatchError("Cupertino Glass: missing theme accent property.")
                    if profile in ("modular","rounded") and json.loads(metadata.read_text(encoding='utf-8')).get('KPlugin',{}).get('Version')!='2.11.0':
                        raise MotionError('Modular/Rounded Glass requires verified Control Station 2.11.0.')
                    full_key=control_glass.KEYS[0]
                    full_source=bases[full_key] if full_key in bases else self.read_target(full_key)
                    if full_source is None:raise MotionError('Missing Control Station full representation.')
                    control_glass.check_layouts(ui,full_source.decode('utf-8'))
                    for key,name in zip(control_glass.KEYS,control_glass.FILES):
                        if key not in before:
                            current=self.read_target(key)
                            if current is None:raise MotionError('Missing Control Station source: '+name)
                            before[key]=bases[key]=current
                        if bases[key] is None:raise MotionError('Missing Control Station original: '+name)
                        transform={"native":control_glass.transform_native,"v10":control_glass.transform,"cupertino":control_glass.transform_cupertino,"modular":control_glass.transform_modular,"rounded":control_glass.control_rounded.transform}[profile]
                        desired[key]=transform(name,bases[key].decode('utf-8')).encode('utf-8')
                    # New assets are managed in the same rollback transaction.
                    # Never adopt a foreign file even if its filename matches.
                    extra={}
                    if profile=="v10" and control_glass.FRAME_KEY in control_glass.KEYS:
                        extra[control_glass.FRAME_KEY]=control_glass.rounded_frame_svg()
                    if profile=="v10" and control_glass.SHADER_KEY in control_glass.KEYS:
                        shader=control_glass.bake_rim_shader()
                        if (shader is None and control_glass.SHADER_KEY in data['files']
                                and control_glass.MARKER.encode() in (before.get(control_glass.SOURCE_KEYS[0]) or b'')):
                            # Preserve a previously validated shader if the optional tool was removed.
                            shader=before[control_glass.SHADER_KEY]
                        extra[control_glass.SHADER_KEY]=shader
                    if profile in ("native","cupertino","modular","rounded"):
                        for key in (control_glass.FRAME_KEY,control_glass.SHADER_KEY):
                            if key in before:
                                if bases[key] is not None:raise MotionError("Unexpected original Control Station asset: "+key)
                                extra[key]=None
                            elif self.read_target(key) is not None:
                                raise MotionError("Unmanaged Control Station asset: "+key)
                    if profile=="rounded":
                        # Reject foreign files before the build; do not adopt them.
                        for key in control_glass.ROUNDED_KEYS:
                            if key in before:
                                if bases[key] is not None:raise MotionError('Unexpected original rounded frame asset: '+key)
                            elif self.read_target(key) is not None:raise MotionError('Unmanaged rounded frame asset: '+key)
                        if self.control_glass_status(data).get('profile')=='rounded':
                            extra.update({key:before[key] for key in control_glass.ROUNDED_KEYS})
                        else:
                            built=control_glass.control_rounded.build_assets()
                            if set(built)!=set(control_glass.control_rounded.FILES):raise MotionError('Incomplete rounded frame build.')
                            extra.update({key:built[name] for key,name in zip(control_glass.ROUNDED_KEYS,control_glass.control_rounded.FILES)})
                    else:
                        for key in control_glass.ROUNDED_KEYS:
                            if key in before:
                                if bases[key] is not None:raise MotionError('Unexpected original rounded frame asset: '+key)
                                extra[key]=None
                            elif self.read_target(key) is not None:raise MotionError('Unmanaged rounded frame asset: '+key)
                    for key,content in extra.items():
                        if key not in before:
                            current=self.read_target(key)
                            if current is not None:raise MotionError('Unmanaged Control Station asset: '+key)
                            before[key]=bases[key]=None
                        elif bases[key] is not None:raise MotionError('Unexpected original Control Station asset: '+key)
                        desired[key]=content
                    layout_key=control_glass.MODULAR_KEY
                    if profile in ("modular","rounded"):
                        if json.loads(metadata.read_text(encoding='utf-8')).get('KPlugin',{}).get('Version')!='2.11.0':
                            raise MotionError('Modular Glass requires verified Control Station 2.11.0.')
                        if layout_key not in before:
                            before[layout_key]=bases[layout_key]=self.read_target(layout_key)
                        if bases[layout_key] is None:raise MotionError('Missing original Default layout.')
                        desired[layout_key]=control_glass.control_modular.layout(bases[layout_key])
                        if profile=="rounded":desired[layout_key]=control_glass.control_rounded.mark(desired[layout_key])
                    elif layout_key in before:
                        desired[layout_key]=bases[layout_key]
                    # Scope wrapper changes to this profile, using the same
                    # owned original backups and atomic transaction as Default.
                    slider_staged={}
                    for key,name in zip(control_glass.MODULAR_SLIDER_KEYS,control_glass.control_modular.SLIDER_SOURCES):
                        if profile in ("modular","rounded"):
                            if key not in before:
                                before[key]=bases[key]=self.read_target(key)
                            if bases[key] is None:raise MotionError('Missing original slider wrapper: '+name)
                            desired[key]=control_glass.control_modular.slider_wrapper(name,bases[key])
                            if profile=="rounded":desired[key]=control_glass.control_rounded.mark(desired[key])
                            slider_staged[name]=desired[key]
                        elif key in before:
                            desired[key]=bases[key]
                            slider_staged[name]=desired[key]
                    if extra.get(control_glass.SHADER_KEY):
                        for key in control_glass.SOURCE_KEYS:
                            if key in desired and desired[key] is not None:
                                desired[key]=desired[key].replace(b'/* PARS_GLASS_GPU_AVAILABLE */ false',b'/* PARS_GLASS_GPU_AVAILABLE */ true')
                    if any(desired[k]!=before[k] for k in control_glass.managed_keys() if k in desired):
                        staged={name:desired[key] for key,name in zip(control_glass.KEYS,control_glass.FILES)}
                        staged.update({key[len('user/'+patches.CONTROL):]:content for key,content in extra.items()})
                        if layout_key in desired:staged[control_glass.control_modular.DEFAULT]=desired[layout_key]
                        staged.update(slider_staged)
                        control_glass.preflight(ui,staged)
                except (patches.PatchError,UnicodeError,ValueError,AttributeError) as e:raise MotionError(str(e)) from e
            else:
                for key in control_glass.managed_keys():
                    if key in before:desired[key]=bases[key]
            plan=Plan(set(data['features']),desired,before,bases,data.get('google',False),
                      active=set(data['active']) if 'active' in data else None,
                      live_google=data.get('live_google',False),preserve_runtime=True)
            plan.notes.append('Control Station glass skin '+('saved' if enabled else 'restored')+'. Layout selection, preferences and icon animations unchanged. Modular profile redesigns Default layout only. Open the popup to verify the actual appearance.')
            return self.commit(plan,pin=False,arrange_tray=False,migrate=False)

    def status(self):
        try:
            data=self.load();drift=[]
            for key,rec in data['files'].items():
                if sha(self.read_target(key))!=rec['installed_sha']:drift.append(key)
            name=data.get('last_transaction',''); undo_available=False; last_panel_changed=False
            if re.fullmatch(r'\d{8}-\d{6}-[0-9a-f]{8}',name):
                try:
                    transaction=json.loads((self.state/'transactions'/name/'transaction.json').read_text())
                    undo_available=transaction.get('transaction')==name
                    last_panel_changed=bool(transaction.get('panel'))
                except (OSError,ValueError):pass
            return {'version':self.version(),'session':os.environ.get('XDG_SESSION_TYPE','unknown'),'available':self.available(),'features':data.get('active',data['features']),'prepared':data['features'],'live': 'active' in data,'managed':self.manifest.is_file(),'installed_version':data.get('version'),'panel_wave_prepared':'system/'+patches.PANEL+'ParsMotionPanelWave.qml' in data['files'],'panel_wave_available':(self.system/patches.PANEL/'main.qml').is_file(),'icon_update_available':(any(k.rsplit('/',1)[-1] in {'ParsMotionTask.qml','ParsMotionLauncher.qml','ParsMotionTray.qml','ParsMotionControl.qml'} and k.rsplit('/',1)[0]+'/ParsMotionCustomIcon.qml' not in data['files'] for k in data['files']) or ('system/'+patches.TASK+'Task.qml' in data['files'] and 'system/'+patches.TASK+'ParsMotionTerminal.qml' not in data['files']) or any(k in data['files'] and data['files'][k]['installed_sha']!=sha(patches.qml(k.rsplit('/',1)[1])) for k in self.icon_refresh_keys()) or (bool(set(data['features']) & {'hover','launcher'}) and (self.system/patches.PANEL/'main.qml').is_file() and 'system/'+patches.PANEL+'ParsMotionPanelWave.qml' not in data['files'])),'undo_available':undo_available,'last_panel_changed':last_panel_changed,'google':data.get('live_google',data.get('google',False)),'google_available':self.google_available(),'legacy':self.legacy_sources(),'drift':drift,'pending':self.pending.exists(),'state_dir':str(self.state),'palette':self.palette(),'gear_style':self.gear_style(),'wave_style':self.wave_style(),'launcher_style':self.launcher_style(),'control_style':self.control_style(),'terminal_style':self.terminal_style(),'control_glass':self.control_glass_status(data)}
        except (MotionError,OSError) as e:return {'error':str(e),'version':self.version(),'available':self.available(),'features':[],'palette':self.palette(),'gear_style':self.gear_style(),'wave_style':self.wave_style(),'launcher_style':self.launcher_style(),'control_style':self.control_style(),'terminal_style':self.terminal_style(),'pending':self.pending.exists()}
    def gear_style(self):
        # This dedicated KConfig file contains just one user preference.
        try:
            if self.gear_config.is_symlink():return 'classic'
            text=self.gear_config.read_text(encoding='utf-8')
            match=re.fullmatch(r'\[Settings\]\s+Style=([a-z]+)\s*',text)
            if match and match[1] in patches.GEAR_STYLES:return match[1]
        except (OSError,UnicodeError):pass
        return 'classic'
    def gear_preference(self):
        """Strict transaction read, distinguishing no preference from classic."""
        if self.gear_config.is_symlink():raise MotionError('Symlinked gear preference is unsupported.')
        if not self.gear_config.exists():return None
        try:match=re.fullmatch(r'\[Settings\]\s+Style=([a-z]+)\s*',self.gear_config.read_text(encoding='utf-8'))
        except (OSError,UnicodeError) as e:raise MotionError('Unreadable gear preference.') from e
        if not match or match[1] not in patches.GEAR_STYLES:raise MotionError('Invalid gear preference.')
        return match[1]
    def write_gear_preference(self,value):
        if value is not None and value not in patches.GEAR_STYLES:raise MotionError('Unknown gear style.')
        if self.gear_config.is_symlink():raise MotionError('Symlinked gear preference is unsupported.')
        if value is None:self.gear_config.unlink(missing_ok=True)
        else:atomic(self.gear_config,('[Settings]\nStyle='+value+'\n').encode('utf-8'))
        if self.gear_preference()!=value:raise MotionError('Gear preference write verification failed.')
    def set_gear_style(self,value):
        if value not in patches.GEAR_STYLES:raise MotionError('Unknown gear style.')
        if os.geteuid()==0:raise MotionError('Run as the desktop user, not root.')
        with self.lock():
            self.write_gear_preference(value)
    def wave_style(self):
        try:return self.wave_preference() or 'follow'
        except (MotionError,OSError):return 'follow'
    def wave_preference(self):
        if self.wave_config.is_symlink():raise MotionError('Symlinked wave preference is unsupported.')
        if not self.wave_config.exists():return None
        try:match=re.fullmatch(r'\[DockWave\]\s+Indicator=([a-z]+)\s*',self.wave_config.read_text(encoding='utf-8'))
        except (OSError,UnicodeError) as e:raise MotionError('Unreadable wave preference.') from e
        if not match or match[1] not in patches.WAVE_STYLES:raise MotionError('Invalid wave preference.')
        return match[1]
    def write_wave_preference(self,value):
        if value is not None and value not in patches.WAVE_STYLES:raise MotionError('Unknown wave style.')
        if self.wave_config.is_symlink():raise MotionError('Symlinked wave preference is unsupported.')
        if value is None:self.wave_config.unlink(missing_ok=True)
        else:atomic(self.wave_config,('[DockWave]\nIndicator='+value+'\n').encode('utf-8'))
        if self.wave_preference()!=value:raise MotionError('Wave preference write verification failed.')
    def launcher_style(self):
        try:return self.launcher_preference() or 'pars-paw'
        except (MotionError,OSError):return 'pars-paw'
    def launcher_preference(self):
        if self.launcher_config.is_symlink():raise MotionError('Symlinked launcher preference is unsupported.')
        if not self.launcher_config.exists():return None
        try:match=re.fullmatch(r'\[Launcher\]\s+Style=([a-z-]+)\s*',self.launcher_config.read_text(encoding='utf-8'))
        except (OSError,UnicodeError) as e:raise MotionError('Unreadable launcher preference.') from e
        if not match or match[1] not in patches.LAUNCHER_STYLES:raise MotionError('Invalid launcher preference.')
        return match[1]
    def write_launcher_preference(self,value):
        if value is not None and value not in patches.LAUNCHER_STYLES:raise MotionError('Unknown launcher style.')
        if self.launcher_config.is_symlink():raise MotionError('Symlinked launcher preference is unsupported.')
        if value is None:self.launcher_config.unlink(missing_ok=True)
        else:atomic(self.launcher_config,('[Launcher]\nStyle='+value+'\n').encode('utf-8'))
        if self.launcher_preference()!=value:raise MotionError('Launcher preference write verification failed.')
    def control_style(self):
        try:return self.control_preference() or patches.CONTROL_DEFAULT
        except (MotionError,OSError):return patches.CONTROL_DEFAULT
    def control_preference(self):
        if self.control_config.is_symlink():raise MotionError('Symlinked control preference is unsupported.')
        if not self.control_config.exists():return None
        try:match=re.fullmatch(r'\[Control\]\s+Style=([a-z-]+)\s*',self.control_config.read_text(encoding='utf-8'))
        except (OSError,UnicodeError) as e:raise MotionError('Unreadable control preference.') from e
        if not match or match[1] not in patches.CONTROL_STYLES:raise MotionError('Invalid control preference.')
        return match[1]
    def write_control_preference(self,value):
        if value is not None and value not in patches.CONTROL_STYLES:raise MotionError('Unknown control style.')
        if self.control_config.is_symlink():raise MotionError('Symlinked control preference is unsupported.')
        if value is None:self.control_config.unlink(missing_ok=True)
        else:atomic(self.control_config,('[Control]\nStyle='+value+'\n').encode('utf-8'))
        if self.control_preference()!=value:raise MotionError('Control preference write verification failed.')
    def terminal_style(self):
        try:return self.terminal_preference() or patches.TERMINAL_DEFAULT
        except (MotionError,OSError):return patches.TERMINAL_DEFAULT
    def terminal_preference(self):
        if self.terminal_config.is_symlink():raise MotionError('Symlinked terminal preference is unsupported.')
        if not self.terminal_config.exists():return None
        try:match=re.fullmatch(r'\[Terminal\]\s+Style=([a-z-]+)\s*',self.terminal_config.read_text(encoding='utf-8'))
        except (OSError,UnicodeError) as e:raise MotionError('Unreadable terminal preference.') from e
        if not match or match[1] not in patches.TERMINAL_STYLES:raise MotionError('Invalid terminal preference.')
        return match[1]
    def write_terminal_preference(self,value):
        if value is not None and value not in patches.TERMINAL_STYLES:raise MotionError('Unknown terminal style.')
        if self.terminal_config.is_symlink():raise MotionError('Symlinked terminal preference is unsupported.')
        if value is None:self.terminal_config.unlink(missing_ok=True)
        else:atomic(self.terminal_config,('[Terminal]\nStyle='+value+'\n').encode('utf-8'))
        if self.terminal_preference()!=value:raise MotionError('Terminal preference write verification failed.')
    def palette(self):
        try:
            if shutil.which('kreadconfig6'):
                val=run(['kreadconfig6','--file','pars-motionrc','--group','Folder','--key','Palette','--default','auto'],check=False,timeout=6).stdout.strip().lower()
                if val in patches.PALETTES:return val
        except MotionError:pass
        return 'auto'
    def set_palette(self,value):
        if value not in patches.PALETTES:raise MotionError('Unknown palette.')
        run(['kwriteconfig6','--file','pars-motionrc','--group','Folder','--key','Palette',value])
    @contextmanager
    def lock(self):
        self.state.mkdir(parents=True,exist_ok=True,mode=0o700)
        with (self.state/'lock').open('a') as f:
            try:fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except BlockingIOError:raise MotionError('Another Pars Motion operation is running.')
            yield
    def write_target(self,key,data,staged):
        target=self.target(key)
        if not target.parent.is_dir():
            # V17 introduces its own one-level QML module directory. All other
            # targets retain the existing strict parent-directory requirement.
            if key in control_glass.ROUNDED_KEYS and target.parent.name=='ParsRoundedFrame' and target.parent.parent.is_dir():
                if data is None:return  # already absent during rollback
                target.parent.mkdir(mode=0o755,exist_ok=True)
                target=self.target(key)  # repeat package/symlink guard
            else:raise MotionError('Target directory missing: '+str(target.parent))
        if key.startswith('system/'):
            if data is None:run(['sudo','-n','rm','-f','--',target],capture=False)
            else:
                # Install to a sibling temporary file and atomically rename it.
                temporary=target.with_name('.'+target.name+'.pars-'+uuid.uuid4().hex)
                try:
                    run(['sudo','-n','install','-m','0644','--',staged,temporary],capture=False)
                    run(['sudo','-n','mv','-T','--',temporary,target],capture=False)
                finally:
                    if temporary.exists():run(['sudo','-n','rm','-f','--',temporary],capture=False)
        elif data is None:target.unlink(missing_ok=True)
        else:atomic(target,data)
        if sha(self.read_target(key))!=sha(data):raise MotionError('Write verification failed: '+key)
    def service(self,action):run(['systemctl','--user',action,SERVICE],capture=True,timeout=30)
    def auth(self,keys):
        if any(k.startswith('system/') for k in keys):
            if os.environ.get('PARS_MOTION_GUI_AUTH')=='1':
                run(['sudo','-A','-v'],capture=True,timeout=180)
            else:run(['sudo','-v'],capture=False,timeout=180)
    def panel_plan(self,migrate,*,pin=False,arrange_tray=False,normal_size=False):
        if not pin and not arrange_tray and not normal_size:return None,b'',[]
        if not self.panel.is_file() or self.panel.is_symlink():raise MotionError('Panel configuration not found or is symlinked.')
        default=None
        if pin:
            # Read the installed default instead of inventing launcher entries.
            default_file=self.system/'org.kde.plasma.taskmanager/contents/config/main.xml'
            if default_file.is_file():
                import xml.etree.ElementTree as ET
                try:
                    tree=ET.parse(default_file)
                    for elem in tree.iter():
                        if elem.tag.split('}')[-1]=='entry' and elem.get('name')=='launchers':
                            default=next((x.text or '' for x in elem if x.tag.split('}')[-1]=='default'),None)
                except ET.ParseError as e:raise MotionError('Cannot parse launcher defaults.') from e
            if default is None:raise MotionError('Cannot verify the installed launcher defaults.')
        before=self.panel.read_bytes();current=before.decode();notes=[]
        try:
            if pin:
                current,pin_notes=pin_settings(current,default,remove_legacy=migrate)
                notes.extend(pin_notes)
            if arrange_tray:
                current,tray_notes=arrange_system_tray(current)
                notes.extend(tray_notes)
            if normal_size:
                current,size_notes=normal_tray_size(current);notes.extend(size_notes)
        except patches.PatchError as e:raise MotionError(str(e)) from e
        return before,current.encode(),notes
    def layout_plan(self,migrate):
        return self.panel_plan(migrate,pin=True,arrange_tray=False)
    def apply(self,selected,*,google=True,migrate=False,pin=False,arrange_tray=False):
        self.check_session()
        with self.lock():
            plan=self.plan(set(selected),google=google,migrate=migrate)
            return self.commit(plan,pin=pin and 'settings' in selected,arrange_tray=arrange_tray,migrate=migrate)
    def restore(self):
        # Restore on unsupported Plasma only if hashes still match; never overwrite upgraded files.
        if os.geteuid()==0:raise MotionError('Run as the desktop user.')
        with self.lock():
            plan=self.plan(set(),google=False,preserve_glass=False)
            return self.commit(plan,pin=False,arrange_tray=False,migrate=False)
    def commit(self,plan:Plan,*,pin:bool,arrange_tray:bool,migrate:bool,normal_size:bool=False,palette=None,gear_style=None,wave_style=None,launcher_style=None,control_style=None,terminal_style=None):
        if palette is not None and palette not in patches.PALETTES:raise MotionError('Unknown palette.')
        palette_before=self.palette() if palette is not None else None
        palette_changed=palette is not None and palette_before!=palette
        if gear_style is not None and gear_style not in patches.GEAR_STYLES:raise MotionError('Unknown gear style.')
        gear_before=self.gear_preference() if gear_style is not None else None
        gear_changed=gear_style is not None and gear_style!=(gear_before or 'classic')
        if wave_style is not None and wave_style not in patches.WAVE_STYLES:raise MotionError('Unknown wave style.')
        wave_before=self.wave_preference() if wave_style is not None else None
        wave_changed=wave_style is not None and wave_style!=(wave_before or 'follow')
        if launcher_style is not None and launcher_style not in patches.LAUNCHER_STYLES:raise MotionError('Unknown launcher style.')
        launcher_before=self.launcher_preference() if launcher_style is not None else None
        launcher_changed=launcher_style is not None and launcher_style!=(launcher_before or 'pars-paw')
        if control_style is not None and control_style not in patches.CONTROL_STYLES:raise MotionError('Unknown control style.')
        control_before=self.control_preference() if control_style is not None else None
        control_changed=control_style is not None and control_style!=(control_before or patches.CONTROL_DEFAULT)
        if terminal_style is not None and terminal_style not in patches.TERMINAL_STYLES:raise MotionError('Unknown terminal style.')
        terminal_before=self.terminal_preference() if terminal_style is not None else None
        terminal_changed=terminal_style is not None and terminal_style!=(terminal_before or patches.TERMINAL_DEFAULT)
        changes=plan.changed
        old_runtime=self.runtime_value()
        new_runtime=old_runtime if plan.preserve_runtime else None if plan.active is None else ','.join(sorted(plan.active|({'clockfont'} if plan.live_google else set()))) or 'none'
        panel_edit=pin or arrange_tray or normal_size
        if panel_edit:
            old_panel,new_panel,_=self.panel_plan(migrate,pin=pin,arrange_tray=arrange_tray,normal_size=normal_size)
            panel_edit=old_panel!=new_panel
        if not changes and not panel_edit and old_runtime==new_runtime and not palette_changed and not gear_changed and not wave_changed and not launcher_changed and not control_changed and not terminal_changed:return 'No changes needed.'
        restart=bool(changes or panel_edit)
        if changes:self.auth(changes)
        tx=self.state/'transactions'/(time.strftime('%Y%m%d-%H%M%S')+'-'+uuid.uuid4().hex[:8]);tx.mkdir(parents=True,mode=0o700)
        old_manifest=self.manifest.read_bytes() if self.manifest.exists() else None
        if old_manifest is not None:atomic(tx/'manifest.before.json',old_manifest)
        journal={'schema':1,'transaction':tx.name,'files':{},'panel':False,'manifest_existed':old_manifest is not None,'runtime_before':old_runtime,'runtime_after':new_runtime}
        if palette_changed:journal.update(palette_before=palette_before,palette_after=palette)
        if gear_changed:journal.update(gear_before=gear_before,gear_after=gear_style)
        if wave_changed:journal.update(wave_before=wave_before,wave_after=wave_style)
        if launcher_changed:journal.update(launcher_before=launcher_before,launcher_after=launcher_style)
        if control_changed:journal.update(control_before=control_before,control_after=control_style)
        if terminal_changed:journal.update(terminal_before=terminal_before,terminal_after=terminal_style)
        for key,after in changes.items():
            before=plan.before[key]
            if before is not None:atomic(tx/'before'/key,before)
            if after is not None:atomic(tx/'after'/key,after)
            journal['files'][key]={'before':sha(before),'after':sha(after)}
        for key,base in plan.bases.items():
            if base is not None and key in plan.desired and plan.desired[key]!=base:
                atomic(self.state/'base'/key,base)
        atomic(tx/'transaction.json',json.dumps(journal,indent=2).encode())
        atomic(self.pending,json.dumps(journal,indent=2).encode())
        print('Backup / transaction:',tx,flush=True)
        stopped=False
        try:
            if restart:self.service('stop');stopped=True
            if panel_edit:
                # Plasma may flush changed settings during shutdown. Never apply stale data.
                before,new,notes=self.panel_plan(migrate,pin=pin,arrange_tray=arrange_tray,normal_size=normal_size)
                if before!=new:
                    atomic(tx/'panel.before',before);atomic(tx/'panel.after',new)
                    journal['panel']=True
                    atomic(tx/'transaction.json',json.dumps(journal,indent=2).encode());atomic(self.pending,json.dumps(journal,indent=2).encode())
                plan.notes.extend(notes)
            for key,after in changes.items():
                if self.read_target(key)!=plan.before[key]:raise MotionError('File changed since preflight: '+key)
                self.write_target(key,after,tx/'after'/key)
            if journal['panel']:atomic(self.panel,(tx/'panel.after').read_bytes())
            if old_runtime!=new_runtime:self.write_runtime(new_runtime)
            if palette_changed:
                if self.palette()!=palette_before:raise MotionError('Folder palette changed outside the transaction.')
                self.set_palette(palette)
                if self.palette()!=palette:raise MotionError('Palette write verification failed.')
            if gear_changed:
                if self.gear_preference()!=gear_before:raise MotionError('Gear preference changed outside the transaction.')
                self.write_gear_preference(gear_style)
            if wave_changed:
                if self.wave_preference()!=wave_before:raise MotionError('Wave preference changed outside the transaction.')
                self.write_wave_preference(wave_style)
            if launcher_changed:
                if self.launcher_preference()!=launcher_before:raise MotionError('Launcher preference changed outside the transaction.')
                self.write_launcher_preference(launcher_style)
            if control_changed:
                if self.control_preference()!=control_before:raise MotionError('Control preference changed outside the transaction.')
                self.write_control_preference(control_style)
            if terminal_changed:
                if self.terminal_preference()!=terminal_before:raise MotionError('Terminal preference changed outside the transaction.')
                self.write_terminal_preference(terminal_style)
            if restart:
                self.service('start');stopped=False
                time.sleep(3)
                if run(['systemctl','--user','is-active',SERVICE],check=False).returncode:raise MotionError('Plasma did not remain active.')
                require_gear = any('Legacy Animated System Settings applet' in n for n in plan.notes)
                self.verify_logs(changes, require_gear=require_gear)
            else:print('User preferences saved. No administrator authentication or Plasma restart needed.',flush=True)
            # A managed record only exists for paths that differ from the clean baseline.
            records={k:{'base_sha':sha(plan.bases[k]),'installed_sha':sha(v)} for k,v in plan.desired.items() if v!=plan.bases[k]}
            new={'schema':1,'version':__version__,'features':sorted(plan.selected),'google':plan.google,'files':records,'last_transaction':tx.name}
            if plan.active is not None:new.update(active=sorted(plan.active),live_google=plan.live_google)
            atomic(self.manifest,json.dumps(new,indent=2).encode())
            self.pending.unlink(missing_ok=True)
        except BaseException as e:
            print('Transaction failed; restoring the pre-operation snapshot:',e,flush=True)
            try:self.rollback_pending(allow_panel=True,already_stopped=stopped)
            except BaseException as recovery:
                print('Automatic recovery incomplete:',recovery,'\nRun pars-motion recover in a terminal.',flush=True)
                try:self.service('start')
                except Exception:pass
            raise MotionError(str(e)) from e
        for note in plan.notes:print(note,flush=True)
        return str(tx)
    def verify_logs(self,changes,require_gear=False):
        panel_key='system/'+patches.PANEL+'ParsMotionPanelWave.qml'
        config=self.panel.read_text(errors='replace') if self.panel.is_file() else ''
        require_panel=bool(changes.get(panel_key) and re.search(r'^plugin=org\.kde\.panel\s*$',config,re.M))
        task_key='system/'+patches.TASK+'ParsMotionState.qml'
        task_source=changes.get(task_key) or b''
        panel_source=changes.get(panel_key) or b''
        task_match=re.search(rb'PARS_MOTION_TASK_WAVE_READY v[0-9]+',task_source)
        panel_match=re.search(rb'PARS_MOTION_PANEL_WAVE_READY v[0-9]+',panel_source)
        task_marker=task_match.group().decode() if task_match else 'PARS_MOTION_TASK_WAVE_READY v8'
        panel_marker=panel_match.group().decode() if panel_match else 'PARS_MOTION_PANEL_WAVE_READY'
        require_task=bool(task_marker.encode() in task_source and re.search(r'^plugin=org\.kde\.plasma\.(?:icontasks|taskmanager)\s*$',config,re.M))
        if not shutil.which('journalctl'):
            if require_panel:raise MotionError('Cannot verify the new panel controller without journalctl; restoring original panel.')
            if require_task:raise MotionError('Cannot verify the new task controller without journalctl; restoring original files.')
            if require_gear:raise MotionError('Cannot verify the new gear before removing the legacy widget.')
            return
        fatal=re.compile(r'Expected token|is not a type|Type .* unavailable|Cannot assign to non-existent property|Cannot override FINAL property|is not available in QtQuick|module .* is not installed|SyntaxError|ReferenceError: ParsMotion',re.I)
        paths=[str(self.target(k)) for k in changes if k.endswith('.qml')]
        log=''
        for _ in range(8 if (require_gear or require_panel or require_task) else 1):
            pid=run(['systemctl','--user','show',SERVICE,'-p','MainPID','--value'],check=False).stdout.strip()
            if pid.isdigit() and pid!='0':
                log=run(['journalctl','--user','-u',SERVICE,'-b','_PID='+pid,'--no-pager','-o','cat'],check=False,timeout=15).stdout
                wave_runtime_error=re.compile(r'TypeError:|ReferenceError:|Unable to assign',re.I)
                wave_paths=[p for p in paths if p.endswith(('ParsMotionState.qml','ParsMotionTask.qml','ParsMotionPanelWave.qml','ParsMotionBridge.qml','ParsMotionLauncher.qml','ParsMotionTray.qml','ParsMotionControl.qml','ParsMotionCustomIcon.qml','ParsMotionGear.qml'))]
                wave_paths.extend(str(self.target(k)) for k in changes if k in control_glass.managed_keys())
                bad=[line for line in log.splitlines() if (fatal.search(line) and ('ParsMotion' in line or any(p in line for p in paths)))
                     or (wave_runtime_error.search(line) and any(p in line for p in wave_paths))]
                if bad:raise MotionError('QML startup errors detected:\n'+'\n'.join(bad[:8]))
                if (not require_gear or 'PARS_MOTION_READY settings' in log) and (not require_panel or panel_marker in log) and (not require_task or task_marker in log):break
            if require_gear or require_panel or require_task:time.sleep(1)
        if require_gear and 'PARS_MOTION_READY settings' not in log:
            raise MotionError('The new Soft Gear was not observed in the journal. Restoring the old widget and panel layout.')
        if require_panel and panel_marker not in log:
            relevant=[line for line in log.splitlines() if 'org.kde.panel' in line or 'ParsMotionPanelWave' in line or 'PARS_MOTION_PANEL_WAVE' in line]
            detail='\n'.join(relevant[-20:]) or '(no matching panel log lines from the attempted Plasma process)'
            raise MotionError('The new panel controller was not observed in the Plasma journal. Restoring original panel files.\n'
                              'Attempted process PID: '+str(pid)+'\n'+detail)
        if require_task and task_marker not in log:
            raise MotionError('The new task controller was not observed in the Plasma journal. Restoring original task and panel files.')
        ready=[line for line in log.splitlines() if 'PARS_MOTION_READY' in line or 'PARS_MOTION_PANEL_WAVE_READY' in line or task_marker in line]
        if ready:print('\n'.join(ready[-15:]),flush=True)
        print('Plasma service is active. Visual behavior still needs testing on this machine.',flush=True)
    def rollback_pending(self,*,allow_panel=False,already_stopped=False):
        if not self.pending.exists():return 'No interrupted transaction.'
        data=json.loads(self.pending.read_text());name=data['transaction']
        if not re.fullmatch(r'\d{8}-\d{6}-[0-9a-f]{8}',name):raise MotionError('Invalid recovery transaction id.')
        tx=self.state/'transactions'/name;files=data['files']
        for key,rec in files.items():
            current=sha(self.read_target(key))
            if current not in (rec['before'],rec['after']):raise MotionError('Recovery refused to overwrite a third-party change: '+key)
            if rec['before'] is not None and sha((tx/'before'/key).read_bytes())!=rec['before']:raise MotionError('Recovery backup checksum mismatch: '+key)
        if 'runtime_before' in data and self.runtime_value() not in (data['runtime_before'],data['runtime_after']):
            raise MotionError('Live settings changed outside the saved transaction.')
        if 'palette_before' in data and self.palette() not in (data['palette_before'],data['palette_after']):
            raise MotionError('Folder palette changed outside the saved transaction.')
        if 'gear_before' in data and self.gear_preference() not in (data['gear_before'],data['gear_after']):
            raise MotionError('Gear preference changed outside the saved transaction.')
        if 'wave_before' in data and self.wave_preference() not in (data['wave_before'],data['wave_after']):
            raise MotionError('Wave preference changed outside the saved transaction.')
        if 'launcher_before' in data and self.launcher_preference() not in (data['launcher_before'],data['launcher_after']):
            raise MotionError('Launcher preference changed outside the saved transaction.')
        if 'control_before' in data and self.control_preference() not in (data['control_before'],data['control_after']):
            raise MotionError('Control preference changed outside the saved transaction.')
        if 'terminal_before' in data and self.terminal_preference() not in (data['terminal_before'],data['terminal_after']):
            raise MotionError('Terminal preference changed outside the saved transaction.')
        if data.get('panel') and not allow_panel:
            raise MotionError('Interrupted operation included panel layout. Run recover --restore-panel to explicitly restore the backed-up layout.')
        restart=bool(files or data.get('panel') or already_stopped)
        if restart and not already_stopped:self.service('stop')
        try:
            for key,rec in reversed(list(files.items())):
                val=(tx/'before'/key).read_bytes() if rec['before'] is not None else None
                if self.read_target(key)!=val:self.write_target(key,val,tx/'before'/key)
            if data.get('panel'):atomic(self.panel,(tx/'panel.before').read_bytes())
            if 'runtime_before' in data and self.runtime_value()!=data['runtime_before']:self.write_runtime(data['runtime_before'])
            if 'palette_before' in data and self.palette()!=data['palette_before']:
                self.set_palette(data['palette_before'])
                if self.palette()!=data['palette_before']:raise MotionError('Palette recovery verification failed.')
            if 'gear_before' in data and self.gear_preference()!=data['gear_before']:
                self.write_gear_preference(data['gear_before'])
            if 'wave_before' in data and self.wave_preference()!=data['wave_before']:
                self.write_wave_preference(data['wave_before'])
            if 'launcher_before' in data and self.launcher_preference()!=data['launcher_before']:
                self.write_launcher_preference(data['launcher_before'])
            if 'control_before' in data and self.control_preference()!=data['control_before']:
                self.write_control_preference(data['control_before'])
            if 'terminal_before' in data and self.terminal_preference()!=data['terminal_before']:
                self.write_terminal_preference(data['terminal_before'])
            if data.get('manifest_existed'):atomic(self.manifest,(tx/'manifest.before.json').read_bytes())
            else:self.manifest.unlink(missing_ok=True)
        finally:
            if restart:self.service('start')
        self.pending.unlink(missing_ok=True)
        return 'Previous snapshot restored.'
    def recover(self,restore_panel=False):
        if os.geteuid()==0:raise MotionError('Run as the desktop user.')
        with self.lock():
            if not self.pending.exists():return 'No interrupted transaction.'
            data=json.loads(self.pending.read_text());self.auth(data['files'])
            return self.rollback_pending(allow_panel=restore_panel)

    def undo(self,restore_panel=False):
        if os.geteuid()==0:raise MotionError('Run as the desktop user.')
        with self.lock():
            if self.pending.exists():raise MotionError('Recover the interrupted transaction first.')
            name=self.load().get('last_transaction','')
            if not re.fullmatch(r'\d{8}-\d{6}-[0-9a-f]{8}',name):raise MotionError('No previous transaction.')
            tx=self.state/'transactions'/name
            data=json.loads((tx/'transaction.json').read_text())
            if 'palette_after' in data and self.palette()!=data['palette_after']:raise MotionError('Folder palette changed after the last transaction.')
            if 'gear_after' in data and self.gear_preference()!=data['gear_after']:raise MotionError('Gear preference changed after the last transaction.')
            if 'wave_after' in data and self.wave_preference()!=data['wave_after']:raise MotionError('Wave preference changed after the last transaction.')
            if 'launcher_after' in data and self.launcher_preference()!=data['launcher_after']:raise MotionError('Launcher preference changed after the last transaction.')
            if 'control_after' in data and self.control_preference()!=data['control_after']:raise MotionError('Control preference changed after the last transaction.')
            if 'terminal_after' in data and self.terminal_preference()!=data['terminal_after']:raise MotionError('Terminal preference changed after the last transaction.')
            if data.get('panel') and not restore_panel:raise MotionError('This transaction changed the panel layout. Use undo --restore-panel only if you want to restore the full pre-transaction layout.')
            for key,rec in data['files'].items():
                if sha(self.read_target(key))!=rec['after']:raise MotionError('File changed after the last transaction: '+key)
            self.auth(data['files'])
            atomic(self.pending,json.dumps(data,indent=2).encode())
            return self.rollback_pending(allow_panel=restore_panel)
