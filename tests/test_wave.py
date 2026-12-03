"""Dock Wave geometry, native input preservation and persistent upgrades."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from pars_motion import patches, wave_math, i18n
from pars_motion.__main__ import parser
from pars_motion.engine import MotionError, atomic, sha
from test_motion import FakeEngine, TASK, MAIN


class WaveTests(unittest.TestCase):
    def test_cosine_falloff_and_continuity(self):
        self.assertEqual(wave_math.weight(0), 1)
        self.assertAlmostEqual(wave_math.weight(1), .75)
        self.assertAlmostEqual(wave_math.weight(2), .25)
        self.assertEqual(wave_math.weight(3), 0)
        self.assertEqual(wave_math.weight(4), 0)
        for i in range(301):
            d=i/100
            self.assertAlmostEqual(wave_math.weight(d),wave_math.weight(-d))
            self.assertAlmostEqual(wave_math.push(d),-wave_math.push(-d))
            self.assertLessEqual(wave_math.weight(d+.01),wave_math.weight(d)+1e-12)

    def test_peak_and_readability(self):
        def g(ch,aw,a):return wave_math.geometry(ch,ch,aw,aw,ch/2,ch/2,1,a,0)
        # With enough reserved panel space, the ratio is exactly 1.70.
        idle,peak=g(54,36,0),g(54,36,1)
        self.assertAlmostEqual(peak['scale']/idle['scale'],1.7)
        self.assertGreaterEqual(idle['scale']*36,24)
        # Narrow panels reduce the amount instead of overflowing or hiding icons.
        idle,peak=g(32,26,0),g(32,26,1)
        self.assertGreaterEqual(idle['scale']*26,24)
        self.assertLess(peak['scale']/idle['scale'],1.7)
        self.assertGreaterEqual(peak['scale'],idle['scale'])

    def test_geometry_no_overlap_or_vertical_clipping(self):
        # Exercise many actual cell aspect ratios, art dimensions, hover points,
        # terminal's extra 12% artwork, and all intermediate animation weights.
        for cw in (16,24,32,36,40,48,54,64,96):
            for ch in (16,24,32,40,48,64,96):
                for aw in (12, max(1,cw-6), cw):
                    for ah in (12,max(1,ch-6),ch):
                        for extra in (1,1.12):
                            for d in (-3,-2.5,-2,-1.5,-1,-.5,0,.5,1,1.5,2,2.5,3):
                                for strength in (0,.25,.5,.75,1):
                                    g=wave_math.geometry(cw,ch,aw,ah,cw/2,ch/2,extra,
                                                        strength*wave_math.weight(d),strength*wave_math.push(d))
                                    sc=g['scale'];x=cw/2+g['dx'];y=ch/2+g['dy']
                                    ew=aw*extra*sc;eh=(ah*extra+(4 if extra>1 else 0))*sc
                                    pad=min(3,min(cw,ch)*.10)
                                    self.assertGreater(sc,0)
                                    self.assertGreaterEqual(x-ew/2+1e-8,pad)
                                    self.assertLessEqual(x+ew/2,cw-pad+1e-8)
                                    self.assertGreaterEqual(y-eh/2+1e-8,pad)
                                    self.assertAlmostEqual(y+eh/2,ch-pad)

    def test_geometry_invalid_cells(self):
        self.assertEqual(wave_math.geometry(0,30,20,20,10,10,1,1,0),{'scale':1,'dx':0,'dy':0})

    def test_native_passive_observer_and_uniform_visual_transform(self):
        state=patches.qml('ParsMotionState.qml').decode()
        art=patches.qml('ParsMotionTask.qml').decode()
        self.assertIn('HoverHandler {',state)
        self.assertIn('blocking: false',state)
        self.assertIn('target: null',state)
        self.assertIn('waveContainer.rows === 1',state)
        self.assertIn('!waveRoot.vertical',state)
        self.assertIn('duration(140) > 0',state)
        self.assertIn('waveFallbackTask.containsMouse',state)
        self.assertIn('motionState.registerWaveRoot(nativeTask.tasksRoot)',art)
        self.assertIn('nativeTask.parent === motionState.waveContainer',art)
        self.assertIn('transform: Translate { x: art.wave.dx; y: art.wave.dy }',art)
        self.assertIn('scale: art.wave.scale',art)
        self.assertNotIn('MouseArea {',art)
        self.assertNotIn('xScale:',art)
        t,m=patches.task_patch(TASK,MAIN,{'hover','folder','settings'})
        self.assertIn('TapHandler { id: leftTapHandler }',t)
        self.assertIn('hoverEnabled: true',m)
        self.assertIn('settingsEnabled: true',m)

    def test_same_feature_id_and_translations(self):
        for lang in i18n.LANGUAGES:
            self.assertEqual(i18n.feature(lang,'hover')[0],'Dock Wave')
        self.assertEqual(parser().parse_args(['dock-wave','on','--yes']).action,'on')
        self.assertEqual(parser().parse_args(['dock-wave','off']).action,'off')


class WaveTransactionTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.e=FakeEngine(Path(self.tmp.name))
        self.run_patch=patch('pars_motion.engine.run',return_value=type('R',(),{'returncode':0,'stdout':'active','stderr':''})())
        self.run_patch.start();self.addCleanup(self.run_patch.stop)
        self.sleep_patch=patch('pars_motion.engine.time.sleep');self.sleep_patch.start();self.addCleanup(self.sleep_patch.stop)
        self.uid_patch=patch('pars_motion.engine.os.geteuid',return_value=1000);self.uid_patch.start();self.addCleanup(self.uid_patch.stop)
        self.palette_value=['auto']
        self.palette_patch=patch.object(self.e,'palette',side_effect=lambda:self.palette_value[0]);self.palette_patch.start();self.addCleanup(self.palette_patch.stop)
        self.set_palette_patch=patch.object(self.e,'set_palette',side_effect=lambda v:self.palette_value.__setitem__(0,v));self.set_palette_patch.start();self.addCleanup(self.set_palette_patch.stop)

    def test_enable_disable_preserves_other_effects_preferences_and_layout(self):
        self.e.apply_live({'folder','settings','clock','wifi'},google=False,palette='nord',gear_style='cogwheel')
        panel=self.e.panel.read_bytes();gear=self.e.gear_config.read_bytes();palette=self.e.palette()
        manifest=self.e.load();prepared=set(manifest['features']);files=manifest['files'].copy()
        self.e.set_dock_wave(True)
        self.assertEqual(set(self.e.load()['active']),{'folder','settings','clock','wifi','hover'})
        self.assertEqual(set(self.e.load()['features']),prepared)
        self.assertEqual(self.e.load()['files'],files)
        self.assertFalse(self.e.load()['live_google'])
        self.assertEqual(self.e.panel.read_bytes(),panel);self.assertEqual(self.e.gear_config.read_bytes(),gear);self.assertEqual(self.e.palette(),palette)
        self.e.set_dock_wave(False)
        self.assertEqual(set(self.e.load()['active']),{'folder','settings','clock','wifi'})
        self.assertEqual(self.e.panel.read_bytes(),panel);self.assertEqual(self.e.gear_config.read_bytes(),gear)
        self.e.undo(False);self.assertIn('hover',self.e.load()['active'])

    def test_enable_updates_older_managed_artwork_and_preserves_other_files(self):
        self.e.apply_live({'folder','hover','clipboard'},google=False)
        key='system/'+patches.TASK+'ParsMotionTask.qml'
        old=b'// older managed artwork fixture\n'
        atomic(self.e.target(key),old)
        data=self.e.load();data['files'][key]['installed_sha']=sha(old)
        import json
        atomic(self.e.manifest,json.dumps(data).encode())
        old_panel=self.e.panel.read_bytes();old_runtime=self.e.runtime_value()
        self.e.set_dock_wave(True)
        self.assertEqual(self.e.target(key).read_bytes(),patches.qml('ParsMotionTask.qml'))
        self.assertEqual(self.e.panel.read_bytes(),old_panel);self.assertEqual(self.e.runtime_value(),old_runtime)
        self.e.undo(False);self.assertEqual(self.e.target(key).read_bytes(),old)

    def test_off_fresh_is_noop_and_external_drift_is_refused(self):
        self.assertEqual(self.e.set_dock_wave(False),'Dock Wave is already off.')
        self.assertFalse(self.e.manifest.exists())
        self.e.apply_live({'folder'},google=False)
        key='system/'+patches.TASK+'ParsMotionTask.qml'
        atomic(self.e.target(key),b'// external change')
        with self.assertRaises(MotionError):self.e.set_dock_wave(True)
        self.assertNotIn('hover',self.e.load()['active'])
