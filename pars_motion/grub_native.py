"""Explicit Pardus/Bilge GRUB theme staging and guarded activation.
No installation of GRUB, EFI writes, boot-entry editing or automatic reboot.
The live cfg is replaced only after a native syntax check and a strict
comparison of all non-visual generated configuration lines.
"""
from __future__ import annotations
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import struct
import subprocess
import sys
import tempfile

BASE=Path(__file__).resolve().parent/'grub_preview'
MODES={'standard':('themes','1024x768,800x600,640x480,auto'),
       'fullhd':('themes_hd','1920x1080,1024x768,800x600,640x480,auto')}
LEGACY_FONT_NAMES=('terminus-16.pf2','terminus-14.pf2','ashbury_tr.pf2')
FONT_NAMES=('menu.pf2','title.pf2','caption.pf2','terminal.pf2')
TAG='pars-motion-v5'
LEGACY_TAG='pars-motion-v4' 
DROP='99-pars-motion-theme.cfg'
MARK='# Pars Motion V5 managed visual settings only\n'
LEGACY_MARK='# Pars Motion V4 managed visual settings only\n'
SYSTEM_PATH='/usr/sbin:/usr/bin:/sbin:/bin'


def profiles():
    return json.loads((BASE/'profiles.json').read_text(encoding='utf-8'))


def slug_path(slug,mode,revision=TAG):
    if slug not in profiles() or not re.fullmatch(r'[a-z0-9-]+',slug) or mode not in MODES or revision not in (TAG,LEGACY_TAG):
        raise RuntimeError('Unknown GRUB theme or resolution.')
    return f'{revision}/{slug}-{mode}'


def digest(data):return hashlib.sha256(data).hexdigest()


def safe(path:Path,kind=None,missing=False):
    for p in (*reversed(path.parents),path):
        if p.is_symlink():raise RuntimeError('Unsafe symlink: '+str(p))
    if not path.exists():
        if missing:return
        raise RuntimeError('Missing path: '+str(path))
    if kind=='file' and not path.is_file():raise RuntimeError('Expected file: '+str(path))
    if kind=='dir' and not path.is_dir():raise RuntimeError('Expected directory: '+str(path))


def atomic(path:Path,data:bytes,mode=0o644):
    safe(path.parent,'dir');safe(path,'file',missing=True)
    fd,name=tempfile.mkstemp(prefix='.pars-',dir=path.parent)
    try:
        with os.fdopen(fd,'wb') as f:
            os.fchmod(f.fileno(),mode);f.write(data);f.flush();os.fsync(f.fileno())
        os.replace(name,path)
        fd=os.open(path.parent,os.O_DIRECTORY)
        try:os.fsync(fd)
        finally:os.close(fd)
    finally:Path(name).unlink(missing_ok=True)


def native(name,*args,timeout=180):
    path=shutil.which(name,path=SYSTEM_PATH)
    if not path:raise RuntimeError('Missing GRUB tool: '+name)
    subprocess.run([path,*map(str,args)],env={**os.environ,'PATH':SYSTEM_PATH},check=True,timeout=timeout)


def pf2(data,name,required):
    pos=0;sections={}
    while pos+8<=len(data):
        tag=data[pos:pos+4];n=struct.unpack_from('>I',data,pos+4)[0];pos+=8
        if tag==b'DATA':break
        if n>len(data)-pos:raise RuntimeError('Invalid PF2 section: '+name)
        sections[tag]=data[pos:pos+n];pos+=n
    if sections.get(b'FILE')!=b'PFF2' or sections.get(b'NAME',b'').rstrip(b'\0').decode('ascii')!=name:
        raise RuntimeError('Unexpected local PF2 font: '+name)
    chars=sections.get(b'CHIX',b'')
    if len(chars)%9:raise RuntimeError('Invalid PF2 character index: '+name)
    codes={struct.unpack_from('>I',chars,i)[0] for i in range(0,len(chars),9)}
    if not set(map(ord,required))<=codes:raise RuntimeError('Missing required glyphs: '+name)
    return codes


