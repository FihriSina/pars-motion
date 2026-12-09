"""Guarded, opt-in Plymouth spinner for the running Debian/Pardus GRUB kernel.

Use the distribution's installed native spinner (including its password/error UI).
Build an initramfs in a private mount namespace with a temporary config, never
run update-grub or replace an initrd until the candidate and backup are verified.
No daemon is started in the desktop session. No package is installed here.
"""
from __future__ import annotations
import argparse
import configparser
from contextlib import contextmanager
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import stat
import subprocess
import sys
import tempfile

# The privileged helper intentionally executes this file directly with
# ``python3 -I``. In that mode there is no package context, so resolve the
# installed package root explicitly before importing the shared frame count.
if __package__:
    from .boot_artwork import FRAME_COUNT as PROGRESS_FRAME_COUNT
else:
    package_root = str(Path(__file__).resolve().parent.parent)
    if package_root not in sys.path:
        sys.path.insert(0, package_root)
    from pars_motion.boot_artwork import FRAME_COUNT as PROGRESS_FRAME_COUNT

SYSTEM_PATH='/usr/sbin:/usr/bin:/sbin:/bin'
CONF='etc/plymouth/plymouthd.conf'
THEME='usr/share/plymouth/themes/spinner'
GRUB='boot/grub/grub.cfg'
STATE='boot/.pars-motion-plymouth'
TOOLS=('mkinitramfs','lsinitramfs','unmkinitramfs','unshare','mount','plymouth-set-default-theme')
KERNEL_RE=r'[A-Za-z0-9][A-Za-z0-9_.+~-]{0,159}'


def safe(p, kind='file', missing=False):
    for part in (*reversed(p.parents),p):
        if part.is_symlink():raise RuntimeError('Unsafe symbolic link: '+str(part))
    if not p.exists():
        if missing:return
        raise RuntimeError('Missing path: '+str(p))
    if (kind=='file' and not p.is_file()) or (kind=='dir' and not p.is_dir()):
        raise RuntimeError('Unexpected path type: '+str(p))


def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest() if hasattr(hashlib,'file_digest') else _sha(f)


def _sha(f):
    h=hashlib.sha256()
    for chunk in iter(lambda:f.read(1024*1024),b''):h.update(chunk)
    return h.hexdigest()


def sync_dir(p):
    fd=os.open(p,os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)


def write_atomic(p,content,mode):
    safe(p.parent,'dir');safe(p,missing=True)
    fd,name=tempfile.mkstemp(prefix='.pars-',dir=p.parent)
    try:
        with os.fdopen(fd,'wb') as f:
            os.fchmod(f.fileno(),mode);f.write(content);f.flush();os.fsync(f.fileno())
        os.replace(name,p);sync_dir(p.parent)
    finally:Path(name).unlink(missing_ok=True)


def copy_atomic(src,dest,mode):
    safe(src);safe(dest.parent,'dir');safe(dest,missing=True)
    fd,name=tempfile.mkstemp(prefix='.pars-',dir=dest.parent)
    try:
        with src.open('rb') as f,os.fdopen(fd,'wb') as out:
            os.fchmod(out.fileno(),mode);shutil.copyfileobj(f,out,1024*1024);out.flush();os.fsync(out.fileno())
        if sha(Path(name))!=sha(src):raise RuntimeError('Backup copy checksum mismatch.')
        os.replace(name,dest);sync_dir(dest.parent)
    finally:Path(name).unlink(missing_ok=True)


def native(name,*args,capture=False,timeout=1200):
    exe=shutil.which(name,path=SYSTEM_PATH)
    if not exe:raise RuntimeError('Missing system command: '+name)
    return subprocess.run([exe,*map(str,args)],check=True,timeout=timeout,
        env={'PATH':SYSTEM_PATH,'LANG':'C.UTF-8','LC_ALL':'C.UTF-8','HOME':'/root'},
        stdin=subprocess.DEVNULL,stdout=subprocess.PIPE if capture else None,text=True).stdout


def parser_conf(data):
    p=configparser.ConfigParser(interpolation=None,strict=True)
    p.optionxform=str
    p.read_string(data.decode('utf-8'))
    return p


def theme_value(data):
    return parser_conf(data).get('Daemon','Theme',fallback='')


def spinner_config(data,theme='spinner'):
    """Change only [Daemon] Theme and ShowDelay; preserve unrelated config/comments."""
    if theme not in ('spinner','pars-progress') and not re.fullmatch(r'pars-progress-[0-9a-f]{12}',theme):raise RuntimeError('Unsupported Plymouth theme')
    before=parser_conf(data)
    lines=data.decode('utf-8').splitlines(keepends=True)
    section='';insert=None;out=[]
    for line in lines:
        m=re.match(r'^\s*\[([^]]+)\]\s*(?:[#;].*)?$',line.rstrip('\r\n'))
        if m:
            section=m.group(1)
            out.append(line)
            if section=='Daemon':insert=len(out)
        elif section=='Daemon' and re.match(r'^\s*(Theme|ShowDelay)\s*=',line):
            continue
        else:out.append(line)
    if insert is None:
        if out and not out[-1].endswith('\n'):out[-1]+='\n'
        out.extend(['\n[Daemon]\n',f'Theme={theme}\n','ShowDelay=0\n'])
    else:
        if not out[insert-1].endswith('\n'):out[insert-1]+='\n'
        out[insert:insert]=[f'Theme={theme}\n','ShowDelay=0\n']
    result=''.join(out).encode('utf-8');after=parser_conf(result)
    def unrelated(p):return {s:{k:v for k,v in p.items(s,raw=True) if s!='Daemon' or k not in ('Theme','ShowDelay')} for s in p.sections() if s!='Daemon' or any(k not in ('Theme','ShowDelay') for k in p[s])}
    if unrelated(before)!=unrelated(after) or theme_value(result)!=theme:raise RuntimeError('Unexpected Plymouth configuration change.')
    return result


def running_kernel():return os.uname().release


def kernel_path(root,kernel):
    if not re.fullmatch(KERNEL_RE,kernel) or '..' in kernel:raise RuntimeError('Invalid kernel version.')
    return root/'boot'/('vmlinuz-'+kernel),root/'boot'/('initrd.img-'+kernel)


def boot_entries(text):
    """Read only conventional GRUB linux/initrd pairs, never execute GRUB code."""
    result=[];current=None
    for line in text.splitlines():
        line=line.strip()
        if re.match(r'^(menuentry|submenu)\s',line):current=None
        if re.match(r'^(linux|linuxefi|initrd|initrdefi)\s',line):
            try:tokens=shlex.split(line,comments=False)
            except ValueError:continue
            if len(tokens)<2:continue
            if tokens[0] in ('linux','linuxefi'):
                name=tokens[1].rsplit('/',1)[-1]
                current=(name[8:],tokens[2:]) if name.startswith('vmlinuz-') else None
            elif current:
                kernel,args=current
                if any(t.rsplit('/',1)[-1]=='initrd.img-'+kernel for t in tokens[1:]):result.append((kernel,args))
                current=None
    return result


def plugin_path(root):
    choices=list((root/'usr/lib').glob('*/plymouth/two-step.so'))+[root/'usr/lib/plymouth/two-step.so']
    for p in choices:
        if p.is_file() and not p.is_symlink():return p
    raise RuntimeError('Native Plymouth two-step plugin missing; install the distribution plymouth-themes package first.')


def spinner_descriptor(root):
    p=root/THEME/'spinner.plymouth';safe(p)
    spec=parser_conf(p.read_bytes())
    if spec.get('Plymouth Theme','ModuleName',fallback='')!='two-step':raise RuntimeError('Unsupported spinner plugin (expected native two-step).')
    plugin=plugin_path(root)
    # Expect distribution assets in the installed theme, never fabricate them.
    frames=[x for x in (root/THEME).glob('*.png') if x.is_file() and not x.is_symlink() and re.search(r'(?:throbber|animation)-?\d+\.png$',x.name)]
    if len(frames)<2:raise RuntimeError('Native spinner animation frames missing; install plymouth-themes.')
    # Keep password, caps-lock and keyboard artwork from the native theme too.
    for name in ('bullet.png','entry.png','lock.png'):
        safe(root/THEME/name)
    assets=[x for x in (root/THEME).glob('*.png') if x.is_file() and not x.is_symlink()]
    return p,plugin,assets


