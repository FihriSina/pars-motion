"""Regression tests for the mandatory Qt runner; no package installation."""
import contextlib
import io
import os
from pathlib import Path
import subprocess
import unittest
from unittest.mock import patch
import verify


class VerificationTests(unittest.TestCase):
    def invoke(self, *args):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return verify.main(list(args))

    def test_isolation_restores_environment(self):
        before = os.environ.copy()
        with verify.isolated_environment():
            home = Path(os.environ['HOME'])
            self.assertTrue(home.is_dir())
            self.assertEqual(os.environ['QT_QPA_PLATFORM'], 'offscreen')
            self.assertNotIn('DBUS_SESSION_BUS_ADDRESS', os.environ)
            self.assertEqual(Path(os.environ['XDG_RUNTIME_DIR']).stat().st_mode & 0o777, 0o700)
        self.assertFalse(home.exists())
        self.assertEqual(os.environ.copy(), before)

    def test_missing_qt_blocks_without_install_or_discovery(self):
        with patch.object(verify, 'probe_qt', return_value=(False, 'missing')), patch.object(verify, 'install_qt') as install, patch.object(verify, 'load_suite') as load:
            self.assertEqual(self.invoke(), 2)
            install.assert_not_called(); load.assert_not_called()

    def test_explicit_install_reprobes(self):
        with patch.object(verify, 'probe_qt', side_effect=[(False, 'missing'), (True, 'ready')]) as probe, patch.object(verify, 'install_qt', return_value=True) as install:
            self.assertEqual(self.invoke('--install-deps', '--probe-qt'), 0)
            self.assertEqual(probe.call_count, 2)
            install.assert_called_once_with()

    def test_successful_probe_does_not_install(self):
        with patch.object(verify, 'probe_qt', return_value=(True, 'ready')), patch.object(verify, 'install_qt') as install:
            self.assertEqual(self.invoke('--install-deps', '--probe-qt'), 0)
            install.assert_not_called()

    def test_failed_install_does_not_continue(self):
        with patch.object(verify, 'probe_qt', return_value=(False, 'missing')) as probe, patch.object(verify, 'install_qt', return_value=False), patch.object(verify, 'load_suite') as load:
            self.assertEqual(self.invoke('--install-deps'), 2)
            self.assertEqual(probe.call_count, 1)
            load.assert_not_called()

    def test_probe_timeout_and_abort_block(self):
        with patch.object(verify.subprocess, 'run', side_effect=subprocess.TimeoutExpired('qt', 30)):
            self.assertFalse(verify.probe_qt()[0])
        with patch.object(verify.subprocess, 'run', return_value=subprocess.CompletedProcess(['qt'], -6, '', 'plugin error')):
            self.assertEqual(verify.probe_qt(), (False, 'plugin error'))

    def test_missing_test_discovery_fails_closed(self):
        with patch.object(verify, 'probe_qt', return_value=(True, 'ready')), patch.object(verify, 'load_suite', return_value=unittest.TestSuite()):
            self.assertEqual(self.invoke('--gui-only'), 1)