def font_specs(mode):
    if mode not in MODES:raise RuntimeError('Unknown font resolution.')
    sizes=(26,44,20,16) if mode=='fullhd' else (18,32,15,14)
    return {filename:(f'Pars V5 {role}',size) for filename,role,size in zip(FONT_NAMES,('Menu','Title','Caption','Terminal'),sizes)}


REQUIRED=''.join(map(chr,range(32,127)))+'ÇĞİÖŞÜçğıöşü'
SANS_PATHS=('dejavu/DejaVuSans.ttf','liberation2/LiberationSans-Regular.ttf','liberation/LiberationSans-Regular.ttf','noto/NotoSans-Regular.ttf')
MONO_PATHS=('dejavu/DejaVuSansMono.ttf','liberation2/LiberationMono-Regular.ttf','liberation/LiberationMono-Regular.ttf')


def validate_font(data,family,size):
    if not 0<len(data)<=8*1024*1024:raise RuntimeError('Unexpected PF2 size: '+family)
    pf2(data,f'{family} Regular {size}',REQUIRED)
    pos=0;sections={}
    while pos+8<=len(data):
        tag=data[pos:pos+4];n=struct.unpack_from('>I',data,pos+4)[0];pos+=8
        if tag==b'DATA':break
        sections[tag]=data[pos:pos+n];pos+=n
    try:
        ascent=struct.unpack('>H',sections[b'ASCE'])[0];descent=struct.unpack('>H',sections[b'DESC'])[0]
    except (KeyError,struct.error):raise RuntimeError('Missing PF2 metrics: '+family)
    # The row reserves 38/28 px for 26/18 px nominal fonts. Reject taller fonts.
    limit=(38 if size==26 else 28) if family.endswith('Menu') else size+12
    if not 0<ascent+descent<=limit:raise RuntimeError('PF2 exceeds layout height: '+family)


def font_files(root,mode='standard'):
    specs=font_specs(mode);fonts={}
    with tempfile.TemporaryDirectory(prefix='pars-grub-fonts-') as tmp:
        for filename,(family,size) in specs.items():
            paths=MONO_PATHS if filename=='terminal.pf2' else SANS_PATHS
            dest=Path(tmp)/filename
            for relative in paths:
                source=root/'usr/share/fonts/truetype'/relative
                if not source.is_file() or source.is_symlink():continue
                try:
                    dest.unlink(missing_ok=True)
                    native('grub-mkfont','--no-bitmap','-n',family,'-s',size,'-r','0x20-0x024f,0x2000-0x206f','-o',dest,source,timeout=30)
                    data=dest.read_bytes();validate_font(data,family,size)
                except (OSError,RuntimeError,ValueError,subprocess.SubprocessError):continue
                fonts[filename]=data;break
            if filename not in fonts:raise RuntimeError('No suitable local font for '+family+'; GRUB not modified.')
    return fonts


def asset_files(slug,mode):
    slug_path(slug,mode)
    folder=BASE/MODES[mode][0]/slug
    manifest=json.loads((BASE/'assets_manifest.json').read_text())
    key=MODES[mode][0]+'/'+slug+'/'
    wanted={p[len(key):]:h for p,h in manifest.items() if p.startswith(key)}
    if len(wanted)!=58 or 'theme.txt' not in wanted:raise RuntimeError('Incomplete GRUB asset manifest.')
    files={}
    for rel,h in wanted.items():
        if not re.fullmatch(r'(?:icons/)?[a-zA-Z0-9_.-]+',rel) or '..' in rel:raise RuntimeError('Unsafe asset name.')
        path=folder/rel;safe(path,'file');data=path.read_bytes()
        if digest(data)!=h:raise RuntimeError('Modified GRUB theme asset: '+rel)
        files[rel]=data
    return files


