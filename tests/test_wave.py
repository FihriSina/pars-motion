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
        self.assertIn('opacity: art.waveCloneReady ? 0 : 1',art)
        self.assertIn('sourceComponent: art.waveArtwork',art)
        self.assertIn('overflowReplica: true',state)
        self.assertIn('waveCloneComponent.createObject(waveWindow.cloneHost)',state)
        self.assertNotIn('model: motion.waveArts',state)
        self.assertIn('onPressedChanged: if (registeredState) registeredState.noteWavePress(art, pressed)',art)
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
        self.assertIn('duration(170) > 0',state)
        self.assertIn('waveFallbackTask.containsMouse',state)
        self.assertIn('motionState.registerWaveRoot(nativeTask.tasksRoot)',art)
        self.assertIn('a.nativeTask.parent !== waveContainer',state)
        self.assertIn('var nextX=placements[j].cx-left-item.w/2, nextY=item.y-top',state)
        self.assertIn('if (slot.x!==nextX) slot.x=nextX',state)
        self.assertIn('if (slot.scale!==placements[j].scale) slot.scale=placements[j].scale',state)
        self.assertNotIn('MouseArea {',art)
        self.assertNotIn('xScale:',art)
        t,m=patches.task_patch(TASK,MAIN,{'hover','folder','settings'})
        self.assertIn('id: leftTapHandler',t)
        self.assertIn('nativeActivate()',t)
        self.assertIn('hoverEnabled: true',m)
        self.assertIn('settingsEnabled: true',m)

    def test_press_and_release_keep_existing_magnification(self):
        state=patches.qml('ParsMotionState.qml').decode()
        art=patches.qml('ParsMotionTask.qml').decode()
        self.assertNotIn('registeredState.cancelWave()',art)
        self.assertNotIn('art.waveCloneReady && !art.pressed',art)
        self.assertNotIn('if (a.pressed ||',state)
        self.assertIn('var active = pointerActive || clickBridge',state)
        self.assertIn('if (pointerActive && now >= waveFocusHoldUntil) {',state)
        self.assertIn('now < wavePressUntil || now < waveClickUntil',state)
        self.assertIn('waveClickUntil = Date.now() + 450',state)
        self.assertIn('var clickBridge = hold && !pointerActive',state)
        self.assertIn('waveActivationUntil = Date.now() + 1200',state)
        self.assertIn('onWaveTrackingChanged: { if (!waveTracking) cancelWave(); else fallbackFrameDemand=true }',state)
        self.assertNotIn('if (changed && waveShowing)',state)
        self.assertIn('if (!waveShowing || changed)',state)

    def test_real_activation_precedes_native_launch_and_startup_indicator_follows_art(self):
        t,_=patches.task_patch(TASK,MAIN,{'hover','folder','settings'})
        self.assertLess(t.index('icon.noteActivation()'),t.index('nativeActivate()'))
        self.assertEqual(t.count('nativeActivate()'),1)
        self.assertIn('launcher: !!task.model?.IsLauncher',t)
        self.assertIn('starting: !!task.model?.IsStartup',t)
        self.assertIn('startupIndicator: busyIndicator',t)
        self.assertIn('active: model.IsStartup && !icon.waveCloneReady',t)
        art=patches.qml('ParsMotionTask.qml').decode()
        self.assertIn('sourceComponent: art.startupIndicator',art)
        self.assertIn('painting.parent.overflowCopy && art.starting',art)
        self.assertIn('!(painting.folderDrawn || art.terminal || (art.settings',art)
        self.assertIn('catch (e) { console.warn("PARS_MOTION Dock Wave activation:", e) }',art)

    def test_anticipation_starts_only_for_accepted_launcher_and_expires(self):
        state=patches.qml('ParsMotionState.qml').decode()
        self.assertIn('if (!art.launcher || !initialized) return',state)
        for kind,role,actual in [('folder','folder','f'),('terminal','terminal','t'),('settings','settings','s')]:
            self.assertIn(f'if (art.{role} && !{kind}Open) {{ {kind}LaunchPending = true; {kind}LaunchTimeout.restart() }}',state)
            if kind=='terminal':
                self.assertIn('terminalTargetOpen: terminalOpen || terminalLaunchPending',state)
                self.assertIn('var target=terminalTargetOpen ? 1 : 0',state)
                self.assertIn('onTerminalTargetOpenChanged: syncTerminalMotion(true)',state)
                self.assertIn('Math.abs(target-terminalProgress)',state)
            else:
                self.assertIn(f'{kind}Progress: {kind}Open || {kind}LaunchPending ? 1 : 0',state)
            self.assertIn(f'id: {kind}LaunchTimeout; interval: 1800; onTriggered: motion.{kind}LaunchPending = false',state)
            self.assertLess(state.index('folderOpen = f; terminalOpen = t; settingsOpen = s'),state.index(f'if ({actual}) {{ {kind}LaunchPending = false;'))
        press=state.split('function noteWavePress(art, down) {',1)[1].split('function noteActivation(art)',1)[0]
        self.assertNotIn('LaunchPending',press)

    def test_incompatible_native_startup_or_click_hook_refused(self):
        for source in [TASK.replace('function leftClick(): void','function otherClick(): void'),
                       TASK.replace('sourceComponent: busyIndicator','sourceComponent: otherIndicator')]:
            with self.assertRaises(patches.PatchError):patches.task_patch(source,MAIN,{'hover'})

    def test_independent_replicas_survive_model_replacement(self):
        state=patches.qml('ParsMotionState.qml').decode()
        art=patches.qml('ParsMotionTask.qml').decode()
        self.assertIn('property var waveSlots: []',state)
        self.assertIn('old.find(function(s) { return s && s.sourceArt === items[i].art })',state)
        self.assertIn('sameWaveKey(candidate.appKey,a.appKey)',state)
        self.assertIn('slot=best || waveCloneComponent.createObject(waveWindow.cloneHost)',state)
        self.assertIn('a.decoration !== "unknown" && slot.decoration!==a.decoration',state)
        self.assertIn('if (orphan.sourceArt!==null) orphan.sourceArt=null',state)
        self.assertIn('hold && now-orphan.lastSeen<1200',state)
        self.assertIn('!overflowReplica && parent',art)
        self.assertIn('property bool overflowCopy: art.overflowReplica',art)
        self.assertNotIn('Repeater {',state)

    def test_no_native_reveal_until_independent_copy_presented(self):
        state=patches.qml('ParsMotionState.qml').decode()
        art=patches.qml('ParsMotionTask.qml').decode()
        self.assertIn('!slot.artworkReady || !slot.presentedOnce',state)
        self.assertIn('motion.markWavePresented()',state)
        self.assertIn('registeredState.presentedSlotFor(art)',art)
        self.assertIn('sameWaveKey(slot.appKey,art.appKey)',state)
        self.assertIn('slot.sourceArt === art',state)
        self.assertIn('!waveWindow.visible || !waveWindow.presented',state)

    def test_click_holds_existing_window_and_missing_row_geometry(self):
        state=patches.qml('ParsMotionState.qml').decode()
        self.assertIn('hold && waveSlots.some(function(slot)',state)
        self.assertIn('now-slot.lastSeen < 180',state)
        self.assertIn('left=waveRect.x; right=waveRect.x+waveRect.width',state)
        self.assertIn('top=waveRect.y; bottom=waveRect.y+waveRect.height',state)
        self.assertIn('if (!items.length) { if (!hold) cancelWave(); return }',state)
        self.assertIn('if (!waveEligible) { if (!hold) cancelWave(); return }',state)
        self.assertIn('waveTracking: !panelWaveOwner && waveSafe && !panelWaveSuspended && (waveEligible ||',state)

    def test_running_marker_and_shadow_are_shared_artwork(self):
        art=patches.qml('ParsMotionTask.qml').decode()
        t,_=patches.task_patch(TASK,MAIN,{'hover'})
        for marker in ('runningWindow: !!task.model?.IsWindow || !!task.model?.IsGroupParent','activeWindow: !!task.model?.IsActive','minimizedWindow: !!task.model?.IsMinimized','indicatorEnabled: inPanel','opacity: icon.waveCloneReady || (icon.indicatorEnabled','id: leftTapHandler'):
            self.assertIn(marker,t)
        for marker in ('property bool panelWavePresented','id: runningMarker','id: dockShadow','createRadialGradient','art.overflowReplica && art.shadowStrength > .01','Math.max(0,4-art.indicatorGap)','art.runningWindow || art.starting || art.attentionWindow'):
            self.assertIn(marker,art)
        self.assertNotIn('MouseArea {',art)
        self.assertIn('opacity: art.waveCloneReady ? 0 : 1',art)
        with self.assertRaises(patches.PatchError):patches.task_patch(TASK.replace('id: frame','id: otherFrame'),MAIN,{'hover'})

    def test_audio_badge_and_fixed_marker_implementation(self):
        task,_=patches.task_patch(TASK,MAIN,{'hover'})
        art=patches.qml('ParsMotionTask.qml').decode()
        state=patches.qml('ParsMotionState.qml').decode()
        self.assertIn('nativeAudioBadge: task.audioStreamIcon ?? null',task)
        self.assertIn('audioMuted: !!task.muted',task)
        self.assertIn('sourceItem: art.waveCloneReady ? art.nativeAudioBadge : null',art)
        self.assertIn('source: art.audioMuted ? "audio-volume-muted-symbolic"',art)
        self.assertIn('!art.overflowReplica && art.fixedIndicator && art.hasIndicator',art)
        self.assertIn('active: !art.fixedIndicator && art.indicatorEnabled',art)
        self.assertIn('nativeOffsetX',art)
        self.assertIn('var audioOpacity=a.nativeAudioBadge && a.nativeAudioBadge.visible ? a.nativeAudioBadge.opacity : 0',state)
        self.assertIn('if (slot.replicaAudioOpacity!==audioOpacity)',state)
        self.assertEqual(parser().parse_args(['wave-style','fixed']).value,'fixed')

    def test_fixed_shadow_connects_exact_marker_and_icon_edges(self):
        art=patches.qml('ParsMotionTask.qml').decode()
        bridge=patches.qml('ParsMotionBridge.qml').decode()
        preview=(Path(__file__).resolve().parents[1]/'pars_motion'/'preview.py').read_text()
        for marker in ('art.width/2+art.nativeOffsetX','originalIcon.paintedWidth','originalIcon.paintedHeight',
                       'paintedH*.12','edgeDistance-underlap','art.replicaZoom',
                       'drawEnabled: art.overflowReplica && art.fixedIndicator'):
            self.assertIn(marker,art)
        for marker in ('iconMid-iconHalf-x,iconEdge-y','iconMid+iconHalf-x,iconEdge-y',
                       'anchorMid+anchorHalf-x,anchorEdge-y','anchorMid-anchorHalf-x,anchorEdge-y',
                       'ctx.closePath()', 'ctx.createLinearGradient','onAnchorMidChanged: if (visible) requestPaint()',
                       'onIconEdgeChanged: if (visible) requestPaint()', 'Qt.rgba(0,0,0,.46)'):
            self.assertIn(marker,bridge)
        self.assertNotIn('createRadialGradient',bridge)
        self.assertIn('bridge.lineTo(marker_x+mark_w/2,baseline)',preview)
        self.assertIn('bridge.lineTo(marker_x-mark_w/2,baseline)',preview)

    def test_fixed_shadow_does_not_require_a_running_window(self):
        art=patches.qml('ParsMotionTask.qml').decode()
        panel=patches.qml('ParsMotionPanelWave.qml').decode()
        # The bridge and lift work for closed pinned launchers. Only the marker
        # depends on running-window state; the original audio and input remain.
        self.assertIn('fixedLift: overflowReplica && fixedIndicator ? 8 * bridgeAmount : 0',art)
        self.assertIn('active: !art.overflowReplica && art.fixedIndicator && art.hasIndicator',art)
        self.assertIn('readWaveStyle: true',panel)
        for marker in ('org.kde.plasma.kickoff','org.kde.plasma.kicker','launcherArtworkRect',
                       'launcherShadowRect','launcherPaint','drawEnabled: copy.launcherBridge && copy.ready',
                       'copy.launcherPaint.height*.12','prefs.waveStyle==="fixed" && !nativeTray && !taskCopy'):
            self.assertIn(marker,panel)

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

    def test_wave_style_user_only_and_undo(self):
        self.e.apply_live({'folder','hover','wifi'},google=False)
        files=self.e.load()['files'].copy();runtime=self.e.runtime_value();panel=self.e.panel.read_bytes()
        self.assertEqual(self.e.wave_style(),'follow')
        with patch.object(self.e,'auth',side_effect=AssertionError('unexpected privilege')),patch.object(self.e,'service',side_effect=AssertionError('unexpected restart')):
            self.e.apply_preferences(wave_style='fixed')
            self.assertEqual(self.e.status()['wave_style'],'fixed')
            self.assertEqual(self.e.load()['files'],files)
            self.assertEqual(self.e.runtime_value(),runtime);self.assertEqual(self.e.panel.read_bytes(),panel)
        self.e.undo();self.assertEqual(self.e.wave_style(),'follow');self.assertFalse(self.e.wave_config.exists())

    def test_wave_style_rejects_symlink_and_drift(self):
        self.e.apply_live({'hover'},google=False,wave_style='fixed')
        self.assertEqual(self.e.wave_style(),'fixed')
        self.e.write_wave_preference('follow')
        with self.assertRaisesRegex(MotionError,'Wave preference changed'):self.e.undo()
        self.e.wave_config.unlink(); self.e.wave_config.symlink_to(self.e.panel)
        before=self.e.panel.read_bytes()
        with self.assertRaises(MotionError):self.e.apply_preferences(wave_style='fixed')
        self.assertEqual(self.e.panel.read_bytes(),before)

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

    def test_gui_icon_refresh_upgrades_native_click_hook_with_rollback(self):
        self.e.apply_live({'folder','hover','settings','clipboard'},google=False,gear_style='cogwheel')
        key='system/'+patches.TASK+'Task.qml'
        art_key='system/'+patches.TASK+'ParsMotionTask.qml'
        # A valid managed older installation must upgrade hooks and artwork atomically.
        old=self.e.read_target(key).replace(b'            icon.noteActivation() // PARS_MOTION_PATCH\n',b'').replace(b'active: model.IsStartup && !icon.waveCloneReady',b'active: model.IsStartup')
        old_art=b'// previous managed artwork\n'
        atomic(self.e.target(key),old);atomic(self.e.target(art_key),old_art)
        data=self.e.load()
        data['files'][key]['installed_sha']=sha(old);data['files'][art_key]['installed_sha']=sha(old_art)
        import json
        atomic(self.e.manifest,json.dumps(data).encode())
        panel=self.e.panel.read_bytes();runtime=self.e.runtime_value();gear=self.e.gear_config.read_bytes()
        self.e.refresh_icons()
        self.assertIn(b'icon.noteActivation()',self.e.read_target(key))
        self.assertIn(b'active: model.IsStartup && !icon.waveCloneReady',self.e.read_target(key))
        self.assertEqual(self.e.read_target(art_key),patches.qml('ParsMotionTask.qml'))
        self.assertEqual(self.e.panel.read_bytes(),panel);self.assertEqual(self.e.runtime_value(),runtime);self.assertEqual(self.e.gear_config.read_bytes(),gear)
        self.assertFalse(self.e.status()['icon_update_available'])
        self.e.undo(False);self.assertEqual(self.e.read_target(key),old);self.assertEqual(self.e.read_target(art_key),old_art)

    def test_off_fresh_is_noop_and_external_drift_is_refused(self):
        self.assertEqual(self.e.set_dock_wave(False),'Dock Wave is already off.')
        self.assertFalse(self.e.manifest.exists())
        self.e.apply_live({'folder'},google=False)
        key='system/'+patches.TASK+'ParsMotionTask.qml'
        atomic(self.e.target(key),b'// external change')
        with self.assertRaises(MotionError):self.e.set_dock_wave(True)
        self.assertNotIn('hover',self.e.load()['active'])
