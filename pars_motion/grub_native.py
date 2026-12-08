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
import zlib

BASE=Path(__file__).resolve().parent/'grub_preview'
_RESOLUTIONS=json.loads((BASE/'resolutions.json').read_text(encoding='utf-8'))
MODES={name:(item['folder'],item['gfx_modes']) for name,item in _RESOLUTIONS.items()}
# Exact v7-and-earlier drop-in values remain recognized for safe migration and restore.
LEGACY_GFX_MODES={
    'standard':'1024x768,800x600,640x480,auto',
    'fullhd':'2560x1600,2560x1440,2256x1504,1920x1200,1920x1080,1680x1050,1600x900,1536x864,1366x768,1280x800,1280x720,1024x768,800x600,640x480,auto',
}
# Exact V6 Azure Modern Full HD drop-in observed on the target machine.
# This predates the later V6 mode preference and is intentionally narrow:
# do not normalize or loosely parse arbitrary user/system overrides.
OBSERVED_V6_AZURE_FULLHD_GFX='1920x1080,1024x768,800x600,640x480,auto'
LEGACY_FONT_NAMES=('terminus-16.pf2','terminus-14.pf2','ashbury_tr.pf2')
FONT_NAMES=('menu.pf2','title.pf2','caption.pf2','terminal.pf2')
TAG='pars-motion-v10'
V9_TAG='pars-motion-v9'
V8_TAG='pars-motion-v8'
V7_TAG='pars-motion-v7'
V6_TAG='pars-motion-v6'
LEGACY_TAG='pars-motion-v4'
V5_TAG='pars-motion-v5'
REVISIONS=(TAG,V9_TAG,V8_TAG,V7_TAG,V6_TAG,V5_TAG,LEGACY_TAG)
DROP='99-pars-motion-theme.cfg'
MARK='# Pars Motion V10 managed visual settings only\n'
V9_MARK='# Pars Motion V9 managed visual settings only\n'
V8_MARK='# Pars Motion V8 managed visual settings only\n'
V7_MARK='# Pars Motion V7 managed visual settings only\n'
V6_MARK='# Pars Motion V6 managed visual settings only\n'
V5_MARK='# Pars Motion V5 managed visual settings only\n'
LEGACY_MARK='# Pars Motion V4 managed visual settings only\n'
SYSTEM_PATH='/usr/sbin:/usr/bin:/sbin:/bin'


def profiles():
    return json.loads((BASE/'profiles.json').read_text(encoding='utf-8'))


def slug_path(slug,mode,revision=TAG):
    if slug not in profiles() or not re.fullmatch(r'[a-z0-9-]+',slug) or mode not in MODES or revision not in REVISIONS:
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
    resolution=_RESOLUTIONS[mode]
    sizes=(resolution['menu_font'],resolution['title_font'],resolution['caption_font'],resolution['terminal_font'])
    return {filename:(f'Pars V{9 if role=="Terminal" else 6} {role}',size) for filename,role,size in zip(FONT_NAMES,('Menu','Title','Caption','Terminal'),sizes)}


REQUIRED=''.join(map(chr,range(32,127)))+'ÇĞİÖŞÜçğıöşü'
SANS_PATHS=('dejavu/DejaVuSans.ttf','liberation2/LiberationSans-Regular.ttf','liberation/LiberationSans-Regular.ttf','noto/NotoSans-Regular.ttf')
MONO_PATHS=('dejavu/DejaVuSansMono.ttf','liberation2/LiberationMono-Regular.ttf','liberation/LiberationMono-Regular.ttf')