def status(root=Path('/'),kernel=None):
    """Read-only cheap GUI/CLI status. No initrd scans or subprocesses."""
    kernel=kernel or running_kernel();missing=[name for name in TOOLS if not shutil.which(name,path=SYSTEM_PATH)]
    info={'kernel':kernel,'theme':None,'ready':False,'reason':'','splash':False,'compatibility_running':False}
    try:
        data=(root/'proc/cmdline').read_text().split()
        info['compatibility_running']='plymouth.ignore-udev' in data
        info['splash']='splash' in data and not any(x in data for x in ('noplymouth','plymouth.enable=0','rd.plymouth=0','nomodeset'))
        if (root/CONF).is_file():info['theme']=theme_value((root/CONF).read_bytes()) or None
        if not info['theme']:
            p=root/'usr/share/plymouth/plymouthd.defaults'
            if p.is_file():info['theme']=theme_value(p.read_bytes()) or None
        if missing:raise RuntimeError('Missing commands: '+', '.join(missing))
        if not info['splash']:raise RuntimeError('Current kernel has no usable splash boot parameter.')
        safe(root/CONF);spinner_descriptor(root)
        v,i=kernel_path(root,kernel);safe(v);safe(i)
        info['ready']=True
    except (RuntimeError,ValueError,OSError,configparser.Error) as e:info['reason']=str(e)
    return info


def preflight(root,kernel):
    for name in TOOLS:
        if not shutil.which(name,path=SYSTEM_PATH):raise RuntimeError('Missing command: '+name)
    safe(root/CONF);safe(root/GRUB);safe(root/'boot','dir')
    safe(root/'usr/share/initramfs-tools/hooks/plymouth')
    safe(root/'usr/lib/modules'/kernel,'dir')
    descriptor,plugin,frames=spinner_descriptor(root)
    vmlinuz,image=kernel_path(root,kernel);safe(vmlinuz);safe(image)
    cmdline=(root/'proc/cmdline').read_text().split()
    forbidden={'noplymouth','plymouth.enable=0','rd.plymouth=0','nomodeset'}
    if 'splash' not in cmdline or forbidden.intersection(cmdline):raise RuntimeError('Current boot does not enable graphical Plymouth; no boot parameters changed.')
    entries=boot_entries((root/GRUB).read_text())
    normal=[(k,args) for k,args in entries if 'recovery' not in args and 'single' not in args]
    if not normal or normal[0][0]!=kernel or 'splash' not in normal[0][1] or forbidden.intersection(normal[0][1]):
        raise RuntimeError('Running kernel is not the first supported GRUB boot entry; boot the latest normal Pardus kernel first.')
    fallback=[]
    for k,_ in normal[1:]:
        if k==kernel or k in fallback:continue
        v,i=kernel_path(root,k)
        if v.is_file() and i.is_file() and not v.is_symlink() and not i.is_symlink() and (root/'usr/lib/modules'/k).is_dir():fallback.append(k)
    if not fallback:raise RuntimeError('No separate fallback kernel found in GRUB; initramfs not changed.')
    # Refuse layouts requiring non-GRUB boot image copies or signing hooks.
    hooks=root/'etc/initramfs/post-update.d'
    if hooks.is_dir():
        for p in hooks.iterdir():
            if p.is_file() and os.access(p,os.X_OK) and re.fullmatch(r'[A-Za-z0-9_-]+',p.name) and p.name not in ('zz-update-grub','update-grub'):
                raise RuntimeError('Unsupported initramfs post-update hook: '+p.name)
    if (root/'var/lib/initramfs-tools'/kernel).exists():raise RuntimeError('Legacy initramfs checksum state detected; native layout not supported.')
    # Do not bypass initramfs-tools configuration that disables automatic updates.
    options=root/'etc/initramfs-tools/update-initramfs.conf'
    if options.is_file() and re.search(r'(?m)^\s*update_initramfs\s*=\s*[\'\"]?no\b',options.read_text()):raise RuntimeError('initramfs updates disabled by system configuration.')
    required=image.stat().st_size*3+256*1024*1024
    if shutil.disk_usage(root/'boot').free<required:raise RuntimeError('Not enough free space for candidate and automatic backup.')
    if shutil.disk_usage(root/'tmp').free<required:raise RuntimeError('Not enough temporary space to verify the candidate.')
    return vmlinuz,image,fallback,descriptor,plugin,frames


def listing(path):
    raw=native('lsinitramfs',path,capture=True,timeout=180)
    members={line.strip().removeprefix('./').lstrip('/').rstrip('/') for line in raw.splitlines() if line.strip()}
    if 'init' not in members:raise RuntimeError('Invalid initramfs archive: '+str(path))
    return members


def visual_member(name):
    return (name.startswith(('usr/share/plymouth/themes/','usr/share/fonts/','etc/plymouth/')) or name in ('etc/plymouth','usr/share/plymouth/themes','usr/share/fonts') or bool(re.fullmatch(r'(?:usr/)?lib/(?:[^/]+/)?plymouth/[^/]+\.so',name)))


def rebuildable_cache_member(name):
    """Fontconfig cache blobs are derived data and may be regenerated at boot."""
    return bool(re.fullmatch(r'var/cache/fontconfig/[0-9a-f]{32}-le64\.cache-[0-9]+',name))


def compare_members(old,new,kernel,descriptor,plugin,frames):
    # mkinitramfs may omit stale, generated fontconfig cache blobs that were
    # present in an older image. Allow only this exact disposable cache shape;
    # every other non-theme member must remain in the candidate archive.
    lost=sorted(p for p in old-new if not visual_member(p) and not rebuildable_cache_member(p))
    if lost:raise RuntimeError('Candidate would remove non-theme archive members: '+', '.join(lost[:8]))
    if not any(re.match(r'(?:usr/)?lib/modules/'+re.escape(kernel)+r'/',p) for p in new):raise RuntimeError('Candidate is missing running-kernel modules.')
    if not {'init','scripts/init-premount/plymouth','usr/bin/plymouth','usr/sbin/plymouthd',descriptor,plugin}<=new:
        raise RuntimeError('Candidate is missing Plymouth boot hooks or native spinner.')
    if not set(frames)<=new:raise RuntimeError('Candidate is missing native animation frames.')
    if not renderer_members(new):raise RuntimeError('Candidate is missing graphical Plymouth renderers.')


def renderer_members(members):
    return sorted(p for p in members if re.fullmatch(r'(?:usr/)?lib/(?:[^/]+/)?plymouth/renderers/(?:drm|frame-buffer)\.so',p))


