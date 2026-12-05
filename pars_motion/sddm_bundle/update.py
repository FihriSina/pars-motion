#!/usr/bin/env python3
"""Reversible update of known Pars SDDM theme files."""
import argparse, hashlib, json, os, tempfile
from pathlib import Path
HERE=Path(__file__).resolve().parent
THEME_ROOT=Path('usr/share/sddm/themes')
SLUGS=('pars-glass', 'pars-neon', 'pars-anadolu', 'pars-minimal', 'pars-fluent', 'pars-flow', 'pars-flow-signature', 'pars-flow-pure', 'pars-flow-pure-slim')
SUFFIX='.pars-sddm-1.0.6.bak'

def backup_suffix(slug):
    return '.pars-sddm-1.0.7.bak' if slug=='pars-flow-pure' else SUFFIX

def sha(data): return hashlib.sha256(data).hexdigest()
def manifest():
    m=json.loads((HERE/'manifest.json').read_text())
    if m.get('version')!='1.0.7' or set(m['themes'])!=set(SLUGS): raise RuntimeError('Manifest gecersiz.')
    return m['themes']
def check_path(p,kind):
    if p.is_symlink() or (kind=='dir' and not p.is_dir()) or (kind=='file' and not p.is_file()):
        raise RuntimeError(f'Guvenli olmayan veya eksik dosya: {p}')
def atomic(path,data,mode=0o644):
    if path.is_symlink() or (path.exists() and not path.is_file()): raise RuntimeError(f'Guvenli olmayan hedef: {path}')
    fd,name=tempfile.mkstemp(prefix='.pars-',dir=path.parent)
    try:
        with os.fdopen(fd,'wb') as f:
            f.write(data); f.flush(); os.fsync(f.fileno())
        os.chmod(name,mode); os.replace(name,path)
    finally: Path(name).unlink(missing_ok=True)
def plan(root,restore=False):
    from manage import verify_payload, effective_theme
    verify_payload(HERE)
    if not restore:
        from install_manager import check_collection
        return check_collection(root)[1]
    if effective_theme(root)[1]!='/usr/share/sddm/themes':raise RuntimeError('Custom ThemeDir; no files changed.')
    base=root/THEME_ROOT
    for parent in (base,*base.parents):check_path(parent,'dir')
    result=[]
    for slug,meta in manifest().items():
        directory=base/slug
        if not directory.exists() and not directory.is_symlink():continue
        check_path(directory,'dir')
        for rel,prior in meta.get('previous_files',{}).items():
            dest=directory/rel; check_path(dest,'file')
            backup=dest.with_name(dest.name+backup_suffix(slug))
            if backup.is_symlink():raise RuntimeError('Unsafe backup: '+str(backup))
            if not backup.exists():continue  # Fresh install; leave it in place.
            check_path(backup,'file')
            allowed={prior}
            if rel=='Main.qml':allowed.update(meta['accepted_sha256'])
            payload=backup.read_bytes()
            if sha(payload) not in allowed:raise RuntimeError('Unknown backup: '+str(backup))
            original=dest.read_bytes(); current=sha(original)
            if original==payload:continue
            if current!=sha((HERE/'themes'/slug/rel).read_bytes()):
                raise RuntimeError('External change; rollback refused: '+str(dest))
            result.append((slug,dest,backup,original,payload,dest.stat().st_mode&0o777))
    return result

def change(root=Path('/'),restore=False):
    if not restore:
        from install_manager import install
        return install(root)
    todo=plan(root,True); done=[]
    try:
        for slug,dest,backup,original,payload,mode in todo:
            atomic(dest,payload,mode); done.append((dest,original,mode))
            if dest.read_bytes()!=payload:raise RuntimeError('Rollback readback failed: '+str(dest))
            print('Restored: '+slug+'/'+dest.name)
    except BaseException:
        for dest,original,mode in reversed(done): atomic(dest,original,mode)
        raise
    print(f'{len(done)} files restored. Active selection, new themes and SDDM settings unchanged.')
    return len(done)

def main():
    ap=argparse.ArgumentParser(description=__doc__); ap.add_argument('action',choices=['check','install','restore']); ap.add_argument('--root',type=Path,default=Path('/'),help=argparse.SUPPRESS); a=ap.parse_args()
    if a.action!='check' and a.root==Path('/') and os.geteuid()!=0: raise SystemExit('Yazma icin sudo gerekir.')
    if a.action=='check': print(f'{len(plan(a.root))} tema guncellemeye hazir.'); return
    change(a.root,a.action=='restore')
if __name__=='__main__':
    try: main()
    except Exception as e: raise SystemExit('HATA: '+str(e))