def preview_text(slug,mode):
    rel=slug_path(slug,mode);p='$prefix/themes/'+rel
    fonts=' '.join(p+'/'+x for x in FONT_NAMES)
    return f'''# Temporary Pars Motion V5 preview. No saved environment or boot entries.
if loadfont {fonts}; then
  set timeout=-1
  terminal_output console
  set gfxmode={MODES[mode][1]}
  if terminal_output gfxterm; then
    set theme={p}/theme.txt
    export theme
  else
    terminal_output console
    echo 'Graphics mode failed. Reboot to return to the original display.'
  fi
else
  echo 'Font load failed. Preview not applied.'
fi
'''.encode()


def config_path(root):return root/'boot/grub/grub.cfg'
def drop_path(root):return root/'etc/default/grub.d'/DROP


def preflight(root):
    safe(root/'boot/grub/themes/bilge','dir');safe(config_path(root),'file');safe(root/'etc/default/grub','file')
    if root==Path('/') and not Path('/sys/firmware/efi').is_dir():raise RuntimeError('This release supports the tested UEFI/Bilge layout only.')
    native('grub-script-check',config_path(root))


def stage(slug,mode,root=Path('/')):
    preflight(root);rel=slug_path(slug,mode);target=root/'boot/grub/themes'/rel
    live=config_path(root).read_bytes();defaults=(root/'etc/default/grub').read_bytes()
    files=asset_files(slug,mode);files.update(font_files(root,mode));files['preview.cfg']=preview_text(slug,mode)
    safe(target.parent,'dir',missing=True);target.parent.mkdir(exist_ok=True,mode=0o755)
    safe(target,'dir',missing=True)
    if target.exists():
        existing={p.relative_to(target).as_posix() for p in target.rglob('*') if p.is_file()}
        if existing!=set(files):raise RuntimeError('Existing managed theme differs; no overwrite.')
        for name,data in files.items():
            p=target/name;safe(p,'file')
            if p.read_bytes()!=data:raise RuntimeError('Existing managed theme differs: '+name)
        native('grub-script-check',target/'preview.cfg')
    else:
        tmp=Path(tempfile.mkdtemp(prefix='.pars-stage-',dir=target.parent))
        try:
            tmp.chmod(0o755)
            for name,data in files.items():
                p=tmp/name;p.parent.mkdir(exist_ok=True,mode=0o755);atomic(p,data)
            native('grub-script-check',tmp/'preview.cfg')
            if target.exists() or target.is_symlink():raise RuntimeError('Theme destination appeared during staging.')
            tmp.rename(target)
        finally:
            if tmp.exists():shutil.rmtree(tmp)
    if config_path(root).read_bytes()!=live or (root/'etc/default/grub').read_bytes()!=defaults:
        raise RuntimeError('GRUB configuration changed externally; stop and inspect.')
    print('Prepared',slug,mode,'with validated native-size local fonts. Existing GRUB configuration unchanged.')
    print('At the GRUB menu press c, enter this command, then Esc:')
    print('source $prefix/themes/'+rel+'/preview.cfg')
    print('Temporary preview only. Reboot returns to the current persistent theme.')
    return target


def managed_drop(slug,mode,revision=TAG):
    mark=MARK if revision==TAG else LEGACY_MARK
    return (mark+f'GRUB_THEME="/boot/grub/themes/{slug_path(slug,mode,revision)}/theme.txt"\nGRUB_GFXMODE="{MODES[mode][1]}"\n').encode()


def parse_drop(data,with_revision=False):
    for revision in (TAG,LEGACY_TAG):
        for slug in profiles():
            for mode in MODES:
                if data==managed_drop(slug,mode,revision):return (slug,mode,revision) if with_revision else (slug,mode)
    raise RuntimeError('Unrecognized GRUB drop-in; no changes made.')