def pad_terminal_font(data):
    """Preserve glyphs and offsets; pad fixed-size PF2 cell metrics only."""
    result=bytearray(data);pos=0;fields={}
    while pos+8<=len(data):
        tag=data[pos:pos+4];n=struct.unpack_from('>I',data,pos+4)[0];pos+=8
        if tag==b'DATA':break
        if n>len(data)-pos:raise RuntimeError('Invalid PF2 metrics')
        if tag in (b'ASCE',b'DESC',b'MAXH'):
            if n!=2 or tag in fields:raise RuntimeError('Invalid PF2 metric section')
            fields[tag]=pos
        pos+=n
    if set(fields)!={b'ASCE',b'DESC',b'MAXH'}:raise RuntimeError('Missing PF2 terminal cell metrics')
    a,d,h=(struct.unpack_from('>H',data,fields[k])[0] for k in (b'ASCE',b'DESC',b'MAXH'))
    if not (0<a<=64 and 0<d<=32 and 0<h<=96):raise RuntimeError('Invalid PF2 terminal cell')
    # The font generator already measures glyph extrema. Enlarge both sides,
    # including the maximum height used by gfxterm, without shifting bitmaps.
    a+=1;d+=8;h=max(h,a+d+8)
    if a>64 or d>32 or h>96:raise RuntimeError('Padded PF2 terminal cell exceeds safe bounds')
    for k,v in ((b'ASCE',a),(b'DESC',d),(b'MAXH',h)):struct.pack_into('>H',result,fields[k],v)
    return bytes(result)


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
    if family.endswith('Menu'):limit=38 if size==26 else 28
    elif family.endswith('Terminal'):limit=size+14
    else:limit=size+12
    if not 0<ascent+descent<=limit:raise RuntimeError('PF2 exceeds layout height: '+family)
    if family.endswith('Terminal'):
        height=struct.unpack('>H',sections.get(b'MAXH',b'\0\0'))[0]
        if descent<10 or height<ascent+descent+8:raise RuntimeError('Insufficient terminal cell height')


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
                    data=dest.read_bytes()
                    if filename=='terminal.pf2':data=pad_terminal_font(data)
                    validate_font(data,family,size)
                except (OSError,RuntimeError,ValueError,subprocess.SubprocessError):continue
                fonts[filename]=data;break
            if filename not in fonts:raise RuntimeError('No suitable local font for '+family+'; GRUB not modified.')
    return fonts


def validate_png(data,name):
    """Strict subset supported by GRUB's PNG reader, not just a file suffix."""
    if len(data)<45 or data[:8]!=b'\x89PNG\r\n\x1a\n':
        raise RuntimeError('Invalid GRUB PNG: '+name)
    pos=8;header=None;seen_idat=False
    while pos+12<=len(data):
        n,tag=struct.unpack_from('>I4s',data,pos)
        end=pos+12+n
        if end>len(data):break
        body=data[pos+8:end-4]
        if zlib.crc32(tag+body)&0xffffffff!=struct.unpack_from('>I',data,end-4)[0]:
            raise RuntimeError('GRUB PNG CRC mismatch: '+name)
        if pos==8:
            if tag!=b'IHDR' or n!=13:break
            w,h,depth,color,compression,filtering,interlace=struct.unpack('>IIBBBBB',body)
            if not (0<w<=1920 and 0<h<=1080 and depth==8 and color in (2,6) and (compression,filtering,interlace)==(0,0,0)):
                raise RuntimeError('GRUB PNG must be non-interlaced 8-bit RGB/RGBA: '+name)
            header=(w,h)
        elif tag==b'IHDR':break
        if tag==b'IDAT':seen_idat=True
        if tag==b'IEND':
            if n==0 and end==len(data) and header and seen_idat:return header
            break
        pos=end
    raise RuntimeError('Incomplete GRUB PNG: '+name)