def diagnose(root=Path('/'),kernel=None):
    """Explicit administrator read-only checks; do not start a daemon or rebuild."""
    kernel=kernel or running_kernel()
    info=status(root,kernel)
    report={'configuration':info,'initramfs':{},'managed_activation':'not found',
            'activation_preflight':'not checked','visual_confirmation':'not measured'}
    try:
        preflight(root,kernel)
        report['activation_preflight']='passed'
    except (RuntimeError,OSError,ValueError,configparser.Error) as e:
        report['activation_preflight']=str(e)
    try:
        _,image=kernel_path(root,kernel);safe(image)
        members=listing(image)
        report['initramfs']={'file':str(image),'spinner_descriptor':THEME+'/spinner.plymouth' in members,
            'animation_frames':sum(bool(re.fullmatch(re.escape(THEME)+r'/(?:throbber|animation)-?\d+\.png',p)) for p in members),
            'progress_descriptor':any(re.fullmatch(re.escape(PROGRESS_THEME)+r'-[0-9a-f]{12}/pars-progress-[0-9a-f]{12}\.plymouth',p) for p in members) or PROGRESS_THEME+'/pars-progress.plymouth' in members,
            'progress_frames':sum(bool(re.fullmatch(re.escape(PROGRESS_THEME)+r'(?:-[0-9a-f]{12})?/progress-\d+\.png',p)) for p in members),
            'renderers':renderer_members(members),
            'plymouth_hook':'scripts/init-premount/plymouth' in members,
            'graphics_modules':sorted(p.rsplit('/',1)[-1] for p in members if re.search(r'/(?:i915|xe|amdgpu|nouveau|nvidia_drm|simpledrm)\.ko(?:\.[a-z0-9]+)?$',p))}
    except (RuntimeError,OSError,ValueError,subprocess.SubprocessError) as e:report['initramfs']={'error':str(e)}
    try:
        state=root/PROGRESS_STATE if (root/PROGRESS_STATE).exists() else root/STATE
        if state.exists():
            d=progress_journal(state) if state.name==Path(PROGRESS_STATE).name else journal(state);v,image=kernel_path(root,d['kernel'])
            safe(v);safe(image);safe(root/CONF)
            report['managed_activation']=('verified configured image (not a visual test)' if d['kernel']==kernel and sha(v)==d['kernel_sha'] and sha(image)==d['new_image'] and sha(root/CONF)==d['new_config'] else 'different kernel or modified files; inspect before changing')
    except (RuntimeError,OSError,ValueError) as e:report['managed_activation']=str(e)
    report['compatibility_running']='plymouth.ignore-udev' in (root/'proc/cmdline').read_text().split() if (root/'proc/cmdline').is_file() else False
    report['progress_override']=(root/PROGRESS_DROP).is_file()
    if root==Path('/'):
        report['drm_devices']=sorted(p.name for p in Path('/sys/class/drm').glob('card[0-9]*') if re.fullmatch(r'card\d+',p.name))
        for unit in ('plymouth-start.service','plymouth-quit.service','plymouth-quit-wait.service'):
            try:report[unit]=native('systemctl','show','--property=LoadState,ActiveState,Result',unit,capture=True,timeout=10).strip()
            except (RuntimeError,OSError,subprocess.SubprocessError):report[unit]='unavailable'
    return report


def build_candidate(root,config,image,kernel):
    if root!=Path('/'):raise RuntimeError('Native build only on the actual system.')
    # Bind only the staged config inside a private mount namespace. The live file
    # remains untouched even if mkinitramfs fails or is killed.
    native('unshare','--mount','--propagation','private','--','/bin/sh','-eu','-c',
        '/usr/bin/mount --bind "$1" /etc/plymouth/plymouthd.conf; exec /usr/sbin/mkinitramfs -o "$2" "$3"',
        'pars-plymouth',config,image,kernel)


def verify_candidate(root,image,original,kernel,descriptor,plugin,frames,temp,expected_theme='spinner',verify_assets=False):
    compare_members(listing(original),listing(image),kernel,descriptor.relative_to(root).as_posix(),plugin.relative_to(root).as_posix(),[p.relative_to(root).as_posix() for p in frames])
    dest=temp/'extracted';dest.mkdir(mode=0o700)
    try:
        native('unmkinitramfs',image,dest,timeout=300)
        paths=[dest/CONF,dest/'main'/CONF]
        found=[p for p in paths if p.is_file() and not p.is_symlink()]
        if len(found)!=1:raise RuntimeError('Candidate Plymouth config missing or ambiguous.')
        cfg=parser_conf(found[0].read_bytes())
        if cfg.get('Daemon','Theme',fallback='')!=expected_theme or cfg.get('Daemon','ShowDelay',fallback='')!='0':raise RuntimeError('Candidate does not select '+expected_theme+' immediately.')
        if verify_assets:
            for src in (descriptor,*frames):
                rel=src.relative_to(root)
                matches=[p for p in (dest/rel,dest/'main'/rel) if p.is_file() and not p.is_symlink()]
                if len(matches)!=1 or sha(matches[0])!=sha(src):raise RuntimeError('Candidate theme checksum mismatch: '+str(rel))
    finally:shutil.rmtree(dest)


def file_mode(path):return stat.S_IMODE(path.stat().st_mode)


def journal(state):
    safe(state,'dir');safe(state/'journal.json');data=json.loads((state/'journal.json').read_text())
    if data.get('version')!=1:raise RuntimeError('Unknown Plymouth rollback journal.')
    if 'theme' in data and not re.fullmatch(r'pars-progress-[0-9a-f]{12}',data.get('theme','')):raise RuntimeError('Invalid selected Plymouth artwork theme.')
    for key in ('original_image','new_image','original_config','new_config','kernel_sha'):
        if not re.fullmatch(r'[0-9a-f]{64}',data.get(key,'')):raise RuntimeError('Invalid rollback checksum.')
    for name,key in (('initrd.before','original_image'),('config.before','original_config'),('config.after','new_config')):
        safe(state/name)
        if sha(state/name)!=data[key]:raise RuntimeError('Rollback backup checksum mismatch: '+name)
    for key in ('image_mode','config_mode'):
        if not isinstance(data.get(key),int) or not 0<=data[key]<=0o777:raise RuntimeError('Invalid rollback file mode.')
    return data


def rollback(root,state,*,cleanup=True):
    d=journal(state);v,image=kernel_path(root,d['kernel']);conf=root/CONF
    for p in (v,image,conf):safe(p)
    if sha(v)!=d['kernel_sha'] or sha(image) not in (d['original_image'],d['new_image']) or sha(conf) not in (d['original_config'],d['new_config']):
        raise RuntimeError('Kernel/initramfs/config changed externally. Stale backup will not be restored. Use the distribution Plymouth tool for the new kernel; backup retained.')
    if sha(image)!=d['original_image']:copy_atomic(state/'initrd.before',image,d['image_mode'])
    if sha(conf)!=d['original_config']:copy_atomic(state/'config.before',conf,d['config_mode'])
    if sha(image)!=d['original_image'] or sha(conf)!=d['original_config']:raise RuntimeError('Rollback readback failed; backup retained.')
    if cleanup:shutil.rmtree(state);sync_dir(state.parent)
    print('Original initramfs and Plymouth configuration restored. No reboot.')


def activate(root,kernel):
    state=root/STATE;safe(state,'dir',missing=True)
    if state.exists():
        d=journal(state);v,i=kernel_path(root,d['kernel'])
        if d['kernel']==kernel and sha(v)==d['kernel_sha'] and sha(i)==d['new_image'] and sha(root/CONF)==d['new_config']:
            print('Spinner already configured for this kernel. No changes.');return
        raise RuntimeError('Existing or interrupted Plymouth transaction. Restore it before trying again.')
    v,image,fallback,descriptor,plugin,frames=preflight(root,kernel)
    # At least one separate recovery image must be readable. Do not modify it.
    fallback_image=kernel_path(root,fallback[0])[1]
    fallback_members=listing(fallback_image)
    if not any(re.match(r'(?:usr/)?lib/modules/'+re.escape(fallback[0])+r'/',p) for p in fallback_members):
        raise RuntimeError('Fallback initramfs lacks its kernel modules; nothing changed.')
    conf=root/CONF;old=conf.read_bytes();new=spinner_config(old)
    guards={p:sha(p) for p in (v,image,conf,root/GRUB,fallback_image)}
    if hashlib.sha256(old).hexdigest()!=guards[conf]:raise RuntimeError('Plymouth config changed during preparation.')
    # Private staging and same-filesystem atomic publication. No kernel/GRUB edits.
    work=Path(tempfile.mkdtemp(prefix='.pars-plymouth-stage-',dir=root/'boot'))
    try:
        write_atomic(work/'config.before',old,0o600);write_atomic(work/'config.after',new,0o600)
        copy_atomic(image,work/'initrd.before',0o600)
        if sha(work/'initrd.before')!=guards[image]:raise RuntimeError('Original initramfs changed during backup.')
        print('Preparing a separate initramfs for '+kernel,flush=True)
        next_image=work/'initrd.next'
        build_candidate(root,work/'config.after',next_image,kernel)
        safe(next_image);os.chmod(next_image,file_mode(image))
        with next_image.open('rb') as f:os.fsync(f.fileno())
        verify_candidate(root,next_image,image,kernel,descriptor,plugin,frames,work)
        d={'version':1,'kernel':kernel,'kernel_sha':guards[v],'original_image':guards[image],'new_image':sha(next_image),
           'original_config':guards[conf],'new_config':sha(work/'config.after'),'image_mode':file_mode(image),'config_mode':file_mode(conf)}
        write_atomic(work/'journal.json',(json.dumps(d,indent=2)+'\n').encode(),0o600)
        journal(work)
        if any(sha(p)!=digest for p,digest in guards.items()):raise RuntimeError('Boot files changed while preparing candidate; nothing applied.')
        if state.exists():raise RuntimeError('Another transaction appeared; nothing applied.')
        work.rename(state);sync_dir(state.parent)
        try:
            copy_atomic(state/'config.after',conf,d['config_mode'])
            os.replace(state/'initrd.next',image);sync_dir(image.parent);sync_dir(state)
            if sha(image)!=d['new_image'] or sha(conf)!=d['new_config'] or any(sha(p)!=guards[p] for p in (v,root/GRUB,fallback_image)):raise RuntimeError('Post-install verification failed.')
        except BaseException:
            rollback(root,state);raise
        print('Plymouth native spinner configured for '+kernel+'.')
        print('Fallback kernel(s) unchanged: '+', '.join(fallback))
        print('Verified automatic backup: /'+STATE+'. No reboot or GRUB changes.')
    finally:
        if work.exists():shutil.rmtree(work)