def configured_state(root=Path('/')):
    path=drop_path(root)
    try:
        safe(path,'file',missing=True)
        if path.exists():return parse_drop(path.read_bytes(),with_revision=True)
    except (OSError,ValueError,RuntimeError):pass
    return None


def configured_selection(root=Path('/')):
    """V5 selection only: an older V4 remains active until explicit upgrade."""
    state=configured_state(root)
    return state[:2] if state and state[2]==TAG else None


def legacy_selection(root=Path('/')):
    state=configured_state(root)
    return state[:2] if state and state[2]==LEGACY_TAG else None


def theme_lines(text):
    return re.findall(r'(?m)^\s*set theme=([^\r\n]+)$',text)


def contains_theme(text,rel):
    # Actual grub-mkconfig output uses ($root) and a path relative to its device.
    matches=theme_lines(text)
    return len(matches)==1 and bool(re.fullmatch(r'(?:\([A-Za-z0-9$,_-]+\))?/(?:boot/)?grub/themes/'+re.escape(rel)+r'/theme\.txt', matches[0].strip(' \t"\'')))


VISUAL_PATH=re.compile(r'/(?:boot/)?grub/themes/(?:bilge|pars-motion-v[45]/[a-z0-9-]+)/(?:[A-Za-z0-9_.-]+/)*[A-Za-z0-9_.-]+')

def nonvisual(text):
    """Remove only known standalone appearance statements in visual sections.
    All boot/menu entries and unrelated shell/control lines remain byte-identical.
    """
    result=[];section=''
    for line in text.splitlines(keepends=True):
        s=line.strip()
        if s.startswith('### BEGIN /etc/grub.d/'):
            section=s.split('/')[-1].split(' ')[0]
        visual=section in ('00_header','05_debian_theme')
        if visual:
            if re.fullmatch(r'set gfxmode=[0-9x,;auto]+',s):continue
            if re.fullmatch(r'insmod (?:png|jpeg|tga)',s):continue
            if re.fullmatch(r'export theme',s):continue
            if (s.startswith('set theme=') or s.startswith('loadfont ')) and VISUAL_PATH.search(s):
                # Reject injected trailing commands, variables, pipes or semicolons.
                if re.fullmatch(r'(?:set theme=|loadfont )["\']?(?:\([A-Za-z0-9$,_-]+\))?/(?:boot/)?grub/themes/(?:bilge|pars-motion-v[45]/[a-z0-9-]+)/(?:[A-Za-z0-9_.-]+/)*[A-Za-z0-9_.-]+["\']?',s):continue
        result.append(line)
        if s.startswith('### END /etc/grub.d/'):section=''
    return ''.join(result)


def candidate(root,folder):
    path=folder/'candidate.cfg'
    native('grub-mkconfig','-o',path,timeout=180)
    safe(path,'file');native('grub-script-check',path)
    return path.read_bytes()


def validate_candidate(old,new,rel,mode=None):
    old=old.decode('utf-8');new=new.decode('utf-8')
    if not contains_theme(new,rel):raise RuntimeError('Candidate did not select the requested theme. Original cfg retained.')
    if mode is not None:
        if not re.search(r'(?m)^\s*set gfxmode='+re.escape(MODES[mode][1])+r'\s*$',new):raise RuntimeError('Requested display mode not found in candidate.')
        for filename in FONT_NAMES:
            if not any('/grub/themes/'+rel+'/'+filename in line for line in new.splitlines() if line.strip().startswith('loadfont ')):
                raise RuntimeError('Candidate did not load '+filename)
    if nonvisual(old)!=nonvisual(new):raise RuntimeError('GRUB regeneration differs beyond permitted visual settings. No live cfg changes. Inspect system configuration before retrying.')
    if not re.search(r'(?m)^\s*menuentry\s+',new):raise RuntimeError('No real boot entry in candidate.')