def validate_theme(data,mode,files):
    """Validate the exact static syntax subset emitted by our generator.

    GRUB's global properties require quoted values, even numeric values;
    component properties use a different grammar. grub-script-check cannot
    parse theme.txt. Reject a broken theme before it ever reaches /boot.
    """
    custom_reference = b'exact user reference composition:' in data
    global_keys={'title-text','desktop-image','desktop-image-scale-method','desktop-color',
                 'message-color','message-bg-color','message-font','terminal-font','terminal-box',
                 'terminal-left','terminal-top','terminal-width','terminal-height','terminal-border'}
    component_keys={
        'label':{'left','top','width','height','align','text','font','color'},
        'progress_bar':{'id','left','top','width','height','fg_color','bg_color','border_color'},
        'boot_menu':{'left','top','width','height','item_font','selected_item_font','item_color',
                     'selected_item_color','icon_width','icon_height','item_icon_space','item_height',
                     'item_padding','item_spacing','menu_pixmap_style','item_pixmap_style',
                     'selected_item_pixmap_style','scrollbar','scrollbar_width','scrollbar_slice',
                     'scrollbar_left_pad','scrollbar_right_pad','scrollbar_top_pad','scrollbar_bottom_pad',
                     'scrollbar_frame','scrollbar_thumb'}}
    globals_={};blocks=[];kind=None;props={}
    for number,line in enumerate(data.decode('utf-8').splitlines(),1):
        line=line.strip()
        if not line or line.startswith('#'):continue
        if kind is None:
            m=re.fullmatch(r'\+ (label|boot_menu|progress_bar) \{',line)
            if m:kind=m[1];props={};continue
            m=re.fullmatch(r'([a-z-]+):\s*"([^"\\]*)"',line)
            if not m or m[1] not in global_keys or m[1] in globals_:
                raise RuntimeError(f'Invalid quoted GRUB global property at theme.txt:{number}')
            globals_[m[1]]=m[2]
        elif line=='}':
            if set(props)!=component_keys[kind]:raise RuntimeError('Incomplete GRUB component: '+kind)
            blocks.append((kind,props));kind=None
        else:
            m=re.fullmatch(r'([a-z_]+)\s*=\s*("[^"\\]*"|[0-9]+%?|true|false)',line)
            if not m or m[1] not in component_keys[kind] or m[1] in props:
                raise RuntimeError(f'Invalid GRUB component property at theme.txt:{number}')
            props[m[1]]=m[2].strip('"')
    expected_blocks = ['boot_menu','progress_bar'] if custom_reference else ['label','label','boot_menu','progress_bar','label']
    if kind is not None or set(globals_)!=global_keys or [k for k,_ in blocks]!=expected_blocks:
        raise RuntimeError('Unexpected GRUB theme structure.')
    bars=[props for name,props in blocks if name=='progress_bar']
    if len(bars)!=1 or bars[0].get('id')!='__timeout__' or bars[0].get('left')!='31%' or bars[0].get('top')!='76%' or bars[0].get('width')!='38%' or bars[0].get('height')!='12':
        raise RuntimeError('GRUB timeout progress bar is missing or misplaced.')
    terminal_geometry=(globals_['terminal-left'],globals_['terminal-top'],globals_['terminal-width'],globals_['terminal-height'],globals_['terminal-border'])
    expected_terminal=('6%','6%','88%','88%','24')
    if terminal_geometry!=expected_terminal:
        raise RuntimeError('Unexpected GRUB diagnostic terminal geometry.')
    if globals_.get('terminal-box')!='terminal_*.png':
        raise RuntimeError('Every GRUB theme requires a matching diagnostic terminal texture.')
    if globals_['desktop-image']!='background.png' or globals_['desktop-image-scale-method']!='crop':raise RuntimeError('Invalid GRUB background.')
    names={f'{family} Regular {size}' for family,size in font_specs(mode).values()}
    for key,value in [*globals_.items(),*(item for _,p in blocks for item in p.items())]:
        if 'font' in key and value not in names:raise RuntimeError('Unknown GRUB font: '+value)
        if value.endswith('.png'):
            paths=[value.replace('*',s) for s in ('nw','n','ne','w','c','e','sw','s','se')] if '*' in value else [value]
            if any(p not in files for p in paths):raise RuntimeError('Missing GRUB texture: '+value)


def asset_files(slug,mode):
    slug_path(slug,mode)
    folder=BASE/MODES[mode][0]/slug
    manifest=json.loads((BASE/'assets_manifest.json').read_text())
    key=MODES[mode][0]+'/'+slug+'/'
    wanted={p[len(key):]:h for p,h in manifest.items() if p.startswith(key)}
    expected_count=68 if slug in ('pars-motion','pars-motion-secure') else 67
    if len(wanted)!=expected_count or 'theme.txt' not in wanted:raise RuntimeError('Incomplete GRUB asset manifest.')
    files={}
    for rel,h in wanted.items():
        if not re.fullmatch(r'(?:icons/)?[a-zA-Z0-9_.-]+',rel) or '..' in rel:raise RuntimeError('Unsafe asset name.')
        path=folder/rel;safe(path,'file');data=path.read_bytes()
        if digest(data)!=h:raise RuntimeError('Modified GRUB theme asset: '+rel)
        if rel.endswith('.png'):
            size=validate_png(data,rel)
            if rel in ('background.png','terminal-background.png') and size!=((1920,1080) if mode=='fullhd' else (1024,768)):
                raise RuntimeError('GRUB background has wrong native resolution.')
        files[rel]=data
    validate_theme(files['theme.txt'],mode,files)
    return files


