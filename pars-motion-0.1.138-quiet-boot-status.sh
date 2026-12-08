#!/bin/sh
# Hide routine systemd boot/shutdown status text while preserving failures.
# Updates only the exact Pars Motion Plymouth drop-in and its adopted rollback checksum.
set -eu

if [ "$(id -u)" -ne 0 ]; then
    if ! command -v sudo >/dev/null 2>&1; then
        echo "sudo is required for this system configuration change." >&2
        exit 1
    fi
    exec sudo -- /bin/sh "$0" --root
fi

if [ "${1:-}" != "--root" ]; then
    echo "Internal invocation error." >&2
    exit 1
fi

/usr/bin/python3 - <<'PY'
from pathlib import Path
import hashlib, json, os, re, shlex, shutil, subprocess, tempfile, time

CFG = Path('/etc/default/grub.d/98-pars-motion-plymouth.cfg')
GRUB = Path('/boot/grub/grub.cfg')
JOURNAL = Path('/boot/.pars-motion-progress/journal.json')
BACKUP_ROOT = Path('/var/lib/pars-motion-grub')
AUTO = ('plymouth.ignore-udev', 'loglevel=3', 'systemd.show_status=auto',
        'rd.systemd.show_status=auto', 'vt.global_cursor_default=0')
ERROR = ('plymouth.ignore-udev', 'loglevel=3', 'systemd.show_status=error',
         'rd.systemd.show_status=error', 'vt.global_cursor_default=0')
PREFIX = b'# Pars Motion: explicit quiet graphical Plymouth compatibility\n'

def drop(args, comment):
    line = ('GRUB_CMDLINE_LINUX_DEFAULT="${GRUB_CMDLINE_LINUX_DEFAULT} ' + ' '.join(args) + '"\n').encode()
    return (PREFIX if comment else b'') + line

def safe_regular(path):
    for parent in (*reversed(path.parents), path):
        if parent.is_symlink():
            raise RuntimeError(f'Unsafe symbolic link: {parent}')
    if not path.is_file():
        raise RuntimeError(f'Expected a regular file: {path}')

def digest(data):
    return hashlib.sha256(data).hexdigest()

def atomic(path, data, mode):
    fd, name = tempfile.mkstemp(prefix='.pars-quiet-', dir=str(path.parent))
    try:
        with os.fdopen(fd, 'wb') as stream:
            os.fchmod(stream.fileno(), mode)
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(name, path)
        dfd = os.open(path.parent, os.O_DIRECTORY)
        try:
            os.fsync(dfd)
        finally:
            os.close(dfd)
    finally:
        Path(name).unlink(missing_ok=True)

def section_lines(data):
    section = ''
    for line in data.splitlines(keepends=True):
        stripped = line.strip()
        if stripped.startswith('### BEGIN /etc/grub.d/'):
            section = stripped.split('/')[-1].split(' ')[0]
        yield section, line
        if stripped.startswith('### END /etc/grub.d/'):
            section = ''

def normalize_grub(data, expected_status):
    out = []
    normal_count = 0
    for section, line in section_lines(data):
        stripped = line.strip()
        if section == '10_linux' and re.match(r'^linux(?:efi)?\s', stripped):
            tokens = shlex.split(stripped, comments=False)
            if len(tokens) >= 3 and tokens[1].rsplit('/', 1)[-1].startswith('vmlinuz-'):
                args = tokens[2:]
                recovery = any(x in args for x in ('recovery', 'single', 'rescue', 'emergency',
                    'systemd.unit=rescue.target', 'systemd.unit=emergency.target'))
                if not recovery:
                    normal_count += 1
                    status_a = [x for x in args if x.startswith('systemd.show_status=')]
                    status_b = [x for x in args if x.startswith('rd.systemd.show_status=')]
                    if status_a != [f'systemd.show_status={expected_status}'] or status_b != [f'rd.systemd.show_status={expected_status}']:
                        raise RuntimeError('A normal Linux GRUB entry has an unexpected systemd status argument.')
                    line = re.sub(rb'systemd[.]show_status=(?:auto|error)', b'systemd.show_status=STATUS', line)
                    line = re.sub(rb'rd[.]systemd[.]show_status=(?:auto|error)', b'rd.systemd.show_status=STATUS', line)
        out.append(line)
    if normal_count < 1:
        raise RuntimeError('No normal Linux GRUB entries were verified.')
    return b''.join(out), normal_count

