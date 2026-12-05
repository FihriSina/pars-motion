"""Structural fixtures based on the public Plasma 6 Control Station component layout.
Not a substitute for compiling the actual installed third-party widget.
"""
import json
import shutil
import subprocess
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from types import SimpleNamespace
from pars_motion import control_glass as glass, patches
from pars_motion.engine import MotionError, atomic
from pars_motion.__main__ import parser
from test_motion import FakeEngine

ROOT='''import QtQuick
Item {
    id: root
    property real scale: 1
    property bool isDarkTheme: true
    property color themeBgColor: "black"
    property bool enableTransparency: true
    property int transparencyLevel: 80
    property bool animations: true
}
'''
SOURCES={
'FullRepresentation.qml':'''import QtQuick
Item {
    id: fullRep
    property bool expanded: root.expanded
    Loader {
        id: wrapper
        active: true
        source: layouts[plasmoid.configuration.layout]
    }
    function togglePage() { nativeTogglePage() }
}
''',
'lib/Card.qml':'''import QtQuick
Rectangle {
    id: rectangle
    property bool filled: !flat
    property alias customBgColor: cardBg.color
    Item {
        id: shadowContainer
        visible: shadow
        layer.enabled: true
        Rectangle {
            id: shadowWidget
            radius: cornerRadius
        }
        DropShadow {
            source: shadowWidget
        }
    }
    Rectangle {
        id: cardBg;
        color: !filled ? "transparent" :
            root.enableTransparency ? root.themeBgColor : root.themeBgColor
        border.color: root.disabledBgColor
        border.width: root.showBorders && bordr ? 1 : 0
        width: shadowWidget.width
        height: shadowWidget.height
        radius: cornerRadius
        z: -1
    }
    Rectangle {
        id: contentOverflowIndicator
        radius: cornerRadius
        visible: showContentOverflowIndicator
    }
    MouseArea {
        enabled: !root.editingLayout
        onClicked: rectangle.clicked()
    }
}
''',
'lib/CardButton.qml':'''Card {
    id: cardButton
    property alias title: title.text
    PlasmaComponents.Label {
        id: heading
        font.weight: Font.Bold
        visible: !parent.small && text
    }
    PlasmaComponents.Label {
        id: title
        font.weight: parent.small ? Font.Bold : Font.Normal
        visible: text && showTitle
    }
}
''',
'lib/Icon.qml':'''Item {
    property bool enableQuickAction: false
    Rectangle {
        id: rect
        radius: width/2
        color: icon.selected ? highlightColor : root.disabledBgColor
        anchors.fill: parent
        Kirigami.Icon {
            id: icon
            anchors.fill: parent
        }
    }
    MouseArea {
        enabled: !root.editingLayout && enableQuickAction
        onClicked: quickActionTriggered()
    }
}
''',
'lib/Slider.qml':'''Card {
    property bool thinSlider: false
    property bool mediumSizeSlider: false
    Loader {
        sourceComponent: root.usePlasmaSliders ? plasmaSlider : customSlider
    }
    Component {
        id: customSlider
        Slider {
            id: slider
            stepSize: sliderComp.stepSize
            background: Rectangle {
                implicitHeight: thinSlider ? 7 : mediumSizeSlider ? 11 : 22
                width: slider.availableWidth
                height: parent.height
                radius: height / 2
                Rectangle {
                    id: levelIndicator
                    width: (value - from) / (to - from) * slider.width
                    height: parent.height - 2
                    color: highlightColor
                    radius: height / 2
                    anchors.verticalCenter: parent.verticalCenter
                }
            }
            handle: Rectangle {
                id: handle
                implicitWidth: thinSlider ? 17 :
                    levelIndicator.height
                implicitHeight: thinSlider ? 17 : levelIndicator.height
                radius: mediumSizeSlider ? 10 : height / 2
                color: slider.pressed ? "transparent" : "white"
                border.color: "gray"
                Behavior on implicitWidth { NumberAnimation { duration: 200 } }
            }
            WheelHandler {
                onWheel: wheel => slider.increase()
            }
        }
    }
}
'''}