def preview_text(slug,mode,terminal_background=True):
    rel=slug_path(slug,mode);p='$prefix/themes/'+rel
    fonts=' '.join(p+'/'+x for x in FONT_NAMES)
    normal,highlight=terminal_colors(slug)
    colors=f'  set color_normal={normal}\n  set color_highlight={highlight}\n'
    reference_terminal=terminal_background and slug in ('pars-motion','pars-motion-secure')
    wallpaper='terminal-background.png' if reference_terminal else 'background.png'
    if reference_terminal:
        wallpaper_lines=f'    set theme={p}/theme.txt\\n    export theme\\n    background_image "{p}/{wallpaper}"\\n'
    else:
        wallpaper_lines=f'    background_image "{p}/{wallpaper}"\\n    set theme={p}/theme.txt\\n    export theme\\n'
    return f'''# Temporary Pars Motion V10 preview. No saved environment or boot entries.
if loadfont {fonts}; then
  set timeout=-1
  terminal_output console
  set gfxmode={MODES[mode][1]}
  set gfxterm_font="Pars V9 Terminal Regular {font_specs(mode)['terminal.pf2'][1]}"
  if terminal_output gfxterm; then
    insmod gfxmenu
    insmod png
{colors}{wallpaper_lines}  else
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
        if existing==set(files):
            for name,data in files.items():
                p=target/name;safe(p,'file')
                if p.read_bytes()!=data:raise RuntimeError('Existing managed theme differs: '+name)
        elif slug in ('pars-motion','pars-motion-secure') and existing==set(files)-{'terminal-background.png'}:
            # Narrow in-place migration from the exact v0.1.111 staged reference theme.
            for name in existing:
                p=target/name;safe(p,'file')
                expected=preview_text(slug,mode,terminal_background=False) if name=='preview.cfg' else files[name]
                if p.read_bytes()!=expected:raise RuntimeError('Existing managed theme differs: '+name)
            atomic(target/'terminal-background.png',files['terminal-background.png'])
            atomic(target/'preview.cfg',files['preview.cfg'])
        else:
            raise RuntimeError('Existing managed theme differs; no overwrite.')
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
    mark={TAG:MARK,V9_TAG:V9_MARK,V8_TAG:V8_MARK,V7_TAG:V7_MARK,V6_TAG:V6_MARK,V5_TAG:V5_MARK,LEGACY_TAG:LEGACY_MARK}[revision]
    rel=slug_path(slug,mode,revision)
    gfx_modes=MODES[mode][1] if revision in (TAG,V9_TAG,V8_TAG) else LEGACY_GFX_MODES[mode]
    text=mark+f'GRUB_THEME="/boot/grub/themes/{rel}/theme.txt"\nGRUB_GFXMODE="{gfx_modes}"\n'
    # 05_debian_theme can independently load an old system PNG even when a
    # theme is active. Give it the same, verified 8-bit RGB background.
    if revision in (TAG,V9_TAG,V8_TAG,V7_TAG,V6_TAG):text+=f'GRUB_BACKGROUND="/boot/grub/themes/{rel}/background.png"\n'
    if revision in (TAG,V9_TAG):
        normal,highlight=terminal_colors(slug)
        text+=f'GRUB_COLOR_NORMAL="{normal}"\nGRUB_COLOR_HIGHLIGHT="{highlight}"\n'
    return text.encode()


def legacy_v9_drop(slug,mode):
    """Exact v0.1.109 managed drop-in, accepted only for safe in-place upgrade."""
    rel=slug_path(slug,mode,V9_TAG)
    text=V9_MARK+f'GRUB_THEME="/boot/grub/themes/{rel}/theme.txt"\nGRUB_GFXMODE="{MODES[mode][1]}"\n'
    text+=f'GRUB_BACKGROUND="/boot/grub/themes/{rel}/background.png"\n'
    if slug in ('pars-motion','pars-motion-secure'):
        text+='GRUB_COLOR_NORMAL="white/blue"\nGRUB_COLOR_HIGHLIGHT="white/light-blue"\n'
    return text.encode()


def parse_drop(data,with_revision=False):
    for revision in REVISIONS:
        for slug in profiles():
            for mode in MODES:
                if data==managed_drop(slug,mode,revision):return (slug,mode,revision) if with_revision else (slug,mode)
    # Exact v0.1.109 V9 settings are recognized so the terminal palette can be
    # migrated without losing the currently selected theme or its backup chain.
    for slug in profiles():
        for mode in MODES:
            if data==legacy_v9_drop(slug,mode):
                return (slug,mode,V9_TAG) if with_revision else (slug,mode)
    # One byte-exact migration exception for the V6 Azure Modern Full HD
    # configuration captured from the target. Every line, path and marker
    # must match; no general relaxation of the managed-drop safety check.
    slug,mode='azure-modern','fullhd'
    rel=slug_path(slug,mode,V6_TAG)
    observed=(V6_MARK+
        f'GRUB_THEME=\"/boot/grub/themes/{rel}/theme.txt\"\n'+
        f'GRUB_GFXMODE=\"{OBSERVED_V6_AZURE_FULLHD_GFX}\"\n'+
        f'GRUB_BACKGROUND=\"/boot/grub/themes/{rel}/background.png\"\n').encode()
    if data==observed:return (slug,mode,V6_TAG) if with_revision else (slug,mode)
    raise RuntimeError('Unrecognized GRUB drop-in; no changes made.')


def configured_state(root=Path('/')):
    path=drop_path(root)
    try:
        safe(path,'file',missing=True)
        if path.exists():return parse_drop(path.read_bytes(),with_revision=True)
    except (OSError,ValueError,RuntimeError):pass
    return None


def configured_selection(root=Path('/')):
    """V10 selection only; previous revisions need explicit upgrade."""
    state=configured_state(root)
    return state[:2] if state and state[2]==TAG else None


def legacy_selection(root=Path('/')):
    state=configured_state(root)
    return state[:2] if state and state[2] in (LEGACY_TAG,V5_TAG,V6_TAG,V7_TAG,V8_TAG,V9_TAG) else None


def theme_lines(text):
    return re.findall(r'(?m)^\s*set theme=([^\r\n]+)$',text)


def contains_theme(text,rel):
    # Actual grub-mkconfig output uses ($root) and a path relative to its device.
    matches=theme_lines(text)
    return len(matches)==1 and bool(re.fullmatch(r'(?:\([A-Za-z0-9$,_-]+\))?/(?:boot/)?grub/themes/'+re.escape(rel)+r'/theme\.txt', matches[0].strip(' \t"\'')))


VISUAL_PATH=re.compile(r'/(?:boot/)?grub/themes/(?:bilge|pars-motion-v(?:4|5|6|7|8|9|10)/[a-z0-9-]+)/(?:[A-Za-z0-9_.-]+/)*[A-Za-z0-9_.-]+')
BACKGROUND_PATH=r'(?:\([A-Za-z0-9$,_-]+\))?/[A-Za-z0-9_./+-]+\.(?i:png|jpe?g|tga)'
BACKGROUND_ARG=rf'(?:"{BACKGROUND_PATH}"|\'{BACKGROUND_PATH}\'|{BACKGROUND_PATH})'
BACKGROUND_IF=re.compile(rf'if background_image (?:-m (?:stretch|normal) )?({BACKGROUND_ARG}); then')
BACKGROUND_COMMAND=re.compile(rf'background_image (?:-m (?:stretch|normal) )?({BACKGROUND_ARG})')
VISUAL_COLOR=re.compile(r'set (?:menu_)?color_(?:normal|highlight)=[A-Za-z-]+/[A-Za-z-]+')


TERMINAL_PALETTES={
    'ice-glass':('dark-gray/black','black/light-gray'),
    'azure-modern':('white/black','white/light-blue'),
    'pars-glass':('white/black','black/cyan'),
    'oled-black':('white/black','white/dark-gray'),
    'forest-mist':('white/black','white/green'),
    'violet-haze':('white/black','white/magenta'),
    'amber-dawn':('white/black','black/yellow'),
    'ember-night':('white/black','white/red'),
    'lunar-shore':('white/black','white/blue'),
    'crystal-blue':('white/black','white/light-blue'),
    'pars-motion':('white/black','white/light-blue'),
    'pars-motion-secure':('white/black','white/light-blue'),
}


def terminal_colors(slug):
    """Theme-specific text colors; black terminal backgrounds are transparent in gfxterm."""
    try:return TERMINAL_PALETTES[slug]
    except KeyError:raise RuntimeError('Unknown GRUB terminal palette: '+str(slug))


LEGACY_TERMINAL_COLOR_SCRIPT=b'''#!/bin/sh\n# Pars Motion managed visual-only terminal colors. Inert unless a reference theme is selected.\nset -eu\ndrop=/etc/default/grub.d/99-pars-motion-theme.cfg\n[ -r \"$drop\" ] || exit 0\ngrep -Fqx 'GRUB_COLOR_NORMAL=\"white/blue\"' \"$drop\" || exit 0\ngrep -Fqx 'GRUB_COLOR_HIGHLIGHT=\"white/light-blue\"' \"$drop\" || exit 0\ngrep -Eq '^GRUB_THEME=\"/boot/grub/themes/pars-motion-v(9|10)/pars-motion(-secure)?-(standard|fullhd)/theme.txt\"$' \"$drop\" || exit 0\nprintf '%s\\n' 'set color_normal=white/blue' 'set color_highlight=white/light-blue'\n'''

