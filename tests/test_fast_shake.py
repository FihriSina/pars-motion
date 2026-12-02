from pathlib import Path
import subprocess
import tempfile
import unittest
from pars_motion.fast_shake import FastShakeController, SETTINGS
from pars_motion.scroll_cursor import ScrollCursorError

class FakeSession:
    def __init__(self):
        self.loaded={'shakecursor'}; self.available={'shakecursor','parsfastshake','capsulescroll'}
        self.cfg={('Plugins','shakecursorEnabled'):'true'}; self.calls=[]; self.reject=set()
    def __call__(self,args,**kw):
        self.calls.append(args); cmd=args[0];out=''
        if cmd=='kwin_wayland':out='kwin 6.3.6'
        elif cmd=='dpkg-architecture':out='x86_64-linux-gnu'
        elif cmd=='kreadconfig6':out=self.cfg.get((args[args.index('--group')+1],args[args.index('--key')+1]),args[args.index('--default')+1])
        elif cmd=='kwriteconfig6':
            k=(args[args.index('--group')+1],args[args.index('--key')+1])
            if '--delete' in args:self.cfg.pop(k,None)
            else:self.cfg[k]=args[-1]
        elif cmd=='qdbus6':
            m=args[3].split('.')[-1];name=args[-1]
            if m=='listOfEffects':out='\n'.join(sorted(self.available))
            elif m=='isEffectLoaded':out=str(name in self.loaded).lower()
            elif m=='loadEffect':
                if name not in self.reject:self.loaded.add(name)
                out=str(name in self.loaded).lower()
            elif m=='unloadEffect':self.loaded.discard(name)
            elif m=='reconfigureEffect':pass
            else:raise AssertionError(args)
        else:raise AssertionError(args)
        return subprocess.CompletedProcess(args,0,out,'')

class FastShakeTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup); self.fake=FakeSession()
        self.controller=FastShakeController(home=self.tmp.name,runner=self.fake,env={'XDG_SESSION_TYPE':'wayland'})
    def test_live_load_and_stock_restoration(self):
        self.fake.loaded.add('capsulescroll')
        st=self.controller.set_loaded(True);self.assertTrue(st.loaded);self.assertEqual(self.fake.loaded,{'capsulescroll','parsfastshake'});self.assertFalse(st.startup)
        self.assertEqual(self.fake.cfg['Plugins','shakecursorEnabled'],'false');self.assertTrue(self.controller.builtin_backup.is_file())
        self.assertTrue(self.controller.set_startup(True).startup)
        self.assertFalse(self.controller.set_loaded(False).loaded);self.assertEqual(self.fake.loaded,{'capsulescroll','shakecursor'})
        self.assertEqual(self.fake.cfg['Plugins','shakecursorEnabled'],'true');self.assertFalse(self.controller.builtin_backup.exists())
    def test_already_disabled_stock_not_reenabled(self):
        self.fake.loaded={'parsfastshake','capsulescroll'};self.fake.cfg['Plugins','shakecursorEnabled']='false'
        self.controller.set_loaded(True);self.assertFalse(self.controller.builtin_backup.exists())
        self.controller.set_loaded(False);self.assertEqual(self.fake.loaded,{'capsulescroll'})
    def test_refused_load_rolls_back(self):
        self.fake.reject={'parsfastshake'}
        with self.assertRaises(ScrollCursorError):self.controller.set_loaded(True)
        self.assertEqual(self.fake.loaded,{'shakecursor'});self.assertEqual(self.fake.cfg['Plugins','shakecursorEnabled'],'true');self.assertFalse(self.controller.builtin_backup.exists())
    def test_restore_absent_stock_config(self):
        self.fake.cfg.clear();self.controller.set_loaded(True);self.controller.set_loaded(False)
        self.assertNotIn(('Plugins','shakecursorEnabled'),self.fake.cfg)
    def test_read_only_status(self):
        self.controller.status();self.assertFalse(any(a[0]=='kwriteconfig6' for a in self.fake.calls))
    def test_settings_ranges_and_effect_only_refresh(self):
        self.controller.set_loaded(True);self.fake.calls.clear()
        values={k:v[0] for k,v in SETTINGS.items()};values.update(GrowDuration=80,Sensitivity=2.0)
        self.assertEqual(self.controller.save_settings(values),values)
        self.assertTrue(any(a[0]=='qdbus6' and a[-2].endswith('reconfigureEffect') and a[-1]=='parsfastshake' for a in self.fake.calls))
        self.assertFalse(any(a[0]=='qdbus6' and a[-2].endswith('unloadEffect') for a in self.fake.calls))
        values['Magnification']=99
        with self.assertRaises(ValueError):self.controller.save_settings(values)
    def test_native_sources_match_vector_revision(self):
        root=Path(__file__).resolve().parents[1]/'pars_motion/shake_native'
        src=(root/'parsfastshake.cpp').read_text()
        for marker in ('vector-0.1.2','CursorItem','m_frameSource->frame','smoothImage','m_grow','m_ignoreUntil'):
            self.assertIn(marker,src)
        self.assertIn('size = 256',(root/'render_vectors.py').read_text())
        self.assertIn('QT_NO_CREATE_VERSIONLESS_TARGETS ON',(root/'CMakeLists.txt').read_text())
