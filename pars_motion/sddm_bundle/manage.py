#!/usr/bin/env python3
"""Pars SDDM theme installer and explicit emergency rollback. No automatic activation."""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import sys
import tempfile

SLUGS = ('pars-glass', 'pars-neon', 'pars-anadolu', 'pars-minimal', 'pars-fluent', 'pars-flow', 'pars-flow-signature', 'pars-flow-pure', 'pars-flow-pure-slim')
HERE = Path(__file__).resolve().parent


def config_paths(root: Path):
    for folder in ('usr/lib/sddm/sddm.conf.d', 'etc/sddm.conf.d'):
        yield from sorted((root / folder).glob('*.conf'))
    yield root / 'etc/sddm.conf'


def effective_theme(root: Path):
    current, theme_dir = '', '/usr/share/sddm/themes'
    for p in config_paths(root):
        if not p.is_file():
            continue
        section = ''
        for line in p.read_text(encoding='utf-8', errors='replace').splitlines():
            line = line.strip()
            if not line or line.startswith(('#', ';')):
                continue
            if line.startswith('[') and ']' in line:
                section = line[1:line.index(']')].strip()
            elif section == 'Theme' and '=' in line:
                key, val = line.split('=', 1)
                if key.strip() == 'Current':
                    current = val.strip()
                elif key.strip() == 'ThemeDir':
                    theme_dir = val.strip()
    if not theme_dir.startswith('/') or '..' in Path(theme_dir).parts:
        raise RuntimeError('SDDM tema klasoru guvenli mutlak yol degil.')
    return current, theme_dir


def safe_directory(path: Path):
    """Refuse an existing symlink or a non-directory in the destination path."""
    for parent in [*reversed(path.parents), path]:
        if parent.is_symlink():
            raise RuntimeError(f'Sembolik bag iceren hedef reddedildi: {parent}')
        if parent.exists() and not parent.is_dir():
            raise RuntimeError(f'Klasor degil: {parent}')
    path.mkdir(parents=True, exist_ok=True)