PREVIOUS_TERMINAL_COLOR_SCRIPT=b'''#!/bin/sh\n# Pars Motion managed visual-only terminal colors for all V9 themes.\nset -eu\ndrop=/etc/default/grub.d/99-pars-motion-theme.cfg\n[ -r \"$drop\" ] || exit 0\ntheme=$(sed -n 's#^GRUB_THEME=\"/boot/grub/themes/pars-motion-v9/\\([a-z0-9-]*\\)-\\(standard\\|fullhd\\)/theme.txt\"$#\\1#p' \"$drop\")\ncase \"$theme\" in\n  ice-glass) normal=dark-gray/black; highlight=black/light-gray ;;\n  azure-modern|crystal-blue|pars-motion|pars-motion-secure) normal=white/black; highlight=white/light-blue ;;\n  pars-glass) normal=white/black; highlight=black/cyan ;;\n  oled-black) normal=white/black; highlight=white/dark-gray ;;\n  forest-mist) normal=white/black; highlight=white/green ;;\n  violet-haze) normal=white/black; highlight=white/magenta ;;\n  amber-dawn) normal=white/black; highlight=black/yellow ;;\n  ember-night) normal=white/black; highlight=white/red ;;\n  lunar-shore) normal=white/black; highlight=white/blue ;;\n  *) exit 0 ;;\nesac\ngrep -Fqx \"GRUB_COLOR_NORMAL=\\\"$normal\\\"\" \"$drop\" || exit 0\ngrep -Fqx \"GRUB_COLOR_HIGHLIGHT=\\\"$highlight\\\"\" \"$drop\" || exit 0\nprintf '%s\\n' \"set color_normal=$normal\" \"set color_highlight=$highlight\"\n'''