# V0.1.94: keep the previous spinner transaction and its original backup intact.
# Progress is an independent, reversible layer over the currently installed splash.
PROGRESS_THEME='usr/share/plymouth/themes/pars-progress'
PROGRESS_STATE='boot/.pars-motion-progress'
PROGRESS_DROP='etc/default/grub.d/98-pars-motion-plymouth.cfg'
LEGACY_PROGRESS_ARGS=('plymouth.ignore-udev','loglevel=4','systemd.show_status=error','rd.systemd.show_status=error')
AUTO_PROGRESS_ARGS=('plymouth.ignore-udev','loglevel=3','systemd.show_status=auto','rd.systemd.show_status=auto','vt.global_cursor_default=0')
PROGRESS_ARGS=('plymouth.ignore-udev','loglevel=3','systemd.show_status=error','rd.systemd.show_status=error','vt.global_cursor_default=0')
QUIET_PROGRESS_ARGS=('plymouth.ignore-udev','loglevel=0','systemd.show_status=false','rd.systemd.show_status=false','vt.global_cursor_default=0')
KNOWN_PROGRESS_ARG_SETS=(PROGRESS_ARGS,QUIET_PROGRESS_ARGS,LEGACY_PROGRESS_ARGS,AUTO_PROGRESS_ARGS)
KNOWN_PROGRESS_ARG_TEXTS=tuple(' '.join(args) for args in KNOWN_PROGRESS_ARG_SETS)
KNOWN_PROGRESS_KEYS={a.split('=',1)[0] for args in KNOWN_PROGRESS_ARG_SETS for a in args}
ARG_TEXT=' '.join(PROGRESS_ARGS)

def _drop_bytes(args,comment=True):
    text=' '.join(args)
    prefix='# Pars Motion: explicit quiet graphical Plymouth compatibility\n' if comment else ''
    return (prefix+'GRUB_CMDLINE_LINUX_DEFAULT="${GRUB_CMDLINE_LINUX_DEFAULT} '+text+'"\n').encode()

DROP_BYTES=_drop_bytes(PROGRESS_ARGS)
# The no-comment form is the exact one-line recovery drop-in previously supplied
# to users for manual repair. Adopt only these byte-for-byte known variants.
KNOWN_DROP_BYTES=tuple(_drop_bytes(args) for args in KNOWN_PROGRESS_ARG_SETS)+tuple(_drop_bytes(args,comment=False) for args in KNOWN_PROGRESS_ARG_SETS)
PROGRESS_ASSETS=Path(__file__).resolve().parent/'boot_progress_assets'
# Bump when generated Plymouth descriptor behavior changes; theme folders are immutable.
PROGRESS_THEME_DESCRIPTOR_REVISION=b'pars-progress-descriptor-v3-wwoods-per-pixel-fade'


def progress_payload(artwork_dir=None):
    """Validate the complete RGBA frame set without a Python image dependency."""
    import struct,zlib
    source=Path(artwork_dir) if artwork_dir is not None else PROGRESS_ASSETS
    if not source.is_absolute():raise RuntimeError('Progress artwork directory must be an absolute path.')
    safe(source,'dir')
    manifest_path=source/'manifest.json';safe(manifest_path)
    manifest=json.loads(manifest_path.read_text())
    expected={f'progress-{i:04d}.png' for i in range(PROGRESS_FRAME_COUNT)}
    if set(manifest)!=expected:raise RuntimeError('Incomplete progress artwork.')
    result={}
    for name,h in manifest.items():
        p=source/name;safe(p)
        if not 45<=p.stat().st_size<=512*1024:raise RuntimeError('Progress artwork size is invalid: '+name)
        data=p.read_bytes()
        if not 45<=len(data)<=512*1024 or hashlib.sha256(data).hexdigest()!=h or data[:8]!=b'\x89PNG\r\n\x1a\n':raise RuntimeError('Progress artwork checksum mismatch: '+name)
        if struct.unpack('>I4sIIBBBBB',data[8:29])!=(13,b'IHDR',392,296,8,6,0,0,0):raise RuntimeError('Unexpected progress artwork geometry: '+name)
        pos=8;ended=False
        while pos+12<=len(data):
            n,tag=struct.unpack_from('>I4s',data,pos);end=pos+12+n
            if end>len(data) or zlib.crc32(data[pos+4:end-4])&0xffffffff!=struct.unpack_from('>I',data,end-4)[0]:raise RuntimeError('Invalid progress PNG: '+name)
            pos=end
            if tag==b'IEND':ended=n==0 and pos==len(data);break
        if not ended:raise RuntimeError('Truncated progress artwork: '+name)
        result[name]=data
    return result


def progress_descriptor(spinner,theme_path=PROGRESS_THEME):
    """Retain the native two-step dialog and update modes, replace boot artwork."""
    import io
    p=parser_conf(spinner)
    if p.get('Plymouth Theme','ModuleName',fallback='')!='two-step':raise RuntimeError('Unsupported native Plymouth theme.')
    for section in ('two-step','boot-up','shutdown','reboot','updates','system-upgrade','firmware-upgrade','system-reset'):
        if not p.has_section(section):p.add_section(section)
    p['Plymouth Theme']['Name']='Pars Progress'
    p['Plymouth Theme']['Description']='Selectable mascot, image-matched glow and fraction-linked progress on black'
    general=p['two-step'];general.update({'ImageDir':'/'+theme_path,'HorizontalAlignment':'.5','VerticalAlignment':'.5',
        'BackgroundStartColor':'0x000000','BackgroundEndColor':'0x000000','Transition':'none','TransitionDuration':'0.0',
        'ProgressBarForegroundColor':'0xffffff','ProgressBarBackgroundColor':'0x303030','MessageBelowAnimation':'false',
        'DialogClearsFirmwareBackground':'true','ProgressFunction':'wwoods','ShowAnimationPercent':'1.0'})
    for mode in ('boot-up','shutdown','reboot'):
        p[mode].update({'UseAnimation':'true','UseProgressBar':'false','UseEndAnimation':'false',
            'UseFirmwareBackground':'false','SuppressMessages':'true','ProgressBarShowPercentComplete':'false'})
    for mode in ('updates','system-upgrade','firmware-upgrade','system-reset'):
        p[mode].update({'UseAnimation':'false','UseProgressBar':'true','UseEndAnimation':'false','UseFirmwareBackground':'false'})
    out=io.StringIO();p.write(out,space_around_delimiters=False);return out.getvalue().encode()


def progress_theme_name(artwork_dir=None):
    source=Path(artwork_dir) if artwork_dir is not None else PROGRESS_ASSETS
    safe(source,'dir');manifest=source/'manifest.json';safe(manifest)
    digest=hashlib.sha256(manifest.read_bytes()+b'\0'+PROGRESS_THEME_DESCRIPTOR_REVISION).hexdigest()[:12]
    return 'pars-progress-'+digest


