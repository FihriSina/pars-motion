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
import tempfile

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


def spinner_config(data):
    """Change only [Daemon] Theme and ShowDelay; preserve unrelated config/comments."""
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
        out.extend(['\n[Daemon]\n','Theme=spinner\n','ShowDelay=0\n'])
    else:
        if not out[insert-1].endswith('\n'):out[insert-1]+='\n'
        out[insert:insert]=['Theme=spinner\n','ShowDelay=0\n']
    result=''.join(out).encode('utf-8');after=parser_conf(result)
    def unrelated(p):return {s:{k:v for k,v in p.items(s,raw=True) if s!='Daemon' or k not in ('Theme','ShowDelay')} for s in p.sections() if s!='Daemon' or any(k not in ('Theme','ShowDelay') for k in p[s])}
    if unrelated(before)!=unrelated(after) or theme_value(result)!='spinner':raise RuntimeError('Unexpected Plymouth configuration change.')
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
    info={'kernel':kernel,'theme':None,'ready':False,'reason':'','splash':False}
    try:
        data=(root/'proc/cmdline').read_text().split()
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


def compare_members(old,new,kernel,descriptor,plugin,frames):
    lost=sorted(p for p in old-new if not visual_member(p))
    if lost:raise RuntimeError('Candidate would remove non-theme archive members: '+', '.join(lost[:8]))
    if not any(re.match(r'(?:usr/)?lib/modules/'+re.escape(kernel)+r'/',p) for p in new):raise RuntimeError('Candidate is missing running-kernel modules.')
    if not {'init','scripts/init-premount/plymouth','usr/bin/plymouth','usr/sbin/plymouthd',descriptor,plugin}<=new:
        raise RuntimeError('Candidate is missing Plymouth boot hooks or native spinner.')
    if not set(frames)<=new:raise RuntimeError('Candidate is missing native animation frames.')


def build_candidate(root,config,image,kernel):
    if root!=Path('/'):raise RuntimeError('Native build only on the actual system.')
    # Bind only the staged config inside a private mount namespace. The live file
    # remains untouched even if mkinitramfs fails or is killed.
    native('unshare','--mount','--propagation','private','--','/bin/sh','-eu','-c',
        '/usr/bin/mount --bind "$1" /etc/plymouth/plymouthd.conf; exec /usr/sbin/mkinitramfs -o "$2" "$3"',
        'pars-plymouth',config,image,kernel)


def verify_candidate(root,image,original,kernel,descriptor,plugin,frames,temp):
    compare_members(listing(original),listing(image),kernel,descriptor.relative_to(root).as_posix(),plugin.relative_to(root).as_posix(),[p.relative_to(root).as_posix() for p in frames])
    dest=temp/'extracted';dest.mkdir(mode=0o700)
    try:
        native('unmkinitramfs',image,dest,timeout=300)
        paths=[dest/CONF,dest/'main'/CONF]
        found=[p for p in paths if p.is_file() and not p.is_symlink()]
        if len(found)!=1:raise RuntimeError('Candidate Plymouth config missing or ambiguous.')
        cfg=parser_conf(found[0].read_bytes())
        if cfg.get('Daemon','Theme',fallback='')!='spinner' or cfg.get('Daemon','ShowDelay',fallback='')!='0':raise RuntimeError('Candidate does not select spinner immediately.')
    finally:shutil.rmtree(dest)


def file_mode(path):return stat.S_IMODE(path.stat().st_mode)


def journal(state):
    safe(state,'dir');safe(state/'journal.json');data=json.loads((state/'journal.json').read_text())
    if data.get('version')!=1:raise RuntimeError('Unknown Plymouth rollback journal.')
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


def operation(action):
    if action=='status':print(json.dumps(status(),ensure_ascii=False,indent=2));return 0
    if action not in ('activate','restore'):raise ValueError('Unknown Plymouth action.')
    if os.geteuid()==0:raise RuntimeError('Run Pars Motion as the normal desktop user.')
    args=['sudo','-A'] if os.environ.get('PARS_MOTION_GUI_AUTH')=='1' else ['sudo']
    return subprocess.run([*args,'--','/usr/bin/python3','-I',str(Path(__file__).resolve()),action],check=False).returncode


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('action',choices=('activate','restore'));a=p.parse_args()
    if os.geteuid()!=0:raise RuntimeError('Administrator authorization required.')
    root=Path('/')
    with system_locks(root):
        if a.action=='activate':activate(root,running_kernel())
        else:
            state=root/STATE;safe(state,'dir',missing=True)
            if not state.exists():print('No managed Plymouth change to restore.');return
            if journal(state)['kernel']!=running_kernel():
                raise RuntimeError('A different kernel is running. Boot the original kernel to restore the saved image; do not overwrite a newer initramfs.')
            rollback(root,state)


if __name__=='__main__':
    try:main()
    except (RuntimeError,OSError,ValueError,configparser.Error,subprocess.SubprocessError) as e:raise SystemExit('Plymouth: '+str(e))