# Exact V9-only helper installed by the 0.1.138-era theme collection. It is accepted only byte-for-byte for migration; edited helpers remain refused.
V9_TEXTLESS_TERMINAL_COLOR_SCRIPT=b'#!/bin/sh\n# Pars Motion managed terminal colors and text-free terminal wallpapers.\nset -eu\ndrop=/etc/default/grub.d/99-pars-motion-theme.cfg\n[ -r "$drop" ] || exit 0\nselection=$(sed -n \'s#^GRUB_THEME="/boot/grub/themes/pars-motion-v9/\\([a-z0-9-]*\\)-\\(standard\\|fullhd\\)/theme.txt"$#\\1 \\2#p\' "$drop")\n[ -n "$selection" ] || exit 0\nset -- $selection\ntheme=$1\nmode=$2\ncase "$theme" in\n  ice-glass) normal=dark-gray/black; highlight=black/light-gray ;;\n  azure-modern|crystal-blue|pars-motion|pars-motion-secure) normal=white/black; highlight=white/light-blue ;;\n  pars-glass) normal=white/black; highlight=black/cyan ;;\n  oled-black) normal=white/black; highlight=white/dark-gray ;;\n  forest-mist) normal=white/black; highlight=white/green ;;\n  violet-haze) normal=white/black; highlight=white/magenta ;;\n  amber-dawn) normal=white/black; highlight=black/yellow ;;\n  ember-night) normal=white/black; highlight=white/red ;;\n  lunar-shore) normal=white/black; highlight=white/blue ;;\n  *) exit 0 ;;\nesac\ngrep -Fqx "GRUB_COLOR_NORMAL=\\"$normal\\"" "$drop" || exit 0\ngrep -Fqx "GRUB_COLOR_HIGHLIGHT=\\"$highlight\\"" "$drop" || exit 0\nif [ "$theme" = pars-motion ] || [ "$theme" = pars-motion-secure ]; then\n  printf \'%s\\n\' \'insmod png\' "background_image (\\$root)/boot/grub/themes/pars-motion-v9/$theme-$mode/terminal-background.png"\nfi\nprintf \'%s\\n\' "set color_normal=$normal" "set color_highlight=$highlight"\n'