def stage_progress(root,descriptor,assets,artwork_dir=None):
    """Stage an immutable, content-addressed theme; never edit native spinner assets."""
    files=progress_payload(artwork_dir)
    theme_name=progress_theme_name(artwork_dir)
    theme_path=PROGRESS_THEME+'-'+theme_name.removeprefix('pars-progress-')
    for path in assets:
        name=path.name
        if not re.fullmatch(r'[A-Za-z0-9_.-]+\.png',name) or '..' in name:raise RuntimeError('Unexpected native theme asset name.')
        if re.match(r'(?i)(?:progress|animation|throbber|startup|shutdown|reboot|watermark|background)',name):continue
        safe(path)
        if path.stat().st_size>8*1024*1024:raise RuntimeError('Native dialog asset too large.')
        files[name]=path.read_bytes()
    if not {'bullet.png','entry.png','lock.png'}<=set(files):raise RuntimeError('Native password dialog assets missing.')
    files[theme_name+'.plymouth']=progress_descriptor(descriptor.read_bytes(),theme_path)
    target=root/theme_path;safe(target.parent,'dir');safe(target,'dir',missing=True)
    if not target.exists():
        work=Path(tempfile.mkdtemp(prefix='.pars-progress-',dir=target.parent))
        try:
            for name,data in files.items():write_atomic(work/name,data,0o644)
            os.chmod(work,0o755);work.rename(target);sync_dir(target.parent)
        finally:
            if work.exists():shutil.rmtree(work)
    if {p.name for p in target.iterdir()}!=set(files):raise RuntimeError('Existing progress theme differs; not overwritten.')
    for name,data in files.items():
        p=target/name;safe(p)
        if p.read_bytes()!=data:raise RuntimeError('Existing progress theme differs: '+name)
    desc=target/(theme_name+'.plymouth')
    return desc,[target/n for n in files if n.endswith('.png')]


def grub_progress_lines(data,remove=False):
    """Exact comparison helper. Never touch recovery, menu entries or EFI."""
    lines=data.decode('utf-8').splitlines(keepends=True);section='';normal=0;out=[]
    for line in lines:
        s=line.strip()
        if s.startswith('### BEGIN /etc/grub.d/'):section=s.split('/')[-1].split(' ')[0]
        if section=='10_linux' and re.match(r'^(linux|linuxefi)\s',s):
            tokens=shlex.split(s,comments=False)
            if len(tokens)<3 or not tokens[1].rsplit('/',1)[-1].startswith('vmlinuz-'):raise RuntimeError('Unsupported Linux boot entry.')
            args=tokens[2:]
            is_recovery=any(x in args for x in ('recovery','single','rescue','emergency','systemd.unit=rescue.target','systemd.unit=emergency.target'))
            if not is_recovery:
                if not {'quiet','splash'}<=set(args):raise RuntimeError('Normal Linux entry does not have quiet splash.')
                normal+=1
                conflicts=[x for x in args if x.split('=',1)[0] in KNOWN_PROGRESS_KEYS or x.startswith('plymouth.debug')]
                if remove:
                    matched=[text for text in KNOWN_PROGRESS_ARG_TEXTS if line.count(' '+text)==1]
                    if conflicts not in [list(argset) for argset in KNOWN_PROGRESS_ARG_SETS] or len(matched)!=1:raise RuntimeError('Unexpected Plymouth command line; refusing to remove other settings.')
                    line=line.replace(' '+matched[0],'',1)
                elif conflicts:raise RuntimeError('Existing custom Plymouth or log parameters; not overwritten.')
        out.append(line)
        if s.startswith('### END /etc/grub.d/'):section=''
    if normal<1:raise RuntimeError('No supported normal GRUB entry.')
    return ''.join(out).encode(),normal


def progress_args_in_grub(data):
    """Return the exact managed argument set used by every normal Linux entry."""
    lines=data.decode('utf-8').splitlines();section='';found=[]
    for raw in lines:
        line=raw.strip()
        if line.startswith('### BEGIN /etc/grub.d/'):section=line.split('/')[-1].split(' ')[0]
        if section=='10_linux' and re.match(r'^(linux|linuxefi)\s',line):
            tokens=shlex.split(line,comments=False)
            if len(tokens)<3 or not tokens[1].rsplit('/',1)[-1].startswith('vmlinuz-'):raise RuntimeError('Unsupported Linux boot entry.')
            args=tokens[2:]
            recovery=any(x in args for x in ('recovery','single','rescue','emergency','systemd.unit=rescue.target','systemd.unit=emergency.target'))
            if not recovery:
                managed=tuple(x for x in args if x.split('=',1)[0] in KNOWN_PROGRESS_KEYS)
                if managed not in KNOWN_PROGRESS_ARG_SETS:raise RuntimeError('Normal Linux entry has an unknown or incomplete Pars Motion boot argument set.')
                found.append(managed)
        if line.startswith('### END /etc/grub.d/'):section=''
    if not found or len(set(found))!=1:raise RuntimeError('Normal Linux entries do not share one verified Pars Motion argument set.')
    return found[0],len(found)


def display_status(root=Path('/')):
    """Read the managed boot-console visibility setting without changing the system."""
    result={'managed':False,'active':False,'mode':'normal','reason':''}
    state=root/PROGRESS_STATE;drop=root/PROGRESS_DROP
    try:
        safe(state,'dir',missing=True);safe(drop,missing=True)
        if not state.is_dir():
            result['reason']='Pars Progress is not active.';return result
        if not drop.is_file():
            result['reason']='The managed Plymouth GRUB override is missing.';return result
        data=drop.read_bytes()
        args=next((item for item in KNOWN_PROGRESS_ARG_SETS if data in (_drop_bytes(item),_drop_bytes(item,comment=False))),None)
        if args is None:
            result['reason']='The Plymouth GRUB override is not a recognized Pars Motion configuration.';return result
        # Both the transaction journal and generated /boot/grub/grub.cfg are
        # deliberately root-only. The desktop UI must not read either one.
        # The exact root-owned, world-readable drop-in is the persisted source
        # of truth for this read-only indicator. The privileged configure_display
        # path still verifies the private journal AND generated GRUB arguments
        # before making any change, so status rendering does not weaken writes.
        result.update({'managed':True,'active':True,'mode':'quiet' if args==QUIET_PROGRESS_ARGS else 'normal'})
        return result
    except (OSError,ValueError,RuntimeError,TypeError) as exc:
        result['reason']=str(exc);return result


def drop_snapshot(root):
    folder=root/'etc/default/grub.d';safe(folder,'dir',missing=True)
    if not folder.exists():return {}
    result={}
    for p in sorted(folder.glob('*.cfg')):
        safe(p)
        result[p.name]=sha(p)
    return result


def generate_progress_grub(root,work,add=True,drop_bytes=None):
    """Generate a native cfg with a private bind of the defaults directory."""
    if root!=Path('/'):raise RuntimeError('Native GRUB generation only on actual system.')
    drops=root/'etc/default/grub.d';safe(drops,'dir',missing=True);drops.mkdir(mode=0o755,exist_ok=True)
    stage=work/'grub-defaults';shutil.copytree(drops,stage,symlinks=True)
    override=stage/Path(PROGRESS_DROP).name
    if not add and drop_bytes is not None:raise RuntimeError('Cannot supply a Plymouth drop-in while removing it.')
    if drop_bytes is not None and drop_bytes not in KNOWN_DROP_BYTES:raise RuntimeError('Unrecognized requested Plymouth drop-in.')
    if add:
        safe(override,missing=True)
        if override.exists():
            if override.read_bytes() not in KNOWN_DROP_BYTES:
                raise RuntimeError('Existing Plymouth override differs from known managed compatibility files; not overwritten.')
            if drop_bytes is not None:write_atomic(override,drop_bytes,file_mode(override))
        else:
            write_atomic(override,drop_bytes or DROP_BYTES,0o644)
    elif override.exists():
        safe(override)
        if override.read_bytes()!=DROP_BYTES:raise RuntimeError('Unexpected Plymouth override.')
        override.unlink()
    candidate=work/'grub.candidate'
    native('unshare','--mount','--propagation','private','--','/bin/sh','-eu','-c',
        '/usr/bin/mount --bind "$1" /etc/default/grub.d; exec /usr/sbin/grub-mkconfig -o "$2"',
        'pars-progress-grub',stage,candidate,timeout=180)
    safe(candidate);native('grub-script-check',candidate,timeout=30)
    return candidate.read_bytes()


