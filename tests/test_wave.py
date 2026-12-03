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

    @staticmethod
    def items(n=7,pitch=44,width=36,offset=200,extra=1):
        return [dict(cx=offset+i*pitch,w=width,pitch=pitch,extra=extra if i==2 else 1) for i in range(n)]

    def test_peak_and_readability(self):
        items=self.items()
        focus=items[3]['cx']
        idle=wave_math.positions(items,focus,0,0,900)
        peak=wave_math.positions(items,focus,1,0,900)
        self.assertEqual(idle,[dict(scale=1,cx=a['cx']) for a in items])
        self.assertAlmostEqual(peak[3]['scale'],1.7)
        self.assertAlmostEqual(peak[2]['scale'],1.525)
        self.assertAlmostEqual(peak[1]['scale'],1.175)
        self.assertAlmostEqual(peak[3]['cx'],focus)
        self.assertGreater(36*peak[3]['scale'],44) # actually extends beyond native panel height

    def test_geometry_no_overlap_or_vertical_clipping(self):
        # Validate expanded centres with every native size and intermediate strength.
        for pitch in (24,32,40,48,64,96):
            for width in (pitch*.5,pitch*.75,pitch-3):
                for extra in (1,1.12):
                    for strength in (0,.25,.5,.75,1):
                        items=self.items(7,pitch,width,200,extra)
                        for f in range(-2,15):
                            r=wave_math.positions(items,200+f*pitch/2,strength,0,1600)
                            for i,(a,g) in enumerate(zip(items,r)):
                                self.assertGreaterEqual(g['scale'],1)
                                self.assertLessEqual(g['scale'],1.7)
                                if not strength:self.assertEqual(g,dict(scale=1,cx=a['cx']))
                                if i:
                                    b,prior=items[i-1],r[i-1]
                                    base=(a['w']*a['extra']+b['w']*b['extra'])/2+2
                                    overlap=max(0,base-(a['cx']-b['cx']))
                                    required=(a['w']*a['extra']*g['scale']+b['w']*b['extra']*prior['scale'])/2+2-overlap
                                    self.assertGreaterEqual(g['cx']-prior['cx']+1e-8,required)

    def test_geometry_invalid_cells(self):
        self.assertEqual(wave_math.positions([],0,1,0,900),[])
        items=self.items(7,40,36,20)
        idle=wave_math.positions(items,140,0,0,280)
        self.assertEqual(idle,[dict(scale=1,cx=a['cx']) for a in items])
        for g in wave_math.positions(items,140,1,0,280):self.assertGreaterEqual(g['scale'],1)

    def test_no_idle_scale_even_on_dense_panel(self):
        for pitch in (16,24,32,48):
            items=self.items(10,pitch,pitch-1,pitch/2,1.12)
            for focus in (0,50,500):
                self.assertEqual(wave_math.positions(items,focus,0,0,pitch*10),[dict(scale=1,cx=a['cx']) for a in items])

    def test_click_through_overflow_window_and_native_fallback(self):
        state=patches.qml('ParsMotionState.qml').decode()
        art=patches.qml('ParsMotionTask.qml').decode()
        for marker in ('PlasmaCore.Dialog.Tooltip','PlasmaCore.Dialog.NoBackground','Qt.WindowTransparentForInput','Qt.WindowDoesNotAcceptFocus','transformOrigin: motion.waveAbove ? Item.Bottom : Item.Top','waveDialogComponent.createObject(motion)','motion.waveShowing','waveWindow.x=left; waveWindow.y=top'):
            self.assertIn(marker,state)
        self.assertIn('opacity: art.waveCloneReady && !art.pressed ? 0 : 1',art)
        self.assertIn('sourceComponent: art.waveArtwork',art)
        self.assertIn('sourceComponent: modelData ? modelData.waveArtwork : null',state)
        self.assertIn('onPressedChanged: if (pressed && registeredState) registeredState.cancelWave()',art)
        self.assertNotIn('var rest =',state)
        self.assertNotIn('scale: art.wave.scale',art)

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
        self.assertIn('a.nativeTask.parent !== waveContainer',state)
        self.assertIn('x: placement ? placement.x : 0',state)
        self.assertIn('scale: placement ? placement.scale : 1',state)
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
