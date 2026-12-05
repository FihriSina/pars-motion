"""Pure Python and simulated-filesystem tests; no Plasma or sudo required."""
from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import patch

from pars_motion import patches
from pars_motion.engine import Engine, MotionError, atomic, sha
from pars_motion.panel import pin_settings, arrange_system_tray, normal_tray_size

TASK = '''import QtQuick
Item {
    id: task
    TapHandler {
        id: leftTapHandler
        function leftClick(): void {
            nativeActivate()
        }
    }
    KSvg.FrameSvgItem {
        id: frame
    }
    Item {
        Kirigami.Icon {
            id: icon

            anchors.fill: parent

            active: task.highlighted
            enabled: true

            source: model.decoration
        }
        Loader {
            active: model.IsStartup
            sourceComponent: busyIndicator
        }
    }
}
'''
MAIN = '''import QtQuick
Item {
    id: tasks
    property var tasksModel: Item { id: tasksModel }
}
'''
COMPACT = '''import QtQuick
Kirigami.Icon {
    id: defaultCompactRepresentation
    property var plasmoidItem
    source: Plasmoid.icon || "plasma"
    active: mouseArea.containsMouse
    MouseArea { id: mouseArea; onClicked: plasmoidItem.expanded = true }
}
'''
SOUND = '''Item {
    id: main
    MouseArea {
        onWheel: wheel => {}
        Kirigami.Icon {
            anchors.fill: parent
            source: plasmoid.icon
            active: parent.containsMouse
        }
    }
}
'''
CLOCK = '''MouseArea {
    id: main
    Item {
        Grid {
            PlasmaComponents.Label {
                id: timeLabel
                text: "12:00"
            }
        }
    }
    PlasmaComponents.Label {
        id: fontHelper
        font.family: "Original"
        font.weight: Font.Bold
        font.italic: true
        font.pixelSize: 20
    }
}
'''
CONTROL = '''Item {
    id: compactRep
    RowLayout {
        Kirigami.Icon {
            Layout.fillWidth: true
            Layout.fillHeight: true
            source: useCustomButtonImage ? Plasmoid.configuration.customButtonImage : Plasmoid.configuration.icon
            smooth: true
            MouseArea { onClicked: root.expanded = !root.expanded }
        }
    }
}
'''
PANEL_SOURCE = """import QtQuick
import org.kde.plasma.plasmoid
ContainmentItem {
    id: root
    property bool isHorizontal: true
    Item {
        id: currentLayout
        Component {
            Item {
                required property Item applet
                property bool isAppletContainer: true
            }
        }
    }
}
"""
PANEL = '''[Containments][1]
plugin=org.kde.panel

[Containments][1][Applets][8]
plugin=org.kde.plasma.icontasks

[Containments][1][Applets][8][Configuration][General]
launchers=applications:org.kde.dolphin.desktop,applications:org.kde.konsole.desktop
fill=false

[Containments][1][Applets][9]
plugin=local.animated.systemsettings

[Containments][1][Applets][9][Configuration]
custom=keep-in-backup

[Containments][1][Applets][10]
plugin=luisbocanegra.panel.colorizer

[Containments][1][Applets][11]
plugin=org.kde.plasma.systemtray

[Containments][1][Applets][11][Configuration]
SystrayContainmentId=7

[Containments][1][General]
AppletOrder=8;9;10;11

[Containments][7]
plugin=org.kde.plasma.private.systemtray

[Containments][7][General]
extraItems=org.kde.plasma.notifications,org.kde.plasma.bluetooth,org.kde.plasma.volume,org.kde.plasma.networkmanagement,org.kde.plasma.clipboard,pardus-updater
knownItems=org.kde.plasma.notifications,org.kde.plasma.bluetooth,org.kde.plasma.volume,org.kde.plasma.networkmanagement,org.kde.plasma.clipboard,pardus-updater
shownItems=org.kde.plasma.clipboard,pardus-updater
hiddenItems=org.kde.plasma.networkmanagement

[Containments][99]
plugin=org.kde.plasma.folder
'''

class FakeEngine(Engine):
    def __init__(self,root):
        super().__init__(home=root/'home',system=root/'sys',state=root/'state',config_dir=root/'config',local=root/'local',compact=root/'compact.qml')
        self.fail_on=None;self.active=True
        self.home.mkdir();self.compact.write_text(COMPACT)
        files={'system/'+patches.TASK+'Task.qml':TASK,'system/'+patches.TASK+'main.qml':MAIN,
               'system/'+patches.CLOCK+'DigitalClock.qml':CLOCK,'user/'+patches.CONTROL+'CompactRepresentation.qml':CONTROL,
               'system/'+patches.PANEL+'main.qml':PANEL_SOURCE}
        for mode,plugin in patches.TRAY.items():
            files['system/'+plugin+'/contents/ui/main.qml']=SOUND if mode=='sound' else 'Item {\n    id: '+{'wifi':'mainWindow','bluetooth':'root','clipboard':'main'}[mode]+'\n}\n'
        for key,value in files.items():atomic(self.target(key),value.encode())
        atomic(self.panel,PANEL.encode())
        atomic(self.system/'org.kde.plasma.taskmanager/contents/config/main.xml',b'<kcfg><group><entry name="launchers"><default>applications:systemsettings.desktop,preferred://browser</default></entry></group></kcfg>')
    def version(self):return '6.3.6'
    def available(self):return dict.fromkeys(patches.FEATURES,True)
    def google_available(self):return True
    def auth(self,keys):pass
    def check_session(self):pass
    def service(self,action):self.active=action!='stop'
    def verify_logs(self,changes,require_gear=False):pass
    def write_target(self,key,data,staged):
        if self.fail_on==key:
            self.fail_on=None
            raise MotionError('Injected write failure')
        path=self.target(key)
        if data is None:path.unlink(missing_ok=True)
        else:atomic(path,data)