def _normalize_optional_progress_grub(data):
    """Return a clean GRUB config whether the exact managed args are absent or already present.

    Mixed, unknown, or partially edited argument sets remain errors.
    """
    try:
        return grub_progress_lines(data,remove=True)
    except RuntimeError as with_progress:
        try:
            return grub_progress_lines(data)
        except RuntimeError:
            raise with_progress


def check_progress_grub(old,new):
    # The compatibility drop-in may already be present after a user-level recovery.
    # Normalize it only when every normal entry has the complete recognized set; the
    # candidate must still contain that set in every normal Linux entry.
    clean,count=_normalize_optional_progress_grub(old)
    stripped,after_count=grub_progress_lines(new,remove=True)
    if clean!=stripped or count!=after_count:raise RuntimeError('GRUB changed beyond the requested Plymouth parameters. Nothing activated.')


def preserve_grub_locale(old,new):
    """Restore only a native 00_header gettext block omitted under C.UTF-8.

    The normalized candidate must otherwise match the current GRUB byte for
    byte. Never ignore a changed locale, kernel argument, or other command.
    """
    clean,count=_normalize_optional_progress_grub(old)
    stripped,after_count=grub_progress_lines(new,remove=True)
    if clean==stripped and count==after_count:return new
    error='GRUB changed beyond the requested Plymouth parameters. Nothing activated.'
    if count!=after_count:raise RuntimeError(error)
    header=re.compile(rb'^### BEGIN /etc/grub[.]d/00_header ###\n[\s\S]*?^### END /etc/grub[.]d/00_header ###\n',re.M)
    old_headers=list(header.finditer(clean));new_headers=list(header.finditer(new))
    if len(old_headers)!=1 or len(new_headers)!=1:raise RuntimeError(error)
    original=old_headers[0];candidate=new_headers[0]
    # Require the exact native sequence, not arbitrary lines in the header.
    pattern=re.compile(rb'^(?P<start>[ \t]+insmod gfxterm\n)(?P<locale>  set locale_dir=\$prefix/locale\n  set lang=[a-z]{2,3}(?:_[A-Z]{2})?(?:@[A-Za-z0-9_-]+)?\n  insmod gettext\n)(?P<end>fi\nterminal_output gfxterm\n)',re.M)
    matches=list(pattern.finditer(original.group()))
    if len(matches)!=1:raise RuntimeError(error)
    m=matches[0];a=original.start()+m.start('locale');z=original.start()+m.end('locale')
    if clean[:a]+clean[z:]!=stripped:raise RuntimeError(error)
    # There must be exactly one corresponding insertion point in 00_header.
    pair=m['start']+m['end'];section=candidate.group()
    if section.count(pair)!=1:raise RuntimeError(error)
    pos=candidate.start()+section.index(pair)+len(m['start'])
    fixed=new[:pos]+m['locale']+new[pos:]
    check_progress_grub(old,fixed)
    return fixed


