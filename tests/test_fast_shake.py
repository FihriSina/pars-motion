from pathlib import Path
import subprocess
import shutil
import tempfile
import unittest
from unittest.mock import patch
from pars_motion.fast_shake import FastShakeController, SETTINGS, TRIGGER_MARKER
from pars_motion.scroll_cursor import ScrollCursorError

class FakeSession:
    def __init__(self):
        self.loaded={'shakecursor'}; self.available={'shakecursor','parsfastshake','capsulescroll'}
        self.cfg={('Plugins','shakecursorEnabled'):'true'}; self.calls=[]; self.reject=set()
    def __call__(self,args,**kw):
        self.calls.append(args); cmd=args[0];out=''
        if cmd=='kwin_wayland':out='kwin 6.3.6'
        elif cmd=='dpkg-architecture':out='x86_64-linux-gnu'
        elif cmd=='dpkg-query':out='6.3.6-1'
        elif cmd=='ldd':out='resolved'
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

    def local_plugin(self, data=b'\x7fELFold-shake'):
        plugin=self.controller.plugin_path();plugin.parent.mkdir(parents=True,exist_ok=True);plugin.write_bytes(data);return plugin

    def test_trigger_setting_defaults_and_bounds(self):
        self.assertEqual(self.controller.settings()['TriggerDuration'],120)
        for raw, expected in [('20',50),('2000',600),('bad',120),('180',180)]:
            self.fake.cfg['Effect-parsfastshake','TriggerDuration']=raw
            self.assertEqual(self.controller.settings()['TriggerDuration'],expected)

    def test_trigger_only_preserves_other_preferences_and_runtime(self):
        self.local_plugin(b'\x7fELF'+TRIGGER_MARKER)
        self.fake.loaded.add('parsfastshake'); self.fake.cfg['Effect-parsfastshake','GrowDuration']='240'
        before=self.fake.cfg.copy(); self.fake.calls.clear()
        self.assertEqual(self.controller.set_trigger_duration(80),80)
        self.assertEqual(self.fake.cfg,{**before,('Effect-parsfastshake','TriggerDuration'):'80'})
        self.assertTrue(any('org.kde.kwin.Effects.reconfigureEffect' in c for c in self.fake.calls))
        self.assertFalse(any('org.kde.kwin.Effects.unloadEffect' in c for c in self.fake.calls))
        for value in (49,601,True,80.5):
            with self.assertRaises(ValueError):self.controller.set_trigger_duration(value)

    def test_old_library_cannot_claim_trigger_support(self):
        self.local_plugin();self.assertFalse(self.controller.trigger_supported());self.assertTrue(self.controller.upgrade_available())
        with self.assertRaises(ScrollCursorError):self.controller.set_trigger_duration(100)
        self.assertNotIn(('Effect-parsfastshake','TriggerDuration'),self.fake.cfg)

    def test_upgrade_backs_up_old_inode_and_keeps_runtime_and_startup(self):
        plugin=self.local_plugin(); original=plugin.read_bytes(); self.fake.loaded.add('parsfastshake')
        self.fake.cfg['Plugins','parsfastshakeEnabled']='true'; before=self.fake.cfg.copy(); self.fake.calls.clear()
        def compile_fake(build):
            build.mkdir(); target=build/'parsfastshake.so';target.write_bytes(b'\x7fELF'+TRIGGER_MARKER);return target
        # Bypass only the desktop UID/path check in the isolated test fixture.
        with patch('pars_motion.fast_shake.os.geteuid',return_value=1000),patch.object(self.controller,'local_upgrade_path',return_value=plugin),patch.object(self.controller,'_compile_upgrade',side_effect=compile_fake):
            with plugin.open('rb') as old_inode:
                backup=self.controller.upgrade();self.assertEqual(old_inode.read(),original)
            self.assertEqual(backup.read_bytes(),original)
        self.assertEqual(plugin.read_bytes(),b'\x7fELF'+TRIGGER_MARKER)
        self.assertEqual(self.fake.cfg,before);self.assertIn('parsfastshake',self.fake.loaded)
        self.assertFalse(any(c[0]=='kwriteconfig6' or 'org.kde.kwin.Effects.unloadEffect' in c or 'org.kde.kwin.Effects.loadEffect' in c for c in self.fake.calls))

    def test_failed_native_build_keeps_original_library(self):
        plugin=self.local_plugin();before=plugin.read_bytes()
        with patch('pars_motion.fast_shake.os.geteuid',return_value=1000),patch.object(self.controller,'local_upgrade_path',return_value=plugin),patch.object(self.controller,'_compile_upgrade',side_effect=ScrollCursorError('build failed')):
            with self.assertRaisesRegex(ScrollCursorError,'build failed'):self.controller.upgrade()
        self.assertEqual(plugin.read_bytes(),before)
        self.assertFalse(list(self.controller.state_dir.glob('plugin-backup-*')))

    def test_concurrent_library_change_aborts_upgrade(self):
        plugin=self.local_plugin(); changed=b'\x7fELFother-version'
        def compile_fake(build):
            plugin.write_bytes(changed);build.mkdir();target=build/'parsfastshake.so';target.write_bytes(b'\x7fELF'+TRIGGER_MARKER);return target
        with patch('pars_motion.fast_shake.os.geteuid',return_value=1000),patch.object(self.controller,'local_upgrade_path',return_value=plugin),patch.object(self.controller,'_compile_upgrade',side_effect=compile_fake):
            with self.assertRaisesRegex(ScrollCursorError,'changed during the build'):self.controller.upgrade()
        self.assertEqual(plugin.read_bytes(),changed)

    def test_symlinked_native_library_refused(self):
        plugin=self.local_plugin(); other=plugin.with_name('original.so');plugin.rename(other);plugin.symlink_to(other)
        self.assertFalse(self.controller.trigger_supported());self.assertFalse(self.controller.upgrade_available())
        with self.assertRaises(ScrollCursorError):self.controller.local_upgrade_path()

    def test_native_detector_used_by_effect(self):
        root=Path(__file__).resolve().parents[1]/'pars_motion/shake_native'
        src=(root/'parsfastshake.cpp').read_text(); header=(root/'shake_detector.h').read_text()
        self.assertIn('g.readEntry("TriggerDuration", ParsShake::DefaultTriggerMs)',src)
        self.assertIn('m_detector.update(',src);self.assertIn(TRIGGER_MARKER.decode(),src)
        self.assertIn('DefaultTriggerMs = 120',header);self.assertIn('MinTriggerMs = 50',header);self.assertIn('MaxTriggerMs = 600',header)

    def test_compiled_native_detector(self):
        compiler=shutil.which('c++') or shutil.which('g++')
        self.assertIsNotNone(compiler,'Install build-essential to verify the actual C++ detector.')
        source=Path(__file__).resolve().parent/'check_shake_detector.cpp'
        target=Path(self.tmp.name)/'shake-detector-test'
        build=subprocess.run([compiler,'-std=c++23','-Wall','-Wextra','-Werror',str(source),'-o',str(target)],capture_output=True,text=True,timeout=60)
        self.assertEqual(build.returncode,0,build.stderr)
        run=subprocess.run([str(target)],capture_output=True,text=True,timeout=10)
        self.assertEqual(run.returncode,0,run.stdout+run.stderr)
        self.assertIn('Native detector checks passed.',run.stdout)