class PatchTests(unittest.TestCase):
    def test_task_anchors(self):
        t,m=patches.task_patch(TASK,MAIN,{'folder','hover'})
        self.assertIn('ParsMotionTask',t);self.assertIn('id: leftTapHandler',t)
        self.assertIn('folderEnabled: true',m);self.assertIn('settingsEnabled: false',m)
    def test_refined_icon_geometry(self):
        task=patches.qml('ParsMotionTask.qml').decode()
        gear=patches.qml('ParsMotionGear.qml').decode()
        tray=patches.qml('ParsMotionTray.qml').decode()
        self.assertIn('scale: art.terminal ? 1.12 : 1',task)
        self.assertIn('Math.min(art.height * .035, 1.5)',task)
        self.assertIn('!settingsGear.item.ready',task)
        self.assertIn('anchors.centerIn: parent',task)
        self.assertIn('c.translate(16, 16)',gear)
        for radius in ('5.9','4.05','1.9'):
            self.assertIn('c.arc(0, 0, '+radius,gear)
        self.assertIn('mode === "copy" ? 1.24',tray)
        # Open clipboard art, including stroke, stays inside its 64px canvas.
        self.assertGreaterEqual(32+(7-.6-32)*1.24,0)
        self.assertLessEqual(32+(55+.6-32)*1.24,64)
    def test_dolphin_theme_icon_fallback(self):
        task=patches.qml('ParsMotionTask.qml').decode()
        self.assertIn('readonly property bool isDolphin:',task)
        self.assertIn('source: art.folder ? "folder" : (art.decoration || (art.isDolphin ? "system-file-manager" : ""))',task)
        self.assertIn('fallback: art.isDolphin ? "folder" : "unknown"',task)
        self.assertRegex(task,r'\n\s*Kirigami\.Icon \{\s+id: originalIcon')
        self.assertIn('visible: !painting.folderDrawn && (!art.settings || settingsGear.status !== Loader.Ready',task)
        self.assertNotIn('id: iconBody',task)
    def test_dolphin_full_size_layered_folder(self):
        task=patches.qml('ParsMotionTask.qml').decode()
        folder=patches.qml('ParsMotionFolder.qml').decode()
        state=patches.qml('ParsMotionState.qml').decode()
        self.assertRegex(task,r'id: folderLoader\s+anchors\.centerIn: parent\s+width: Math\.min\(parent\.width, parent\.height\)')
        self.assertIn('active: art.folder',task)
        self.assertIn('folderLoader.item.ready',task)
        self.assertIn('progress: art.folderProgress',task)
        self.assertIn('accent: art.motionState ? art.motionState.folderColor',task)
        self.assertNotIn('* .43',task)
        self.assertIn('y:27-19*art.progress',folder)
        self.assertIn('yScale:1-art.progress*.35',folder)
        self.assertIn('PARS_MOTION_READY folder',folder)
        self.assertIn('(motion.folderOpen || motion.folderLaunchPending) ? 480 : 380',state)
        self.assertIn('IsWindow',state)
        self.assertIn('IsGroupParent',state)
        self.assertIn('IsStartup',state)
        self.assertIn('system/'+patches.TASK+'ParsMotionFolder.qml',Engine.icon_refresh_keys())
    def test_wrong_anchor_aborts(self):
        with self.assertRaises(patches.PatchError):patches.task_patch(TASK.replace('source: model.decoration','source: other'),MAIN,{'folder'})
    def test_multiple_anchors_abort(self):
        with self.assertRaises(patches.PatchError):patches.task_patch(TASK+TASK,MAIN,{'folder'})
    def test_compact_retains_click_handler(self):
        t=patches.compact_patch(COMPACT)
        self.assertIn('onClicked: plasmoidItem.expanded = true',t)
        self.assertIn('visible: !parsArt.useCustom || !parsArt.ready',t)
    def test_clipboard_follows_popup_state_and_does_not_read_contents(self):
        t=patches.tray_patch('Item {\n    id: main\n}\n','clipboard')
        self.assertIn('parsPopupOpen: main.expanded',t)
        self.assertIn('popupOpen: defaultCompactRepresentation.parsPopupOpen',patches.compact_patch(COMPACT))
        qml=patches.qml('ParsMotionTray.qml').decode()
        for marker in ['PARS_CLIPBOARD_V4', 'readonly property real artScale', 'mode === "copy" && popupOpen ? 1 : 0', 'Behavior on copyProgress']:
            self.assertIn(marker,qml)
        for forbidden in ['onCurrentTextChanged()', 'copyModel', 'onRowsInserted', 'onDataChanged', 'historyModel', 'var reveal=']:
            self.assertNotIn(forbidden,qml)
    def test_volume_retains_wheel(self):
        t=patches.tray_patch(SOUND,'sound');self.assertIn('onWheel: wheel => {}',t);self.assertIn('PreferredDevice.sink.volume',t)
    def test_existing_custom_representation_refused(self):
        with self.assertRaises(patches.PatchError):patches.tray_patch('Item {\n    id: root\n    compactRepresentation: Item {}\n}','bluetooth')
    def test_clock_font_optional(self):
        self.assertIn('parsClockPrefs.featureEnabled("clockfont") ? ("Google Sans") : ("Original")',patches.clock_patch(CLOCK,True))
        self.assertIn('font.family: "Original"',patches.clock_patch(CLOCK,False))
    def test_control_retains_click_and_custom_image(self):
        t=patches.control_patch(CONTROL);self.assertIn('root.expanded = !root.expanded',t);self.assertIn('source: compactRep.useCustomButtonImage ? Plasmoid.configuration.customButtonImage',t);self.assertIn('(compactRep.useCustomButtonImage && !parsControlArt.customArtworkReady) || !parsControlArt.motionEnabled',t);self.assertIn('(!compactRep.useCustomButtonImage || customArtworkReady) && motionEnabled',t)
    def test_panel_pinning_and_legacy_removal(self):
        out,notes=pin_settings(PANEL,remove_legacy=True)
        self.assertIn('launchers=applications:systemsettings.desktop,applications:org.kde.dolphin.desktop,applications:org.kde.konsole.desktop',out)
        self.assertIn('fill=false',out);self.assertIn('AppletOrder=8;10',out)
        self.assertIn('luisbocanegra.panel.colorizer',out);self.assertNotIn('[Applets][9]',out);self.assertTrue(notes)
    def test_pin_idempotent(self):
        once,_=pin_settings(PANEL,remove_legacy=True);twice,_=pin_settings(once,remove_legacy=True);self.assertEqual(once,twice)
    def test_arrange_system_tray(self):
        out,notes=arrange_system_tray(PANEL)
        self.assertIn('extraItems=org.kde.plasma.networkmanagement,org.kde.plasma.volume,org.kde.plasma.bluetooth,org.kde.plasma.clipboard',out)
        self.assertIn('shownItems=org.kde.plasma.networkmanagement,org.kde.plasma.volume,org.kde.plasma.bluetooth,org.kde.plasma.clipboard,pardus-updater',out)
        self.assertIn('hiddenItems=',out)
        self.assertNotIn('scaleIconsToFit=',out)
        self.assertIn('reverseIconOrder=false',out)
        self.assertTrue(notes)
    def test_normal_size_preserves_all_other_settings(self):
        original=PANEL.replace('[Containments][7][General]\n','[Containments][7][General]\nscaleIconsToFit=true\niconSpacing=4\n')
        result,notes=normal_tray_size(original)
        self.assertEqual(result,original.replace('scaleIconsToFit=true','scaleIconsToFit=false'))
        self.assertEqual(normal_tray_size(result)[0],result)
        self.assertEqual(normal_tray_size(PANEL)[0],PANEL)
        arranged,_=arrange_system_tray(original)
        self.assertIn('scaleIconsToFit=true',arranged)
        self.assertIn('iconSpacing=4',arranged)
    def test_live_components_keep_native_fallback(self):
        prefs=patches.qml('ParsMotionPrefs.qml').decode()
        self.assertIn('pars-motion-live.rc',prefs)
        self.assertIn('function featureEnabled(key)',prefs)
        self.assertIn('prefs.featureEnabled(featureKey)',patches.qml('ParsMotionTray.qml').decode())
        self.assertIn('visible: !parsSound.useCustom || !parsSound.ready',patches.tray_patch(SOUND,'sound'))
        self.assertIn('!parsControlArt.motionEnabled',patches.control_patch(CONTROL))
        self.assertIn('motionEnabled: parsClockPrefs.featureEnabled("clock")',patches.clock_patch(CLOCK,True))
    def test_graphical_auth_does_not_run_a_terminal(self):
        import os
        with patch.dict(os.environ,{'PARS_MOTION_GUI_AUTH':'1'}), patch('pars_motion.engine.run') as run:
            e=Engine();e.auth(['system/'+patches.TASK+'Task.qml'])
            run.assert_called_once_with(['sudo','-A','-v'],capture=True,timeout=180)
            run.reset_mock();e.auth(['user/'+patches.CONTROL+'CompactRepresentation.qml']);run.assert_not_called()
    def test_multiple_panels_without_target_refused(self):
        text=PANEL.replace('plugin=local.animated.systemsettings','plugin=some.other.widget')+'\n[Containments][2]\nplugin=org.kde.panel\n[Containments][2][Applets][20]\nplugin=org.kde.plasma.icontasks\n'
        with self.assertRaises(patches.PatchError):pin_settings(text)

class TransactionTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name);self.e=FakeEngine(self.root)
        self.system_call=patch('pars_motion.engine.run',return_value=SimpleNamespace(returncode=0,stdout='active\n',stderr='')).start()
        self.sleep=patch('pars_motion.engine.time.sleep').start()
        self.uid=patch('pars_motion.engine.os.geteuid',return_value=1000).start()
    def tearDown(self):patch.stopall();self.temp.cleanup()
    def test_dry_run_all_does_not_write(self):
        key='system/'+patches.TASK+'Task.qml';before=self.e.read_target(key)
        plan=self.e.plan(set(patches.FEATURES))
        self.assertEqual(len([k for k in plan.changed if not k.endswith('/ParsMotionCustomIcon.qml')]),37);self.assertEqual(len([k for k in plan.changed if k.endswith('/ParsMotionCustomIcon.qml')]),7);self.assertEqual(self.e.read_target(key),before);self.assertFalse(self.e.state.exists())
        self.assertTrue(set(plan.desired)<=patches.allowed_keys())
    def test_terminal_styles_persist_and_undo_without_panel_restart(self):
        self.e.apply_live({'folder','terminal','control'},control_style='signal')
        self.assertEqual(self.e.terminal_style(),'dock');panel=self.e.panel.read_bytes();runtime=self.e.runtime_value()
        with patch.object(self.e,'service') as service,patch.object(self.e,'write_target') as write:
            for style in patches.TERMINAL_STYLES[1:]:
                self.e.apply_preferences(terminal_style=style)
                self.assertEqual(self.e.status()['terminal_style'],style)
                self.assertEqual(self.e.control_style(),'signal')
                self.assertEqual(Engine(home=self.e.home,config_dir=self.e.config_dir).terminal_style(),style)
            self.e.apply_preferences(terminal_style='dock');self.e.undo()
            self.assertEqual(self.e.terminal_style(),'reference');service.assert_not_called();write.assert_not_called()
        self.assertEqual(self.e.panel.read_bytes(),panel);self.assertEqual(self.e.runtime_value(),runtime)
    def test_terminal_missing_component_is_added_and_undoable(self):
        import json
        self.e.apply_live({'terminal','control','hover'},control_style='fold')
        key='system/'+patches.TASK+'ParsMotionTerminal.qml'
        data=self.e.load();data['files'].pop(key);data['version']='0.1.47';self.e.target(key).unlink();atomic(self.e.manifest,json.dumps(data).encode())
        panel=self.e.panel.read_bytes();runtime=self.e.runtime_value();self.assertTrue(self.e.status()['icon_update_available'])
        self.e.refresh_icons();self.assertEqual(self.e.read_target(key),patches.qml('ParsMotionTerminal.qml'))
        self.assertFalse(self.e.status()['icon_update_available']);self.assertEqual(self.e.control_style(),'fold')
        self.assertEqual(self.e.panel.read_bytes(),panel);self.assertEqual(self.e.runtime_value(),runtime);self.e.undo();self.assertFalse(self.e.target(key).exists())
    def test_terminal_preference_drift_and_invalid_value(self):
        with self.assertRaises(MotionError):self.e.apply_preferences(terminal_style='bad')
        self.e.apply_live({'terminal'});self.e.apply_preferences(terminal_style='fold');self.e.write_terminal_preference('relay')
        with self.assertRaisesRegex(MotionError,'Terminal preference changed'):self.e.undo()
        self.assertEqual(self.e.terminal_style(),'relay')
    def test_terminal_renderer_has_no_per_frame_capture_or_timer(self):
        source=patches.qml('ParsMotionTerminal.qml').decode()
        self.assertNotIn('Canvas {',source);self.assertNotIn('Timer {',source);self.assertNotIn('ShaderEffect',source)
        self.assertIn('readonly property var g: geometry(motionStyle,progress)',source)
        self.assertIn('ParsMotionTerminal {',patches.qml('ParsMotionTask.qml').decode())

    def test_control_style_defaults_and_preference_transactions(self):
        self.assertEqual(self.e.control_style(),'magnet');self.assertFalse(self.e.control_config.exists())
        self.e.apply_live({'control','hover','launcher'})
        panel=self.e.panel.read_bytes();runtime=self.e.runtime_value();manifest=self.e.manifest.read_bytes()
        with patch.object(self.e,'service') as service,patch.object(self.e,'write_target') as write:
            for style in patches.CONTROL_STYLES[1:]:
                self.e.apply_preferences(control_style=style)
                self.assertEqual(self.e.status()['control_style'],style)
                self.assertEqual(Engine(home=self.e.home,config_dir=self.e.config_dir).control_style(),style)
                self.assertEqual(self.e.launcher_style(),'pars-paw')
                self.assertEqual(self.e.runtime_value(),runtime);self.assertEqual(self.e.panel.read_bytes(),panel)
            self.e.apply_preferences(control_style='magnet')
            self.e.undo();self.assertEqual(self.e.control_style(),'reference')
            service.assert_not_called();write.assert_not_called()
        self.assertEqual(self.e.panel.read_bytes(),panel)
    def test_control_style_rollback_and_drift(self):
        self.e.apply_live({'control','folder'});before=self.e.manifest.read_bytes();runtime=self.e.runtime_value()
        original=self.e.write_control_preference
        def fail_once(v):
            original(v)
            if v=='fold':raise MotionError('Injected control preference failure')
        with patch.object(self.e,'write_control_preference',side_effect=fail_once):
            with self.assertRaisesRegex(MotionError,'Injected control'):self.e.apply_preferences(control_style='fold')
        self.assertFalse(self.e.control_config.exists());self.assertEqual(self.e.manifest.read_bytes(),before)
        self.assertEqual(self.e.runtime_value(),runtime);self.assertFalse(self.e.pending.exists())
        self.e.apply_preferences(control_style='signal');self.e.write_control_preference('orbit')
        with self.assertRaisesRegex(MotionError,'Control preference changed'):self.e.undo()
        self.assertEqual(self.e.control_style(),'orbit')
    def test_control_style_invalid_and_symlink_refused(self):
        with self.assertRaises(MotionError):self.e.apply_preferences(control_style='invalid')
        atomic(self.e.control_config,b'[Control]\nStyle=invalid\n')
        self.assertEqual(self.e.control_style(),'magnet')
        with self.assertRaises(MotionError):self.e.apply_preferences(control_style='signal')
        self.e.control_config.unlink();external=self.root/'external-control.rc';external.write_text('keep')
        self.e.control_config.symlink_to(external)
        with self.assertRaises(MotionError):self.e.apply_preferences(control_style='signal')
        self.assertEqual(external.read_text(),'keep')
    def test_control_refresh_and_optional_widget_preserve_selection(self):
        self.e.apply_live({'folder','control','hover','launcher'},control_style='fold',launcher_style='pars-iris')
        self.e.apply_live({'folder','hover','launcher'})
        key='user/'+patches.CONTROL+'ParsMotionControl.qml'
        self.assertIn(key,self.e.load()['files']);self.assertNotIn('control',self.e.status()['features'])
        # Emulate a previously managed v0.1.45 control artwork, not an external edit.
        import json
        data=self.e.load();old=b'import QtQuick\nItem { property bool opened: false }\n'
        atomic(self.e.target(key),old);data['files'][key]['installed_sha']=sha(old);data['version']='0.1.45'
        atomic(self.e.manifest,json.dumps(data).encode())
        self.assertTrue(self.e.status()['icon_update_available'])
        self.e.refresh_icons()
        self.assertEqual(self.e.control_style(),'fold');self.assertEqual(self.e.launcher_style(),'pars-iris')
        self.assertNotIn('control',self.e.status()['features']);self.assertEqual(self.e.read_target(key),patches.qml('ParsMotionControl.qml'))
        self.e.apply_live({'folder','hover','launcher','control'})
        self.assertEqual(self.e.control_style(),'fold')
    def test_control_optional_not_implicitly_prepared(self):
        self.e.apply_live({'folder'})
        self.assertNotIn('control',self.e.status()['prepared'])
        self.e.apply_preferences(control_style='signal')
        self.assertNotIn('control',self.e.status()['prepared']);self.assertEqual(self.e.control_style(),'signal')

    def test_gear_style_persists_across_engine_instances(self):
        self.assertEqual(self.e.gear_style(),'classic')
        self.e.apply_live({'settings','folder','clipboard'},google=False)
        panel=self.e.panel.read_bytes(); runtime=self.e.runtime_value(); manifest=self.e.manifest.read_bytes()
        for style in patches.GEAR_STYLES:
            self.e.set_gear_style(style)
            reopened=Engine(home=self.e.home,config_dir=self.e.config_dir,state=self.e.state)
            self.assertEqual(reopened.gear_style(),style)
            self.assertEqual(self.e.status()['gear_style'],style)
            self.assertEqual(self.e.gear_config.read_text(),'[Settings]\nStyle='+style+'\n')
            self.assertEqual(self.e.panel.read_bytes(),panel)
            self.assertEqual(self.e.runtime_value(),runtime)
            self.assertEqual(self.e.manifest.read_bytes(),manifest)
        self.e.refresh_icons()
        self.assertEqual(self.e.gear_style(),'settings')
        with self.assertRaises(MotionError):self.e.set_gear_style('invalid')
        self.assertEqual(self.e.gear_style(),'settings')
    def test_gear_style_invalid_or_symlinked_config(self):
        atomic(self.e.gear_config,b'[Settings]\nStyle=unsupported\n')
        self.assertEqual(self.e.gear_style(),'classic')
        self.e.gear_config.unlink(); target=self.root/'external.rc'; target.write_text('keep')
        self.e.gear_config.symlink_to(target)
        with self.assertRaises(MotionError):self.e.set_gear_style('gear')
        self.assertEqual(target.read_text(),'keep')
    def test_gear_style_refresh_includes_state_and_preference_reader(self):
        for name in ('ParsMotionGear.qml','ParsMotionState.qml','ParsMotionPrefs.qml','ParsMotionTask.qml'):
            self.assertIn('system/'+patches.TASK+name,self.e.icon_refresh_keys())
        self.assertIn('pars-motion-gear.rc',patches.qml('ParsMotionPrefs.qml').decode())
        self.assertIn('gearStyle: art.motionState ? art.motionState.settingsStyle',patches.qml('ParsMotionTask.qml').decode())
        self.assertIn('height: width',patches.qml('ParsMotionGear.qml').decode())
        self.assertIn('transformOrigin: Item.Center',patches.qml('ParsMotionGear.qml').decode())
        self.assertIn('rotation: gear.turnAngle * gear.progress',patches.qml('ParsMotionGear.qml').decode())

    def test_refresh_icons_preserves_panel_runtime_and_other_files(self):
        import json
        self.e.apply_live({'settings','terminal','clipboard','wifi'},google=False)
        data=self.e.load()
        keys=[k for k in self.e.icon_refresh_keys() if k in data['files']]
        # Simulate the previously installed v0.1.8 artwork and its valid manifest.
        for key in keys:
            old=self.e.read_target(key)+b'\n// old artwork\n'
            atomic(self.e.target(key),old)
            data['files'][key]['installed_sha']=sha(old)
        atomic(self.e.manifest,json.dumps(data).encode())
        old_files={k:self.e.read_target(k) for k in data['files']}
        panel=self.e.panel.read_bytes();runtime=self.e.runtime_value()
        self.assertTrue(self.e.status()['icon_update_available'])
        self.e.refresh_icons()
        self.assertEqual(self.e.panel.read_bytes(),panel)
        self.assertEqual(self.e.runtime_value(),runtime)
        self.assertEqual(self.e.load()['active'],data['active'])
        self.assertEqual(self.e.load()['features'],data['features'])
        self.assertFalse(self.e.status()['icon_update_available'])
        for key,value in old_files.items():
            self.assertEqual(self.e.read_target(key),patches.qml(key.rsplit('/',1)[1]) if key in keys else value)
        self.e.undo()
        self.assertEqual(self.e.runtime_value(),runtime)
        self.assertEqual(self.e.panel.read_bytes(),panel)
        self.assertEqual({k:self.e.read_target(k) for k in old_files},old_files)
    def test_custom_artwork_dependency_upgrade_and_undo(self):
        import json
        from pars_motion.custom_icons import IconArtwork
        from test_custom_icons import png
        self.e.apply_live({'folder','launcher','control','wifi'},google=False,launcher_style='hilal-yildiz')
        data=self.e.load()
        helper_keys=[k for k in data['files'] if k.endswith('/ParsMotionCustomIcon.qml')]
        self.assertEqual(len(helper_keys),7)
        # Simulate an older verified manifest without the new dependency.
        for key in helper_keys:
            self.e.target(key).unlink();data['files'].pop(key)
        atomic(self.e.manifest,json.dumps(data).encode())
        old_files={k:self.e.read_target(k) for k in data['files']}
        art=IconArtwork(self.e.config_dir);saved=art.save_one('launcher',png(),{})
        layout=self.e.panel.read_bytes();runtime=self.e.runtime_value()
        self.assertTrue(self.e.status()['icon_update_available'])
        self.e.refresh_icons()
        for key in helper_keys:self.assertEqual(self.e.read_target(key),patches.qml('ParsMotionCustomIcon.qml'))
        self.assertFalse(self.e.status()['icon_update_available'])
        self.assertEqual(self.e.panel.read_bytes(),layout);self.assertEqual(self.e.runtime_value(),runtime);self.assertEqual(art.read(),saved)
        self.assertEqual(self.e.launcher_style(),'hilal-yildiz')
        self.e.undo()
        self.assertEqual({k:self.e.read_target(k) for k in old_files},old_files)
        for key in helper_keys:self.assertIsNone(self.e.read_target(key))
        self.assertEqual(art.read(),saved)
        # Existing unowned dependency cannot be overwritten.
        foreign=helper_keys[0];atomic(self.e.target(foreign),b'foreign')
        with self.assertRaisesRegex(MotionError,'Unmanaged custom icon source'):self.e.refresh_icons()
        self.assertEqual(self.e.read_target(foreign),b'foreign')

    def test_refresh_folder_only_preserves_other_modules_and_preferences(self):
        import json
        self.e.apply_live({'folder','terminal','settings','clipboard','wifi'},google=False)
        key='system/'+patches.TASK+'ParsMotionFolder.qml'
        data=self.e.load(); old=self.e.read_target(key)+b'\n// old badge\n'
        atomic(self.e.target(key),old); data['files'][key]['installed_sha']=sha(old)
        atomic(self.e.manifest,json.dumps(data).encode())
        before={k:self.e.read_target(k) for k in data['files']}
        runtime=self.e.runtime_value();panel=self.e.panel.read_bytes();palette=self.e.palette()
        self.assertTrue(self.e.status()['icon_update_available'])
        self.e.refresh_icons()
        self.assertEqual(self.e.read_target(key),patches.qml('ParsMotionFolder.qml'))
        self.assertEqual({k:self.e.read_target(k) for k in before if k!=key},{k:v for k,v in before.items() if k!=key})
        self.assertEqual(self.e.runtime_value(),runtime)
        self.assertEqual(self.e.panel.read_bytes(),panel)
        self.assertEqual(self.e.palette(),palette)
        self.e.undo()
        self.assertEqual(self.e.read_target(key),old)
    def test_refresh_icons_refuses_unmanaged_or_drifted_files(self):
        with self.assertRaises(MotionError):self.e.refresh_icons()
        self.e.apply({'settings','clipboard'},google=False)
        key=self.e.icon_refresh_keys()[0];atomic(self.e.target(key),b'externally modified')
        with self.assertRaises(MotionError):self.e.refresh_icons()
        self.assertEqual(self.e.read_target(key),b'externally modified')
    def test_apply_and_restore(self):
        source={k:self.e.read_target(k) for k in self.e.source_keys()}
        self.e.apply(set(patches.FEATURES),pin=True,migrate=True)
        self.assertTrue(self.e.active);self.assertFalse(self.e.pending.exists());self.assertIn('settings',self.e.load()['features']);self.assertNotIn('local.animated.systemsettings',self.e.panel.read_text())
        self.e.restore()
        for k,v in source.items():self.assertEqual(self.e.read_target(k),v)
        self.assertEqual(self.e.load()['files'],{});self.assertTrue(self.e.active)
        self.assertIn('applications:systemsettings.desktop',self.e.panel.read_text())
    def test_apply_with_tray_arrangement(self):
        self.e.apply({'wifi','sound','bluetooth','clipboard'},arrange_tray=True)
        panel=self.e.panel.read_text()
        self.assertIn('shownItems=org.kde.plasma.networkmanagement,org.kde.plasma.volume,org.kde.plasma.bluetooth,org.kde.plasma.clipboard,pardus-updater',panel)
        self.assertNotIn('scaleIconsToFit=',panel)
    def test_status_tracks_managed_empty_and_undo(self):
        before=self.e.status();self.assertFalse(before['managed']);self.assertFalse(before['undo_available'])
        self.e.apply({'folder'});info=self.e.status();self.assertTrue(info['managed']);self.assertTrue(info['undo_available']);self.assertFalse(info['last_panel_changed'])
        self.e.restore();info=self.e.status();self.assertTrue(info['managed']);self.assertEqual(info['features'],[]);self.assertTrue(info['undo_available'])
    def test_status_tracks_layout_snapshot(self):
        self.e.apply({'wifi'},arrange_tray=True)
        self.assertTrue(self.e.status()['last_panel_changed'])
    def test_layout_is_reread_after_shell_stops(self):
        real=self.e.service
        def service(action):
            real(action)
            if action=='stop':atomic(self.e.panel,self.e.panel.read_bytes()+b'\n[LatePanelSetting]\nkeep=true\n')
        self.e.service=service
        self.e.apply({'wifi'},arrange_tray=True)
        self.assertIn('[LatePanelSetting]\nkeep=true',self.e.panel.read_text())
    def test_missing_launcher_defaults_refused(self):
        (self.e.system/'org.kde.plasma.taskmanager/contents/config/main.xml').unlink()
        with self.assertRaisesRegex(MotionError,'Cannot verify'):self.e.layout_plan(False)
    def test_live_apply_prepares_native_then_toggles_without_sudo_or_restart(self):
        initial={'folder','clipboard','clock'}
        self.e.apply_live(initial,google=True)
        info=self.e.status();self.assertEqual(set(info['features']),initial)
        self.assertEqual(set(info['prepared']),set(patches.FEATURES)-{'control'})
        self.assertEqual(self.e.runtime_value(),'clipboard,clock,clockfont,folder')
        files={key:self.e.read_target(key) for key in self.e.load()['files']}
        panel=self.e.panel.read_bytes()
        with patch.object(self.e,'auth') as auth, patch.object(self.e,'service') as service, patch.object(self.e,'write_target') as write:
            self.e.apply_live({'wifi','sound','clock'},google=False)
            self.assertEqual(self.e.runtime_value(),'clock,sound,wifi')
            self.assertEqual(set(self.e.status()['features']),{'wifi','sound','clock'})
            auth.assert_not_called();service.assert_not_called();write.assert_not_called()
            self.assertEqual(self.e.panel.read_bytes(),panel)
        self.assertEqual({k:self.e.read_target(k) for k in files},files)
        self.e.undo();self.assertEqual(set(self.e.status()['features']),initial)
        self.assertEqual(self.e.runtime_value(),'clipboard,clock,clockfont,folder')
        with patch.object(self.e,'auth') as auth,patch.object(self.e,'service') as service:
            self.e.apply_live(set());auth.assert_not_called();service.assert_not_called()
        self.assertEqual(self.e.runtime_value(),'none');self.assertEqual(self.e.status()['features'],[])
        self.assertTrue(self.e.status()['prepared']);self.e.restore();self.assertIsNone(self.e.runtime_value());self.assertEqual(self.e.load()['files'],{})
    def test_normalize_tray_only_user_layout_no_auth(self):
        self.e.apply_live({'folder','clipboard'})
        original=self.e.panel.read_text().replace('[Containments][7][General]\n','[Containments][7][General]\nscaleIconsToFit=true\n')
        atomic(self.e.panel,original.encode());runtime=self.e.runtime_value();features=self.e.status()['features']
        with patch.object(self.e,'auth') as auth,patch.object(self.e,'write_target') as write:
            self.e.normalize_tray();auth.assert_not_called();write.assert_not_called()
        self.assertEqual(self.e.panel.read_text(),original.replace('scaleIconsToFit=true','scaleIconsToFit=false'))
        self.assertEqual(self.e.runtime_value(),runtime);self.assertEqual(self.e.status()['features'],features)
        self.e.undo(restore_panel=True);self.assertEqual(self.e.panel.read_text(),original)
    def test_gear_preferences_only_are_undoable_without_restart(self):
        self.e.apply_live({'settings','folder'})
        panel=self.e.panel.read_bytes(); runtime=self.e.runtime_value(); before=self.e.manifest.read_bytes()
        self.assertFalse(self.e.gear_config.exists())
        with patch.object(self.e,'auth') as auth,patch.object(self.e,'service') as service:
            self.e.apply_preferences(gear_style='cogwheel')
            self.assertEqual(self.e.gear_style(),'cogwheel');self.assertEqual(self.e.runtime_value(),runtime);self.assertEqual(self.e.panel.read_bytes(),panel)
            self.e.undo();self.assertFalse(self.e.gear_config.exists());self.assertEqual(self.e.manifest.read_bytes(),before)
            service.assert_not_called();auth.assert_called_once_with({})
    def test_gear_with_effect_toggle_and_palette_undoes_together(self):
        self.e.apply_live({'folder'});self.e.set_gear_style('gear');value=['auto']
        with patch.object(self.e,'palette',side_effect=lambda:value[0]),patch.object(self.e,'set_palette',side_effect=lambda v:value.__setitem__(0,v)),patch.object(self.e,'service') as service:
            self.e.apply_live({'folder','settings'},palette='nord',gear_style='settings')
            self.assertEqual(self.e.gear_style(),'settings');self.assertEqual(value[0],'nord');self.assertEqual(set(self.e.status()['features']),{'settings','folder'})
            self.e.undo();self.assertEqual(self.e.gear_style(),'gear');self.assertEqual(value[0],'auto');self.assertEqual(self.e.status()['features'],['folder']);service.assert_not_called()
    def test_gear_transaction_refuses_drift_on_undo(self):
        self.e.apply_live({'settings'});self.e.apply_preferences(gear_style='gear');self.e.set_gear_style('settings')
        with self.assertRaisesRegex(MotionError,'Gear preference changed'):self.e.undo()
        self.assertEqual(self.e.gear_style(),'settings');self.assertFalse(self.e.pending.exists())
    def test_gear_write_failure_recovers_preference_and_runtime(self):
        self.e.apply_live({'folder'});self.e.set_gear_style('gear');before=self.e.manifest.read_bytes();runtime=self.e.runtime_value()
        original=self.e.write_gear_preference
        def fail_once(v):
            original(v)
            if v=='cogwheel':raise MotionError('Injected preference failure')
        with patch.object(self.e,'write_gear_preference',side_effect=fail_once):
            with self.assertRaisesRegex(MotionError,'Injected preference failure'):self.e.apply_live({'folder','settings'},gear_style='cogwheel')
        self.assertEqual(self.e.gear_style(),'gear');self.assertEqual(self.e.runtime_value(),runtime);self.assertEqual(self.e.manifest.read_bytes(),before);self.assertFalse(self.e.pending.exists())
    def test_palette_transactions_are_user_only_and_undoable(self):
        self.e.apply_live({'folder'})
        value=['auto']
        with patch.object(self.e,'palette',side_effect=lambda:value[0]), patch.object(self.e,'set_palette',side_effect=lambda v:value.__setitem__(0,v)), patch.object(self.e,'auth') as auth, patch.object(self.e,'service') as service:
            self.e.apply_palette('nord')
            self.assertEqual(value[0],'nord');self.assertEqual(self.e.status()['features'],['folder'])
            self.e.undo();self.assertEqual(value[0],'auto');self.assertEqual(self.e.status()['features'],['folder'])
            auth.assert_called_once_with({})  # undo sees no privileged targets
            service.assert_not_called()
    def test_palette_with_toggle_is_one_undoable_transaction(self):
        self.e.apply_live({'folder'}); value=['teal']
        with patch.object(self.e,'palette',side_effect=lambda:value[0]), patch.object(self.e,'set_palette',side_effect=lambda v:value.__setitem__(0,v)), patch.object(self.e,'service') as service:
            self.e.apply_live({'folder','wifi'},palette='nord');self.assertEqual(value[0],'nord')
            self.e.undo();self.assertEqual(value[0],'teal');self.assertEqual(self.e.status()['features'],['folder']);service.assert_not_called()
    def test_new_unselected_module_does_not_cause_privileged_update(self):
        available=dict.fromkeys(patches.FEATURES,True);available['wifi']=False
        with patch.object(self.e,'available',return_value=available):self.e.apply_live({'folder'})
        with patch.object(self.e,'auth') as auth,patch.object(self.e,'service') as service:
            self.e.apply_live({'folder','sound'});auth.assert_not_called();service.assert_not_called()
        self.assertNotIn('wifi',self.e.status()['prepared'])
    def test_live_install_failure_restores_runtime_and_manifest(self):
        self.e.apply_live({'folder'})
        runtime=self.e.runtime_value();before=self.e.manifest.read_bytes()
        self.e.fail_on='user/'+patches.CONTROL+'CompactRepresentation.qml'
        with self.assertRaisesRegex(MotionError,'Injected write failure'):
            self.e.apply_live({'control','clipboard'})
        self.assertEqual(self.e.runtime_value(),runtime);self.assertEqual(self.e.manifest.read_bytes(),before)
    def test_live_dry_run_and_auth_failure_do_not_write(self):
        plan=self.e.live_plan({'clipboard'})
        self.assertEqual(plan.active,{'clipboard'});self.assertFalse(self.e.live_config.exists());self.assertFalse(self.e.manifest.exists())
        with patch.object(self.e,'auth',side_effect=MotionError('cancelled')):
            with self.assertRaisesRegex(MotionError,'cancelled'):self.e.apply_live({'clipboard'})
        self.assertFalse(self.e.live_config.exists());self.assertFalse(self.e.pending.exists())
    def test_reapply_subset_restores_disabled(self):
        self.e.apply({'folder','sound'})
        self.e.apply({'folder'})
        self.assertEqual(self.e.read_target('system/'+patches.TRAY['sound']+'/contents/ui/main.qml'),SOUND.encode())
        self.assertEqual(self.e.load()['features'],['folder'])
    def test_reapply_upgraded_clipboard_preserves_other_features(self):
        current_qml=patches.qml
        old= current_qml('ParsMotionTray.qml') + b'\n// simulated previous release\n'
        def previous_qml(name):
            return old if name=='ParsMotionTray.qml' else current_qml(name)
        with patch.object(patches,'qml',side_effect=previous_qml):
            self.e.apply({'folder','clipboard'})
        folder='system/'+patches.TASK+'Task.qml'
        tray='system/'+patches.TRAY['clipboard']+'/contents/ui/ParsMotionTray.qml'
        original_folder=self.e.read_target(folder)
        plan=self.e.plan({'folder','clipboard'})
        self.assertEqual(set(plan.changed),{tray})
        self.e.apply({'folder','clipboard'})
        self.assertEqual(self.e.read_target(folder),original_folder)
        self.assertEqual(self.e.read_target(tray),current_qml('ParsMotionTray.qml'))
        self.assertEqual(self.e.load()['features'],['clipboard','folder'])
        self.e.restore()
        self.assertIsNone(self.e.read_target(tray))
    def test_external_drift_refused(self):
        self.e.apply({'folder'});key='system/'+patches.TASK+'Task.qml';atomic(self.e.target(key),b'externally changed')
        with self.assertRaisesRegex(MotionError,'changed outside'):self.e.plan({'folder','terminal'})
        self.assertEqual(self.e.read_target(key),b'externally changed')
    def test_rollback_on_write_failure(self):
        self.e.fail_on='system/'+patches.TASK+'main.qml';before={k:self.e.read_target(k) for k in self.e.source_keys()}
        with self.assertRaisesRegex(MotionError,'Injected write failure'):self.e.apply({'folder','settings'},pin=True)
        self.assertTrue(self.e.active);self.assertFalse(self.e.pending.exists());self.assertFalse(self.e.manifest.exists());self.assertEqual(self.e.panel.read_text(),PANEL)
        for k,v in before.items():self.assertEqual(self.e.read_target(k),v)
    def test_legacy_migration_requires_opt_in_and_backup(self):
        key='system/'+patches.TASK+'Task.qml';main='system/'+patches.TASK+'main.qml'
        atomic(self.e.target(key),(TASK+'// PARS_SOFT_GEAR\n').encode());atomic(self.e.target(main),(MAIN+'// PARS_DOCK_V7\n').encode())
        with self.assertRaisesRegex(MotionError,'migration'):self.e.plan({'folder'})
        with self.assertRaisesRegex(MotionError,'No original legacy backup'):self.e.plan({'folder'},migrate=True)
        d=self.e.home/'KDE-Dock-Fix-test';d.mkdir();(d/'Task.qml.original').write_text(TASK);(d/'main.qml.original').write_text(MAIN)
        self.e.apply({'folder'},migrate=True);self.e.restore();self.assertEqual(self.e.read_target(key),TASK.encode())
    def test_undo_restores_previous_working_state(self):
        self.e.apply({'folder'});key='system/'+patches.TASK+'main.qml';before=self.e.read_target(key)
        self.e.apply({'folder','settings'});self.e.undo();self.assertEqual(self.e.load()['features'],['folder']);self.assertEqual(self.e.read_target(key),before)
    def test_local_override_refused(self):
        (self.e.local/'org.kde.plasma.icontasks').mkdir(parents=True)
        with self.assertRaisesRegex(MotionError,'local override'):self.e.plan({'folder'})
    def test_target_allowlist_and_symlink(self):
        with self.assertRaises(MotionError):self.e.target('system/../../etc/passwd')
        key='system/'+patches.TASK+'Task.qml';p=self.e.target(key);p.unlink();p.symlink_to(self.e.compact)
        with self.assertRaisesRegex(MotionError,'Symlinked'):self.e.target(key)
    def test_missing_google_font_fallback(self):
        with patch.object(self.e,'google_available',return_value=False):p=self.e.plan({'clock'},google=True)
        self.assertFalse(p.google);self.assertTrue(any('not installed' in n for n in p.notes))
    def test_backup_checksum_refused(self):
        self.e.apply({'folder'});key='system/'+patches.TASK+'Task.qml';atomic(self.e.state/'base'/key,b'bad')
        with self.assertRaisesRegex(MotionError,'Backup checksum mismatch'):self.e.plan({'folder'})

if __name__=='__main__':unittest.main()
