"""Local FreeDesktop sound theme management. No daemon, no network, no root."""
from __future__ import annotations
import configparser
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import posixpath
import re
import shutil
import subprocess
import tarfile
import tempfile
import zipfile

AUDIO = {'.oga', '.ogg', '.wav', '.flac', '.opus', '.mp3'}
NATIVE_AUDIO = {'.oga', '.ogg', '.wav'}
ID = re.compile(r'^[\w .+-]{1,100}$', re.UNICODE)
EVENT = re.compile(r'^[a-zA-Z0-9_-]{1,100}$')
PACKS = Path(__file__).parent / 'sound_packs'
COLLECTION = ('ds-harmony2-2.0.5.tar.gz', 'Enchanted_1.3.5.zip', 'freedawn-white-1.25.tar.gz', 'modern-minimal-ui-sounds-v1.2.zip', 'Smooth_v1.2.tar.gz')
# Common standard event IDs. More events are browsable in every imported theme.
COMMON = ('message-new-instant', 'message-new-email', 'dialog-information', 'dialog-warning', 'dialog-error', 'dialog-question', 'outcome-success', 'outcome-failure', 'power-plug', 'power-unplug', 'battery-low', 'battery-caution', 'battery-full', 'device-added', 'device-removed', 'desktop-login', 'desktop-logout', 'desktop-screen-lock', 'desktop-screen-unlock', 'audio-volume-change', 'trash-empty', 'complete-download', 'button-pressed', 'button-released', 'menu-popup', 'menu-popdown', 'window-new', 'window-close')
class SoundError(RuntimeError): pass

def safe_id(s):
    return isinstance(s, str) and bool(ID.fullmatch(s)) and s not in ('.', '..') and not s.startswith('.')

def read_index(path):
    p=configparser.ConfigParser(interpolation=None, strict=False)
    p.optionxform=str
    p.read_string(path.read_text(encoding='utf-8-sig', errors='replace'))
    return dict(p['Sound Theme'])

def parts(value): return tuple(s.strip() for s in value.split(',') if s.strip())

def clean_path(name):
    path=PurePosixPath(name)
    if path.is_absolute() or '..' in path.parts or '\\' in name or not path.parts:
        raise SoundError('Unsafe archive path: '+name)
    return path.as_posix()

@dataclass(frozen=True)
class Theme:
    id: str
    name: str
    root: Path
    dirs: tuple
    parents: tuple
    demo: str
    comment: str