class GlassTransforms(unittest.TestCase):
    def test_all_five_anchors_and_input_preservation(self):
        glass.check_root(ROOT)
        out={n:glass.transform(n,s) for n,s in SOURCES.items()}
        self.assertEqual(set(out),set(glass.FILES))
        for name,src in out.items():
            self.assertIn(glass.MARKER,src)
            self.assertNotIn('ShaderEffect',src)
            self.assertNotIn('Timer {',src)
            self.assertNotIn('ShaderEffectSource',src)
            self.assertNotIn('grabToImage',src)
        self.assertIn('layer.enabled: false',out['lib/Card.qml'])
        self.assertIn('visible: false //',out['lib/Card.qml'])
        self.assertIn('property alias customBgColor: cardBg.color',out['lib/Card.qml'])
        self.assertIn('border.width: root.showBorders && bordr ? 1 : 0',out['lib/Card.qml'])
        self.assertIn('onClicked: rectangle.clicked()',out['lib/Card.qml'])
        self.assertIn('source: layouts[plasmoid.configuration.layout]',out['FullRepresentation.qml'])
        self.assertIn('function togglePage() { nativeTogglePage() }',out['FullRepresentation.qml'])
        self.assertIn('color: icon.selected ? highlightColor : root.disabledBgColor',out['lib/Icon.qml'])
        self.assertIn('onClicked: quickActionTriggered()',out['lib/Icon.qml'])
        self.assertIn('root.usePlasmaSliders ? plasmaSlider : customSlider',out['lib/Slider.qml'])
        self.assertIn('onWheel: wheel => slider.increase()',out['lib/Slider.qml'])
        self.assertIn('thinSlider ? 5 : mediumSizeSlider ? 7 : 10',out['lib/Slider.qml'])
        self.assertIn('slider.position * parent.width',out['lib/Slider.qml'])
        self.assertIn('slider.mirrored ? parent.right',out['lib/Slider.qml'])
        self.assertIn('Kirigami.Units.veryShortDuration',out['lib/Icon.qml'])
    def test_v2_only_native_popup_background_opacity(self):
        out=glass.transform('FullRepresentation.qml',SOURCES['FullRepresentation.qml'])
        self.assertIn('fullRep.Window.window',out)
        self.assertIn('target: fullRep.parsGlassNativeFrame',out)
        self.assertIn('property: "opacity"',out)
        self.assertIn('fullRep.expanded',out)
        self.assertIn('Binding.RestoreBindingOrValue',out)
        self.assertIn('PARS_MOTION_CONTROL_GLASS_FRAME_MATCH V2',out)
        self.assertNotIn('parsGlassSurface',out)
        self.assertNotIn('window.opacity',out)
        self.assertNotIn('backgroundHints:',out)
        card=glass.transform('lib/Card.qml',SOURCES['lib/Card.qml'])
        self.assertIn('Math.min(width, height) * 0.50',card)
        self.assertIn('root.transparencyLevel / 200',card)
        with self.assertRaises(patches.PatchError):
            glass.transform('FullRepresentation.qml',SOURCES['FullRepresentation.qml']+'\n// PARS_MOTION_CONTROL_GLASS_V1')

    def test_native_frame_selector(self):
        # Evaluate the exact production selector, not an independent reimplementation.
        # The target-only Qt/KWin rendering test remains separate.
        if not shutil.which('node'):
            # Node is optional on the target desktop; structural tests still run.
            self.assertIn('ancestor !== win.mainItem',glass.FRAME_SELECTOR)
            self.assertIn('if (found !== null) return null',glass.FRAME_SELECTOR)
            return
        js=glass.FRAME_SELECTOR+r'''
        const assert=require('assert');
        const obj=(name, props={})=>({toString:()=>name+'(0x1234)',...props});
        const frame=obj('PlasmaQuick::DialogBackground',{opacity:1});
        const main=obj('QQuickItem'), content=obj('QQuickRootItem',{children:[frame,main]});
        const win=obj('PlasmaQuick::AppletPopup',{mainItem:main,contentItem:content});
        const rep=obj('FullRepresentation_QMLTYPE_22',{parent:main});
        assert.strictEqual(parsGlassFindNativeFrame(win,main),frame);
        assert.strictEqual(parsGlassFindNativeFrame(win,rep),frame);
        assert.strictEqual(parsGlassFindNativeFrame(null,rep),null);
        assert.strictEqual(parsGlassFindNativeFrame(win,obj('Unrelated')),null);
        assert.strictEqual(parsGlassFindNativeFrame(obj('PanelView',{mainItem:main,contentItem:content}),rep),null);
        assert.strictEqual(parsGlassFindNativeFrame(obj('QQuickWindow',{mainItem:main,contentItem:content}),rep),null);
        content.children=[main,obj('QQuickRectangle')];
        assert.strictEqual(parsGlassFindNativeFrame(win,rep),null);
        content.children=[frame,main,obj('PlasmaQuick::DialogBackground')];
        assert.strictEqual(parsGlassFindNativeFrame(win,rep),null);
        content.children=[main];
        assert.strictEqual(parsGlassFindNativeFrame(win,rep),null);
        assert.strictEqual(frame.opacity,1); // selector never writes
        '''
        subprocess.run(['node','-e',js],check=True,timeout=10)

    def test_unknown_duplicate_or_unowned_anchors_fail(self):
        for name,src in SOURCES.items():
            with self.subTest(name=name):
                with self.assertRaises(patches.PatchError):glass.transform(name,'Item {}')
                with self.assertRaises(patches.PatchError):glass.transform(name,src+'\n// '+glass.MARKER)
        with self.assertRaises(patches.PatchError):glass.transform('other.qml','Item {}')
        with self.assertRaises(patches.PatchError):glass.check_root(ROOT.replace('property bool animations: true',''))
        with self.assertRaises(patches.PatchError):glass.transform('FullRepresentation.qml',SOURCES['FullRepresentation.qml']+'\n    id: fullRep\n')
    def test_old_two_way_slider(self):
        src=SOURCES['lib/Slider.qml'].replace('    property bool mediumSizeSlider: false\n','').replace('thinSlider ? 7 : mediumSizeSlider ? 11 : 22','thinSlider ? 7 : 22')
        self.assertIn('thinSlider ? 5 : 9',glass.transform('lib/Slider.qml',src))
    def test_cli_and_allowlist(self):
        self.assertEqual(parser().parse_args(['control-glass','on','--yes']).action,'on')
        self.assertTrue(set(glass.KEYS)<=patches.allowed_keys())
        self.assertFalse(any(k.startswith('system/') for k in glass.KEYS))
        self.assertNotIn('user/'+patches.CONTROL+'lib/Other.qml',patches.allowed_keys())
    def test_staged_preflight_uses_real_package_and_fails_on_error(self):
        with tempfile.TemporaryDirectory() as d:
            ui=Path(d)/'widget/contents/ui';ui.mkdir(parents=True)
            (ui/'main.qml').write_text(ROOT)
            for name,source in SOURCES.items():atomic(ui/name,source.encode())
            desired={n:glass.transform(n,s).encode() for n,s in SOURCES.items()}
            def verify(args,**kwargs):
                staged=Path(args[4]);self.assertNotEqual(staged,ui)
                self.assertEqual((staged/'main.qml').read_text(),ROOT)
                for name,src in desired.items():self.assertEqual((staged/name).read_bytes(),src)
                self.assertEqual(kwargs['env']['QT_QPA_PLATFORM'],'offscreen')
                self.assertTrue(kwargs['timeout']>0)
                return SimpleNamespace(returncode=1,stdout='injected compiler failure')
            with patch('pars_motion.control_glass.subprocess.run',side_effect=verify):
                with self.assertRaisesRegex(patches.PatchError,'preflight failed'):glass.preflight(ui,desired)
            for name,src in SOURCES.items():self.assertEqual((ui/name).read_text(),src)
            (ui/'bad-link').symlink_to(ui/'main.qml')
            with self.assertRaisesRegex(patches.PatchError,'linked'):glass.preflight(ui,desired)

