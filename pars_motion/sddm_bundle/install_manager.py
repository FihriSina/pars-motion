#!/usr/bin/env python3
"""Explicit, narrowly scoped install/select/restore for the 1.0.10 collection.
No daemon, login, PAM, keyboard, session or auto-login configuration is changed.
"""
from pathlib import Path
import argparse, hashlib, json, os, shutil, stat, tempfile, fcntl
from manage import (SLUGS, HERE, effective_theme, verify_payload, safe_directory,
                    atomic_write, record_previous, set_current, restore)
from update import manifest, change, SUFFIX, backup_suffix


def destination(root):
    _, directory=effective_theme(root)
    if directory!='/usr/share/sddm/themes': raise RuntimeError('Custom SDDM ThemeDir: use KDE settings; no changes made.')
    return root/directory.lstrip('/')


def check_collection(root, allow_missing=True, slugs=SLUGS):
    verify_payload(HERE)
    base=destination(root)
    # Do not accept a symlink anywhere in an existing target path.
    for p in (base,*base.parents):
        if p.is_symlink(): raise RuntimeError('Symlinked theme directory: '+str(p))
    approved=manifest(); plan=[]
    for slug in slugs:
        if slug not in SLUGS: raise ValueError('Unknown Pars SDDM theme.')
        src=HERE/'themes'/slug; dest=base/slug
        if dest.is_symlink(): raise RuntimeError('Symlinked theme: '+slug)
        if not dest.exists():
            if not allow_missing: raise RuntimeError('Theme not installed: '+slug)
            plan.append((src,dest,'new')); continue
        if not dest.is_dir(): raise RuntimeError('Invalid theme directory: '+slug)
        main=dest/'Main.qml'
        if main.is_symlink() or not main.is_file():raise RuntimeError('Missing or unsafe Main.qml: '+str(main))
        old_main=hashlib.sha256(main.read_bytes()).hexdigest()
        # New nonexecutable SVG assets may be added only to a known older theme.
        additions=approved[slug].get('added_files',{})
        # Preserve local theme.conf.user, backup files, and all other themes.
        # Never replace an externally edited asset or executable QML file.
        for file in src.rglob('*'):
            relative=file.relative_to(src); target=dest/relative
            if target.is_symlink(): raise RuntimeError('Symlinked theme file: '+str(target))
            if file.is_dir():
                if not target.is_dir(): raise RuntimeError('Missing theme directory: '+str(target))
                continue
            if not target.is_file():
                rel=relative.as_posix()
                if (allow_missing and not target.exists() and old_main in approved[slug]['accepted_sha256']
                        and rel in additions and relative.parts[0]=='assets' and relative.suffix=='.svg'
                        and hashlib.sha256(file.read_bytes()).hexdigest()==additions[rel]):
                    plan.append((file,target,'add'));continue
                raise RuntimeError('Missing theme file: '+str(target))
            current=hashlib.sha256(target.read_bytes()).hexdigest()
            expected=hashlib.sha256(file.read_bytes()).hexdigest()
            if current!=expected:
                rel=relative.as_posix()
                accepted=approved[slug].get('previous_files',{}).get(rel)
                allowed={accepted} if accepted else set()
                if rel=='Main.qml':allowed.update(approved[slug]['accepted_sha256'])
                if not allow_missing or current not in allowed:
                    raise RuntimeError(('Unknown or old Main.qml: ' if rel=='Main.qml' else 'Externally modified or unknown theme file: ')+str(target))
                backup=target.with_name(target.name+backup_suffix(target.relative_to(base).parts[0]))
                if backup.is_symlink() or (backup.exists() and (not backup.is_file() or backup.read_bytes()!=target.read_bytes())):
                    raise RuntimeError('Conflicting theme backup: '+str(backup))
                plan.append((file,target,'update'))
        # Unknown QML imports could override an installed theme's behaviour.
        for item in dest.rglob('*'):
            if item.is_symlink(): raise RuntimeError('Symlinked theme asset: '+str(item))
            if item.is_file() and item.suffix in ('.qml','.js','.so') and not (src/item.relative_to(dest)).is_file():
                raise RuntimeError('Unexpected executable theme file: '+str(item))
    return base,plan


