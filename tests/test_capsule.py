from pathlib import Path
import subprocess
import tempfile
import unittest
from pars_motion.scroll_cursor import CapsuleController, ScrollCursorError

class FakeKWin:
    def __init__(self):
        self.calls=[]; self.version='6.3.6'; self.available=True
        self.loaded=False; self.startup=False; self.reject_load=False; self.broken=False
    def __call__(self,args,**kwargs):
        self.calls.append(args); cmd=args[0]; out=''; rc=0
        if cmd=='kwin_wayland':out='kwin '+self.version
        elif cmd=='dpkg-architecture':out='x86_64-linux-gnu'
        elif cmd=='kreadconfig6':out=str(self.startup).lower()
        elif cmd=='kwriteconfig6':self.startup=args[-1]=='true'
        elif cmd=='qdbus6':
            method=args[3].split('.')[-1]
            if self.broken:return subprocess.CompletedProcess(args,1,'','No KWin session')
            if method=='listOfEffects':out='blur\ncapsulescroll\n' if self.available else 'blur\n'
            elif method=='isEffectLoaded':out=str(self.loaded).lower()
            elif method=='loadEffect':
                self.loaded=not self.reject_load; out=str(self.loaded).lower()
            elif method=='unloadEffect':self.loaded=False
            else:raise AssertionError(args)
        else:raise AssertionError(args)
        return subprocess.CompletedProcess(args,rc,out,'')

class CapsuleTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.fake=FakeKWin(); self.env={'XDG_SESSION_TYPE':'wayland'}
        self.controller=CapsuleController(home=self.tmp.name,config_dir=Path(self.tmp.name)/'.config',runner=self.fake,env=self.env)
    def test_readonly_discovery(self):
        self.fake.loaded=True
        st=self.controller.status();self.assertTrue(st.available and st.loaded and st.compatible); self.assertFalse(st.startup)
        self.assertFalse(any(a[0]=='kwriteconfig6' or a[3].endswith('loadEffect') for a in self.fake.calls if len(a)>3))
    def test_enable_and_disable(self):
        self.assertTrue(self.controller.set_loaded(True).loaded);self.assertFalse(self.fake.startup)
        self.assertTrue(self.controller.set_startup(True).startup)
        self.assertFalse(self.controller.set_loaded(False).loaded);self.assertFalse(self.fake.startup)
    def test_startup_requires_live_test(self):
        with self.assertRaises(ScrollCursorError):self.controller.set_startup(True)
        self.assertFalse(self.fake.startup)
    def test_refused_load_not_persisted(self):
        self.fake.reject_load=True
        with self.assertRaises(ScrollCursorError):self.controller.set_loaded(True)
        self.assertFalse(self.fake.startup)
    def test_wrong_version_or_x11(self):
        self.fake.version='6.4.0'
        with self.assertRaises(ScrollCursorError):self.controller.set_loaded(True)
        self.assertFalse(any(a[0]=='qdbus6' for a in self.fake.calls))
        self.fake.version='6.3.6';self.env['XDG_SESSION_TYPE']='x11'
        self.assertFalse(self.controller.status().compatible)
    def test_installed_but_not_discovered(self):
        self.fake.available=False; p=self.controller.plugin_path();p.parent.mkdir(parents=True);p.write_bytes(b'mock')
        st=self.controller.status();self.assertTrue(st.installed);self.assertFalse(st.available)
        with self.assertRaises(ScrollCursorError):self.controller.set_loaded(True)
    def test_dbus_error_distinct_from_off(self):
        self.fake.broken=True;self.assertTrue(self.controller.status().error)
        self.fake.startup=True
        with self.assertRaises(ScrollCursorError):self.controller.set_loaded(False)
        self.assertFalse(self.fake.startup)
    def test_native_sources_keep_confirmed_design_and_factory(self):
        root=Path(__file__).resolve().parents[1]/'pars_motion/capsule_native'
        source=(root/'capsule_scroll.cpp').read_text();cmake=(root/'CMakeLists.txt').read_text()
        for marker in ('PARS_CAPSULE_CLASSIC','PARS_CAPSULE_MORPH','MorphDurationMs = 220','IdleDelayMs = 250','#858688','#00E9D4','Qt::RoundCap, Qt::RoundJoin'):
            self.assertIn(marker,source)
        self.assertIn('QT_NO_CREATE_VERSIONLESS_TARGETS ON',cmake)
        self.assertIn('Core Gui Widgets DBus Quick',cmake)

class PersistentEnableTests(unittest.TestCase):
    def test_enable_and_disable_use_verified_native_startup(self):
        from pars_motion.scroll_cursor import enable_persistent, CapsuleState
        from unittest.mock import Mock
        c=Mock()
        c.set_loaded.return_value=CapsuleState(True,True,True,False,True)
        c.set_startup.return_value=CapsuleState(True,True,True,True,True)
        self.assertTrue(enable_persistent(c,True).startup)
        c.set_startup.assert_called_once_with(True)
        c.set_loaded.return_value=CapsuleState(True,True,False,False,True)
        self.assertFalse(enable_persistent(c,False).startup)
        c.set_loaded.assert_called_with(False)
    def test_no_startup_when_native_is_unverified_or_persistence_fails(self):
        from pars_motion.scroll_cursor import enable_persistent, CapsuleState, ScrollCursorError
        from unittest.mock import Mock
        c=Mock();c.set_loaded.return_value=CapsuleState(True,True,False,False,True)
        with self.assertRaises(ScrollCursorError):enable_persistent(c,True)
        c.set_startup.assert_not_called()
        c.set_loaded.return_value=CapsuleState(True,True,True,False,True)
        c.set_startup.return_value=c.set_loaded.return_value
        with self.assertRaises(ScrollCursorError):enable_persistent(c,True)