TERMINAL_COLOR_SCRIPT=b'''#!/bin/sh
# Pars Motion managed terminal colors and text-free terminal wallpapers.
set -eu
drop=/etc/default/grub.d/99-pars-motion-theme.cfg
[ -r "$drop" ] || exit 0
theme_line=$(grep -E 'GRUB_THEME="/boot/grub/themes/pars-motion-v(9|10)/' "$drop" || exit 0)
prefix='GRUB_THEME="/boot/grub/themes/'
case "$theme_line" in
  'GRUB_THEME="/boot/grub/themes/pars-motion-v9/'*'/theme.txt"'|'GRUB_THEME="/boot/grub/themes/pars-motion-v10/'*'/theme.txt"') ;;
  *) exit 0 ;;
esac
selection=${theme_line#"$prefix"}
revision=${selection%%/*}
case "$revision" in pars-motion-v9|pars-motion-v10) ;; *) exit 0 ;; esac
selection=${selection#*/}
suffix='/theme.txt"'
selection=${selection%"$suffix"}
case "$selection" in
  *-standard) theme=${selection%-standard}; mode=standard ;;
  *-fullhd) theme=${selection%-fullhd}; mode=fullhd ;;
  *) exit 0 ;;
esac
case "$theme" in
  ice-glass) normal=dark-gray/black; highlight=black/light-gray ;;
  azure-modern|crystal-blue|pars-motion|pars-motion-secure) normal=white/black; highlight=white/light-blue ;;
  pars-glass) normal=white/black; highlight=black/cyan ;;
  oled-black) normal=white/black; highlight=white/dark-gray ;;
  forest-mist) normal=white/black; highlight=white/green ;;
  violet-haze) normal=white/black; highlight=white/magenta ;;
  amber-dawn) normal=white/black; highlight=black/yellow ;;
  ember-night) normal=white/black; highlight=white/red ;;
  lunar-shore) normal=white/black; highlight=white/blue ;;
  *) exit 0 ;;
esac
grep -Fqx "GRUB_COLOR_NORMAL=\\"$normal\\"" "$drop" || exit 0
grep -Fqx "GRUB_COLOR_HIGHLIGHT=\\"$highlight\\"" "$drop" || exit 0
if [ "$theme" = pars-motion ] || [ "$theme" = pars-motion-secure ]; then
  printf '%s\\n' 'insmod png' "background_image (\\$root)/boot/grub/themes/$revision/$theme-$mode/terminal-background.png"
fi
printf '%s\\n' "set color_normal=$normal" "set color_highlight=$highlight"
'''


def ensure_terminal_color_script(root):
    """Install one exact, inert-unless-selected GRUB visual helper."""
    path=root/'etc/grub.d/06_pars_motion_terminal_colors'
    safe(path.parent,'dir')
    safe(path,'file',missing=True)
    if path.exists():
        existing=path.read_bytes()
        if not (stat.S_IMODE(path.stat().st_mode)&0o111):
            raise RuntimeError('Unrecognized Pars Motion terminal helper; no changes made.')
        if existing==TERMINAL_COLOR_SCRIPT:return
        if existing in (PREVIOUS_TERMINAL_COLOR_SCRIPT,LEGACY_TERMINAL_COLOR_SCRIPT,V9_TEXTLESS_TERMINAL_COLOR_SCRIPT):
            atomic(path,TERMINAL_COLOR_SCRIPT,0o755)
            return path
        raise RuntimeError('Unrecognized Pars Motion terminal helper; no changes made.')
    atomic(path,TERMINAL_COLOR_SCRIPT,0o755)
    return path

def nonvisual(text):
    """Remove only known standalone appearance statements in visual sections.
    All boot/menu entries and unrelated shell/control lines remain byte-identical.
    """
    result=[];section='';lines=text.splitlines(keepends=True);i=0
    while i<len(lines):
        line=lines[i];i+=1
        s=line.strip()
        if s.startswith('### BEGIN /etc/grub.d/'):
            section=s.split('/')[-1].split(' ')[0]
        visual=section in ('00_header','05_debian_theme','06_pars_motion_terminal_colors')
        if section=='06_pars_motion_terminal_colors' and (s.startswith('### BEGIN /etc/grub.d/') or s.startswith('### END /etc/grub.d/')):
            if s.startswith('### END /etc/grub.d/'):section=''
            continue
        if visual:
            if section=='05_debian_theme' and BACKGROUND_IF.fullmatch(s):
                # Only an exact, non-nested background conditional with purely
                # visual assignments is equivalent to the fallback colors.
                j=i;seen_else=False
                while j<len(lines):
                    part=lines[j].strip()
                    if part=='fi':
                        i=j+1;break
                    if part=='else' and not seen_else:seen_else=True
                    elif part!='true' and not VISUAL_COLOR.fullmatch(part):break
                    j+=1
                if i==j+1:continue
            if section=='05_debian_theme' and VISUAL_COLOR.fullmatch(s):continue
            if section=='06_pars_motion_terminal_colors' and VISUAL_COLOR.fullmatch(s):continue
            if BACKGROUND_COMMAND.fullmatch(s):continue
            if re.fullmatch(r'set gfxmode=[0-9x,;auto]+',s):continue
            if re.fullmatch(r'insmod (?:png|jpeg|tga)',s):continue
            if re.fullmatch(r'export theme',s):continue
            if (s.startswith('set theme=') or s.startswith('loadfont ')) and VISUAL_PATH.search(s):
                # Reject injected trailing commands, variables, pipes or semicolons.
                if re.fullmatch(r'(?:set theme=|loadfont )["\']?(?:\([A-Za-z0-9$,_-]+\))?/(?:boot/)?grub/themes/(?:bilge|pars-motion-v(?:4|5|6|7|8|9|10)/[a-z0-9-]+)/(?:[A-Za-z0-9_.-]+/)*[A-Za-z0-9_.-]+["\']?',s):continue
        result.append(line)
        if s.startswith('### END /etc/grub.d/'):section=''
    return ''.join(result)


