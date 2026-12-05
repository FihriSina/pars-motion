"""Mocked compositor/native update transactions; not a live ABI test."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from pars_motion.scroll_cursor import CapsuleController, CapsuleState, ScrollCursorError
from pars_motion.wind_shift import WindController, MARKER, DEFAULTS, digest

OLD=b'\x7fELF-old-center-only';NEW=b'\x7fELF-new-'+MARKER

class FakeWind(WindController):
    def __init__(self,root):
        super().__init__(home=root,config_dir=root/'config');self.root=root;self.session='session-A';self.live=False;self.start=False;self.available=True;self.revision=0;self.built=0
    def plugin_root(self):return self.root/'plugins'
    def session_identity(self):return self.session
    def compatible(self):return True
    def read_startup(self):return self.start
    def write_startup(self,value):self.start=value
    def command(self,*args,**kw):
        if args[0]=='dpkg-query':return '6.3.6-test'
        if args[-1]=='org.kde.KWin.supportInformation':return 'Compositing Type: OpenGL'
        raise AssertionError(args)
    def dbus(self,method,*args):
        if method=='listOfEffects':return self.effect if self.available else ''
        if method=='isEffectLoaded':return str(self.live).lower()
        if method=='isEffectSupported':return 'true'
        if method=='supportInformation':return 'positionGeometryRevision: '+str(self.revision)
        if method=='unloadEffect':self.live=False;return ''
        if method=='loadEffect':self.live=True;return 'true'
        raise AssertionError(method)
    def _build(self,build):self.built+=1;return NEW

class WindNativeTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.c=FakeWind(Path(self.tmp.name));self.path=self.c.plugin_path();self.path.parent.mkdir(parents=True);self.path.write_bytes(OLD);self.c.live=True;self.c.start=True
        if os.geteuid()==0:
            # Only the fixture bypasses the root/ownership guard. Production never runs as root.
            original=self.c.safe_path
            def safe(path):
                with patch('os.geteuid',return_value=0):return original(path)
            self.c.safe_path=safe
            uid=patch('os.geteuid',return_value=1000);uid.start();self.addCleanup(uid.stop)
    def test_old_upgrade_backup_login_gate_and_runtime_revision(self):
        self.c.save_settings({**DEFAULTS,'position':3,'color':'#123456'});self.assertTrue(self.c.status().update_required)
        with self.path.open('rb') as original:
            self.c.install();self.assertEqual(original.read(),OLD)
        self.assertEqual(self.path.read_bytes(),NEW);self.assertFalse(self.c.live);self.assertTrue(self.c.start)
        self.assertEqual((self.c.native_state/(digest(OLD)+'.so.bak')).read_bytes(),OLD)
        self.assertTrue(self.c.status().pending_login)
        with self.assertRaisesRegex(ScrollCursorError,'log out'):self.c.set_loaded(True)
        self.c.install();self.assertEqual(self.c.built,1)
        self.c.session='session-B';self.c.revision=1;self.assertTrue(self.c.set_loaded(True).runtime_current)
        self.assertEqual(self.c.settings()['position'],3);self.assertEqual(self.c.settings()['color'],'#123456')
        self.c.rollback_native();self.assertEqual(self.path.read_bytes(),OLD);self.assertTrue(self.c.start);self.assertFalse(self.c.live)
    def test_build_failure_no_mutation(self):
        with patch.object(self.c,'_build',side_effect=ScrollCursorError('compile failed')):
            with self.assertRaisesRegex(ScrollCursorError,'compile failed'):self.c.install()
        self.assertEqual(self.path.read_bytes(),OLD);self.assertTrue(self.c.live);self.assertTrue(self.c.start);self.assertFalse(self.c.receipt_path.exists())
    def test_replacement_failure_restores_runtime_and_record(self):
        replace=os.replace
        def fail(src,dst):
            if dst==self.path:raise OSError('replace failed')
            return replace(src,dst)
        with patch('os.replace',side_effect=fail):
            with self.assertRaisesRegex(OSError,'replace failed'):self.c.install()
        self.assertEqual(self.path.read_bytes(),OLD);self.assertTrue(self.c.live);self.assertTrue(self.c.start);self.assertFalse(self.c.receipt_path.exists())
    def test_fresh_install_no_autostart_and_pending(self):
        self.path.unlink();self.c.live=False;self.c.start=False;self.c.available=False
        self.c.install();self.assertEqual(self.path.read_bytes(),NEW);self.assertTrue(self.c.status().pending_login);self.assertFalse(self.c.start);self.assertFalse(self.c.live)
        self.c.session='session-B';self.c.available=True;self.c.revision=1
        self.assertTrue(self.c.set_loaded(True).runtime_current);self.assertFalse(self.c.start)
    def test_runtime_revision_mismatch_not_success(self):
        self.c.install();self.c.session='session-B';self.c.revision=0
        with self.assertRaisesRegex(ScrollCursorError,'revision'):self.c.set_loaded(True)
        self.assertFalse(self.c.live)
    def test_drift_and_interrupt_recovery(self):
        self.c.install();self.path.write_bytes(b'\x7fELF-external')
        self.assertTrue(self.c.status().error)
        with self.assertRaisesRegex(ScrollCursorError,'drift'):self.c.rollback_native()
        self.path.write_bytes(OLD);self.c.rollback_native();self.assertFalse(self.c.receipt_path.exists());self.assertEqual(self.path.read_bytes(),OLD)
    def test_symlinked_library_refused(self):
        self.path.unlink();other=self.c.root/'foreign';other.write_bytes(OLD);self.path.symlink_to(other)
        with self.assertRaisesRegex(ScrollCursorError,'Unsafe'):self.c.install()
        self.assertEqual(other.read_bytes(),OLD)