def write_pending(path,old,prior,desired,new=None):
    info={'old_sha256':digest(old),'new_sha256':digest(new) if new is not None else None,
          'prior':prior.decode('ascii') if prior is not None else None,
          'desired':desired.decode('ascii') if desired is not None else None}
    atomic(path,(json.dumps(info,sort_keys=True)+'\n').encode(),0o600)


def recover_pending(root):
    """Resolve a power loss/kill between the override and live cfg writes.
    Only exact known states are repaired; unrelated changes are never overwritten.
    """
    state=root/'var/lib/pars-motion-grub';journal=state/'pending.json';safe(journal,'file',missing=True)
    if not journal.exists():return
    safe(state/'grub.cfg.before-operation','file');old=(state/'grub.cfg.before-operation').read_bytes()
    info=json.loads(journal.read_text());before=info.get('old_sha256');after=info.get('new_sha256')
    if before!=digest(old):raise RuntimeError('Pending GRUB recovery checksum mismatch; no changes made.')
    prior=info.get('prior');desired=info.get('desired')
    prior=prior.encode('ascii') if isinstance(prior,str) else None;desired=desired.encode('ascii') if isinstance(desired,str) else None
    for data in (prior,desired):
        if data is not None:parse_drop(data)
    cfg=config_path(root);drop=drop_path(root);safe(cfg,'file');safe(drop,'file',missing=True)
    live=digest(cfg.read_bytes());override=drop.read_bytes() if drop.exists() else None
    if live==before and override in (prior,desired):
        if override!=prior:
            if prior is None:drop.unlink(missing_ok=True)
            else:atomic(drop,prior)
        print('Recovered interrupted pre-commit GRUB change. Existing cfg retained.')
    elif after is not None and live==after and override==desired:
        native('grub-script-check',cfg)
        print('Verified previously committed GRUB change after interruption.')
    else:
        raise RuntimeError('Unrecognized interrupted GRUB state. No automatic writes. Inspect '+str(journal))
    journal.unlink()