@contextmanager
def shared_grub_lock(root):
    """Use the same flock as native GRUB visual operations."""
    folder=root/'var/lib/pars-motion-grub';safe(folder,'dir',missing=True);folder.mkdir(parents=True,exist_ok=True,mode=0o700)
    if (folder/'pending.json').exists():raise RuntimeError('Finish the pending GRUB theme recovery before changing Plymouth.')
    lock=folder/'operation.lock';safe(lock,missing=True)
    fd=os.open(lock,os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
    try:
        fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if (folder/'pending.json').exists():raise RuntimeError('Pending GRUB operation.')
        yield
    finally:os.close(fd)


def progress_journal(state):
    d=journal(state)
    for name,key in (('grub.before','grub_before'),('grub.after','grub_after')):
        p=state/name;safe(p)
        if not re.fullmatch(r'[0-9a-f]{64}',d.get(key,'')) or sha(p)!=d[key]:raise RuntimeError('GRUB progress backup checksum mismatch.')
    if not isinstance(d.get('grub_mode'),int) or not 0<=d['grub_mode']<=0o777:raise RuntimeError('Invalid GRUB backup mode.')
    if 'drop_preexisting' in d and not isinstance(d['drop_preexisting'],bool):raise RuntimeError('Invalid Plymouth override ownership record.')
    if d.get('drop_preexisting',False) and not re.fullmatch(r'[0-9a-f]{64}',d.get('drop_preexisting_sha','')):raise RuntimeError('Invalid pre-existing Plymouth override checksum.')
    check_progress_grub((state/'grub.before').read_bytes(),(state/'grub.after').read_bytes())
    return d


def restore_progress(root,state,kernel,*,strict=False):
    """Restore exactly this layer; preserve later theme changes if possible."""
    d=progress_journal(state)
    if d['kernel']!=kernel:raise RuntimeError('Boot the originally modified kernel before restoring progress.')
    v,image=kernel_path(root,kernel);conf=root/CONF;cfg=root/GRUB;drop=root/PROGRESS_DROP
    for p in (v,image,conf,cfg):safe(p)
    safe(drop,missing=True)
    if sha(v)!=d['kernel_sha'] or sha(image) not in (d['original_image'],d['new_image']) or sha(conf) not in (d['original_config'],d['new_config']):raise RuntimeError('Kernel, initramfs or config changed externally. Progress backup retained.')
    drop_preexisting=d.get('drop_preexisting',False)
    if drop_preexisting:
        if not drop.is_file() or drop.read_bytes() not in KNOWN_DROP_BYTES or sha(drop)!=d['drop_preexisting_sha']:raise RuntimeError('Pre-existing managed Plymouth GRUB override changed externally; progress backup retained.')
    elif drop.exists() and drop.read_bytes() not in KNOWN_DROP_BYTES:
        raise RuntimeError('Plymouth GRUB override changed externally.')
    current=cfg.read_bytes();now_hash=hashlib.sha256(current).hexdigest()
    if strict and now_hash not in (d['grub_before'],d['grub_after']):raise RuntimeError('Concurrent GRUB configuration change; progress backup retained.')
    marker=state/'restore.json';safe(marker,missing=True)
    if drop_preexisting:
        # This exact drop-in existed before the transaction. Preserve it and all
        # current GRUB visuals/entries instead of removing arguments we do not own.
        grub_progress_lines(current,remove=True);desired=current
    elif now_hash==d['grub_before']:
        desired=current
    elif marker.exists() and now_hash==json.loads(marker.read_text()).get('clean_sha'):
        # Resume an interrupted restoration after cfg publication.
        grub_progress_lines(current);desired=current
    else:
        desired,_=grub_progress_lines(current,remove=True)
        check_progress_grub(desired,current)
    # Native check before the first live write, even when the theme changed later.
    with tempfile.TemporaryDirectory(prefix='.pars-progress-restore-',dir=cfg.parent) as tmp:
        p=Path(tmp)/'grub.cfg';write_atomic(p,desired,0o600);native('grub-script-check',p,timeout=30)
    drop_unchanged=(drop.is_file() and sha(drop)==d['drop_preexisting_sha']) if drop_preexisting else (not drop.exists() or (drop.is_file() and drop.read_bytes() in KNOWN_DROP_BYTES))
    if cfg.read_bytes()!=current or not drop_unchanged:raise RuntimeError('Concurrent GRUB change; restoration cancelled.')
    write_atomic(marker,(json.dumps({'clean_sha':hashlib.sha256(desired).hexdigest()})+'\n').encode(),0o600)
    if current!=desired:write_atomic(cfg,desired,file_mode(cfg))
    if not drop_preexisting and drop.exists():drop.unlink();sync_dir(drop.parent)
    if sha(image)!=d['original_image']:copy_atomic(state/'initrd.before',image,d['image_mode'])
    if sha(conf)!=d['original_config']:copy_atomic(state/'config.before',conf,d['config_mode'])
    drop_ok=(drop.is_file() and sha(drop)==d['drop_preexisting_sha']) if drop_preexisting else not drop.exists()
    if sha(image)!=d['original_image'] or sha(conf)!=d['original_config'] or cfg.read_bytes()!=desired or not drop_ok:raise RuntimeError('Progress rollback readback failed; backup retained.')
    shutil.rmtree(state);sync_dir(state.parent)
    print('Previous Plymouth animation and its boot arguments restored. Other GRUB themes preserved. No reboot.')


def activate_progress(root,kernel,artwork_dir=None):
    # Validate the selected frame set before touching an already-active setup.
    progress_payload(artwork_dir)
    theme_name=progress_theme_name(artwork_dir)
    state=root/PROGRESS_STATE;safe(state,'dir',missing=True);preferred_drop=None
    if state.exists():
        d=progress_journal(state);v,image=kernel_path(root,d['kernel']);drop=root/PROGRESS_DROP
        if d['kernel']!=kernel or sha(v)!=d['kernel_sha'] or sha(image)!=d['new_image'] or sha(root/CONF)!=d['new_config'] or not drop.is_file() or drop.read_bytes() not in KNOWN_DROP_BYTES:
            raise RuntimeError('Existing or interrupted progress operation. Restore before activating again.')
        current_drop=drop.read_bytes()
        current_args=next((item for item in KNOWN_PROGRESS_ARG_SETS if current_drop in (_drop_bytes(item),_drop_bytes(item,comment=False))),None)
        if current_args==QUIET_PROGRESS_ARGS:preferred_drop=current_drop
        same_owned_drop=(drop.is_file() and current_drop in KNOWN_DROP_BYTES and not d.get('drop_preexisting',False))
        same_adopted_drop=(drop.is_file() and d.get('drop_preexisting',False) and sha(drop)==d.get('drop_preexisting_sha'))
        if d.get('theme')==theme_name and (same_owned_drop or same_adopted_drop):
            grub_progress_lines((root/GRUB).read_bytes(),remove=True)
            print('Pars Progress already configured with the selected mascot. No changes.');return
        print('Updating the selected boot mascot; restoring the verified previous initramfs first.',flush=True)
        restore_progress(root,state,kernel)
    v,image,fallback,spinner,plugin,assets=preflight(root,kernel)
    previous=root/STATE;safe(previous,'dir',missing=True)
    if previous.exists():
        old_state=journal(previous)
        if old_state['kernel']!=kernel or sha(v)!=old_state['kernel_sha'] or sha(image)!=old_state['new_image'] or sha(root/CONF)!=old_state['new_config']:
            raise RuntimeError('Previous Plymouth transaction is not in its verified active state; restore or inspect it first.')
    # Compatibility is a known workaround, not a universal driver setting.
    if 'plymouth.ignore-udev' not in (root/'proc/cmdline').read_text().split():raise RuntimeError('First test plymouth.ignore-udev once at GRUB and confirm the graphical splash, then enable Pars Progress.')
    fallback_image=kernel_path(root,fallback[0])[1]
    if not any(re.match(r'(?:usr/)?lib/modules/'+re.escape(fallback[0])+r'/',p) for p in listing(fallback_image)):raise RuntimeError('Fallback image is invalid.')
    drop=root/PROGRESS_DROP;safe(drop,missing=True)
    drop_preexisting=drop.exists()
    drop_preexisting_sha=sha(drop) if drop_preexisting else None
    if drop_preexisting:
        if drop.read_bytes() not in KNOWN_DROP_BYTES:raise RuntimeError('Existing Plymouth GRUB override differs from known managed compatibility files; not overwritten.')
    conf=root/CONF;cfg=root/GRUB;defaults=root/'etc/default/grub';safe(defaults)
    old=conf.read_bytes();new=spinner_config(old,theme_name);old_grub=cfg.read_bytes()
    if drop_preexisting:grub_progress_lines(old_grub,remove=True)
    else:grub_progress_lines(old_grub)
    original_drops=drop_snapshot(root)
    guards={p:sha(p) for p in (v,image,conf,cfg,defaults,fallback_image)}
    if hashlib.sha256(old).hexdigest()!=guards[conf] or hashlib.sha256(old_grub).hexdigest()!=guards[cfg]:raise RuntimeError('Boot configuration changed during preparation.')
    # Stage only a separate asset directory; no system settings are changed yet.
    descriptor,frames=stage_progress(root,spinner,assets,artwork_dir)
    work=Path(tempfile.mkdtemp(prefix='.pars-progress-stage-',dir=root/'boot'))
    try:
        write_atomic(work/'config.before',old,0o600);write_atomic(work/'config.after',new,0o600)
        copy_atomic(image,work/'initrd.before',0o600)
        if sha(work/'initrd.before')!=guards[image]:raise RuntimeError('Original initramfs changed during backup.')
        print('Preparing a separate progress initramfs for '+kernel,flush=True)
        next_image=work/'initrd.next';build_candidate(root,work/'config.after',next_image,kernel)
        safe(next_image);os.chmod(next_image,file_mode(image))
        with next_image.open('rb') as f:os.fsync(f.fileno())
        verify_candidate(root,next_image,image,kernel,descriptor,plugin,frames,work,theme_name,True)
        generated_grub=generate_progress_grub(root,work,drop_bytes=preferred_drop) if preferred_drop is not None else generate_progress_grub(root,work)
        next_grub=preserve_grub_locale(old_grub,generated_grub);check_progress_grub(old_grub,next_grub)
        write_atomic(work/'grub.before',old_grub,0o600);write_atomic(work/'grub.after',next_grub,0o600)
        native('grub-script-check',work/'grub.after',timeout=30)
        d={'version':1,'kernel':kernel,'kernel_sha':guards[v],'original_image':guards[image],'new_image':sha(next_image),
           'original_config':guards[conf],'new_config':sha(work/'config.after'),'image_mode':file_mode(image),'config_mode':file_mode(conf),
           'grub_before':guards[cfg],'grub_after':sha(work/'grub.after'),'grub_mode':file_mode(cfg),'theme':theme_name,
           'drop_preexisting':drop_preexisting,'drop_preexisting_sha':drop_preexisting_sha}
        write_atomic(work/'journal.json',(json.dumps(d,indent=2)+'\n').encode(),0o600);progress_journal(work)
        drop_unchanged=(drop.is_file() and sha(drop)==drop_preexisting_sha) if drop_preexisting else not drop.exists()
        if any(sha(p)!=digest for p,digest in guards.items()) or state.exists() or not drop_unchanged or drop_snapshot(root)!=original_drops:raise RuntimeError('Boot files changed during preparation. Nothing activated.')
        safe(drop.parent,'dir',missing=True);drop.parent.mkdir(mode=0o755,exist_ok=True)
        work.rename(state);sync_dir(state.parent)
        try:
            copy_atomic(state/'config.after',conf,d['config_mode'])
            os.replace(state/'initrd.next',image);sync_dir(image.parent);sync_dir(state)
            if not drop_preexisting:write_atomic(drop,preferred_drop or DROP_BYTES,0o644)
            copy_atomic(state/'grub.after',cfg,d['grub_mode'])
            if sha(image)!=d['new_image'] or sha(conf)!=d['new_config'] or sha(cfg)!=d['grub_after'] or drop.read_bytes() not in KNOWN_DROP_BYTES or (drop_preexisting and sha(drop)!=drop_preexisting_sha) or any(sha(p)!=guards[p] for p in (v,defaults,fallback_image)):raise RuntimeError('Progress activation readback failed.')
            native('grub-script-check',cfg,timeout=30)
        except BaseException:
            restore_progress(root,state,kernel,strict=True);raise
        print('Pars Progress configured; previous animation and initramfs backed up.')
        print('Quiet graphical compatibility applies to normal GRUB Linux entries; recovery entries and fallback images unchanged.')
        print('No GPU driver or EFI changes. No reboot. Visual confirmation still required.')
    finally:
        if work.exists():shutil.rmtree(work)


def configure_display(root,mode):
    """Switch only the known normal-entry console visibility arguments, with rollback."""
    if mode not in ('quiet','normal'):raise RuntimeError('Unknown boot display mode.')
    state=root/PROGRESS_STATE;safe(state,'dir');d=progress_journal(state)
    kernel=running_kernel();v,image=kernel_path(root,kernel);drop=root/PROGRESS_DROP;cfg=root/GRUB
    for path in (v,image,drop,cfg,state/'journal.json'):safe(path)
    if d['kernel']!=kernel or sha(v)!=d['kernel_sha'] or sha(image)!=d['new_image'] or sha(root/CONF)!=d['new_config']:
        raise RuntimeError('The active Pars Progress backup does not match the running kernel. No changes made.')
    defaults=root/'etc/default/grub';safe(defaults)
    old_drop=drop.read_bytes();old_grub=cfg.read_bytes();old_defaults_sha=sha(defaults);old_drop_snapshot=drop_snapshot(root);journal_path=state/'journal.json';old_journal=journal_path.read_bytes()
    current_args=next((item for item in KNOWN_PROGRESS_ARG_SETS if old_drop in (_drop_bytes(item),_drop_bytes(item,comment=False))),None)
    if current_args is None:raise RuntimeError('The Plymouth GRUB override is not a recognized Pars Motion configuration.')
    if d.get('drop_preexisting',False):
        if sha(drop)!=d.get('drop_preexisting_sha'):raise RuntimeError('The adopted Plymouth GRUB override changed externally; backup retained.')
    elif old_drop not in KNOWN_DROP_BYTES:
        raise RuntimeError('The Pars Motion Plymouth GRUB override changed externally; backup retained.')
    grub_args,normal_count=progress_args_in_grub(old_grub)
    if grub_args!=current_args:raise RuntimeError('GRUB arguments do not match the managed Plymouth drop-in. No changes made.')
    target_args=QUIET_PROGRESS_ARGS if mode=='quiet' else PROGRESS_ARGS
    new_drop=_drop_bytes(target_args,comment=old_drop.startswith(b'# Pars Motion: explicit quiet graphical Plymouth compatibility\n'))
    if new_drop==old_drop:
        print('Boot console visibility is already '+mode+'. No changes.');return
    backup_root=root/'var/lib/pars-motion-grub';safe(backup_root,'dir',missing=True);backup_root.mkdir(parents=True,exist_ok=True,mode=0o700)
    backup=Path(tempfile.mkdtemp(prefix='quiet-display-',dir=backup_root));os.chmod(backup,0o700)
    write_atomic(backup/'plymouth.cfg.before',old_drop,0o600)
    write_atomic(backup/'grub.cfg.before',old_grub,0o600)
    write_atomic(backup/'journal.before',old_journal,0o600)
    with tempfile.TemporaryDirectory(prefix='.pars-display-stage-',dir=root/'boot') as folder:
        work=Path(folder)
        candidate=generate_progress_grub(root,work,add=True,drop_bytes=new_drop)
        candidate=preserve_grub_locale(old_grub,candidate)
        check_progress_grub(old_grub,candidate)
        next_args,next_count=progress_args_in_grub(candidate)
        if next_args!=target_args or next_count!=normal_count:raise RuntimeError('Generated GRUB does not contain the requested console visibility mode.')
        candidate_path=work/'grub.after';write_atomic(candidate_path,candidate,0o600);native('grub-script-check',candidate_path,timeout=30)
        if drop.read_bytes()!=old_drop or cfg.read_bytes()!=old_grub or journal_path.read_bytes()!=old_journal or sha(defaults)!=old_defaults_sha or drop_snapshot(root)!=old_drop_snapshot:
            raise RuntimeError('Boot configuration changed during preparation. Nothing applied.')
        try:
            write_atomic(drop,new_drop,file_mode(drop))
            copy_atomic(candidate_path,cfg,file_mode(cfg))
            if d.get('drop_preexisting',False):
                d['drop_preexisting_sha']=hashlib.sha256(new_drop).hexdigest()
                write_atomic(journal_path,(json.dumps(d,ensure_ascii=False,indent=2)+'\n').encode(),file_mode(journal_path))
            if drop.read_bytes()!=new_drop or sha(cfg)!=sha(candidate_path) or progress_args_in_grub(cfg.read_bytes())!=(target_args,normal_count):
                raise RuntimeError('Boot display readback failed.')
            native('grub-script-check',cfg,timeout=30)
            progress_journal(state)
        except BaseException:
            write_atomic(drop,old_drop,file_mode(drop))
            write_atomic(cfg,old_grub,file_mode(cfg))
            write_atomic(journal_path,old_journal,file_mode(journal_path))
            raise
    print('Boot console visibility set to '+mode+'.')
    print('Updated '+str(normal_count)+' normal GRUB entries; recovery entries, theme, locale, Plymouth artwork and initramfs preserved.')
    print('Kernel and systemd messages remain in the system journal. No reboot.')


@contextmanager
def system_locks(root):
    """Serialize this operation and refuse active apt/dpkg transactions."""
    descriptors=[]
    try:
        paths=[(root/'run/lock/pars-motion-plymouth.lock',True),(root/'var/lib/dpkg/lock-frontend',False),(root/'var/lib/dpkg/lock',False)]
        for path,create in paths:
            safe(path,missing=create)
            fd=os.open(path,os.O_RDWR|os.O_NOFOLLOW|(os.O_CREAT if create else 0),0o600);descriptors.append(fd)
            try:fcntl.lockf(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except OSError:raise RuntimeError('Another package or Plymouth operation is active.')
        yield
    finally:
        for fd in reversed(descriptors):os.close(fd)


def operation(action,artwork_dir=None,display_mode=None):
    if action=='status':print(json.dumps(status(),ensure_ascii=False,indent=2));return 0
    if action not in ('activate','restore','diagnose','progress','display'):raise ValueError('Unknown Plymouth action.')
    if artwork_dir is not None and action!='progress':raise ValueError('Custom artwork is only valid for Pars Progress.')
    if action=='display' and display_mode not in ('quiet','normal'):raise ValueError('Choose quiet or normal boot display mode.')
    if display_mode is not None and action!='display':raise ValueError('Display mode is only valid for the display action.')
    if os.geteuid()==0:raise RuntimeError('Run Pars Motion as the normal desktop user.')
    args=['sudo','-A'] if os.environ.get('PARS_MOTION_GUI_AUTH')=='1' else ['sudo']
    command=[*args,'--','/usr/bin/python3','-I',str(Path(__file__).resolve()),action]
    if artwork_dir is not None:
        path=Path(artwork_dir)
        if not path.is_absolute():raise ValueError('Progress artwork directory must be absolute.')
        command.extend(['--artwork-dir',str(path)])
    if display_mode is not None:command.extend(['--mode',display_mode])
    return subprocess.run(command,check=False).returncode


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('action',choices=('activate','restore','diagnose','progress','display'));p.add_argument('--artwork-dir');p.add_argument('--mode',choices=('quiet','normal'));a=p.parse_args()
    if a.artwork_dir is not None and a.action!='progress':raise RuntimeError('Custom artwork is only valid for Pars Progress.')
    if a.action=='display' and a.mode not in ('quiet','normal'):raise RuntimeError('Choose quiet or normal boot display mode.')
    if a.action!='display' and a.mode is not None:raise RuntimeError('The display mode option is only valid for the display action.')
    if os.geteuid()!=0:raise RuntimeError('Administrator authorization required.')
    root=Path('/')
    if a.action=='diagnose':
        print(json.dumps(diagnose(root),ensure_ascii=False,indent=2));return
    with system_locks(root),shared_grub_lock(root):
        progress=root/PROGRESS_STATE;safe(progress,'dir',missing=True)
        if a.action=='display':configure_display(root,a.mode)
        elif a.action=='progress':activate_progress(root,running_kernel(),a.artwork_dir)
        elif a.action=='activate':
            if progress.exists():raise RuntimeError('Restore Pars Progress before selecting the previous spinner.')
            activate(root,running_kernel())
        elif progress.exists():restore_progress(root,progress,running_kernel())
        else:
            state=root/STATE;safe(state,'dir',missing=True)
            if not state.exists():print('No managed Plymouth change to restore.');return
            if journal(state)['kernel']!=running_kernel():
                raise RuntimeError('A different kernel is running. Boot the original kernel to restore the saved image; do not overwrite a newer initramfs.')
            rollback(root,state)


if __name__=='__main__':
    try:main()
    except (RuntimeError,OSError,ValueError,configparser.Error,subprocess.SubprocessError) as e:raise SystemExit('Plymouth: '+str(e))