class SoundManager:
    def __init__(self, home=None, config_dir=None, data_dir=None, system_dirs=None):
        self.home=Path(home or Path.home())
        self.config_dir=Path(config_dir or os.environ.get('XDG_CONFIG_HOME', self.home/'.config'))
        self.user=Path(data_dir or os.environ.get('XDG_DATA_HOME', self.home/'.local/share'))/'sounds'
        self.system=tuple(Path(x)/'sounds' for x in (system_dirs if system_dirs is not None else os.environ.get('XDG_DATA_DIRS','/usr/local/share:/usr/share').split(':')) if x)
    def scan(self):
        found={}
        for root in (self.user,*self.system):
            if not root.is_dir():continue
            for folder in sorted(root.iterdir()):
                if not folder.is_dir() or not safe_id(folder.name) or folder.name in found:continue
                try:
                    meta=read_index(folder/'index.theme')
                    if not meta.get('Name') or meta.get('Hidden','false').lower()=='true':continue
                    dirs=tuple(d for d in parts(meta.get('Directories','stereo')) if not PurePosixPath(d).is_absolute() and '..' not in PurePosixPath(d).parts)
                    found[folder.name]=Theme(folder.name,meta['Name'],folder,dirs,parts(meta.get('Inherits','')),meta.get('Example','theme-demo'),meta.get('Comment',''))
                except (OSError,ValueError,KeyError,configparser.Error):continue
        return found
    def events(self, theme):
        found={}
        for d in theme.dirs:
            folder=theme.root/d
            if not folder.is_dir():continue
            for path in sorted(folder.iterdir()):
                if path.suffix.lower() in AUDIO and path.is_file() and EVENT.fullmatch(path.stem):
                    found.setdefault(path.stem,path)
        return found
    def resolve(self, theme_id, event, themes=None):
        themes=self.scan() if themes is None else themes
        visited=set()
        def get(tid):
            if tid in visited or tid not in themes:return None
            visited.add(tid); t=themes[tid]; files=self.events(t)
            if event in files:return files[event]
            for parent in t.parents:
                result=get(parent)
                if result:return result
            return None
        return get(theme_id) or get('freedesktop')
    def current(self):
        cfg=self.config_dir/'kdeglobals'
        # Use KDE's own reader for layered defaults and immutable entries.
        reader=shutil.which('kreadconfig6')
        if reader:
            env=dict(os.environ,XDG_CONFIG_HOME=str(self.config_dir))
            try:
                def read(key,default):
                    return subprocess.check_output([reader,'--file','kdeglobals','--group','Sounds','--key',key,'--default',default],env=env,text=True,timeout=4).strip()
                return read('Theme','ocean'), read('Enable','true').lower() not in ('false','0','off')
            except (OSError,subprocess.SubprocessError):pass
        p=configparser.ConfigParser(interpolation=None,strict=False);p.optionxform=str
        try:p.read(cfg,encoding='utf-8')
        except configparser.Error:pass
        return p.get('Sounds','Theme',fallback='ocean'), p.get('Sounds','Enable',fallback='true').lower() not in ('false','0','off')
    def apply(self, theme_id, enabled):
        if theme_id not in self.scan():raise SoundError('Sound theme not installed: '+str(theme_id))
        writer=shutil.which('kwriteconfig6')
        if not writer:raise SoundError('kwriteconfig6 is unavailable. Use KDE System Settings.')
        env=dict(os.environ,XDG_CONFIG_HOME=str(self.config_dir))
        old=self.current()
        def write(key,value):
            args=[writer,'--file','kdeglobals','--group','Sounds','--key',key,'--notify']
            if key=='Enable':args+=['--type','bool']
            subprocess.run(args+[str(value)],env=env,check=True,timeout=6,capture_output=True)
        try:
            write('Theme',theme_id); write('Enable','true' if enabled else 'false')
            if self.current()!=(theme_id,bool(enabled)):raise SoundError('KDE did not accept the sound setting.')
        except (OSError,subprocess.SubprocessError,SoundError) as exc:
            try:write('Theme',old[0]);write('Enable','true' if old[1] else 'false')
            except Exception:pass
            raise SoundError(str(exc)) from exc
    def _stage_archive(self, archive, stage):
        # Only extract bounded regular data, or copy safe internal audio aliases.
        # Never create archive symlinks, execute code or extract special files.
        is_zip=zipfile.is_zipfile(archive)
        with (zipfile.ZipFile(archive) if is_zip else tarfile.open(archive,'r:*')) as a:
            members={}; links={}; total=0
            items=a.infolist() if is_zip else a.getmembers()
            if len(items)>4000:raise SoundError('Too many archive entries')
            for m in items:
                if (m.is_dir() if is_zip else m.isdir()):continue
                name=clean_path(m.filename if is_zip else m.name)
                if is_zip:
                    mode=(m.external_attr>>16)&0o170000
                    if m.is_dir():continue
                    if mode==0o120000:
                        if m.file_size>1024:raise SoundError('Invalid link')
                        links[name]=a.read(m).decode('utf-8');continue
                    if mode not in (0,0o100000):continue
                    size=m.file_size
                else:
                    if m.issym():links[name]=m.linkname;continue
                    if m.islnk():links[name]=posixpath.relpath(m.linkname,posixpath.dirname(name) or '.');continue
                    if not m.isfile():continue
                    size=m.size
                total+=size
                if size>32*1024*1024 or total>160*1024*1024:raise SoundError('Archive exceeds size limit')
                members[name]=m
            def content(name):
                seen=set()
                while name in links:
                    if name in seen:raise SoundError('Circular link')
                    seen.add(name); target=links[name]
                    if posixpath.isabs(target):raise SoundError('Unsafe link')
                    name=clean_path(posixpath.normpath(posixpath.join(posixpath.dirname(name),target)))
                m=members.get(name)
                if m is None:raise SoundError('Missing archive link target: '+name)
                return a.read(m) if is_zip else a.extractfile(m).read()
            indices=[n for n in members if PurePosixPath(n).name=='index.theme']
            if not indices:raise SoundError('No index.theme found')
            installed=[]
            for i,n in enumerate(sorted(indices)):
                prefix=posixpath.dirname(n); folder=stage/str(i);folder.mkdir()
                (folder/'index.theme').write_bytes(content(n))
                try:meta=read_index(folder/'index.theme')
                except (KeyError,configparser.Error):continue
                if not meta.get('Name'):continue
                dirs=parts(meta.get('Directories','stereo'))
                for d in dirs:clean_path(d)
                count=0; extracted=0
                for src in sorted(set(members)|set(links)):
                    if prefix and not src.startswith(prefix+'/'):continue
                    rel=src[len(prefix)+1:] if prefix else src
                    if rel=='index.theme':continue
                    p=PurePosixPath(rel)
                    audio=p.suffix.lower() in AUDIO and any(rel.startswith(d+'/') for d in dirs)
                    # Retain author/readme/license documentation; never extract installers.
                    doc=(p.suffix.lower() in ('.txt','.md','.license','.pdf') or p.name.lower().startswith(('license','copying','readme','authors','credits'))) and not audio
                    if not (audio or doc):continue
                    if doc and src in links:continue
                    raw=content(src);extracted+=len(raw)
                    if extracted>160*1024*1024:raise SoundError('Expanded archive exceeds size limit')
                    dest=folder/rel;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(raw)
                    if audio:count+=1
                if count:
                    fallback=archive.name.removesuffix('.tar.gz').removesuffix('.zip').removesuffix('.tar.xz').removesuffix('.tar.bz2')
                    tid=PurePosixPath(prefix).name if prefix else fallback
                    if not safe_id(tid):tid='sound-'+hashlib.sha256(n.encode()).hexdigest()[:12]
                    installed.append((folder,tid,meta['Name'],count))
            if not installed:raise SoundError('No supported sound theme found')
            return installed
    def import_archive(self, archive):
        archive=Path(archive)
        self.user.mkdir(parents=True,exist_ok=True)
        results=[]
        with tempfile.TemporaryDirectory(prefix='.pars-import-',dir=self.user) as tmp:
            for folder,tid,name,count in self._stage_archive(archive,Path(tmp)):
                existing=self.scan()
                same=next((t for t in existing.values() if t.name==name),None)
                if same:results.append((same.id,False));continue
                dest=self.user/tid
                if dest.exists() or dest.is_symlink():
                    tid='pars-import-'+hashlib.sha256((tid+name).encode()).hexdigest()[:12];dest=self.user/tid
                if dest.exists() or dest.is_symlink():raise SoundError('Theme path already exists')
                folder.rename(dest);results.append((tid,True))
        return results
    def collection(self, downloads=None):
        if downloads is None:
            try:downloads=Path(subprocess.check_output(['xdg-user-dir','DOWNLOAD'],text=True,timeout=3).strip())
            except (OSError,subprocess.SubprocessError):downloads=self.home/'Downloads'
        names={t.name for t in self.scan().values()}; results=[];missing=[];errors=[]
        expected=('Harmony 2','Enchanted','FreeDawn White +1.25','Modern Minimal UI','Smooth')
        for file,name in zip(COLLECTION,expected):
            if name in names:continue
            archive=PACKS/file
            if not archive.is_file():archive=Path(downloads)/file
            if not archive.is_file():missing.append(name);continue
            try:results.extend(self.import_archive(archive))
            except Exception as exc:errors.append(f'{name}: {exc}')
        return results,missing,errors
    def mix(self, base, overrides):
        themes=self.scan()
        if base not in themes:raise SoundError('Base theme is missing')
        if not overrides:return base
        sources={}
        for event,(tid,source_event) in overrides.items():
            if not EVENT.fullmatch(event):raise SoundError('Invalid event')
            if tid not in themes:raise SoundError('Source theme missing: '+tid)
            path=self.events(themes[tid]).get(source_event)
            if path is None or path.suffix.lower() not in NATIVE_AUDIO:raise SoundError('Unsupported source audio: '+source_event)
            sources[event]=path
        # Content-addressed immutable variants avoid stale libcanberra caches.
        identity={'base':base,'overrides':overrides,'hashes':{k:hashlib.sha256(p.read_bytes()).hexdigest() for k,p in sources.items()}}
        digest=hashlib.sha256(json.dumps(identity,sort_keys=True).encode()).hexdigest()[:12]
        tid='pars-sonic-custom-'+digest; dest=self.user/tid
        if dest.exists():
            if dest.is_symlink() or not (dest/'pars-mix.json').is_file():raise SoundError('Custom theme path occupied')
            return tid
        self.user.mkdir(parents=True,exist_ok=True)
        with tempfile.TemporaryDirectory(dir=self.user,prefix='.pars-mix-') as tmp:
            stage=Path(tmp)/'theme'; (stage/'stereo').mkdir(parents=True)
            for event,path in sources.items():shutil.copyfile(path,stage/'stereo'/(event+path.suffix.lower()))
            (stage/'index.theme').write_text('[Sound Theme]\nName=Pars Sonic Custom '+digest[:4]+'\nName[tr]=Pars Sonic Kisisel '+digest[:4]+'\nComment=Personal sound selection\nInherits='+base+'\nDirectories=stereo\nExample=theme-demo\n\n[stereo]\nOutputProfile=stereo\n',encoding='utf-8')
            (stage/'pars-mix.json').write_text(json.dumps({'base':base,'overrides':overrides},indent=2),encoding='utf-8')
            stage.rename(dest)
        return tid
    def mix_data(self, tid):
        if not tid.startswith('pars-sonic-custom-') or tid not in self.scan():return None
        try:
            data=json.loads((self.scan()[tid].root/'pars-mix.json').read_text())
            if not safe_id(data['base']) or not isinstance(data['overrides'],dict):return None
            return data['base'],{k:tuple(v) for k,v in data['overrides'].items() if EVENT.fullmatch(k) and isinstance(v,list) and len(v)==2 and all(isinstance(x,str) for x in v)}
        except (OSError,ValueError,KeyError,TypeError):return None
