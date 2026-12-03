#!/usr/bin/env python3
"""Strict test runner. Offscreen Qt, isolated test state, no live KDE patches."""
import argparse
from contextlib import contextmanager
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parent
QT_PROBE = r'''
import resource
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
from PyQt6.QtCore import PYQT_VERSION_STR, QT_VERSION_STR, qVersion
from PyQt6.QtWidgets import QApplication, QPushButton
from PyQt6.QtTest import QTest
from PyQt6.QtCore import Qt
app = QApplication([])
assert app.platformName() == 'offscreen', app.platformName()
button = QPushButton('Pars Motion Qt probe')
button.resize(200, 50)
clicked = []
button.clicked.connect(lambda: clicked.append(True))
button.show()
app.processEvents()
QTest.mouseClick(button, Qt.MouseButton.LeftButton)
assert clicked == [True], 'QtTest click was not delivered'
assert not button.grab().isNull(), 'Qt widget rendering failed'
print(f'Qt probe OK: PyQt {PYQT_VERSION_STR}, Qt headers {QT_VERSION_STR}, runtime {qVersion()}, offscreen rendering and click')
'''


@contextmanager
def isolated_environment():
    """Do not use the desktop user's actual config, cache, runtime or bus."""
    saved = os.environ.copy()
    with tempfile.TemporaryDirectory(prefix='pars-motion-test-') as tmp:
        try:
            base = Path(tmp)
            for name, dirname in [('HOME', 'home'), ('XDG_CONFIG_HOME', 'config'),
                                  ('XDG_DATA_HOME', 'data'), ('XDG_CACHE_HOME', 'cache'),
                                  ('XDG_STATE_HOME', 'state'), ('XDG_RUNTIME_DIR', 'runtime')]:
                directory = base / dirname
                directory.mkdir(mode=0o700)
                os.environ[name] = str(directory)
            for name in ('DISPLAY', 'WAYLAND_DISPLAY', 'DBUS_SESSION_BUS_ADDRESS',
                         'SESSION_MANAGER', 'QT_PLUGIN_PATH', 'QT_QPA_PLATFORM_PLUGIN_PATH',
                         'QT_SCALE_FACTOR', 'QT_SCREEN_SCALE_FACTORS', 'QT_FONT_DPI',
                         'QT_QPA_PLATFORMTHEME'):
                os.environ.pop(name, None)
            os.environ['QT_QPA_PLATFORM'] = 'offscreen'
            os.environ['QT_STYLE_OVERRIDE'] = 'Fusion'
            yield
        finally:
            os.environ.clear()
            os.environ.update(saved)


def probe_qt():
    """Use a child process: Qt plugin/ABI failures may abort the interpreter."""
    try:
        with isolated_environment():
            result = subprocess.run([sys.executable, '-c', QT_PROBE],
                                    capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired) as error:
        return False, f'Qt probe could not complete: {error}'
    detail = '\n'.join(part.strip() for part in (result.stdout, result.stderr) if part.strip())
    return result.returncode == 0, detail or f'Qt probe exited with code {result.returncode}'


def install_qt():
    """Only invoked after explicit --install-deps; uses distribution packages."""
    apt = shutil.which('apt-get')
    if (not apt or sys.prefix != sys.base_prefix or
            Path(sys.executable).resolve() != Path('/usr/bin/python3').resolve()):
        print('Automatic dependency installation requires Pardus/Debian system Python.\n'
              'Use /usr/bin/python3, or install PyQt6 in your selected Python environment first.', file=sys.stderr)
        return False
    sudo = shutil.which('sudo') if os.geteuid() != 0 else None
    if os.geteuid() != 0 and not sudo:
        print('sudo is unavailable. Ask your administrator to install python3-pyqt6.', file=sys.stderr)
        return False
    prefix = [sudo] if sudo else []
    try:
        for command in ([apt, 'update'], [apt, 'install', 'python3-pyqt6']):
            if subprocess.run(prefix + command).returncode != 0:
                print('Dependency installation failed. Tests remain blocked; nothing was marked passed.', file=sys.stderr)
                return False
    except (OSError, KeyboardInterrupt) as error:
        print(f'Dependency installation interrupted: {error}', file=sys.stderr)
        return False
    return True


def load_suite(scope):
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    for file in sorted((ROOT / 'tests').glob('test_*.py')):
        is_gui = file.name == 'test_gui.py'
        if (scope == 'core' and is_gui) or (scope == 'gui' and not is_gui):
            continue
        suite.addTests(loader.discover(str(ROOT / 'tests'), pattern=file.name))
    return suite


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    scope = parser.add_mutually_exclusive_group()
    scope.add_argument('--core-only', action='store_true', help='Run only non-GUI tests; not a full verification.')
    scope.add_argument('--gui-only', action='store_true', help='Run all Qt GUI tests only; not a full verification.')
    parser.add_argument('--install-deps', action='store_true', help='If Qt probe fails, install python3-pyqt6 through apt (administrator approval required).')
    parser.add_argument('--probe-qt', action='store_true', help='Check actual Qt rendering and clicks without running the suite.')
    args = parser.parse_args(argv)
    if args.core_only and (args.install_deps or args.probe_qt):
        parser.error('--core-only cannot be combined with Qt preparation/probe options')
    if args.gui_only and args.probe_qt:
        parser.error('--gui-only and --probe-qt are mutually exclusive')
    selected = 'core' if args.core_only else 'gui' if args.gui_only else 'full'
    print(f'Python: {sys.executable} ({sys.version.split()[0]})', flush=True)
    if selected != 'core':
        ready, detail = probe_qt()
        print(detail, flush=True)
        if not ready and args.install_deps:
            print('Preparing Qt dependencies via apt (no Pars Motion or Plasma modifications).', flush=True)
            if install_qt():
                ready, detail = probe_qt()
                print(detail, flush=True)
        if not ready:
            print('BLOCKED: real Qt GUI could not be started. No full-suite pass is reported.\n'
                  'Pardus/Debian: bash verify.sh --install-deps\n'
                  'Or install python3-pyqt6 for /usr/bin/python3 and rerun.', file=sys.stderr)
            return 2
        if args.probe_qt:
            print('QT PREFLIGHT PASSED; no application tests run.')
            return 0
    with isolated_environment():
        suite = load_suite(selected)
        count = suite.countTestCases()
        # Missing or undiscoverable tests must not lead to a false green result.
        minimum = {'core': 120, 'gui': 17, 'full': 137}[selected]
        if count < minimum:
            print(f'FAIL: only {count} tests discovered; expected at least {minimum}.', file=sys.stderr)
            return 1
        print(f'Scope: {selected}; {count} tests; skips forbidden.', flush=True)
        result = unittest.TextTestRunner(verbosity=2).run(suite)
    print(f'Summary: {result.testsRun}/{count} executed, {len(result.failures)} failures, '
          f'{len(result.errors)} errors, {len(result.skipped)} skipped, '
          f'{len(result.expectedFailures)} expected failures, {len(result.unexpectedSuccesses)} unexpected successes.', flush=True)
    if (result.testsRun != count or not result.wasSuccessful() or result.skipped or result.expectedFailures):
        print('FAIL: incomplete execution, failed or skipped tests.', file=sys.stderr)
        return 1
    if selected == 'full':
        print('FULL AUTOMATED SUITE PASSED (zero skips). Live Plasma integration is separate.')
    else:
        print(f'{selected.upper()} ONLY PASSED; full verification remains incomplete.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
