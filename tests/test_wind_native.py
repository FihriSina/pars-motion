"""Mocked compositor/native update transactions; not a live ABI test."""
import os
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from pars_motion.scroll_cursor import CapsuleController, CapsuleState, ScrollCursorError
from pars_motion.wind_shift import WindController, MARKER, POSITION_MARKER, ARTWORK_MARKER, SHOWCASE_MARKER, WAVE_MARKER, ORGANIC_MARKER, EDGE_MARKER, STYLES, DEFAULTS, digest, binary_current

OLD=b'\x7fELF-old-center-only';POSITION_ONLY=b'\x7fELF-old-'+POSITION_MARKER;TIMING_ONLY=b'\x7fELF-old-'+POSITION_MARKER+b'-'+MARKER;OLD_ART=TIMING_ONLY+b'-'+ARTWORK_MARKER;OLD_SHOWCASE=OLD_ART+b'-'+SHOWCASE_MARKER;OLD_WAVE=OLD_SHOWCASE+b'-'+WAVE_MARKER;OLD_ORGANIC=OLD_WAVE+b'-'+ORGANIC_MARKER;NEW=OLD_ORGANIC+b'-'+EDGE_MARKER

class FakeWind(WindController):
    def __init__(self,root):
        super().__init__(home=root,config_dir=root/'config');self.root=root;self.session='session-A';self.live=False;self.start=False;self.available=True;self.revision=0;self.timing_revision=0;self.art_revision=4;self.organic_revision=1;self.style_count=len(STYLES);self.built=0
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
        if method=='supportInformation':return 'positionGeometryRevision: '+str(self.revision)+'\nwindTimingRevision: '+str(self.timing_revision)+'\nwindArtworkRevision: '+str(self.art_revision)+'\nwindOrganicRevision: '+str(self.organic_revision)+'\nwindStyleCount: '+str(self.style_count)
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
        self.c.session='session-B';self.c.revision=1;self.c.timing_revision=1;self.assertTrue(self.c.set_loaded(True).runtime_current)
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
        self.c.session='session-B';self.c.available=True;self.c.revision=1;self.c.timing_revision=1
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

    def test_position_only_0150_receipt_is_upgraded_without_settings_loss(self):
        self.path.write_bytes(POSITION_ONLY);self.c.revision=1
        self.c.native_state.mkdir(parents=True)
        self.c.receipt_path.write_text(json.dumps({'session':self.c.session,'old_sha':digest(OLD),'old_mode':0o755,'new_sha':digest(POSITION_ONLY)}))
        self.c.save_settings({'style':'veil','color':'#00BFAE','position':9,'size':'small','intensity':50})
        before=self.c.settings_path.read_bytes()
        state=self.c.status();self.assertTrue(state.update_required);self.assertFalse(state.pending_login)
        self.assertFalse(binary_current(POSITION_ONLY));self.assertFalse(binary_current(b'\x7fELF'+MARKER));self.assertTrue(binary_current(NEW))
        self.c.install();self.assertEqual(self.path.read_bytes(),NEW);self.assertEqual(self.c.settings_path.read_bytes(),before)
        self.assertEqual((self.c.native_state/(digest(POSITION_ONLY)+'.so.bak')).read_bytes(),POSITION_ONLY)
        self.assertTrue(self.c.status().pending_login);self.assertTrue(self.c.start)
        self.c.session='session-B';self.c.live=True
        self.assertFalse(self.c.status().runtime_current);self.assertTrue(self.c.status().pending_login)
        self.c.timing_revision=1;self.assertTrue(self.c.status().runtime_current)
        self.c.rollback_native();self.assertEqual(self.path.read_bytes(),POSITION_ONLY);self.assertEqual(self.c.settings_path.read_bytes(),before);self.assertTrue(self.c.start)

    def test_position_only_runtime_readback_refuses_activation(self):
        self.c.install();self.c.session='session-B';self.c.revision=1;self.c.timing_revision=0
        with self.assertRaisesRegex(ScrollCursorError,'revision'):self.c.set_loaded(True)
        self.assertFalse(self.c.live)

    def test_previous_timing_library_and_runtime_artwork_revision(self):
        self.path.write_bytes(OLD_ART);self.c.revision=1;self.c.timing_revision=1;self.c.art_revision=1
        self.assertFalse(binary_current(OLD_ART));self.assertTrue(self.c.status().update_required)
        self.c.save_settings({'style':'anime-waves','position':7,'color':'#123456'});before=self.c.settings_path.read_bytes()
        self.c.install();self.assertEqual(self.c.settings_path.read_bytes(),before)
        self.c.session='session-B';self.c.art_revision=0
        with self.assertRaisesRegex(ScrollCursorError,'revision'):self.c.set_loaded(True)
        self.c.art_revision=4;self.assertTrue(self.c.set_loaded(True).runtime_current)
        self.c.rollback_native();self.assertEqual(self.path.read_bytes(),OLD_ART)

    def test_showcase_library_migrates_and_checks_live_style_count(self):
        self.path.write_bytes(OLD_SHOWCASE);self.c.revision=1;self.c.timing_revision=1;self.c.art_revision=2;self.c.style_count=9
        self.assertFalse(binary_current(OLD_SHOWCASE));self.assertTrue(self.c.status().update_required)
        self.c.save_settings({'style':'silk-current','position':2,'size':'small','intensity':55,'color':'#A3BE8C'});before=self.c.settings_path.read_bytes()
        self.c.install();self.assertTrue(self.c.start);self.assertEqual(self.c.settings_path.read_bytes(),before)
        self.c.session='session-B';self.c.art_revision=4
        with self.assertRaisesRegex(ScrollCursorError,'revision'):self.c.set_loaded(True)
        self.c.style_count=12;self.assertTrue(self.c.set_loaded(True).runtime_current)
        self.c.rollback_native();self.assertEqual(self.path.read_bytes(),OLD_SHOWCASE);self.assertEqual(self.c.settings_path.read_bytes(),before)

    def test_0156_wave_binary_and_live_organic_revision(self):
        self.path.write_bytes(OLD_WAVE);self.c.revision=1;self.c.timing_revision=1
        self.assertFalse(binary_current(OLD_WAVE));self.assertTrue(self.c.status().update_required)
        self.c.save_settings({'style':'blue-breaker','organic':True});before=self.c.settings_path.read_bytes()
        self.c.install();self.assertEqual(self.c.settings_path.read_bytes(),before)
        self.c.session='session-B';self.c.organic_revision=0
        with self.assertRaisesRegex(ScrollCursorError,'revision'):self.c.set_loaded(True)
        self.c.organic_revision=1;self.assertTrue(self.c.set_loaded(True).runtime_current)
        self.c.rollback_native();self.assertEqual(self.path.read_bytes(),OLD_WAVE);self.assertEqual(self.c.settings_path.read_bytes(),before)

    def test_soft_edge_revision_rejects_old_organic_library_and_live_revision(self):
        self.path.write_bytes(OLD_ORGANIC)
        self.assertFalse(binary_current(OLD_ORGANIC))
        self.assertTrue(self.c.status().update_required)
        self.c.install();self.assertEqual(self.path.read_bytes(),NEW)
        self.c.session='session-B';self.c.revision=1;self.c.timing_revision=1;self.c.art_revision=3;self.c.live=True
        self.assertFalse(self.c.status().runtime_current)
        self.assertTrue(self.c.status().pending_login)
        self.c.art_revision=4
        self.assertTrue(self.c.status().runtime_current)