def atomic_write(path: Path, content: bytes, mode: int):
    safe_directory(path.parent)
    if path.is_symlink() or (path.exists() and not path.is_file()):
        raise RuntimeError(f'Guvenli olmayan dosya: {path}')
    fd, temp = tempfile.mkstemp(prefix='.pars-', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as f:
            f.write(content)
            f.flush(); os.fsync(f.fileno())
        os.chmod(temp, mode)
        os.replace(temp, path)
    finally:
        Path(temp).unlink(missing_ok=True)


def verify_payload(source: Path):
    manifest = json.loads((source / 'payload.json').read_text(encoding='utf-8'))
    expected = {}
    for slug in SLUGS:
        folder = source / 'themes' / slug
        if not folder.is_dir() or folder.is_symlink():
            raise RuntimeError(f'Tema yok veya guvenli degil: {slug}')
        for p in folder.rglob('*'):
            if p.is_symlink() or not (p.is_file() or p.is_dir()):
                raise RuntimeError(f'Guvenli olmayan paket girdisi: {p}')
            if p.is_file():
                rel = p.relative_to(source).as_posix()
                expected[rel] = hashlib.sha256(p.read_bytes()).hexdigest()
        for p in ('Main.qml', 'metadata.desktop', 'preview.jpg', 'assets/background.jpg'):
            if not (folder / p).is_file():
                raise RuntimeError(f'Eksik tema dosyasi: {slug}/{p}')
        data = (folder / 'metadata.desktop').read_text(encoding='utf-8')
        if 'QtVersion=6\n' not in data or 'MainScript=Main.qml\n' not in data:
            raise RuntimeError(f'Gecersiz SDDM metadata: {slug}')
    if expected != manifest:
        raise RuntimeError('Tema dosyalari SHA256 manifestiyle eslesmiyor.')
    return len(expected)


def record_previous(root: Path):
    current, theme_dir = effective_theme(root)
    state = root / 'var/lib/pars-sddm/previous-theme.json'
    if current in SLUGS:
        if not state.is_file():
            raise RuntimeError('Pars temasi zaten secili, once eski temaya donun.')
        return state
    safe_directory(state.parent)
    # Remember the last non-Pars selection, never copy unrelated config or credentials.
    atomic_write(state, (json.dumps({'previous': current, 'theme_dir': theme_dir}, ensure_ascii=False) + '\n').encode(), 0o600)
    return state


def install(source: Path, root: Path = Path('/')):
    n = verify_payload(source)
    current, theme_dir = effective_theme(root)
    if theme_dir != '/usr/share/sddm/themes':
        raise RuntimeError('Ozel ThemeDir yapilandirmasi bulundu. Guvenlik icin kurulum durduruldu; tema dizini degistirilmedi.')
    target_dir = root / theme_dir.lstrip('/')
    # No overwrites; an identical installation is an idempotent no-op.
    # A different directory with the same name is not ours to replace.
    to_install = []
    for slug in SLUGS:
        src = source / 'themes' / slug
        dest = target_dir / slug
        if dest.is_symlink():
            raise RuntimeError(f'Sembolik bag hedefi reddedildi: {dest}')
        if dest.exists():
            if not dest.is_dir():
                raise RuntimeError(f'Tema hedefi klasor degil: {dest}')
            src_files = {p.relative_to(src).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in src.rglob('*') if p.is_file()}
            dst_files = {}
            for p in dest.rglob('*'):
                if p.is_symlink() or not (p.is_dir() or p.is_file()):
                    raise RuntimeError(f'Guvenli olmayan mevcut tema: {p}')
                if p.is_file():
                    dst_files[p.relative_to(dest).as_posix()] = hashlib.sha256(p.read_bytes()).hexdigest()
            # A user theme.conf.user may be written by KDE. Preserve it.
            dst_files.pop('theme.conf.user', None)
            if src_files != dst_files:
                raise RuntimeError(f'Farkli mevcut tema bulundu; uzerine yazilmadi: {dest}')
            print(f'Zaten kurulu: {slug}')
        else:
            to_install.append((src, dest))
    helper = root / 'usr/share/pars-sddm/restore.py'
    if helper.is_symlink() or (helper.exists() and (not helper.is_file() or helper.read_bytes() != (source / 'manage.py').read_bytes())):
        raise RuntimeError(f'Mevcut geri donus araci farkli; uzerine yazilmadi: {helper}')
    # Copy into a staging directory on the destination filesystem, then rename.
    safe_directory(target_dir)
    safe_directory(helper.parent)
    record_previous(root)
    if not helper.exists():
        atomic_write(helper, (source / 'manage.py').read_bytes(), 0o644)
    created = []
    stage = Path(tempfile.mkdtemp(prefix='.pars-sddm-', dir=target_dir))
    try:
        for src, dest in to_install:
            staged = stage / src.name
            shutil.copytree(src, staged, symlinks=False)
            for p in [staged, *staged.rglob('*')]:
                p.chmod(0o755 if p.is_dir() else 0o644)
            if dest.exists() or dest.is_symlink():
                raise RuntimeError(f'Kurulum sirasinda hedef ortaya cikti: {dest}')
            staged.rename(dest)
            created.append(dest)
            print(f'Kuruldu: {dest}')
    except BaseException:
        for dest in reversed(created):
            shutil.rmtree(dest)
        raise
    finally:
        shutil.rmtree(stage)
    print(f'{n} tema dosyasi dogrulandi. Etkin tema DEGISTIRILMEDI: {current or "SDDM varsayilani"}')
    print('Sistem Ayarlari > Renkler ve Temalar > Oturum Acma Ekrani (SDDM).')


def set_current(text: str, name: str) -> str:
    if any(x in name for x in ('\n','\r','/','\\','\x00')):
        raise RuntimeError('Gecersiz tema adi.')
    lines = text.splitlines(keepends=True)
    section = ''
    indices, headers = [], []
    for i, line in enumerate(lines):
        m = re.match(r'^\s*\[([^]]+)\]', line)
        if m:
            section = m.group(1).strip()
            if section == 'Theme':
                headers.append(i)
        elif section == 'Theme' and re.match(r'^\s*Current\s*=', line):
            indices.append(i)
    if indices:
        for i in indices:
            lines[i] = f'Current={name}\n'
    elif headers:
        i = headers[-1] + 1
        if not lines[i-1].endswith('\n'):
            lines[i-1] += '\n'
        lines.insert(i, f'Current={name}\n')
    else:
        if lines and not lines[-1].endswith('\n'):
            lines[-1] += '\n'
        lines.extend(['\n[Theme]\n', f'Current={name}\n'])
    return ''.join(lines)


def restore(root: Path = Path('/')):
    current, theme_dir = effective_theme(root)
    if current not in SLUGS:
        print(f'Pars temasi etkin degil ({current or "SDDM varsayilani"}); ayarlara dokunulmadi.')
        return
    state = root / 'var/lib/pars-sddm/previous-theme.json'
    previous = ''
    if state.is_file() and not state.is_symlink():
        try:
            saved = json.loads(state.read_text(encoding='utf-8'))
            previous = saved.get('previous', '') if isinstance(saved, dict) else ''
        except (OSError, ValueError):
            print('Eski tema kaydi okunamadi; SDDM yerlesik varsayilani kullanilacak.')
    if previous in SLUGS or not isinstance(previous, str) or any(x in previous for x in ('\n','\r','/','\\','\x00')) or previous in ('.','..'):
        previous = ''
    if previous and not (root / theme_dir.lstrip('/') / previous / 'metadata.desktop').is_file():
        print('Eski tema artik mevcut degil; SDDM yerlesik varsayilani seciliyor.')
        previous = ''
    dest = root / 'etc/sddm.conf'
    if dest.is_symlink() or (dest.exists() and not dest.is_file()):
        raise RuntimeError('/etc/sddm.conf sembolik bag veya normal dosya degil; otomatik degistirilmedi.')
    # Back up the file as it is immediately before explicit restoration.
    # The backup is root-only and is not a broad config rollback.
    if dest.exists():
        backup = root / 'var/lib/pars-sddm/sddm.conf.before-restore'
        atomic_write(backup, dest.read_bytes(), 0o600)
    before = dest.read_text(encoding='utf-8') if dest.exists() else ''
    after = set_current(before, previous)
    mode = stat.S_IMODE(dest.stat().st_mode) if dest.exists() else 0o644
    atomic_write(dest, after.encode(), mode)
    print(f'Geri donuldu: {previous or "SDDM yerlesik varsayilani"}. Yalniz [Theme] Current degistirildi.')
    print('Oturum ve servis yeniden baslatilmadi. Gerekirse calismalarinizi kaydettikten sonra yeniden baslatin.')


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('action', nargs='?', default='restore' if Path(__file__).name == 'restore.py' else 'install', choices=['install','restore','verify'])
    a = ap.parse_args()
    try:
        if a.action == 'verify':
            print(f'{verify_payload(HERE)} tema dosyasi: SHA256 dogrulandi.')
            return 0
        if os.geteuid() != 0:
            raise RuntimeError('Bu islem icin sudo gereklidir.')
        if a.action == 'install':
            if not shutil.which('sddm-greeter-qt6'):
                raise RuntimeError('Qt 6 SDDM greeter bulunamadi. Hicbir sistem dosyasi degistirilmedi.')
            install(HERE)
        else:
            restore()
        return 0
    except Exception as exc:
        print(f'HATA: {exc}', file=sys.stderr)
        return 1

if __name__ == '__main__':
    sys.exit(main())