def install(root=Path('/')):
    base,plan=check_collection(root)
    helper=root/'usr/share/pars-sddm/restore.py'
    helper_data=(HERE/'manage.py').read_bytes()
    helper_previous=None
    if helper.is_symlink() or (helper.exists() and not helper.is_file()):
        raise RuntimeError('Unsafe recovery helper; no files changed.')
    if helper.exists() and helper.read_bytes()!=helper_data:
        old=helper.read_bytes()
        # Accept only byte-identical recovery helpers shipped in 1.0.3 through 1.0.5.
        if hashlib.sha256(old).hexdigest() not in ('7d0897b45fb796a2efa46027280ec27e3b2d1b988818d4aedd06a20d6c8efdac', '0dd341b8cf7cf7e8a9fad64361d14800ad249bb2729684cf67df2ffdfd922050', '00d1ab49df7c12403a818e1b9cbeae7fff5f4beceffa1ad4f932b8d10dc0862b'):
            raise RuntimeError('Existing recovery helper differs; no files changed.')
        helper_previous=(old,stat.S_IMODE(helper.stat().st_mode))
    # No configuration writes, including no change of current theme.
    safe_directory(base); safe_directory(helper.parent)
    stage=Path(tempfile.mkdtemp(prefix='.pars-motion-sddm-',dir=base)); created=[]; added=[]; modified=[]; helper_created=False
    try:
        # Assets must exist before any new QML starts referring to them.
        for src,dest,operation in sorted(plan,key=lambda entry:{'new':0,'add':1,'update':2}[entry[2]]):
            if operation=='new':
                staged=stage/dest.name; shutil.copytree(src,staged)
                for p in (staged,*staged.rglob('*')): p.chmod(0o755 if p.is_dir() else 0o644)
                if dest.exists() or dest.is_symlink(): raise RuntimeError('Theme appeared during installation.')
                staged.rename(dest); created.append(dest)
            elif operation=='add':
                if dest.exists() or dest.is_symlink():raise RuntimeError('Theme asset appeared during installation: '+str(dest))
                atomic_write(dest,src.read_bytes(),0o644);added.append(dest)
            else:
                target=dest; old=target.read_bytes(); mode=stat.S_IMODE(target.stat().st_mode)
                backup=target.with_name(target.name+backup_suffix(target.relative_to(base).parts[0]))
                if backup.is_symlink() or (backup.exists() and (not backup.is_file() or backup.read_bytes()!=old)):
                    raise RuntimeError('Conflicting theme backup: '+str(backup))
                if not backup.exists(): atomic_write(backup,old,mode)
                atomic_write(target,src.read_bytes(),mode); modified.append((target,old,mode))
        if not helper.exists():
            atomic_write(helper,helper_data,0o644);helper_created=True
        elif helper_previous is not None:
            atomic_write(helper,helper_data,helper_previous[1])
        check_collection(root,False)
    except BaseException:
        for target,old,mode in reversed(modified): atomic_write(target,old,mode)
        for path in reversed(added): path.unlink()
        for path in reversed(created): shutil.rmtree(path)
        if helper_created:helper.unlink()
        elif helper_previous is not None:atomic_write(helper,*helper_previous)
        raise
    finally: shutil.rmtree(stage)
    print('Nine Pars SDDM themes (1.0.10 collection; vector icons and unboxed authentication status) installed or already current. Active theme unchanged.')


def activate(slug, root=Path('/')):
    if slug not in SLUGS: raise ValueError('Unknown theme.')
    check_collection(root,False,(slug,))
    current,_=effective_theme(root)
    if current==slug: print('Theme already selected.'); return
    dest=root/'etc/sddm.conf'
    if dest.is_symlink() or (dest.exists() and not dest.is_file()): raise RuntimeError('Unsafe SDDM configuration path.')
    before=dest.read_bytes() if dest.exists() else None
    mode=stat.S_IMODE(dest.stat().st_mode) if dest.exists() else 0o644
    # Keep last non-Pars theme; switch among Pars themes without replacing it.
    record_previous(root)
    state=root/'var/lib/pars-sddm/sddm.conf.before-pars-motion'
    if before is not None: atomic_write(state,before,0o600)
    try:
        atomic_write(dest,set_current((before or b'').decode('utf-8'),slug).encode('utf-8'),mode)
        if effective_theme(root)[0]!=slug: raise RuntimeError('Theme configuration verification failed.')
    except BaseException:
        if before is None: dest.unlink(missing_ok=True)
        else: atomic_write(dest,before,mode)
        raise
    print('Selected:',slug,'(next normal SDDM start; no reboot or service restart).')


def main():
    p=argparse.ArgumentParser();p.add_argument('action',choices=('install','activate','restore','rollback'));p.add_argument('slug',nargs='?',choices=SLUGS);a=p.parse_args()
    if os.geteuid()!=0: raise SystemExit('Administrator authorization is required.')
    # Serialize only Pars SDDM operations; existing recovery state is preserved.
    root=Path('/'); lock=root/'var/lib/pars-sddm/operation.lock';safe_directory(lock.parent)
    fd=os.open(lock,os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,'w') as f:
        fcntl.flock(f,fcntl.LOCK_EX)
        if a.action=='install': install(root)
        elif a.action=='activate': activate(a.slug,root)
        elif a.action=='rollback': change(root,restore=True)
        else: restore(root)
if __name__=='__main__':
    try:main()
    except Exception as e:raise SystemExit('SDDM: '+str(e))