def candidate(root,folder):
    path=folder/'candidate.cfg'
    native('grub-mkconfig','-o',path,timeout=180)
    safe(path,'file');native('grub-script-check',path)
    return path.read_bytes()


def validate_candidate(old,new,rel,mode=None,colors=None):
    old=old.decode('utf-8');new=new.decode('utf-8')
    if not contains_theme(new,rel):raise RuntimeError('Candidate did not select the requested theme. Original cfg retained.')
    if mode is not None:
        if not re.search(r'(?m)^\s*set gfxmode='+re.escape(MODES[mode][1])+r'\s*$',new):raise RuntimeError('Requested display mode not found in candidate.')
        for filename in FONT_NAMES:
            if not any('/grub/themes/'+rel+'/'+filename in line for line in new.splitlines() if line.strip().startswith('loadfont ')):
                raise RuntimeError('Candidate did not load '+filename)
        # Reference themes must switch gfxterm to their text-free wallpaper;
        # their main-menu background remains the original branded artwork.
        match=re.fullmatch(r'pars-motion-v(?:9|10)/(pars-motion(?:-secure)?)-(standard|fullhd)',rel)
        if match:
            theme_slug,theme_mode=match.groups()
            expected=f'background_image ($root)/boot/grub/themes/{rel}/terminal-background.png'
            if expected not in new:
                raise RuntimeError('Candidate is missing the text-free terminal wallpaper; original cfg retained.')
        # The secondary GRUB terminal wallpaper must not refer to an old
        # indexed PNG. Do not accept unknown background commands in headers.
        section=''
        for line in new.splitlines():
            s=line.strip()
            if s.startswith('### BEGIN /etc/grub.d/'):section=s.split('/')[-1].split(' ')[0]
            if s.startswith('### END /etc/grub.d/'):section=''
            if section in ('00_header','05_debian_theme') and re.match(r'^(?:if\s+)?background_image\b',s):
                m=BACKGROUND_IF.fullmatch(s) or BACKGROUND_COMMAND.fullmatch(s)
                if not m or not re.fullmatch(r'(?:\([A-Za-z0-9$,_-]+\))?/(?:boot/)?grub/themes/'+re.escape(rel)+r'/background\.png',m[1].strip('\"\'')):
                    raise RuntimeError('Unexpected secondary GRUB background; original cfg retained.')
    if colors is not None:
        normal,highlight=colors
        section='';seen=set()
        for line in new.splitlines():
            s=line.strip()
            if s.startswith('### BEGIN /etc/grub.d/'):section=s.split('/')[-1].split(' ')[0]
            if section=='06_pars_motion_terminal_colors':
                if s==f'set color_normal={normal}':seen.add('normal')
                if s==f'set color_highlight={highlight}':seen.add('highlight')
            if s.startswith('### END /etc/grub.d/'):section=''
        if seen!={'normal','highlight'}:
            raise RuntimeError('Candidate is missing the managed Pars Motion terminal colors.')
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
        colors=terminal_colors(slug)
        if prior==desired:print('Theme already selected.');return
    else:raise RuntimeError('Unknown GRUB operation.')
    if action=='restore':colors=None
    if cfg.read_bytes()!=before or original.read_bytes()!=defaults or (drop.read_bytes() if drop.exists() else None)!=prior:
        raise RuntimeError('Configuration changed externally. No changes made.')
    if colors is not None:ensure_terminal_color_script(root)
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
            validate_candidate(before,new,new_rel,new_mode,colors)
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
