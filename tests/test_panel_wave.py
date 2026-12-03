"""Panel containment extension: reversible upgrade, native input and geometry contracts."""
import json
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
    def test_panel_patch_keeps_native_applet_loader_and_layout(self):
        updated=patches.panel_wave_patch(PANEL_SOURCE)
        self.assertEqual(updated.count('ParsMotionPanelWave {'),1)
        self.assertIn('panelLayout: currentLayout',updated)
        self.assertIn('required property Item applet',updated)
        self.assertIn('property bool isAppletContainer: true',updated)
        with self.assertRaises(patches.PatchError):patches.panel_wave_patch(PANEL_SOURCE.replace('id: currentLayout','id: otherLayout'))
        with self.assertRaises(patches.PatchError):patches.panel_wave_patch(PANEL_SOURCE+PANEL_SOURCE)
    def test_runtime_discovery_not_icon_name_list(self):
        q=patches.qml('ParsMotionPanelWave.qml').decode()
        for marker in ('panelLayout.children','c.isAppletContainer !== true','c.applet.plasmoid','applet.internalSystray','tray.visibleLayout','grid.itemAtIndex(i)','cell.item.iconContainer','arrow.iconSize','nativeArtwork(app)','compactRepresentationItem'):
            self.assertIn(marker,q)
        self.assertIn('if (isTaskManager(plugin))',q)
        self.assertIn('org.kde.plasma.panelspacer',q)
        self.assertNotIn('org.kde.plasma.networkmanagement',q)
    def test_sources_are_not_hidden_until_presented(self):
        q=patches.qml('ParsMotionPanelWave.qml').decode()
        self.assertIn('onFrameSwapped: if (visible)',q)
        self.assertIn('!replicas.every(function(s){return s && s.ready && s.nativeItem})',q)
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
        for marker in ('if (!n || amount<=0)','Math.max(0,Math.min(1,amount))','if (now-shownAt>750)','now-s.requestedAt>700','prefs.duration(140) > 0','!panelRoot.plasmoid.userConfiguring','running: wave.safe && (pointer.hovered || !!wave.group)','transformOrigin: wave.above?Item.Bottom:Item.Top','nextGrab=now+35','pending<3'):
            self.assertIn(marker,q)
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
            return SimpleNamespace(returncode=0, stdout='1234' if cmd[0]=='systemctl' else 'qml: PARS_MOTION_PANEL_WAVE_READY', stderr='')
        with patch('pars_motion.engine.shutil.which',return_value='/usr/bin/journalctl'),patch('pars_motion.engine.run',side_effect=reply):
            Engine.verify_logs(self.e,{ART:b'new'})
    def test_missing_ready_marker_blocks_panel_install(self):
        def reply(cmd, **kwargs):
            return SimpleNamespace(returncode=0,stdout='1234' if cmd[0]=='systemctl' else 'qml: other',stderr='')
        with patch('pars_motion.engine.shutil.which',return_value='/usr/bin/journalctl'),patch('pars_motion.engine.run',side_effect=reply):
            with self.assertRaisesRegex(MotionError,'panel controller was not observed'):
                Engine.verify_logs(self.e,{ART:b'new'})
