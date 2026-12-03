"""Coordinated, explicit upgrade of the two existing user-local KWin cursor effects."""
from __future__ import annotations

import fcntl
import os
from pathlib import Path
import shutil
import tempfile

from .fast_shake import FastShakeController, TRIGGER_MARKER
from .scroll_cursor import CapsuleController, ScrollCursorError

MARKERS = {
    'parsfastshake': (TRIGGER_MARKER, b'PARS_FAST_SHAKE_SCROLL_HOLD_V1'),
    'capsulescroll': (b'PARS_CAPSULE_SCROLL_GUARD_V1',),
}


def compatible_binary(data, effect):
    return data.startswith(b'\x7fELF') and all(marker in data for marker in MARKERS[effect])


def local_library(controller, *, required=False):
    state = controller.status()
    if state.error or not state.compatible:
        raise ScrollCursorError(state.error or 'Only KWin 6.3.6 Wayland is supported.')
    path = controller.plugin_path()
    if not path.exists() and not path.is_symlink():
        if state.installed or state.available or required:
            raise ScrollCursorError(f'No user-local {controller.effect} library found; system libraries are not replaced.')
        return None
    if path.is_symlink() or path.resolve() != path.absolute() or not path.is_file() or path.stat().st_uid != os.geteuid():
        raise ScrollCursorError(f'Unsafe or non-user-owned plugin path: {path}')
    if not path.read_bytes().startswith(b'\x7fELF'):
        raise ScrollCursorError(f'Existing plugin is not an ELF library: {path}')
    return path


def compile_effect(controller, build):
    source = Path(__file__).resolve().parent / controller.native_dir
    print(f'Building {controller.effect} for KWin 6.3.6...', flush=True)
    print(controller.command('cmake', '-S', source, '-B', build, '-DCMAKE_BUILD_TYPE=Release', '-DQT_NO_CREATE_VERSIONLESS_TARGETS=ON', timeout=120), flush=True)
    print(controller.command('cmake', '--build', build, '--parallel', '2', timeout=600), flush=True)
    candidates = list(build.rglob(controller.effect + '.so'))
    if len(candidates) != 1 or not candidates[0].is_file():
        raise ScrollCursorError(f'Expected one compiled {controller.effect} library.')
    candidate = candidates[0]
    if not compatible_binary(candidate.read_bytes(), controller.effect):
        raise ScrollCursorError(f'Compiled {controller.effect} is missing scroll-priority support.')
    if 'not found' in controller.command('ldd', candidate):
        raise ScrollCursorError(f'Unresolved dependencies: {controller.effect}')
    return candidate


def stage_bytes(path, data, mode):
    with tempfile.NamedTemporaryFile(dir=path.parent, prefix='.pars-scroll-', delete=False) as stream:
        staged = Path(stream.name)
        try:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
            staged.chmod(mode)
        except BaseException:
            staged.unlink(missing_ok=True)
            raise
    return staged


def upgrade_cursor_scroll(shake, capsule):
    """Compile every required update before replacing any plugin. Do not reload KWin.

    Only existing user-owned libraries are touched; missing optional Capsule Scroll
    is left uninstalled. On ordinary errors, already replaced files are restored.
    Keep verified backups for manual recovery, including interruption/power loss.
    """
    if os.geteuid() == 0:
        raise ScrollCursorError('Run as the desktop user, not root.')
    root = shake.state_dir
    root.mkdir(parents=True, exist_ok=True)
    with (root / 'upgrade.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        pending = []
        for controller in (shake, capsule):
            path = local_library(controller, required=controller is shake)
            if path is None:
                continue
            original = path.read_bytes()
            if not compatible_binary(original, controller.effect):
                pending.append((controller, path, original, path.stat().st_mode & 0o777))
        if not pending:
            print('Cursor scroll fix already installed on disk. Log out and back in if not done since upgrading.', flush=True)
            return None
        if shake.command('dpkg-query', '-W', '-f=${Version}', 'kwin-wayland') != shake.command('dpkg-query', '-W', '-f=${Version}', 'kwin-dev'):
            raise ScrollCursorError('kwin-dev and kwin-wayland package versions must match.')
        with tempfile.TemporaryDirectory(prefix='pars-scroll-build-') as tmp:
            replacements = []
            for controller, path, original, mode in pending:
                candidate = compile_effect(controller, Path(tmp) / controller.effect)
                data = candidate.read_bytes()
                if not compatible_binary(data, controller.effect):
                    raise ScrollCursorError('Native build capability verification failed: ' + controller.effect)
                replacements.append((controller, path, original, mode, data))
            def verify_originals():
                for controller, path, original, _, _ in replacements:
                    if local_library(controller, required=True) != path or path.read_bytes() != original:
                        raise ScrollCursorError('Plugin changed during build; no update applied: ' + str(path))
            verify_originals()
            backup = Path(tempfile.mkdtemp(prefix='scroll-backup-', dir=root))
            stages, replaced = {}, []
            try:
                for _, path, original, mode, data in replacements:
                    saved = backup / path.name
                    saved.write_bytes(original)
                    saved.chmod(mode)
                    if saved.read_bytes() != original:
                        raise ScrollCursorError('Backup verification failed: ' + str(saved))
                    staged = stage_bytes(path, data, 0o755)
                    stages[path] = staged
                    if staged.read_bytes() != data:
                        raise ScrollCursorError('Staged library verification failed: ' + str(path))
                print('Original plugin backups:', backup, flush=True)
                verify_originals()
                for _, path, original, mode, data in replacements:
                    if path.read_bytes() != original:
                        raise ScrollCursorError('Plugin changed during staging: ' + str(path))
                    os.replace(stages[path], path)
                    replaced.append((path, original, mode, data))
                    if path.read_bytes() != data:
                        raise ScrollCursorError('Installed library verification failed: ' + str(path))
            except BaseException:
                for path, original, mode, data in reversed(replaced):
                    if path.read_bytes() != data:
                        raise ScrollCursorError('Concurrent change during rollback; original backup: ' + str(backup))
                    restore = stage_bytes(path, original, mode)
                    try:
                        os.replace(restore, path)
                    finally:
                        restore.unlink(missing_ok=True)
                raise
            finally:
                for staged in stages.values():
                    staged.unlink(missing_ok=True)
    print('Updated cursor libraries on disk. Log out and back in; runtime and startup settings were not changed.', flush=True)
    return backup