class GlassTransactions(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.e=FakeEngine(Path(self.tmp.name))
        self.ui=self.e.target(glass.KEYS[0]).parent
        atomic(self.ui.parent.parent/'metadata.json',json.dumps({'KPlugin':{'Id':'KdeControlStation','Version':'2.8.0'}}).encode())
        atomic(self.ui/'main.qml',ROOT.encode())
        for name,source in SOURCES.items():atomic(self.ui/name,source.encode())
        for p in ('pars_motion.engine.time.sleep','pars_motion.control_glass.preflight'):
            item=patch(p);item.start();self.addCleanup(item.stop)
        item=patch('pars_motion.engine.run',return_value=SimpleNamespace(returncode=0,stdout='active\n',stderr=''));item.start();self.addCleanup(item.stop)
        item=patch('pars_motion.engine.os.geteuid',return_value=1000);item.start();self.addCleanup(item.stop)
    def snapshot(self):return {key:self.e.read_target(key) for key in glass.KEYS}
    def test_on_off_undo_preserves_runtime_layout_and_compact(self):
        self.e.apply_live({'folder','control','launcher'},control_style='signal',launcher_style='hilal-yildiz')
        base=self.snapshot();panel=self.e.panel.read_bytes();runtime=self.e.runtime_value();compact=self.e.read_target('user/'+patches.CONTROL+'CompactRepresentation.qml')
        self.e.set_control_glass(True);styled=self.snapshot()
        self.assertEqual(self.e.status()['control_glass']['state'],'on')
        self.assertNotEqual(styled,base);self.assertEqual(self.e.set_control_glass(True),'No changes needed.')
        self.e.refresh_icons();self.assertEqual(styled,self.snapshot())
        self.e.set_control_glass(False);self.assertEqual(base,self.snapshot());self.assertEqual(self.e.status()['control_glass']['state'],'off')
        self.e.undo();self.assertEqual(styled,self.snapshot())
        self.assertEqual(self.e.panel.read_bytes(),panel);self.assertEqual(self.e.runtime_value(),runtime)
        self.assertEqual(self.e.control_style(),'signal');self.assertEqual(self.e.launcher_style(),'hilal-yildiz')
        self.assertEqual(self.e.read_target('user/'+patches.CONTROL+'CompactRepresentation.qml'),compact)
    def test_v1_migration_is_detected_upgraded_and_reversible(self):
        base=self.snapshot()
        transform=glass.transform
        with patch('pars_motion.control_glass.transform',side_effect=lambda name,src:transform(name,src).replace(glass.MARKER,'PARS_MOTION_CONTROL_GLASS_V1')):
            self.e.set_control_glass(True)
        legacy=self.snapshot()
        status=self.e.control_glass_status()
        self.assertEqual(status['state'],'on');self.assertTrue(status['update_available'])
        self.e.set_control_glass(True)
        self.assertNotEqual(self.snapshot(),legacy)
        self.assertEqual(self.e.control_glass_status()['revision'],'V2')
        self.assertFalse(self.e.control_glass_status()['update_available'])
        self.e.undo();self.assertEqual(self.snapshot(),legacy)
        self.assertTrue(self.e.control_glass_status()['update_available'])
        self.e.set_control_glass(True);self.e.set_control_glass(False)
        self.assertEqual(self.snapshot(),base)

    def test_normal_effect_toggle_keeps_glass_and_full_restore_removes_it(self):
        base=self.snapshot();self.e.set_control_glass(True);styled=self.snapshot()
        self.e.apply_live({'folder','control'});self.assertEqual(styled,self.snapshot())
        self.e.apply_live(set());self.assertEqual(styled,self.snapshot())
        self.e.restore();self.assertEqual(base,self.snapshot());self.assertEqual(self.e.status()['control_glass']['state'],'off')
    def test_preflight_failure_and_write_failure_never_partially_install(self):
        base=self.snapshot();self.e.fail_on=glass.KEYS[2]
        with self.assertRaisesRegex(MotionError,'Injected write failure'):self.e.set_control_glass(True)
        self.assertEqual(base,self.snapshot());self.assertFalse(self.e.pending.exists());self.assertTrue(self.e.active)
        with patch('pars_motion.control_glass.preflight',side_effect=patches.PatchError('failed real compile')):
            with self.assertRaisesRegex(MotionError,'failed real compile'):self.e.set_control_glass(True)
        self.assertEqual(base,self.snapshot());self.assertFalse(self.e.manifest.exists())
    def test_foreign_edit_missing_source_and_bad_identity_block_before_writes(self):
        base=self.snapshot();metadata=self.ui.parent.parent/'metadata.json'
        original=metadata.read_bytes();metadata.write_text('{"KPlugin":{"Id":"other"}}')
        with self.assertRaisesRegex(MotionError,'identity'):self.e.set_control_glass(True)
        self.assertEqual(base,self.snapshot());metadata.write_bytes(original)
        self.e.target(glass.KEYS[2]).unlink()
        with self.assertRaisesRegex(MotionError,'Missing Control Station source'):self.e.set_control_glass(True)
        self.e.target(glass.KEYS[2]).write_bytes(base[glass.KEYS[2]])
        self.e.set_control_glass(True);key=glass.KEYS[2];self.e.target(key).write_bytes(b'foreign')
        self.assertEqual(self.e.status()['control_glass']['state'],'drift')
        with self.assertRaisesRegex(MotionError,'outside Pars Motion'):self.e.set_control_glass(False)
        self.assertEqual(self.e.read_target(key),b'foreign')
    def test_unmanaged_link_does_not_break_global_status(self):
        target=self.e.target(glass.KEYS[2]);target.unlink();target.symlink_to(self.ui/'main.qml')
        self.assertFalse(self.e.status()['control_glass']['available'])
        self.assertNotIn('error',self.e.status())
        with self.assertRaises(MotionError):self.e.set_control_glass(True)

