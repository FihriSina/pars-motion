#!/usr/bin/env python3
"""Reversible update of only the known Pars SDDM Main.qml files."""
import argparse, hashlib, json, os, tempfile
from pathlib import Path
HERE=Path(__file__).resolve().parent
THEME_ROOT=Path('usr/share/sddm/themes')
SLUGS=('pars-glass', 'pars-neon', 'pars-anadolu', 'pars-minimal', 'pars-fluent', 'pars-flow', 'pars-flow-signature', 'pars-flow-pure')
SUFFIX='.pars-sddm-1.0.3.bak'

def sha(data): return hashlib.sha256(data).hexdigest()
def manifest():
    m=json.loads((HERE/'manifest.json').read_text())
    if m.get('version')!='1.0.5' or set(m['themes'])!=set(SLUGS): raise RuntimeError('Manifest gecersiz.')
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
    base=root/THEME_ROOT
    # Refuse symlinks in the target tree, not only the final file.
    for parent in [base,*[p for p in base.parents if p!=root and root in p.parents]]: check_path(parent,'dir')
    result=[]
    for slug,meta in manifest().items():
        directory=base/slug
        if not meta['accepted_sha256']:
            # New-only themes have no pre-1.0.4 QML backup.
            continue
        check_path(directory,'dir')
        dest=directory/'Main.qml'; check_path(dest,'file')
        original=dest.read_bytes(); h=sha(original); new=meta['new_sha256']; accepted=meta['accepted_sha256']
        backup=dest.with_name(dest.name+SUFFIX)
        if backup.is_symlink() or (backup.exists() and (not backup.is_file() or sha(backup.read_bytes()) not in accepted)):
            raise RuntimeError(f'{slug}: Yedek guvenli degil.')
        if restore:
            if h in accepted: continue
            if h!=new: raise RuntimeError(f'{slug}: Geri donus icin beklenen dosyalar yok.')
            if not backup.is_file():
                print(f'{slug}: Onceki QML yedegi yok; tema korunuyor.')
                continue
            payload=backup.read_bytes()
        else:
            if h==new:
                if not backup.is_file(): raise RuntimeError(f'{slug}: Geri donus yedegi eksik.')
                continue
            if h not in accepted: raise RuntimeError(f'{slug}: Main.qml farkli veya elle degistirilmis. Hicbir dosya degistirilmedi.')
            if backup.exists() and sha(backup.read_bytes())!=h: raise RuntimeError(f'{slug}: Yedek ile mevcut dosya farkli.')
            source=HERE/'themes'/slug/'Main.qml'; check_path(source,'file'); payload=source.read_bytes()
            if sha(payload)!=new: raise RuntimeError(f'{slug}: Paket hash uyusmuyor.')
            for asset in ('background.jpg','person.png','pardus.png','lock.png','eye.png','eye-off.png','monitor.png','keyboard.png','power.png','reboot.png','sleep.png'):
                check_path(directory/'assets','dir'); check_path(directory/'assets'/asset,'file')
        result.append((slug,dest,backup,original,payload,dest.stat().st_mode&0o777))
    return result

def change(root=Path('/'),restore=False):
    todo=plan(root,restore); done=[]
    try:
        for slug,dest,backup,original,payload,mode in todo:
            if not restore and not backup.exists(): atomic(backup,original,mode)
            atomic(dest,payload,mode); done.append((dest,original,mode))
            print(('Geri alindi: ' if restore else 'Guncellendi: ')+slug)
    except BaseException:
        for dest,original,mode in reversed(done): atomic(dest,original,mode)
        raise
    print(f'{len(done)} tema islemi tamamlandi. SDDM yapilandirmasi, PAM, servis ve aktif tema degistirilmedi.')
    return len(done)

def main():
    ap=argparse.ArgumentParser(description=__doc__); ap.add_argument('action',choices=['check','install','restore']); ap.add_argument('--root',type=Path,default=Path('/'),help=argparse.SUPPRESS); a=ap.parse_args()
    if a.action!='check' and a.root==Path('/') and os.geteuid()!=0: raise SystemExit('Yazma icin sudo gerekir.')
    if a.action=='check': print(f'{len(plan(a.root))} tema guncellemeye hazir.'); return
    change(a.root,a.action=='restore')
if __name__=='__main__':
    try: main()
    except Exception as e: raise SystemExit('HATA: '+str(e))
