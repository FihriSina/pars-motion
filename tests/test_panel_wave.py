"""Panel containment extension: reversible upgrade, native input and geometry contracts."""
import json
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
from pars_motion import patches
from pars_motion.engine import Engine, MotionError, atomic, sha
from test_motion import FakeEngine, PANEL_SOURCE

PREFIX='system/'+patches.PANEL
MAIN=PREFIX+'main.qml'
ART=PREFIX+'ParsMotionPanelWave.qml'
PREF=PREFIX+'ParsMotionPrefs.qml'

class PanelWaveTests(unittest.TestCase):
    def test_custom_item_properties_do_not_shadow_qt_item_members(self):
        # Real Qt 6.8 QQuickItem member names, including FINAL properties.
        inherited = set("objectName parent data resources children x y z width height opacity enabled visible palette visibleChildren states transitions state childrenRect anchors left right horizontalCenter top bottom verticalCenter baseline baselineOffset clip focus activeFocus activeFocusOnTab focusPolicy rotation scale transformOrigin transformOriginPoint transform smooth antialiasing implicitWidth implicitHeight containmentMask layer window screen".split())
        q = patches.qml('ParsMotionPanelWave.qml').decode()
        names = set(re.findall(r'^\s*(?:(?:required|readonly)\s+)*property\s+\w+\s+(\w+)\b', q, re.M))
        self.assertFalse(names & inherited, f'Inherited QML property collision: {names & inherited}')
        self.assertIn('property real waveFocusX: 0', q)
        self.assertIn('waveFocusX+=(p.x-waveFocusX)*easing', q)
        self.assertNotRegex(q, r'\bproperty\s+\w+\s+focus\b')

    def test_panel_patch_keeps_native_applet_loader_and_layout(self):
        updated=patches.panel_wave_patch(PANEL_SOURCE)
        self.assertEqual(updated.count('ParsMotionPanelWave {'),1)
        self.assertIn('panelLayout: currentLayout',updated)
        self.assertIn('required property Item applet',updated)
        self.assertIn('property bool isAppletContainer: true',updated)
        with self.assertRaises(patches.PatchError):patches.panel_wave_patch(PANEL_SOURCE.replace('id: currentLayout','id: otherLayout'))
        with self.assertRaises(patches.PatchError):patches.panel_wave_patch(PANEL_SOURCE+PANEL_SOURCE)
    def test_qtquick_215_native_hover_observer(self):
        source=PANEL_SOURCE.replace('import QtQuick\n','import QtQuick 2.15\n',1)
        updated=patches.panel_wave_patch(source)
        self.assertIn('import QtQuick 2.15\n',updated)
        self.assertIn('HoverHandler {',updated)
        self.assertNotRegex(updated,r'(?m)^\s*blocking\s*:')
        self.assertIn('acceptedDevices: PointerDevice.Mouse | PointerDevice.TouchPad',updated)

    def test_runtime_discovery_not_icon_name_list(self):
        q=patches.qml('ParsMotionPanelWave.qml').decode()
        for marker in ('panelLayout.children','c.isAppletContainer !== true','c.applet.plasmoid','applet.internalSystray','tray.visibleLayout','grid.itemAtIndex(i)','delegateItem.iconContainer','arrow.iconSize','nativeArtwork(app)','compactRepresentationItem'):
            self.assertIn(marker,q)
        self.assertIn('if (isTaskManager(plugin))',q)
        self.assertIn('org.kde.plasma.panelspacer',q)
        self.assertNotIn('org.kde.plasma.networkmanagement',q)
    def test_sources_are_not_hidden_until_presented(self):
        q=patches.qml('ParsMotionPanelWave.qml').decode()
        self.assertIn('onFrameSwapped: if (visible)',q)
        self.assertIn('!s || !s.ready || !s.nativeItem || s.replaced || s.skipped',q)
        self.assertIn('s.hider=hiderComponent.createObject(wave,{sourceItem:s.nativeItem})',q)
        self.assertIn('hideSource:true',q)
        self.assertIn('slot.hider.sourceItem=null',q)
        self.assertLess(q.index('slot.hider.sourceItem=null'),q.index('slot.visible=false; slot.destroy()'))
        self.assertIn('Qt.WindowTransparentForInput',q)
        self.assertIn('Qt.WindowDoesNotAcceptFocus',q)
        self.assertIn('blocking: false',q)
        self.assertNotIn('MouseArea {',q)
        self.assertNotIn('saveToFile(',q)
        self.assertNotIn('nativeItem.opacity',q)
        self.assertIn('generation++',q)
        self.assertIn('token!==generation',q)
    def test_idle_and_fallback_guards(self):
        q=patches.qml('ParsMotionPanelWave.qml').decode()
        for marker in ('if (!n || amount<=0)','Math.max(0,Math.min(1,amount))','if (!presented && now-shownAt>750)','now-s.requestedAt>700','prefs.duration(170) <= 0','panelContainment.userConfiguring','running: wave.safe','transformOrigin: wave.above?Item.Bottom:Item.Top','nextGrab=now+(slowFrames?150:60)','captureInFlight'):
            self.assertIn(marker,q)
    def test_tray_has_direct_hover_and_native_mouse_fallback(self):
        q=patches.qml('ParsMotionPanelWave.qml').decode()
        for marker in ('function trayTargets()', 'function syncTrayObservers(force)', 'trayHoverComponent.createObject(item)', 'nativeMousePosition(area,0)', 'item.mouseX', 'cell.containsMouse===true', 'var trayPoint=trayPointerPosition()', 'TRAY_FOCUS', 'trayEntry:true', 'trayMouseBridgeComponent.createObject', 'onPositionChanged(mouse)'):
            self.assertIn(marker,q)
        self.assertIn('if (!p && !group)',q)
        self.assertIn('interval: wave.observerPollDelay(wave.waveBusy)',q)

    def test_tray_observer_failures_report_qml_exception_details(self):
        q=patches.qml('ParsMotionPanelWave.qml').decode()
        self.assertIn('function diagnosticError(error)',q)
        self.assertIn('String(error.stack).split("\\n").slice(0,4)',q)
        self.assertIn('wave.report("TRAY_OBSERVER_FALLBACK",wave.diagnosticError(e))',q)
        self.assertIn('native mouse tracking: "+diagnosticError(e)',q)
        self.assertIn('mouse signal bridge unavailable: "+diagnosticError(e)',q)

    def test_tray_native_transform_without_capture_or_hide(self):
        q=patches.qml('ParsMotionPanelWave.qml').decode()
        for marker in ('visualTarget.transform.push(liveScale)', 'visualTarget.transform.push(liveShift)',
                       'Binding.RestoreBindingOrValue', 'if (!slot || slot.taskCopy || slot.nativeTray',
                       'else if (!s.nativeTray)', 'q.taskCopy || q.nativeTray || q.controlSource || q.liveArtwork || q.pending',
                       'if (v.nativeTray) { if (!applyTrayTransform(v,placements[k].scale,placements[k].cx-v.cx)) retryTray=true', 'updateLocalTray(p,now)', 'resetTrayTransforms()',
                       'cellRect.cx-size/2', 'TRAY_LIVE', 'trayLocalAmount'):
            self.assertIn(marker,q)
        self.assertLess(q.index('updateLocalTray(p,now)'),q.index('if (blockedUntilExit)'))

    def test_launcher_motion_uses_native_icon_and_restores_it(self):
        q=patches.qml('ParsMotionPanelWave.qml').decode()
        art=patches.qml('ParsMotionLauncher.qml').decode()
        for marker in ('function launcherApplet()', 'function launcherArtworkItem(item, depth)', 'function launcherGeometry(item)', 'function syncLauncher(force)', 'launcherArt.sourceItem=artwork', 'typeof app.plasmoid.expanded === \"boolean\"', 'interval: wave.launcherPollDelay(wave.inputActive, launcherArt.opened, launcherArt.progress, !!wave.launcherTargetApplet)', 'style: prefs.launcherStyle', 'z: 1000'):
            self.assertIn(marker,q)
        for marker in ('ShaderEffectSource {', 'hideSource: root.replacingNative', 'live: visible && !root.cacheableOriginal', 'property bool opened: false', 'property string style: "pars-paw"', 'function paintGlyph(ctx)', 'anadolu-ufku'):
            self.assertIn(marker,art)
        self.assertEqual(len(patches.LAUNCHER_STYLES),28)
        self.assertEqual(len(set(patches.LAUNCHER_STYLES)),28)
        for style in patches.LAUNCHER_STYLES:self.assertIn('g === \"'+style+'\"',art)
        self.assertIn('launcher',patches.FEATURES)
        self.assertIn('system/'+patches.PANEL+'ParsMotionLauncher.qml',patches.allowed_keys())
        # While the morph overlay hides the native compact icon, Dock Wave must
        # capture the morph artwork itself and keep the applet as its hit target.
        self.assertIn('isApplicationLauncher(plugin) && launcherSafe && launcherArt.active && launcherArt.sourceItem',q)
        self.assertIn('item:launcherArt.sourceItem',q)
        self.assertIn('hit:a,plugin:plugin',q)
        self.assertIn('launcherPaint:launcherArt.artworkRect',q)
        self.assertIn('LAUNCHER_WAVE_LIVE',q)
        self.assertIn('launcherWaveCaptureReported=false',q)

    def test_launcher_glyph_fits_actual_painted_icon_bounds(self):
        q=patches.qml('ParsMotionPanelWave.qml').decode()
        art=patches.qml('ParsMotionLauncher.qml').decode()
        for marker in ('var painted=launcherArtworkRect(artwork,4)',
                       'var paintX=paintedPoint.x-point.x, paintY=paintedPoint.y-point.y',
                       'var right=Math.min(rect.w,paintX+painted.w), bottom=Math.min(rect.h,paintY+painted.h)',
                       'launcherArt.artworkRect=nextArtworkRect',
                       'launcherPaint:launcherArt.artworkRect',
                       'LAUNCHER_BOUNDS', 'Math.min(rect.w,paintX+painted.w)'):
            self.assertIn(marker,q)
        for marker in ('property rect artworkRect: Qt.rect(0, 0, 0, 0)',
                       'x: root.artworkRect.width > 0 ? root.artworkRect.x : 0',
                       'width: root.artworkRect.width > 0 ? root.artworkRect.width : root.width',
                       'Math.min(canvasSize.width, canvasSize.height) * root.glyphInset',
                       'ctx.translate((canvasSize.width - side) / 2, (canvasSize.height - side) / 2)',
                       'ctx.scale(side / 100, side / 100)'):
            self.assertIn(marker,art)

    def test_launcher_morph_uses_hidpi_canvas_and_directional_easing(self):
        art=patches.qml('ParsMotionLauncher.qml').decode()
        for marker in ('import QtQuick.Window', 'Screen.devicePixelRatio',
                       'canvasSize: Qt.size', 'renderTarget: Canvas.Image',
                       'onCanvasSizeChanged: { root.builtinGlyphReady=false; requestPaint() }',
                       'textureSize: Qt.size', 'mipmap: true',
                       'easing.type: Easing.Linear', 'motion.duration=Math.max(1,Math.round(ms*remaining))',
                       'scale: root.pose.glyphScale / root.samples', 'onPainted: root.builtinGlyphReady=true'):
            self.assertIn(marker,art)
        self.assertNotIn('onProgressChanged: artwork.requestPaint()',art)
        self.assertIn('duration: prefs.duration(520)',patches.qml('ParsMotionPanelWave.qml').decode())

    def test_launcher_canvas_uses_full_logical_viewport(self):
        art=patches.qml('ParsMotionLauncher.qml').decode()
        self.assertIn('canvasSize: Qt.size(Math.max(1, Math.ceil(width)),',art)
        self.assertIn('Math.max(1, Math.ceil(height)))',art)
        self.assertNotIn('Math.ceil(width * root.renderDpr)',art)
        self.assertNotIn('Math.ceil(height * root.renderDpr)',art)
        self.assertIn('Inverse scale preserves the logical glyph bounds',art)
        # Anadolu Ufku must be painted wholly inside the same 100x100 viewBox.
        self.assertIn('circle(ctx,50,37,19,goldColor)',art)
        self.assertIn('path(ctx,[[8,73],[31,45],[46,62],[63,38],[92,73]]',art)
        self.assertIn('path(ctx,[[8,79],[33,61],[48,75],[71,53],[92,79]]',art)

    def test_launcher_wave_uses_live_timeline_and_hidpi_fallback(self):
        q=patches.qml('ParsMotionPanelWave.qml').decode()
        for marker in ('property real captureScale:', 'launcherMorph:true',
                       'var factor=captureScale',
                       'Math.ceil(targetItem.width*factor)',
                       'Math.ceil(targetItem.height*factor)',
                       'externalProgress: launcherArt.progress',
                       'nextGrab=now+(slowFrames?150:60)', 'mipmap:true', 'asynchronous:true'):
            self.assertIn(marker,q)
        self.assertIn('prefs.duration(170)',q)
        state=patches.qml('ParsMotionState.qml').decode()
        self.assertIn('var ease=1-Math.exp(-dt/55)',state)

    def test_native_container_hover_and_screen_binding(self):
        updated=patches.panel_wave_patch(PANEL_SOURCE)
        for marker in ('id: parsPanelWave','anchors.fill: parent','panelContainment: root.Plasmoid',
                       'screenRect: root.screenGeometry','readonly property alias parsMotionHover: parsWidgetHover',
                       'enabled: parsPanelWave.safe','target: null'):
            self.assertIn(marker,updated)
        q=patches.qml('ParsMotionPanelWave.qml').decode()
        for marker in ('widgetHoverActive','c.parsMotionHover.hovered','function pointerPosition()',
                       'c.mapToGlobal(pos.x,pos.y)','panelLayout.mapToGlobal(pt.x,pt.y)',
                       'var p=pointerPosition()','screen=screenRect'):
            self.assertIn(marker,q)
    def test_capture_failure_is_isolated_and_compact_fallback_is_available(self):
        q=patches.qml('ParsMotionPanelWave.qml').decode()
        for marker in ('slot.pending=false; slot.skipped=true','if (v.obstacle)',
                       'compact && compact.visible', 'nativeTray:!overflow',
                       'skipCapture(slot,"native widget cannot be captured")',
                       'skipCapture(s,"widget image unavailable")'):
            self.assertIn(marker,q)
    def test_screen_overflow_is_not_limited_to_native_task_boundary(self):
        q=patches.qml('ParsMotionPanelWave.qml').decode()
        self.assertIn('function surfaceBounds(g, screen)',q)
        self.assertIn('left:Math.max(screen.x,Math.floor(first.x-margin))',q)
        self.assertIn('right:Math.min(screen.x+screen.width,Math.ceil(last.x+last.w+margin))',q)
        self.assertIn('positions(group.items,waveFocusX,strength,Math.max(extent.x,group.left),Math.min(extent.x+extent.width,group.right),placementWorkspace)',q)
    def test_runtime_diagnostics_distinguish_disabled_and_capture_failure(self):
        q=patches.qml('ParsMotionPanelWave.qml').decode()
        for marker in ('inactiveReason','PARS_MOTION_PANEL_WAVE_READY v17','report("STATE"',
                       'report("HIT"','report("CAPTURE_SKIPPED"','invalid screen geometry',
                       'overflow surface not presented; requested '):
            self.assertIn(marker,q)
    def test_combined_task_widget_surface_uses_live_task_art(self):
        q=patches.qml('ParsMotionPanelWave.qml').decode()
        state=patches.qml('ParsMotionState.qml').decode()
        for marker in ('state.panelTaskArts()', 'r.taskState=state', 'candidates=candidates.concat(tasks)', 'copy.taskCopy=v.taskState.makePanelCopy(copy,v.item)', 'if (!slot || slot.taskCopy || slot.nativeTray', 'slot.nativeItem.panelWavePresented=false', 'claimedStates=states', 'releaseTasks()', 'a.taskState.syncPanelCopy(s.taskCopy,a.item)'):
            self.assertIn(marker,q)
        self.assertIn('waveTracking: !panelWaveOwner && waveSafe',state)
        self.assertIn('enabled: motion.waveSafe',state)
        self.assertIn('syncIndicator(slot,a)',state)
        self.assertIn('panelWaveOwner.noteTaskActivation(art)',state)
        self.assertIn('PARS_MOTION_TASK_WAVE_READY v12',state)

    def test_combined_model_replacement_and_bounded_capture(self):
        q=patches.qml('ParsMotionPanelWave.qml').decode()
        for marker in ('sameWaveKey(v.taskKey,other.taskKey)', 'now-modelGapAt<180', 'now-startedAt>450', 'widget image timeout', 'report("PREPARED"', 'firstFrameSeen', 'replicas=made.slice()', 's.width=a.w; s.height=a.h'):
            self.assertIn(marker,q)
        self.assertLess(q.index('slot.nativeItem.panelWavePresented=false'),q.index('releaseTasks()',q.index('function stop(')))

    def test_build_only_installs_when_hover_prepared(self):
        # Pure patch test with a minimal fake installed panel.
        with tempfile.TemporaryDirectory() as tmp:
            e=FakeEngine(Path(tmp))
            reader=lambda key:e.read_target(key).decode()
            result=patches.build({'folder'},reader,lambda:e.compact.read_text(),False,panel_wave=True)
            self.assertNotIn(ART,result)
            result=patches.build({'hover'},reader,lambda:e.compact.read_text(),False,panel_wave=True)
            self.assertEqual(set(result)&{MAIN,ART,PREF},{MAIN,ART,PREF})
            self.assertTrue(set(result)<=patches.allowed_keys())

class PanelWaveTransactionTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.e=FakeEngine(Path(self.tmp.name))
        for p in (patch('pars_motion.engine.run',return_value=SimpleNamespace(returncode=0,stdout='active',stderr='')),patch('pars_motion.engine.time.sleep'),patch('pars_motion.engine.os.geteuid',return_value=1000)):
            p.start();self.addCleanup(p.stop)
    def test_upgrade_from_task_only_and_undo(self):
        original=self.e.read_target(MAIN)
        self.e.target(MAIN).unlink()
        self.e.apply_live({'hover','folder','settings'},google=False,gear_style='cogwheel')
        atomic(self.e.target(MAIN),original)
        task={k:self.e.read_target(k) for k in self.e.load()['files']}
        layout=self.e.panel.read_bytes();runtime=self.e.runtime_value();gear=self.e.gear_config.read_bytes()
        self.assertTrue(self.e.status()['icon_update_available'])
        self.e.set_dock_wave(True)
        self.assertIn(ART,self.e.load()['files']);self.assertIn('ParsMotionPanelWave',self.e.read_target(MAIN).decode())
        self.assertEqual(task,{k:self.e.read_target(k) for k in task})
        self.assertEqual(self.e.runtime_value(),runtime);self.assertEqual(self.e.panel.read_bytes(),layout);self.assertEqual(self.e.gear_config.read_bytes(),gear)
        self.e.undo();self.assertEqual(self.e.read_target(MAIN),original);self.assertIsNone(self.e.read_target(ART))
    def test_gui_refresh_adds_extension_without_enabling_other_effects(self):
        original=self.e.read_target(MAIN);self.e.target(MAIN).unlink()
        self.e.apply_live({'folder','settings'},google=False)
        atomic(self.e.target(MAIN),original)
        runtime=self.e.runtime_value();layout=self.e.panel.read_bytes()
        self.e.refresh_icons();self.assertIsNotNone(self.e.read_target(ART));self.assertEqual(runtime,self.e.runtime_value());self.assertEqual(layout,self.e.panel.read_bytes());self.assertNotIn('hover',self.e.load()['active'])
        self.e.set_dock_wave(True);self.assertIn('hover',self.e.load()['active'])
        self.e.set_dock_wave(False);self.assertEqual(self.e.runtime_value(),runtime)
    def test_refresh_upgrades_old_manifest_with_bridge_and_undo(self):
        self.e.apply_live({'hover','folder'},google=False,wave_style='fixed')
        data=self.e.load()
        keys=['system/'+prefix+'ParsMotionBridge.qml' for prefix in (patches.TASK,patches.PANEL)]
        # Simulate a V7 manifest without the newly introduced shared component.
        for key in keys:
            self.e.target(key).unlink();del data['files'][key]
        old_art=self.e.read_target(ART)+b'\n// V7 fixture'
        atomic(self.e.target(ART),old_art);data['files'][ART]['installed_sha']=sha(old_art)
        atomic(self.e.manifest,json.dumps(data).encode())
        runtime=self.e.runtime_value();layout=self.e.panel.read_bytes()
        self.e.refresh_icons()
        for key in keys:
            self.assertEqual(self.e.read_target(key),patches.qml('ParsMotionBridge.qml'))
            self.assertIn(key,self.e.load()['files'])
        self.assertEqual(self.e.runtime_value(),runtime)
        self.assertEqual(self.e.panel.read_bytes(),layout)
        self.assertEqual(self.e.wave_style(),'fixed')
        self.e.undo()
        for key in keys:self.assertIsNone(self.e.read_target(key))
        self.assertEqual(self.e.read_target(ART),old_art)

    def test_refresh_adds_control_replica_without_enabling_widget(self):
        self.e.apply_live({'hover','folder'},google=False)
        data=self.e.load(); key='system/'+patches.PANEL+'ParsMotionControl.qml'
        self.e.target(key).unlink(); del data['files'][key]
        old_art=self.e.read_target(ART)+b'\n// previous release fixture'
        atomic(self.e.target(ART),old_art);data['files'][ART]['installed_sha']=sha(old_art)
        atomic(self.e.manifest,json.dumps(data).encode())
        runtime=self.e.runtime_value();layout=self.e.panel.read_bytes()
        self.e.refresh_icons()
        self.assertEqual(self.e.read_target(key),patches.qml('ParsMotionControl.qml'))
        self.assertIn(key,self.e.load()['files'])
        self.assertNotIn('control',self.e.load()['active'])
        self.assertIsNone(self.e.read_target('user/'+patches.CONTROL+'ParsMotionControl.qml'))
        self.assertEqual(self.e.runtime_value(),runtime);self.assertEqual(self.e.panel.read_bytes(),layout)
        self.e.undo();self.assertIsNone(self.e.read_target(key));self.assertEqual(self.e.read_target(ART),old_art)

    def test_launcher_feature_installs_native_panel_morph_and_style(self):
        self.e.apply_live({'launcher'},google=False,launcher_style='anadolu-ufku')
        info=self.e.status()
        self.assertIn('launcher',info['features'])
        self.assertEqual(info['launcher_style'],'anadolu-ufku')
        self.assertEqual(self.e.read_target('system/'+patches.PANEL+'ParsMotionLauncher.qml'),patches.qml('ParsMotionLauncher.qml'))
        self.assertIn(b'PARS_MOTION_PANEL_WAVE_READY v17',self.e.read_target('system/'+patches.PANEL+'ParsMotionPanelWave.qml'))
        self.assertIn('function syncLauncher(force)',self.e.read_target(ART).decode())
        self.e.undo()
        self.assertNotIn('launcher',self.e.status()['features'])
        self.assertFalse(self.e.launcher_config.exists())

    def test_launcher_style_preference_is_user_only_and_reversible(self):
        self.e.apply_live({'hover','folder'},google=False)
        before=self.e.panel.read_bytes();runtime=self.e.runtime_value();manifest=self.e.load().copy()
        with patch.object(self.e,'auth',side_effect=AssertionError('unexpected auth')),patch.object(self.e,'service',side_effect=AssertionError('unexpected restart')):
            self.e.apply_preferences(launcher_style='pars-iris')
            self.assertEqual(self.e.launcher_style(),'pars-iris')
            self.assertEqual(self.e.panel.read_bytes(),before);self.assertEqual(self.e.runtime_value(),runtime)
            self.assertEqual(self.e.load()['files'],manifest['files']);self.assertEqual(self.e.load()['features'],manifest['features'])
        self.e.undo();self.assertEqual(self.e.launcher_style(),'pars-paw');self.assertFalse(self.e.launcher_config.exists())

    def test_new_launcher_choices_persist_and_undo(self):
        self.e.apply_live({'hover','launcher','folder'},google=False,launcher_style='pars-paw',wave_style='fixed')
        before=self.e.panel.read_bytes();runtime=self.e.runtime_value();manifest=self.e.load()['files']
        prior='pars-paw'
        for key in patches.LAUNCHER_STYLES[-4:]:
            self.e.apply_preferences(launcher_style=key)
            self.assertEqual(self.e.status()['launcher_style'],key)
            self.assertEqual(self.e.panel.read_bytes(),before)
            self.assertEqual(self.e.runtime_value(),runtime)
            self.assertEqual(self.e.load()['files'],manifest)
            self.e.undo();self.assertEqual(self.e.launcher_style(),prior)

    def test_launcher_style_rejects_external_drift_and_symlinks(self):
        with self.assertRaisesRegex(MotionError,'Unknown launcher style'):
            self.e.apply_preferences(launcher_style='invalid-style')
        self.e.apply_preferences(launcher_style='pars-pixel')
        self.e.write_launcher_preference('anadolu-ufku')
        with self.assertRaisesRegex(MotionError,'Launcher preference changed'):
            self.e.undo()
        self.e.launcher_config.unlink();self.e.launcher_config.symlink_to(self.e.panel)
        with self.assertRaisesRegex(MotionError,'Symlinked launcher preference'):
            self.e.apply_preferences(launcher_style='pars-paw')

    def test_foreign_panel_patch_refused_without_write(self):
        original=self.e.read_target(MAIN);broken=original.replace(b'id: currentLayout',b'id: foreignLayout')
        atomic(self.e.target(MAIN),broken)
        with self.assertRaises(MotionError):self.e.set_dock_wave(True)
        self.assertEqual(self.e.read_target(MAIN),broken);self.assertIsNone(self.e.read_target(ART));self.assertFalse(self.e.manifest.exists())
    def test_install_failure_rolls_back_new_files_and_task_state(self):
        original=self.e.read_target(MAIN)
        self.e.fail_on=ART
        with self.assertRaises(MotionError):self.e.set_dock_wave(True)
        self.assertEqual(self.e.read_target(MAIN),original);self.assertIsNone(self.e.read_target(ART));self.assertFalse(self.e.manifest.exists())
    def test_drift_and_local_override_refused(self):
        self.e.apply_live({'hover'},google=False)
        old=self.e.read_target(ART);atomic(self.e.target(ART),old+b'\n// external change')
        with self.assertRaises(MotionError):self.e.set_dock_wave(True)
        atomic(self.e.target(ART),old)
        (self.e.local/'org.kde.panel').mkdir(parents=True)
        with self.assertRaises(MotionError):self.e.set_dock_wave(True)

    def test_ready_marker_required_for_panel_install(self):
        def reply(cmd, **kwargs):
            return SimpleNamespace(returncode=0, stdout='1234' if cmd[0]=='systemctl' else 'qml: PARS_MOTION_PANEL_WAVE_READY v17', stderr='')
        with patch('pars_motion.engine.shutil.which',return_value='/usr/bin/journalctl'),patch('pars_motion.engine.run',side_effect=reply):
            Engine.verify_logs(self.e,{ART:b'new'})
    def test_new_version_requires_both_ready_markers(self):
        task_key='system/'+patches.TASK+'ParsMotionState.qml'
        changed={ART:patches.qml('ParsMotionPanelWave.qml'),task_key:patches.qml('ParsMotionState.qml')}
        for log,expected in (('qml: PARS_MOTION_PANEL_WAVE_READY v16\nqml: PARS_MOTION_TASK_WAVE_READY v12','panel controller'), ('qml: PARS_MOTION_PANEL_WAVE_READY v17\nqml: PARS_MOTION_TASK_WAVE_READY v11','task controller'),('qml: PARS_MOTION_PANEL_WAVE_READY v17','task controller')):
            def reply(cmd,**kwargs):return SimpleNamespace(returncode=0,stdout='1234' if cmd[0]=='systemctl' else log,stderr='')
            with patch('pars_motion.engine.shutil.which',return_value='/usr/bin/journalctl'),patch('pars_motion.engine.run',side_effect=reply):
                with self.assertRaisesRegex(MotionError,expected):Engine.verify_logs(self.e,changed)
        def good(cmd,**kwargs):return SimpleNamespace(returncode=0,stdout='1234' if cmd[0]=='systemctl' else 'qml: PARS_MOTION_PANEL_WAVE_READY v17\nqml: PARS_MOTION_TASK_WAVE_READY v12',stderr='')
        with patch('pars_motion.engine.shutil.which',return_value='/usr/bin/journalctl'),patch('pars_motion.engine.run',side_effect=good):Engine.verify_logs(self.e,changed)

    def test_missing_ready_marker_blocks_panel_install(self):
        def reply(cmd, **kwargs):
            return SimpleNamespace(returncode=0,stdout='1234' if cmd[0]=='systemctl' else 'qml: other',stderr='')
        with patch('pars_motion.engine.shutil.which',return_value='/usr/bin/journalctl'),patch('pars_motion.engine.run',side_effect=reply):
            with self.assertRaisesRegex(MotionError,'panel controller was not observed'):
                Engine.verify_logs(self.e,{ART:b'new'})

    def test_final_property_error_blocks_even_without_outer_type_error(self):
        def reply(cmd, **kwargs):
            log = f'{self.e.target(ART)}:40:5: Cannot override FINAL property'
            return SimpleNamespace(returncode=0, stdout='1234' if cmd[0]=='systemctl' else log, stderr='')
        with patch('pars_motion.engine.shutil.which',return_value='/usr/bin/journalctl'), patch('pars_motion.engine.run',side_effect=reply):
            with self.assertRaisesRegex(MotionError,'Cannot override FINAL property'):
                Engine.verify_logs(self.e,{ART:b'new'})

    def test_versioned_hover_error_is_reported_not_just_missing_ready(self):
        log = f'error when loading applet "org.kde.panel" {self.e.target(MAIN)}:231:21: "HoverHandler.blocking" is not available in QtQuick 2.15.'
        def reply(cmd, **kwargs):
            return SimpleNamespace(returncode=0, stdout='1234' if cmd[0]=='systemctl' else log, stderr='')
        with patch('pars_motion.engine.shutil.which',return_value='/usr/bin/journalctl'), patch('pars_motion.engine.run',side_effect=reply):
            with self.assertRaisesRegex(MotionError,'HoverHandler.blocking'):
                Engine.verify_logs(self.e,{ART:b'new',MAIN:b'new'})