def change(action,slug=None,mode='standard',root=Path('/')):
    preflight(root);cfg=config_path(root);drop=drop_path(root);original=root/'etc/default/grub';before=cfg.read_bytes();defaults=original.read_bytes()
    safe(drop.parent,'dir',missing=True);safe(drop,'file',missing=True);prior=drop.read_bytes() if drop.exists() else None
    text=before.decode('utf-8');current=parse_drop(prior,with_revision=True) if prior is not None else None
    old_rel=slug_path(*current) if current else 'bilge'
    if not contains_theme(text,old_rel):raise RuntimeError('Live GRUB theme is not the expected Bilge or Pars theme. No changes made.')
    if action=='restore':
        if prior is None:print('Bilge theme already selected. No changes.');return
        desired=None;new_rel='bilge';new_mode=None
    elif action=='activate':
        # Activation itself prepares the selected theme if missing. This is
        # still an explicit authorized action; stage verifies both new and
        # previously prepared files without changing the boot configuration.
        stage(slug,mode,root)
        desired=managed_drop(slug,mode);new_rel=slug_path(slug,mode);new_mode=mode
        if prior==desired:print('Theme already selected.');return
    else:raise RuntimeError('Unknown GRUB operation.')
    if cfg.read_bytes()!=before or original.read_bytes()!=defaults or (drop.read_bytes() if drop.exists() else None)!=prior:
        raise RuntimeError('Configuration changed externally. No changes made.')
    drop.parent.mkdir(mode=0o755,exist_ok=True)
    state=root/'var/lib/pars-motion-grub';safe(state,'dir',missing=True);state.mkdir(parents=True,exist_ok=True,mode=0o700)
    journal=state/'pending.json';safe(journal,'file',missing=True)
    if journal.exists():raise RuntimeError('Pending operation requires recovery before changing GRUB.')
    # The emergency file is readable by GRUB; only created/replaced when starting from Bilge.
    emergency=root/'boot/grub/pars-motion-v4-before.cfg'
    if prior is None and action=='activate':atomic(emergency,before,0o600)
    atomic(state/'grub.cfg.before-operation',before,0o600)
    atomic(state/'drop.before-operation',prior or b'',0o600)
    oldmode=stat.S_IMODE(cfg.stat().st_mode);dropmode=stat.S_IMODE(drop.stat().st_mode) if drop.exists() else 0o644
    write_pending(journal,before,prior,desired)
    new=None
    try:
        if desired is None:drop.unlink()
        else:atomic(drop,desired,0o644)
        with tempfile.TemporaryDirectory(prefix='.pars-candidate-',dir=cfg.parent) as tmp:
            new=candidate(root,Path(tmp))
            validate_candidate(before,new,new_rel,new_mode)
        if cfg.read_bytes()!=before or original.read_bytes()!=defaults or (drop.read_bytes() if drop.exists() else None)!=desired:
            raise RuntimeError('Concurrent GRUB change detected. Live cfg was not replaced.')
        write_pending(journal,before,prior,desired,new)
        atomic(cfg,new,oldmode)
        if cfg.read_bytes()!=new:raise RuntimeError('Live configuration readback failed.')
        native('grub-script-check',cfg)
    except BaseException:
        # Only undo our own change; never overwrite a concurrent third-party edit.
        live=cfg.read_bytes()
        if new is not None and live==new and live!=before:atomic(cfg,before,oldmode)
        elif live!=before:raise RuntimeError('Live GRUB cfg changed concurrently; recovery journal retained.')
        now=drop.read_bytes() if drop.exists() else None
        if now==desired:
            if prior is None:drop.unlink(missing_ok=True)
            else:atomic(drop,prior,dropmode)
        elif now!=prior:raise RuntimeError('Drop-in changed externally; recovery journal retained.')
        journal.unlink(missing_ok=True)
        raise
    journal.unlink(missing_ok=True)
    print('Verified: all non-visual GRUB configuration lines unchanged; active theme:',new_rel)
    print('No EFI, GRUB installation, saved default, or boot entries changed. No reboot performed.')
    if action=='activate':print('Emergency prior cfg:',emergency,'(only use while its kernel entries remain valid).')


def operation(action,slug=None,mode='standard'):
    if action not in ('stage','activate','restore'):raise ValueError('Unknown GRUB action.')
    if action!='restore':slug_path(slug,mode)
    if os.geteuid()==0:raise RuntimeError('Run Pars Motion as your normal desktop user.')
    args=['sudo','-A' if os.environ.get('PARS_MOTION_GUI_AUTH')=='1' else '-v']
    if args[-1]=='-v':subprocess.run(args,check=True);args=['sudo','-n']
    return subprocess.run([*args,'--','/usr/bin/python3',str(Path(__file__).resolve()),action,*([slug,'--resolution',mode] if action!='restore' else [])],check=False).returncode


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('action',choices=('stage','activate','restore'));p.add_argument('slug',nargs='?');p.add_argument('--resolution',choices=MODES,default='standard');a=p.parse_args()
    if os.geteuid()!=0:raise RuntimeError('Administrator authorization required.')
    root=Path('/');lock=root/'var/lib/pars-motion-grub/operation.lock';safe(lock.parent,'dir',missing=True);lock.parent.mkdir(parents=True,exist_ok=True,mode=0o700);safe(lock,'file',missing=True)
    fd=os.open(lock,os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,'w') as f:
        fcntl.flock(f,fcntl.LOCK_EX)
        recover_pending(root)
        if a.action=='stage':stage(a.slug,a.resolution,root)
        else:change(a.action,a.slug,a.resolution,root)

if __name__=='__main__':
    try:main()
    except (OSError,ValueError,RuntimeError,subprocess.SubprocessError) as e:raise SystemExit('GRUB: '+str(e))