for path in (CFG, GRUB, JOURNAL):
    safe_regular(path)
old_drop = CFG.read_bytes()
if old_drop not in (drop(AUTO, False), drop(AUTO, True)):
    raise RuntimeError('The Plymouth GRUB drop-in is not the exact known auto-status version. No changes made.')
old_grub = GRUB.read_bytes()
old_journal = JOURNAL.read_bytes()
journal = json.loads(old_journal.decode('utf-8'))
if journal.get('drop_preexisting') is not True:
    raise RuntimeError('The active Plymouth rollback record does not own a pre-existing drop-in. No changes made.')
if journal.get('drop_preexisting_sha') != digest(old_drop):
    raise RuntimeError('The Plymouth rollback checksum does not match the current drop-in. No changes made.')
normalize_grub(old_grub, 'auto')
old_theme = [line.strip() for line in old_grub.decode('utf-8').splitlines() if line.strip().startswith('set theme=')]
old_lang = [line.strip() for line in old_grub.decode('utf-8').splitlines() if line.strip().startswith('set lang=')]
if len(old_theme) != 1 or 'set lang=tr_TR' not in old_lang:
    raise RuntimeError('The existing GRUB theme or Turkish locale could not be verified. No changes made.')

stamp = time.strftime('%Y%m%d-%H%M%S')
BACKUP_ROOT.mkdir(mode=0o700, parents=True, exist_ok=True)
if BACKUP_ROOT.is_symlink():
    raise RuntimeError('Unsafe GRUB backup directory symlink.')
backup = BACKUP_ROOT / ('quiet-status-' + stamp)
backup.mkdir(mode=0o700)
shutil.copy2(CFG, backup / 'plymouth.cfg.before')
shutil.copy2(GRUB, backup / 'grub.cfg.before')
shutil.copy2(JOURNAL, backup / 'journal.before')

new_drop = drop(ERROR, old_drop.startswith(PREFIX))
try:
    atomic(CFG, new_drop, CFG.stat().st_mode & 0o777)
    subprocess.run(['/usr/sbin/update-grub'], check=True, timeout=180)
    new_grub = GRUB.read_bytes()
    normalize_grub(new_grub, 'error')
    normalized_old, old_count = normalize_grub(old_grub, 'auto')
    normalized_new, new_count = normalize_grub(new_grub, 'error')
    if old_count != new_count or normalized_old != normalized_new:
        raise RuntimeError('GRUB changed beyond the two requested systemd status values.')
    new_theme = [line.strip() for line in new_grub.decode('utf-8').splitlines() if line.strip().startswith('set theme=')]
    new_lang = [line.strip() for line in new_grub.decode('utf-8').splitlines() if line.strip().startswith('set lang=')]
    if new_theme != old_theme or 'set lang=tr_TR' not in new_lang:
        raise RuntimeError('The GRUB theme or Turkish locale changed unexpectedly.')
    subprocess.run(['/usr/bin/grub-script-check', str(GRUB)], check=True, timeout=30)
    journal['drop_preexisting_sha'] = digest(new_drop)
    atomic(JOURNAL, (json.dumps(journal, ensure_ascii=False, indent=2) + '\n').encode(), JOURNAL.stat().st_mode & 0o777)
except Exception:
    atomic(CFG, (backup / 'plymouth.cfg.before').read_bytes(), CFG.stat().st_mode & 0o777)
    atomic(GRUB, (backup / 'grub.cfg.before').read_bytes(), GRUB.stat().st_mode & 0o777)
    atomic(JOURNAL, (backup / 'journal.before').read_bytes(), JOURNAL.stat().st_mode & 0o777)
    raise

print('Routine systemd status messages suppressed; error messages remain enabled.')
print(f'Updated {new_count} normal GRUB entries. Recovery entries, GRUB theme and Turkish locale preserved.')
print(f'Rollback journal checksum updated. Backup: {backup}')
print('No initramfs, Plymouth artwork, GPU settings or EFI files changed. No reboot performed.')
PY
