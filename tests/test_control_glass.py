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
    property bool showBorders: true
}
'''
SOURCES={
'FullRepresentation.qml':'''import QtQuick
Item {
    id: fullRep
    property bool expanded: root.expanded
    property var layouts: ["layouts/Default.qml", "layouts/ControlCenter.qml", "layouts/Flat.qml", "layouts/Tahoe.qml", "layouts/Custom.qml"]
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
    property bool hovered: false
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
    PlasmaComponents.Label {
        id: title
        font.weight: Font.Bold
    }
    PlasmaComponents.Label {
        id: secondaryTitle
        font.weight: Font.Bold
    }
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
                color: root.disabledBgColor
                border.color: root.isDarkTheme ? root.disabledBgColor : Qt.rgba(0, 0, 0, 0.27)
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
''',
'components/CommandRun.qml':'''CardButton {
    id: cmdRunButton
    property color normalBgColor: root.themeBgColor
    Timer {
        id: timer
        onTriggered: {
            cmdRunButton.customBgColor = normalBgColor;
        }
    }
    function result(ok) {
        cmdRunButton.customBgColor = ok ? "green" : "red";
    }
    onClicked: executeNativeCommand()
}
'''}

LAYOUT_SOURCES={name: 'import QtQuick\nItem { property string layoutName: "'+name+'" }\n' for name in glass.LAYOUT_FILES}

class GlassTransforms(unittest.TestCase):
    def test_all_five_anchors_and_input_preservation(self):
        glass.check_root(ROOT)
        out={n:glass.transform(n,s) for n,s in SOURCES.items()}
        self.assertEqual(set(out),set(glass.FILES))
        for name,src in out.items():
            self.assertIn(glass.MARKER,src)
            self.assertNotIn('ShaderEffect',src)
            if name!='components/CommandRun.qml':self.assertNotIn('Timer {',src)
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
        self.assertIn('thinSlider ? 4 : mediumSizeSlider ? 8 : 12',out['lib/Slider.qml'])
        self.assertIn('slider.position * Math.max(0, parent.width - handle.width)',out['lib/Slider.qml'])
        self.assertIn('slider.mirrored ? parent.right',out['lib/Slider.qml'])
        self.assertIn('Kirigami.Units.veryShortDuration',out['lib/Icon.qml'])
    def test_v6_retains_native_popup_background_opacity(self):
        out=glass.transform('FullRepresentation.qml',SOURCES['FullRepresentation.qml'])
        self.assertIn('fullRep.Window.window',out)
        self.assertIn('target: fullRep.parsGlassNativeFrame',out)
        self.assertIn('property: "opacity"',out)
        self.assertIn('fullRep.expanded',out)
        self.assertIn('Binding.RestoreBindingOrValue',out)
        self.assertIn('PARS_MOTION_CONTROL_GLASS_FRAME_MATCH V6',out)
        self.assertIn('PARS_MOTION_CONTROL_GLASS_FRAME_UNMATCHED V6',out)
        self.assertIn('when: fullRep.parsGlassNativeFrame !== null && root.enableTransparency',out)
        self.assertIn('parsGlassPopup.visible && fullRep.expanded',out)
        self.assertIn('parsGlassProbeFrame(parsGlassPopup, fullRep, root)',out)
        self.assertIn('Qt.callLater(parsGlassRetry)',out)
        self.assertIn('PARS_MOTION_CONTROL_GLASS_FRAME_READBACK V6',out)
        self.assertIn('property: "backgroundHints"',out)
        self.assertIn('fullRep.parsGlassOpacity < 1',out)
        self.assertNotIn('parsGlassSurface',out)
        self.assertNotIn('window.opacity',out)
        self.assertNotIn('backgroundHints:',out)
        card=glass.transform('lib/Card.qml',SOURCES['lib/Card.qml'])
        self.assertIn('Math.min(width, height) * 0.50',card)
        self.assertIn('root.transparencyLevel / 100',card)
        self.assertIn('!filled ? "transparent"',card)
        self.assertIn('opacity: Math.sqrt(rectangle.parsGlassAlpha)',card)
        self.assertIn('border.width: root.showBorders ? 1 : 0',glass.transform('lib/Icon.qml',SOURCES['lib/Icon.qml']))
        with self.assertRaises(patches.PatchError):
            glass.transform('FullRepresentation.qml',SOURCES['FullRepresentation.qml']+'\n// PARS_MOTION_CONTROL_GLASS_V1')

    def test_full_range_and_checkbox(self):
        import math
        full=glass.transform('FullRepresentation.qml',SOURCES['FullRepresentation.qml'])
        card=glass.transform('lib/Card.qml',SOURCES['lib/Card.qml'])
        self.assertIn('1 - Math.sqrt(1 - parsGlassOpacity)',full)
        self.assertIn('1 - Math.sqrt(1 - Math.max(0, Math.min(1, root.transparencyLevel / 100))) : 1',card)
        # Verify the actual expressions in Node (not just a formula approximation).
        if shutil.which('node'):
            import re
            expr=re.search(r'readonly property real parsGlassOpacity: ([^\n]+)',full)[1]
            layer=re.search(r'readonly property real parsGlassLayerOpacity: ([^\n]+)',full)[1]
            base_expr=re.search(r'readonly property real parsGlassBaseAlpha: ([^\n]+)',card)[1]
            card_expr=re.search(r'readonly property real parsGlassAlpha: ([^\n]+)',card)[1]
            script=r'''
const assert=require('assert');let root={transparencyLevel:0,enableTransparency:true};let previous=-1, previousCard=-1;
for(let n=0;n<=100;n++){
  root.transparencyLevel=n;
  const parsGlassOpacity=EXPR;
  const frame=LAYER; let parsGlassBaseAlpha=BASE; const card=CARD;
  assert(frame>=0&&frame<=1&&card>=0&&card<=1);
  assert(frame>previous); previous=frame;
  assert(Math.abs(frame-(1-Math.sqrt(1-n/100)))<1e-12);
  assert(card>=frame && card>previousCard); previousCard=card;
  assert(card<=1 && (n===0 || n===100 || card>frame));
  if(n===0)assert(frame===0&&card===0);
  if(n===100)assert(frame===1&&card===1);
  root.enableTransparency=false;parsGlassBaseAlpha=BASE;assert((CARD)===1);root.enableTransparency=true;
}
root.transparencyLevel=-20;assert((EXPR)===0);root.transparencyLevel=150;assert((EXPR)===1);
'''.replace('EXPR',expr).replace('LAYER',layer).replace('BASE',base_expr).replace('CARD',card_expr)
            subprocess.run(['node','-e',script],check=True,timeout=10)

    def test_v6_motion_is_single_event_driven_and_respects_user_preferences(self):
        full=glass.transform('FullRepresentation.qml',SOURCES['FullRepresentation.qml'])
        self.assertIn('root.animations && ParsGlassKirigami.Units.veryShortDuration > 0',full)
        self.assertIn('duration: Math.min(220, 2 * ParsGlassKirigami.Units.veryShortDuration)',full)
        self.assertEqual(full.count('id: parsGlassEntrance'),1)
        self.assertIn('parsGlassEntrance.stop(); parsGlassReveal = 1;',full)
        self.assertIn('onParsGlassMotionAllowedChanged: if (!parsGlassMotionAllowed) parsGlassResetMotion()',full)
        self.assertIn('if (parsGlassOpen) {',full)
        self.assertIn('parsGlassReveal = 0;',full)
        self.assertIn('parsGlassEntrance.start();',full)
        self.assertNotIn('loops:',full)
        self.assertNotIn('Timer {',full)
        self.assertNotIn('window.opacity',full)
        self.assertNotIn('win.hide(',full)
        self.assertNotIn('window.mask',full)
        self.assertNotIn('parsGlassRim',full)
        self.assertNotIn('Rectangle {',full)
        with self.assertRaisesRegex(patches.PatchError,'existing root visual transform'):
            glass.transform('FullRepresentation.qml',SOURCES['FullRepresentation.qml'].replace('id: fullRep','id: fullRep\n    scale: 0.9'))

    def test_v6_readability_and_slider_visuals_preserve_models(self):
        button=glass.transform('lib/CardButton.qml',SOURCES['lib/CardButton.qml'])
        slider=glass.transform('lib/Slider.qml',SOURCES['lib/Slider.qml'])
        for out in (button,slider):
            self.assertEqual(out.count('style: Text.Normal'),2)
            self.assertNotIn('Text.Outline',out)
            self.assertNotIn('styleColor:',out)
        self.assertIn('property alias title: title.text',button)
        self.assertIn('visible: text && showTitle',button)
        self.assertIn('root.usePlasmaSliders ? plasmaSlider : customSlider',slider)
        self.assertIn('stepSize: sliderComp.stepSize',slider)
        self.assertIn('onWheel: wheel => slider.increase()',slider)
        self.assertIn('slider.mirrored ? parent.right : undefined',slider)
        if shutil.which('node'):
            import re
            expr=re.search(r'width: (Math.max\(0, Math.min\(parent.width, slider.position[^\n]+)',slider)[1]
            js=r'''const assert=require('assert');
for (const w of [0,1,12,17,60,100,255,1000]) for (const h of [14,17,25]) {
 const parent={width:w},handle={width:h},slider={position:0};let prev=-1;
 for(let i=0;i<=100;i++){slider.position=i/100;const fill=EXPR;assert(fill>=0&&fill<=w&&fill>=prev);prev=fill;
 if(w>=h)assert(Math.abs(fill-(slider.position*(w-h)+h/2))<1e-10);}
}
'''.replace('EXPR',expr)
            subprocess.run(['node','-e',js],check=True,timeout=10)

    def test_v6_glass_material_keeps_status_colors_and_flat_behavior(self):
        card=glass.transform('lib/Card.qml',SOURCES['lib/Card.qml'])
        icon=glass.transform('lib/Icon.qml',SOURCES['lib/Icon.qml'])
        slider=glass.transform('lib/Slider.qml',SOURCES['lib/Slider.qml'])
        self.assertIn('rectangle.filled && rectangle.parsGlassAlpha > 0 && Qt.colorEqual(cardBg.color, rectangle.parsGlassNormalColor)',card)
        self.assertIn('!filled ? "transparent"',card)
        self.assertIn('anchors.margins: parent.border.width',card)
        self.assertIn('radius: Math.max(0, parent.radius - parent.border.width)',card)
        self.assertIn('border.width: root.showBorders && bordr ? 1 : 0',card)
        self.assertIn('color: icon.selected ? highlightColor : root.disabledBgColor',icon)
        self.assertIn('visible: rect.color.a > 0',icon)
        self.assertIn('opacity: rect.color.a',icon)
        self.assertIn('Qt.lighter(highlightColor, 1.25)',slider)
        self.assertIn('color: highlightColor',slider)
        self.assertNotIn('layer.enabled: true',card)
        for output in (card,icon,slider):
            self.assertNotIn('ShaderEffect',output)
            self.assertNotIn('Timer {',output)

    def test_all_layouts_validated_and_command_color_reset(self):
        cmd=glass.transform('components/CommandRun.qml',SOURCES['components/CommandRun.qml'])
        self.assertIn('Qt.binding(function() { return cmdRunButton.parsGlassNormalColor; })',cmd)
        self.assertIn('customBgColor = ok ? "green" : "red"',cmd)
        self.assertIn('onClicked: executeNativeCommand()',cmd)
        with tempfile.TemporaryDirectory() as d:
            ui=Path(d)
            for name,source in LAYOUT_SOURCES.items():atomic(ui/name,source.encode())
            glass.check_layouts(ui,SOURCES['FullRepresentation.qml'])
            for name in glass.LAYOUT_FILES:
                with self.subTest(layout=name):
                    target=ui/name;source=target.read_bytes();target.unlink()
                    with self.assertRaisesRegex(patches.PatchError,'missing or linked layout'):
                        glass.check_layouts(ui,SOURCES['FullRepresentation.qml'])
                    target.write_bytes(source)
            with self.assertRaisesRegex(patches.PatchError,'five native layout paths'):
                glass.check_layouts(ui,SOURCES['FullRepresentation.qml'].replace('layouts/Tahoe.qml','layouts/Other.qml'))

    def test_native_frame_selector(self):
        # Execute exact production JavaScript. Fixtures cover the native source
        # topology, QML-generated class names, and fail-closed cases.
        if not shutil.which('node'):
            self.assertIn('win.appletInterface !== owner',glass.FRAME_SELECTOR)
            self.assertIn('ancestor !== win.mainItem',glass.FRAME_SELECTOR)
            self.assertIn('ambiguous-background',glass.FRAME_SELECTOR)
            return
        js=glass.FRAME_SELECTOR+r'''
        const assert=require('assert');
        const obj=(name, props={})=>({toString:()=>name+'(0x1234)',...props});
        const owner=obj('PlasmoidItem_QML_10');
        const content=obj('QQuickRootItem');
        const frame=obj('PlasmaQuick::DialogBackground',{opacity:1,parent:content});
        const main=obj('MouseEventListener',{parent:content});
        content.children=[frame,main];
        const win=obj('PlasmaQuick::AppletPopup',{mainItem:main,contentItem:content,appletInterface:owner,objectName:'popupWindow'});
        const rep=obj('FullRepresentation_QMLTYPE_22',{parent:main});
        const probe=(w=win,r=rep,o=owner)=>parsGlassProbeFrame(w,r,o);
        assert.strictEqual(probe().frame,frame);
        assert.strictEqual(probe(win,main).frame,frame);
        assert.strictEqual(probe().mode,'native-wrapper');
        // Qt-derived class names and named native popup with erased class.
        for(const name of ['PlasmaQuick::AppletPopup_QML_58','AppletPopup_QMLTYPE_7','QQuickWindow']){
            assert.strictEqual(probe(obj(name,winProperties())).frame,frame);
        }
        function winProperties(){return {mainItem:main,contentItem:content,appletInterface:owner,objectName:'popupWindow'}}
        assert.strictEqual(probe(obj('AppletPopup_QML_42',{...winProperties(),objectName:''})).frame,frame);
        // Fallback is the known theme SVG structure, not arbitrary rectangles.
        const svg=obj('KSvg::FrameSvgItem_QMLTYPE_3',{opacity:1,parent:content,imagePath:'dialogs/background',fixedMargins:{},enabledBorders:15});
        content.children=[main,svg];assert.strictEqual(probe().frame,svg);assert.strictEqual(probe().mode,'theme-svg');
        const wrapper=obj('QQuickItem',{opacity:1,parent:content,children:[svg]});
        svg.parent=wrapper;svg.imagePath='solid/dialogs/background';content.children=[main,wrapper];
        assert.strictEqual(probe().frame,wrapper);assert.strictEqual(probe().mode,'wrapped-theme-svg');
        svg.imagePath='widgets/panel-background';assert.strictEqual(probe().reason,'no-native-background');
        svg.imagePath='dialogs/background';wrapper.children.push(obj('Item'));assert.strictEqual(probe().frame,null);
        content.children=[frame,main];
        assert.strictEqual(probe(null).reason,'no-window');
        assert.strictEqual(probe(win,rep,obj('ForeignApplet')).reason,'owner-mismatch');
        assert.strictEqual(probe(obj('AppletPopup_QML_1',{...winProperties(),appletInterface:null})).reason,'owner-mismatch');
        assert.strictEqual(probe(win,obj('Unrelated')).reason,'main-ancestry-mismatch');
        assert.strictEqual(probe(obj('PanelView',{...winProperties(),objectName:'panel'})).reason,'not-applet-popup');
        assert.strictEqual(probe(obj('QQuickWindow',{...winProperties(),objectName:''})).reason,'not-applet-popup');
        assert.strictEqual(probe(obj('AppletPopup',{...winProperties(),mainItem:null})).reason,'missing-content-or-main');
        main.parent=null;assert.strictEqual(probe().reason,'main-ancestry-mismatch');main.parent=content;
        content.children=[main,obj('QQuickRectangle',{parent:content})];assert.strictEqual(probe().reason,'no-native-background');
        content.children=[frame,main,obj('PlasmaQuick::DialogBackground',{parent:content})];assert.strictEqual(probe().reason,'ambiguous-background');
        content.children=Array(33).fill(frame);assert.strictEqual(probe().reason,'unexpected-child-count');
        content.children=[main];assert.strictEqual(probe().frame,null);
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
        self.assertIn('thinSlider ? 4 : 12',glass.transform('lib/Slider.qml',src))
    def test_cli_and_allowlist(self):
        self.assertEqual(parser().parse_args(['control-glass','on','--yes']).action,'on')
        self.assertTrue(set(glass.KEYS)<=patches.allowed_keys())
        self.assertFalse(any(k.startswith('system/') for k in glass.KEYS))
        self.assertNotIn('user/'+patches.CONTROL+'lib/Other.qml',patches.allowed_keys())
    def test_staged_preflight_uses_real_package_and_fails_on_error(self):
        with tempfile.TemporaryDirectory() as d:
            ui=Path(d)/'widget/contents/ui';ui.mkdir(parents=True)
            (ui/'main.qml').write_text(ROOT)
            for name,source in {**SOURCES,**LAYOUT_SOURCES}.items():atomic(ui/name,source.encode())
            desired={n:glass.transform(n,s).encode() for n,s in SOURCES.items()}
            def verify(args,**kwargs):
                staged=Path(args[4]);self.assertNotEqual(staged,ui)
                self.assertEqual((staged/'main.qml').read_text(),ROOT)
                for name,src in desired.items():self.assertEqual((staged/name).read_bytes(),src)
                self.assertEqual(kwargs['env']['QT_QPA_PLATFORM'],'offscreen')
                self.assertEqual(tuple(args[-5:]),glass.LAYOUT_FILES)
                for name,src in LAYOUT_SOURCES.items():self.assertEqual((staged/name).read_text(),src)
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
        for name,source in {**SOURCES,**LAYOUT_SOURCES}.items():atomic(self.ui/name,source.encode())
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
        self.assertEqual(self.e.control_glass_status()['revision'],glass.REVISION)
        self.assertFalse(self.e.control_glass_status()['update_available'])
        self.e.undo();self.assertEqual(self.snapshot(),legacy)
        self.assertTrue(self.e.control_glass_status()['update_available'])
        self.e.set_control_glass(True);self.e.set_control_glass(False)
        self.assertEqual(self.snapshot(),base)

    def test_real_five_file_legacy_shape_upgrade_and_restore(self):
        # Model old manifest with exactly five managed files; a sixth is new in V3.
        base=self.snapshot();layouts={n:(self.ui/n).read_bytes() for n in glass.LAYOUT_FILES}
        with patch('pars_motion.control_glass.KEYS',glass.LEGACY_KEYS), patch('pars_motion.control_glass.FILES',glass.FILES[:-1]):
            transform=glass.transform
            with patch('pars_motion.control_glass.transform',side_effect=lambda name,src:transform(name,src).replace(glass.MARKER,'PARS_MOTION_CONTROL_GLASS_V2')):
                self.e.set_control_glass(True)
        legacy=self.snapshot()
        self.assertEqual(legacy[glass.KEYS[-1]],base[glass.KEYS[-1]])
        self.assertEqual(self.e.control_glass_status()['managed'],5)
        self.assertTrue(self.e.control_glass_status()['update_available'])
        self.e.set_control_glass(True)
        self.assertEqual(self.e.control_glass_status()['managed'],6)
        self.assertEqual(self.e.control_glass_status()['revision'],glass.REVISION)
        self.assertEqual({n:(self.ui/n).read_bytes() for n in glass.LAYOUT_FILES},layouts)
        self.e.undo();self.assertEqual(self.snapshot(),legacy)
        self.e.set_control_glass(True);self.e.set_control_glass(False)
        self.assertEqual(self.snapshot(),base)
        self.assertEqual({n:(self.ui/n).read_bytes() for n in glass.LAYOUT_FILES},layouts)

    def test_v3_six_file_upgrade_is_detected_and_reversible(self):
        base=self.snapshot();transform=glass.transform
        with patch('pars_motion.control_glass.transform',side_effect=lambda name,src:transform(name,src).replace(glass.MARKER,'PARS_MOTION_CONTROL_GLASS_V3')):
            self.e.set_control_glass(True)
        old=self.snapshot();self.assertTrue(self.e.control_glass_status()['update_available'])
        self.e.set_control_glass(True);self.assertEqual(self.e.control_glass_status()['revision'],glass.REVISION)
        self.assertFalse(self.e.control_glass_status()['update_available']);self.e.undo();self.assertEqual(self.snapshot(),old)
        self.e.set_control_glass(True);self.e.set_control_glass(False);self.assertEqual(self.snapshot(),base)

    def test_v4_upgrade_and_undo_preserve_custom_layout(self):
        original=self.snapshot();layout=self.ui/glass.LAYOUT_FILES[-1]
        layout.write_bytes(layout.read_bytes()+b'// personal layout\n')
        custom=layout.read_bytes();transform=glass.transform
        with patch('pars_motion.control_glass.transform',side_effect=lambda name,src:transform(name,src).replace(glass.MARKER,'PARS_MOTION_CONTROL_GLASS_V4')):
            self.e.set_control_glass(True)
        legacy=self.snapshot();self.assertTrue(self.e.control_glass_status()['update_available'])
        self.e.set_control_glass(True);self.assertEqual(self.e.control_glass_status()['revision'],glass.REVISION)
        self.assertFalse(self.e.control_glass_status()['update_available']);self.assertEqual(layout.read_bytes(),custom)
        self.e.undo();self.assertEqual(self.snapshot(),legacy)
        self.e.set_control_glass(True);self.e.set_control_glass(False);self.assertEqual(self.snapshot(),original)
        self.assertEqual(layout.read_bytes(),custom)

    def test_v5_update_preserves_full_layout_and_native_prefs(self):
        original=self.snapshot()
        transform=glass.transform
        layout=self.ui/glass.LAYOUT_FILES[-1]
        layout.write_bytes(layout.read_bytes()+b'// custom retained\n')
        saved=layout.read_bytes()
        with patch('pars_motion.control_glass.transform',side_effect=lambda name,src:transform(name,src).replace(glass.MARKER,'PARS_MOTION_CONTROL_GLASS_V5')):
            self.e.set_control_glass(True)
        old=self.snapshot();self.assertTrue(self.e.control_glass_status()['update_available'])
        self.e.set_control_glass(True);self.assertFalse(self.e.control_glass_status()['update_available'])
        self.assertEqual(layout.read_bytes(),saved)
        self.e.undo();self.assertEqual(self.snapshot(),old)
        self.e.set_control_glass(True);self.e.set_control_glass(False)
        self.assertEqual(self.snapshot(),original);self.assertEqual(layout.read_bytes(),saved)

    def test_missing_layout_blocks_without_mutation(self):
        base=self.snapshot(); (self.ui/glass.LAYOUT_FILES[-1]).unlink()
        self.assertFalse(self.e.control_glass_status()['available'])
        with self.assertRaisesRegex(MotionError,'missing or linked layout'):
            self.e.set_control_glass(True)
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

