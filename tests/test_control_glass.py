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
    property bool roundedWidget: false
    property bool noMargins: false
    property bool hovered: false
    property alias customBgColor: cardBg.color
    Item {
        id: shadowContainer
        visible: shadow
        layer.enabled: true
        Rectangle {
            id: shadowWidget
            anchors.margins: 6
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
'lib/CardButton.qml':'''import QtQuick
import QtQuick.Layouts
Card {
    id: cardButton
    default property alias content: icon.data
    property alias title: title.text
    property alias heading: heading.text
    property bool isLongButton: false
    property bool shouldStickIconSize: false
    property bool fullSizeIcon: grid.small && !showTitle && !shouldStickIconSize
    property bool showTitle: true
    GridLayout {
        id: grid
        anchors.fill: parent
        property bool small: width < root.fullRepWidth/3
        anchors.margins: root.smallSpacing
        rows: 2
        columns: small ? 1 : 2
        columnSpacing: 2
        rowSpacing: 0
        Item {
            id: icon
            Layout.preferredHeight: parent.small ? parent.height / 1.5 :
                parent.height - 4
            Layout.preferredWidth: Layout.preferredHeight
            Layout.alignment: Qt.AlignVCenter | Qt.AlignHCenter
            Layout.rowSpan: 2
        }
        PlasmaComponents.Label {
            id: heading
            Layout.fillWidth: true
            Layout.fillHeight: true
            font.pixelSize: root.mediumFontSize
            font.weight: Font.Bold
            elide: Text.ElideRight
            visible: !parent.small && text
            Layout.rowSpan: (isLongButton && !showTitle) ? 2 : 1
            horizontalAlignment: Qt.AlignLeft
            verticalAlignment: showTitle ? Qt.AlignBottom : Qt.AlignVCenter
        }
        PlasmaComponents.Label {
            id: title
            Layout.fillHeight: true
            Layout.fillWidth: true
            Layout.margins: parent.small ? 5 : 1
            Layout.rowSpan: heading.visible ? 1 : 2
            font.pixelSize: parent.small ? root.smallFontSize : root.mediumFontSize
            font.weight: parent.small ? Font.Bold : Font.Normal
            horizontalAlignment: parent.small ? Qt.AlignHCenter : Qt.AlignLeft
            verticalAlignment: !heading.visible ? Qt.AlignVCenter : Qt.AlignTop
            wrapMode: Text.WordWrap
            elide: Text.ElideRight
            visible: text && showTitle
        }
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

SOURCES.update({
    'components/NetworkBtn.qml': 'import QtQuick\nLib.CardButton {\n    heading: isLongButton ? (isWifi ? i18n("Wi-Fi") : isAirplane ? i18n("Airplane mode") : i18n("Network")) : ""\n    title: Funcs.getNetworkConnectionName()\n    onClicked: fullRep.togglePage(fullRep.defaultInitialWidth, 400, networkPage);\n}\n',
    'components/BluetoothBtn.qml': 'import QtQuick\nLib.CardButton {\n    heading: isLongButton ? "Bluetooth" : ""\n    title: Funcs.getBtDevice().message\n    onClicked: fullRep.togglePage(fullRep.defaultInitialWidth, 400, bluetoothPage);\n}\n',
    'components/MediaPlayer.qml': 'import QtQuick\nLib.Card {\n    RowLayout {\n        PlasmaComponents.ToolButton { // Pause/Play\n            id: playPauseButton\n            enabled: mediaPlayerPage.isPlaying ? mediaPlayerPage.canPause : mediaPlayerPage.canPlay\n            icon.name: mediaPlayerPage.isPlaying ? "media-playback-pause" : "media-playback-start"\n            onClicked: mediaPlayerPage.togglePlaying()\n        }\n    }\n}\n',
})

class GlassTransforms(unittest.TestCase):
    def test_all_five_anchors_and_input_preservation(self):
        glass.check_root(ROOT)
        out={n:glass.transform(n,s) for n,s in SOURCES.items()}
        self.assertEqual(set(out),set(glass.FILES))
        for name,src in out.items():
            self.assertIn(glass.MARKER,src)
            self.assertEqual(src.count('ShaderEffect {'),1 if name in ('FullRepresentation.qml','lib/Card.qml') else 0)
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
        self.assertIn('thinSlider ? 4 : mediumSizeSlider ? 5 : 7',out['lib/Slider.qml'])
        self.assertIn('slider.position * Math.max(0, parent.width - handle.width)',out['lib/Slider.qml'])
        self.assertIn('slider.mirrored ? parent.right',out['lib/Slider.qml'])
        self.assertIn('Kirigami.Units.veryShortDuration',out['lib/Icon.qml'])
    def test_v9_retains_native_popup_background_opacity(self):
        out=glass.transform('FullRepresentation.qml',SOURCES['FullRepresentation.qml'])
        self.assertIn('fullRep.Window.window',out)
        self.assertIn('target: fullRep.parsGlassNativeFrame',out)
        self.assertIn('property: "opacity"',out)
        self.assertIn('fullRep.expanded',out)
        self.assertIn('Binding.RestoreBindingOrValue',out)
        self.assertIn('PARS_MOTION_CONTROL_GLASS_FRAME_MATCH V10',out)
        self.assertIn('PARS_MOTION_CONTROL_GLASS_FRAME_UNMATCHED V10',out)
        self.assertIn('when: fullRep.parsGlassNativeFrame !== null && root.enableTransparency',out)
        self.assertIn('parsGlassPopup.visible && fullRep.expanded',out)
        self.assertIn('parsGlassProbeFrame(parsGlassPopup, fullRep, root, parsGlassRoundedPath)',out)
        self.assertIn('Qt.callLater(parsGlassRetry)',out)
        self.assertIn('PARS_MOTION_CONTROL_GLASS_FRAME_READBACK V10',out)
        self.assertIn('property: "backgroundHints"',out)
        self.assertIn('fullRep.parsGlassOpacity < 1',out)
        self.assertNotIn('parsGlassSurface',out)
        self.assertNotIn('window.opacity',out)
        self.assertNotIn('backgroundHints:',out)
        card=glass.transform('lib/Card.qml',SOURCES['lib/Card.qml'])
        self.assertIn('rectangle.roundedWidget ? 0.46 : 0.39',card)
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

    def test_v9_motion_is_single_event_driven_and_respects_user_preferences(self):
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
        self.assertIn('id: parsGlassOuterOptics',full)
        self.assertNotIn('Rectangle {',full)
        with self.assertRaisesRegex(patches.PatchError,'existing root visual transform'):
            glass.transform('FullRepresentation.qml',SOURCES['FullRepresentation.qml'].replace('id: fullRep','id: fullRep\n    scale: 0.9'))

    def test_v9_readability_and_slider_visuals_preserve_models(self):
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

    def test_v9_glass_material_keeps_status_colors_and_flat_behavior(self):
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
        self.assertIn('Qt.lighter(highlightColor, 1.32)',slider)
        self.assertIn('color: highlightColor',slider)
        self.assertNotIn('layer.enabled: true',card)
        for output in (card,icon,slider):
            self.assertNotIn('ShaderEffectSource',output)
            self.assertNotIn('Timer {',output)

    def test_adaptive_button_cells_and_card_radii(self):
        import re
        button=glass.transform('lib/CardButton.qml',SOURCES['lib/CardButton.qml'])
        card=glass.transform('lib/Card.qml',SOURCES['lib/Card.qml'])
        self.assertIn('rows: small ? 3 : 2',button)
        self.assertIn('default property alias content: icon.data',button)
        self.assertIn('Layout.minimumWidth: 0',button)
        self.assertIn('maximumLineCount:',button)
        self.assertIn('width: shadowWidget.width',card)
        self.assertIn('anchors.margins: Math.max(2, Math.min(6, Math.round(4 * root.scale)))',card)
        if not shutil.which('node'): return
        def expr(src,prop): return re.search(r'^\s*'+re.escape(prop)+r': ([^\n]+)',src,re.M)[1]
        blocks={}
        for kind,ident in [('Item','icon'),('PlasmaComponents.Label','heading'),('PlasmaComponents.Label','title')]:
            glass._object(button,kind,ident,lambda b,i=ident: blocks.setdefault(i,b))
        code='const assert=require("assert");\n'
        code+='const compact=(cardButton,root)=>'+expr(button,'property bool small')+';\n'
        code+='const radius=(width,height,rectangle)=>'+re.search(r'radius: (Math.max\(0, Math.min\(width, height\)[^\n]+)',card)[1]+';\n'
        for name,block in blocks.items():
            for prop in ('Layout.row','Layout.column','Layout.rowSpan')+ (('Layout.columnSpan','Layout.preferredHeight') if name=='icon' else ()):
                code+='const '+name+prop.split('.')[-1]+'=(parent,heading,title,fullSizeIcon,shouldStickIconSize)=>'+expr(block,prop)+';\n'
        code+=r'''
let cases=0;
for(const scale of [.5,.75,1,1.25,1.5,2,3])for(const w of [24,48,72,95,110,145,200,330])for(const h of [24,44,56,72,95,140]) {
 const root={scale},cardButton={width:w*scale,height:h*scale},small=compact(cardButton,root);
 const parent={small,width:cardButton.width,height:cardButton.height};
 for(const hv of [false,true])for(const tv of [false,true])for(const fs of [false,true]) {
  const heading={visible:hv,font:{pixelSize:11*scale}}, title={visible:tv,font:{pixelSize:11*scale},maximumLineCount:hv||h<56?1:2};
  const args=[parent,heading,title,fs,false];const cells=new Set();
  function occupy(r,c,rs,cs){assert(r>=0&&c>=0&&rs>0&&cs>0);assert(r+rs<=(small?3:2)&&c+cs<=(small?1:2));for(let i=r;i<r+rs;i++)for(let j=c;j<c+cs;j++){let key=i+':'+j;assert(!cells.has(key));cells.add(key)}}
  occupy(iconrow(...args),iconcolumn(...args),iconrowSpan(...args),iconcolumnSpan(...args));
  if(hv)occupy(headingrow(...args),headingcolumn(...args),headingrowSpan(...args),1);
  if(tv)occupy(titlerow(...args),titlecolumn(...args),titlerowSpan(...args),1);
  const size=iconpreferredHeight(...args);assert(size>=0&&size<=Math.min(parent.width,parent.height));
  if(small){const text=(hv?heading.font.pixelSize*1.3:0)+(tv?title.font.pixelSize*(title.maximumLineCount===2?2.35:1.3):0);assert(size<=Math.max(0,parent.height-text)+1e-9)}
  cases++;
 }
 for(const roundedWidget of [false,true])for(const noMargins of [false,true]){let r=radius(w,h,{roundedWidget,noMargins});assert(r>=0&&r<=Math.min(w,h)/2);}
}
assert(Math.abs(radius(80,80,{roundedWidget:false,noMargins:false})-31.2)<1e-9);
assert(radius(80,80,{roundedWidget:true,noMargins:true})===40);
assert(radius(220,50,{roundedWidget:false,noMargins:false})===25);
console.log(cases+' adaptive button geometry cases passed');
'''
        subprocess.run(['node','-e',code],check=True,timeout=15)

    def test_optical_rim_is_static_noninteractive_and_scoped(self):
        for name, ident in [('FullRepresentation.qml','parsGlassOuterOptics'),('lib/Card.qml','parsGlassCardOptics')]:
            out=glass.transform(name,SOURCES[name]);self.assertIn('id: '+ident,out)
            self.assertEqual(out.count('Canvas {'),1)
            self.assertIn('renderTarget: Canvas.Image',out)
            self.assertIn('ctx.createLinearGradient(0, 0, w, h)',out)
            self.assertIn('ctx.clip()',out)
            self.assertIn('enabled: false',out)
            self.assertNotIn('requestAnimationFrame',out)
            self.assertNotIn('ShaderEffectSource',out)
            self.assertNotIn('grabToImage',out)
            self.assertIn('root.showBorders' if name.startswith('Full') else 'cardBg.border.width > 0',out)
            self.assertIn('width * height <= 900000',out)
        card=glass.transform('lib/Card.qml',SOURCES['lib/Card.qml'])
        self.assertIn('parsGlassCardOptics.available && parsGlassCardOptics.visible',card)
        self.assertIn('rectangle.parsGlassAlpha > 0',card)

    def test_optical_canvas_paths_are_bounded(self):
        if not shutil.which('node'):
            self.skipTest('node unavailable')
        scripts=[]
        for outer in (False,True):
            canvas=glass._optical_rim('rim','32','true','1',outer=outer)
            functions=canvas[canvas.index('function parsRound'):canvas.index('function parsRepaint')]
            paint=canvas[canvas.index('onPaint: {')+len('onPaint: {'):canvas.rfind('\n    }')]
            scripts.append('function run'+str(int(outer))+'(width,height,cornerSize,ctx){\n'+functions+'\nfunction getContext(){return ctx;}\n'+paint+'\n}\n')
        script='\n'.join(scripts)+r"""
const assert=require('assert');let cases=0;
for(const fn of [run0,run1]) for(const w of [1,8,9,24,45,85,160,320,1200]) for(const h of [1,8,24,55,160,400,1400]) for(const radius of [0,5,32,2000]) {
 let strokes=0, saved=0;
 const check=(...args)=>{for(let i=0;i<args.length;i+=2){assert(Number.isFinite(args[i])&&Number.isFinite(args[i+1]));assert(args[i]>=-1e-8&&args[i]<=w+1e-8);assert(args[i+1]>=-1e-8&&args[i+1]<=h+1e-8)}};
 const ctx={clearRect(){},beginPath(){},closePath(){},moveTo:check,lineTo:check,quadraticCurveTo:check,clip(){},save(){saved++},restore(){saved--},stroke(){strokes++;assert(this.globalAlpha>=0&&this.globalAlpha<=1);assert(this.lineWidth>0)},createLinearGradient(...p){check(...p);return {addColorStop(p){assert(p>=0&&p<=1)}}}};
 fn(w,h,radius,ctx);assert(saved===0);assert(strokes<=4);cases++;
}
console.log(cases+' bounded optical paint cases passed');
"""
        subprocess.run(['node','-e',script],check=True,timeout=10)

    def test_connectivity_and_media_keep_native_actions(self):
        for name, action, status in [
            ('NetworkBtn','networkPage','Funcs.getNetworkConnectionName()'),
            ('BluetoothBtn','bluetoothPage','Funcs.getBtDevice().message')]:
            path='components/'+name+'.qml';out=glass.transform(path,SOURCES[path])
            self.assertIn('heading: (isLongButton || showTitle)',out)
            self.assertIn('title: '+status,out)
            self.assertIn('onClicked: fullRep.togglePage(fullRep.defaultInitialWidth, 400, '+action+');',out)
        out=glass.transform('components/MediaPlayer.qml',SOURCES['components/MediaPlayer.qml'])
        self.assertIn('background: Rectangle',out)
        self.assertIn('onClicked: mediaPlayerPage.togglePlaying()',out)
        self.assertIn('enabled: mediaPlayerPage.isPlaying ? mediaPlayerPage.canPause : mediaPlayerPage.canPlay',out)
        self.assertIn('playPauseButton.activeFocus',out)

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

    def test_rounded_svg_nine_slice_contract(self):
        import xml.etree.ElementTree as ET
        root=ET.fromstring(glass.rounded_frame_svg())
        els={e.attrib.get('id'):e for e in root.iter() if e.attrib.get('id')}
        for prefix in ('','mask-'):
            for name in ('center','top','bottom','left','right','topleft','topright','bottomleft','bottomright'):
                self.assertIn(prefix+name,els)
            for name in ('top','bottom'):
                self.assertEqual(els[prefix+'hint-'+name+'-margin'].attrib['height'],'20')
            for name in ('left','right'):
                self.assertEqual(els[prefix+'hint-'+name+'-margin'].attrib['width'],'20')
        self.assertEqual(els['mask-center'].attrib['fill'],'#ffffff')
        self.assertEqual(els['mask-top'].attrib['height'],'52')
        self.assertEqual(els['mask-left'].attrib['width'],'52')
        self.assertIn('A 52,52',els['mask-topleft'].attrib['d'])
        compile(glass.PROBE,'probe','exec')
        self.assertIn('mask.contains(QPoint',glass.PROBE)
        self.assertIn('KSvg rounded-mask: three native sizes verified',glass.PROBE)

    def test_mask_selector_scopes_known_native_svg_and_custom_path(self):
        if not shutil.which('node'): self.fail('node required for native mask selector verification')
        script=glass.FRAME_SELECTOR+r"""
const assert=require('assert'); const path='/safe/ParsGlassWindowV9.svg';
const obj=(name,props={})=>({toString:()=>name+'(0x1)',...props});
const wrapper=obj('PlasmaQuick::DialogBackground');
const svg=obj('DialogBackground_QMLTYPE_3',{imagePath:'dialogs/background',fixedMargins:{},enabledBorders:15,parent:wrapper});
wrapper.children=[svg];assert.strictEqual(parsGlassMaskSvg(wrapper,path),svg);
svg.imagePath=path;assert.strictEqual(parsGlassMaskSvg(wrapper,path),svg);
assert.strictEqual(parsGlassMaskSvg(wrapper,'/different.svg'),null);
svg.imagePath='foreign.svg';assert.strictEqual(parsGlassMaskSvg(wrapper,path),null);
svg.imagePath='dialogs/background';wrapper.children.push(obj('Item'));assert.strictEqual(parsGlassMaskSvg(wrapper,path),null);
wrapper.children=[svg];svg.parent={};assert.strictEqual(parsGlassMaskSvg(wrapper,path),null);
"""
        subprocess.run(['node','-e',script],check=True,timeout=10)
        out=glass.transform('FullRepresentation.qml',SOURCES['FullRepresentation.qml'])
        self.assertIn('parsGlassMaskTarget.enabledBorders === 15',out)
        self.assertIn('item.imagePath === parsGlassRoundedPath && original',out)
        self.assertIn('parsGlassPopup.backgroundHints !== 0',out)
        self.assertIn('PARS_MOTION_CONTROL_GLASS_MASK V10',out)
        self.assertNotIn('window.mask',out)

    def test_native_mask_lifecycle_uses_actual_qml_functions(self):
        import re
        out=glass.transform('FullRepresentation.qml',SOURCES['FullRepresentation.qml'])
        functions='\n'.join(re.search(r'    function '+n+r'\(\) \{[\s\S]*?^    \}',out,re.M)[0] for n in ('parsGlassReleaseMask','parsGlassSyncMask'))
        code=functions+r"""
const assert=require('assert');
let parsGlassRoundedPath='/safe/ParsGlassWindowV9.svg', parsGlassAppliedSvg=null,parsGlassOriginalPath='';
let parsGlassMaskAllowed=true,parsGlassOpen=true,parsGlassPopup={backgroundHints:0};
let native={imagePath:'dialogs/background'},parsGlassMaskTarget=native;
parsGlassSyncMask();assert.equal(native.imagePath,parsGlassRoundedPath);assert.equal(parsGlassOriginalPath,'dialogs/background');
parsGlassSyncMask();assert.equal(parsGlassOriginalPath,'dialogs/background');
parsGlassOpen=false;parsGlassSyncMask();assert.equal(native.imagePath,'dialogs/background');assert.equal(parsGlassAppliedSvg,null);
parsGlassOpen=true;parsGlassSyncMask();native.imagePath='solid/dialogs/background';
parsGlassOpen=false;parsGlassReleaseMask();assert.equal(native.imagePath,'solid/dialogs/background');
parsGlassOpen=true;parsGlassPopup.backgroundHints=1;parsGlassSyncMask();assert.equal(native.imagePath,'solid/dialogs/background');
parsGlassPopup.backgroundHints=0;native.imagePath='foreign.svg';parsGlassSyncMask();assert.equal(native.imagePath,'foreign.svg');
native.imagePath='dialogs/background';parsGlassSyncMask();let second={imagePath:'dialogs/background'};parsGlassMaskTarget=second;
parsGlassSyncMask();assert.equal(native.imagePath,'dialogs/background');assert.equal(second.imagePath,parsGlassRoundedPath);
parsGlassMaskAllowed=false;parsGlassSyncMask();assert.equal(second.imagePath,'dialogs/background');
"""
        if not shutil.which('node'):self.fail('node required for native mask lifecycle verification')
        subprocess.run(['node','-e',code],check=True,timeout=10)

    def test_gpu_material_optional_no_backdrop_capture(self):
        for name in ('FullRepresentation.qml','lib/Card.qml'):
            out=glass.transform(name,SOURCES[name]);self.assertIn('/* PARS_GLASS_GPU_AVAILABLE */ false',out)
            self.assertIn('GraphicsInfo.api !== GraphicsInfo.Software',out)
            self.assertIn('ShaderEffect.Compiled',out);self.assertIn('ShaderEffect.Error',out)
            self.assertNotIn('ShaderEffectSource',out);self.assertNotIn('grabToImage',out)
        self.assertIn('roundedDistance',glass.RIM_FRAGMENT)
        self.assertNotIn('sampler',glass.RIM_FRAGMENT)
        self.assertIn('fragColor=vec4(vec3(a),a)',glass.RIM_FRAGMENT)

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
        self.assertIn('thinSlider ? 4 : 7',glass.transform('lib/Slider.qml',src))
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
        item=patch('pars_motion.control_glass.bake_rim_shader',return_value=None);item.start();self.addCleanup(item.stop)
        item=patch('pars_motion.engine.run',return_value=SimpleNamespace(returncode=0,stdout='active\n',stderr=''));item.start();self.addCleanup(item.stop)
        item=patch('pars_motion.engine.os.geteuid',return_value=1000);item.start();self.addCleanup(item.stop)
    def snapshot(self):return {key:self.e.read_target(key) for key in glass.KEYS}
    def test_on_off_undo_preserves_runtime_layout_and_compact(self):
        self.e.apply_live({'folder','control','launcher'},control_style='signal',launcher_style='hilal-yildiz')
        base=self.snapshot();panel=self.e.panel.read_bytes();runtime=self.e.runtime_value();compact=self.e.read_target('user/'+patches.CONTROL+'CompactRepresentation.qml')
        self.e.set_control_glass(True,profile="v10");styled=self.snapshot()
        self.assertEqual(self.e.status()['control_glass']['state'],'on')
        self.assertNotEqual(styled,base);self.assertEqual(self.e.set_control_glass(True,profile="v10"),'No changes needed.')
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
            self.e.set_control_glass(True,profile="v10")
        legacy=self.snapshot()
        status=self.e.control_glass_status()
        self.assertEqual(status['state'],'on');self.assertTrue(status['update_available'])
        self.e.set_control_glass(True,profile="v10")
        self.assertNotEqual(self.snapshot(),legacy)
        self.assertEqual(self.e.control_glass_status()['revision'],glass.REVISION)
        self.assertFalse(self.e.control_glass_status()['update_available'])
        self.e.undo();self.assertEqual(self.snapshot(),legacy)
        self.assertTrue(self.e.control_glass_status()['update_available'])
        self.e.set_control_glass(True,profile="v10");self.e.set_control_glass(False)
        self.assertEqual(self.snapshot(),base)

    def test_real_five_file_legacy_shape_upgrade_and_restore(self):
        # Model old manifest with exactly five managed files; a sixth is new in V3.
        base=self.snapshot();layouts={n:(self.ui/n).read_bytes() for n in glass.LAYOUT_FILES}
        with patch('pars_motion.control_glass.KEYS',glass.LEGACY_KEYS), patch('pars_motion.control_glass.FILES',glass.FILES[:5]):
            transform=glass.transform
            with patch('pars_motion.control_glass.transform',side_effect=lambda name,src:transform(name,src).replace(glass.MARKER,'PARS_MOTION_CONTROL_GLASS_V2')):
                self.e.set_control_glass(True,profile="v10")
        legacy=self.snapshot()
        self.assertEqual(legacy[glass.KEYS[-1]],base[glass.KEYS[-1]])
        self.assertEqual(self.e.control_glass_status()['managed'],5)
        self.assertTrue(self.e.control_glass_status()['update_available'])
        self.e.set_control_glass(True,profile="v10")
        self.assertEqual(self.e.control_glass_status()['managed'],len(glass.KEYS)-1)
        self.assertEqual(self.e.control_glass_status()['revision'],glass.REVISION)
        self.assertEqual({n:(self.ui/n).read_bytes() for n in glass.LAYOUT_FILES},layouts)
        self.e.undo();self.assertEqual(self.snapshot(),legacy)
        self.e.set_control_glass(True,profile="v10");self.e.set_control_glass(False)
        self.assertEqual(self.snapshot(),base)
        self.assertEqual({n:(self.ui/n).read_bytes() for n in glass.LAYOUT_FILES},layouts)

    def test_v3_six_file_upgrade_is_detected_and_reversible(self):
        base=self.snapshot();transform=glass.transform
        with patch('pars_motion.control_glass.KEYS',glass.PREVIOUS_KEYS), patch('pars_motion.control_glass.FILES',glass.FILES[:6]), patch('pars_motion.control_glass.transform',side_effect=lambda name,src:transform(name,src).replace(glass.MARKER,'PARS_MOTION_CONTROL_GLASS_V3')):
            self.e.set_control_glass(True,profile="v10")
        old=self.snapshot();self.assertEqual(self.e.control_glass_status()['managed'],6);self.assertTrue(self.e.control_glass_status()['update_available'])
        self.e.set_control_glass(True,profile="v10");self.assertEqual(self.e.control_glass_status()['revision'],glass.REVISION)
        self.assertFalse(self.e.control_glass_status()['update_available']);self.e.undo();self.assertEqual(self.snapshot(),old)
        self.e.set_control_glass(True,profile="v10");self.e.set_control_glass(False);self.assertEqual(self.snapshot(),base)

    def test_v4_upgrade_and_undo_preserve_custom_layout(self):
        original=self.snapshot();layout=self.ui/glass.LAYOUT_FILES[-1]
        layout.write_bytes(layout.read_bytes()+b'// personal layout\n')
        custom=layout.read_bytes();transform=glass.transform
        with patch('pars_motion.control_glass.transform',side_effect=lambda name,src:transform(name,src).replace(glass.MARKER,'PARS_MOTION_CONTROL_GLASS_V4')):
            self.e.set_control_glass(True,profile="v10")
        legacy=self.snapshot();self.assertTrue(self.e.control_glass_status()['update_available'])
        self.e.set_control_glass(True,profile="v10");self.assertEqual(self.e.control_glass_status()['revision'],glass.REVISION)
        self.assertFalse(self.e.control_glass_status()['update_available']);self.assertEqual(layout.read_bytes(),custom)
        self.e.undo();self.assertEqual(self.snapshot(),legacy)
        self.e.set_control_glass(True,profile="v10");self.e.set_control_glass(False);self.assertEqual(self.snapshot(),original)
        self.assertEqual(layout.read_bytes(),custom)

    def test_v5_update_preserves_full_layout_and_native_prefs(self):
        original=self.snapshot()
        transform=glass.transform
        layout=self.ui/glass.LAYOUT_FILES[-1]
        layout.write_bytes(layout.read_bytes()+b'// custom retained\n')
        saved=layout.read_bytes()
        with patch('pars_motion.control_glass.transform',side_effect=lambda name,src:transform(name,src).replace(glass.MARKER,'PARS_MOTION_CONTROL_GLASS_V5')):
            self.e.set_control_glass(True,profile="v10")
        old=self.snapshot();self.assertTrue(self.e.control_glass_status()['update_available'])
        self.e.set_control_glass(True,profile="v10");self.assertFalse(self.e.control_glass_status()['update_available'])
        self.assertEqual(layout.read_bytes(),saved)
        self.e.undo();self.assertEqual(self.snapshot(),old)
        self.e.set_control_glass(True,profile="v10");self.e.set_control_glass(False)
        self.assertEqual(self.snapshot(),original);self.assertEqual(layout.read_bytes(),saved)

    def test_missing_layout_blocks_without_mutation(self):
        base=self.snapshot(); (self.ui/glass.LAYOUT_FILES[-1]).unlink()
        self.assertFalse(self.e.control_glass_status()['available'])
        with self.assertRaisesRegex(MotionError,'missing or linked layout'):
            self.e.set_control_glass(True,profile="v10")
        self.assertEqual(self.snapshot(),base)

    def test_normal_effect_toggle_keeps_glass_and_full_restore_removes_it(self):
        base=self.snapshot();self.e.set_control_glass(True,profile="v10");styled=self.snapshot()
        self.e.apply_live({'folder','control'});self.assertEqual(styled,self.snapshot())
        self.e.apply_live(set());self.assertEqual(styled,self.snapshot())
        self.e.restore();self.assertEqual(base,self.snapshot());self.assertEqual(self.e.status()['control_glass']['state'],'off')
    def test_preflight_failure_and_write_failure_never_partially_install(self):
        base=self.snapshot();self.e.fail_on=glass.KEYS[2]
        with self.assertRaisesRegex(MotionError,'Injected write failure'):self.e.set_control_glass(True,profile="v10")
        self.assertEqual(base,self.snapshot());self.assertFalse(self.e.pending.exists());self.assertTrue(self.e.active)
        with patch('pars_motion.control_glass.preflight',side_effect=patches.PatchError('failed real compile')):
            with self.assertRaisesRegex(MotionError,'failed real compile'):self.e.set_control_glass(True,profile="v10")
        self.assertEqual(base,self.snapshot());self.assertFalse(self.e.manifest.exists())
    def test_foreign_edit_missing_source_and_bad_identity_block_before_writes(self):
        base=self.snapshot();metadata=self.ui.parent.parent/'metadata.json'
        original=metadata.read_bytes();metadata.write_text('{"KPlugin":{"Id":"other"}}')
        with self.assertRaisesRegex(MotionError,'identity'):self.e.set_control_glass(True,profile="v10")
        self.assertEqual(base,self.snapshot());metadata.write_bytes(original)
        self.e.target(glass.KEYS[2]).unlink()
        with self.assertRaisesRegex(MotionError,'Missing Control Station source'):self.e.set_control_glass(True,profile="v10")
        self.e.target(glass.KEYS[2]).write_bytes(base[glass.KEYS[2]])
        self.e.set_control_glass(True,profile="v10");key=glass.KEYS[2];self.e.target(key).write_bytes(b'foreign')
        self.assertEqual(self.e.status()['control_glass']['state'],'drift')
        with self.assertRaisesRegex(MotionError,'outside Pars Motion'):self.e.set_control_glass(False)
        self.assertEqual(self.e.read_target(key),b'foreign')
    def test_v9_owned_asset_and_optional_gpu_roundtrip(self):
        base=self.snapshot();panel=self.e.panel.read_bytes()
        self.e.set_control_glass(True,profile="v10")
        self.assertEqual(self.e.read_target(glass.FRAME_KEY),glass.rounded_frame_svg())
        self.assertIsNone(self.e.read_target(glass.SHADER_KEY))
        self.assertEqual(self.e.control_glass_status()['gpu_material'],'static-canvas-fallback')
        old=self.snapshot()
        with patch('pars_motion.control_glass.bake_rim_shader',return_value=b'test-only-baked-shader'):
            self.e.set_control_glass(True,profile="v10")
        self.assertEqual(self.e.control_glass_status()['gpu_material'],'baked-shader-on-disk')
        self.assertIn(b'/* PARS_GLASS_GPU_AVAILABLE */ true',self.e.read_target(glass.KEYS[0]))
        self.assertEqual(self.e.read_target(glass.SHADER_KEY),b'test-only-baked-shader')
        self.e.undo();self.assertEqual(self.snapshot(),old)
        self.e.set_control_glass(False);self.assertEqual(self.snapshot(),base)
        self.assertEqual(panel,self.e.panel.read_bytes())
        self.e.target(glass.FRAME_KEY).write_bytes(b'foreign')
        with self.assertRaisesRegex(MotionError,'Unmanaged Control Station asset'):
            self.e.set_control_glass(True,profile="v10")
        self.assertEqual(self.e.read_target(glass.FRAME_KEY),b'foreign')

    def test_unmanaged_link_does_not_break_global_status(self):
        target=self.e.target(glass.KEYS[2]);target.unlink();target.symlink_to(self.ui/'main.qml')
        self.assertFalse(self.e.status()['control_glass']['available'])
        self.assertNotIn('error',self.e.status())
        with self.assertRaises(MotionError):self.e.set_control_glass(True,profile="v10")


    def test_v11_fresh_install_without_assets_and_restore(self):
        base=self.snapshot();panel=self.e.panel.read_bytes()
        with patch('pars_motion.control_glass.bake_rim_shader',side_effect=AssertionError('unexpected shader build')):
            self.e.set_control_glass(True)
            self.assertEqual(self.e.set_control_glass(True),'No changes needed.')
        status=self.e.control_glass_status()
        self.assertEqual((status['state'],status['revision'],status['profile'],status['managed']),('on','V11','native',9))
        self.assertEqual(status['gpu_material'],'qtquick-native-aa')
        self.assertFalse(status['native_update_available'])
        self.assertIsNone(self.e.read_target(glass.FRAME_KEY));self.assertIsNone(self.e.read_target(glass.SHADER_KEY))
        self.assertEqual(panel,self.e.panel.read_bytes());self.e.set_control_glass(False);self.assertEqual(base,self.snapshot())

    def test_v10_to_v11_removes_only_owned_assets_and_can_undo(self):
        base=self.snapshot()
        with patch('pars_motion.control_glass.bake_rim_shader',return_value=b'fixture shader'):
            self.e.set_control_glass(True,profile='v10')
        old=self.snapshot();self.assertTrue(self.e.control_glass_status()['native_update_available'])
        self.e.set_control_glass(True);new=self.snapshot();self.assertNotEqual(old,new)
        self.assertIsNone(new[glass.FRAME_KEY]);self.assertIsNone(new[glass.SHADER_KEY])
        self.e.undo();self.assertEqual(old,self.snapshot());self.assertEqual(self.e.control_glass_status()['revision'],'V10')
        self.e.set_control_glass(True);self.e.set_control_glass(False);self.assertEqual(base,self.snapshot())

    def test_v11_to_v10_explicit_profile_and_off(self):
        base=self.snapshot();self.e.set_control_glass(True);native=self.snapshot()
        self.e.set_control_glass(True,profile='v10');self.assertEqual(self.e.control_glass_status()['profile'],'v10')
        self.e.undo();self.assertEqual(native,self.snapshot());self.e.set_control_glass(False);self.assertEqual(base,self.snapshot())

    def test_v11_preflight_and_commit_failure_restore_v10(self):
        self.e.set_control_glass(True,profile='v10');old=self.snapshot()
        with patch('pars_motion.control_glass.preflight',side_effect=patches.PatchError('native rejected')):
            with self.assertRaisesRegex(MotionError,'native rejected'):self.e.set_control_glass(True)
        self.assertEqual(old,self.snapshot());self.e.fail_on=glass.FRAME_KEY
        with self.assertRaisesRegex(MotionError,'Injected write failure'):self.e.set_control_glass(True)
        self.assertEqual(old,self.snapshot())

    def test_v11_refuses_foreign_assets_and_drift(self):
        self.e.target(glass.FRAME_KEY).write_bytes(b'foreign')
        before=self.snapshot()
        with self.assertRaisesRegex(MotionError,'Unmanaged Control Station asset'):self.e.set_control_glass(True)
        self.assertEqual(before,self.snapshot());self.e.target(glass.FRAME_KEY).unlink()
        self.e.set_control_glass(True,profile='v10');self.e.target(glass.FRAME_KEY).write_bytes(b'drift')
        with self.assertRaisesRegex(MotionError,'outside Pars Motion'):self.e.set_control_glass(True)
        self.assertEqual(self.e.read_target(glass.FRAME_KEY),b'drift')

    def test_v11_preserves_layout_panel_compact_and_runtime(self):
        self.e.apply_live({'folder','control','launcher'},control_style='signal',launcher_style='hilal-yildiz')
        custom=self.ui/'layouts/Custom.qml';custom.write_bytes(custom.read_bytes()+b'\n// personal arrangement\n')
        panel=self.e.panel.read_bytes();runtime=self.e.runtime_value();layout=custom.read_bytes();compact=(self.ui/'CompactRepresentation.qml').read_bytes()
        self.e.set_control_glass(True);styled=self.snapshot();self.e.refresh_icons()
        self.assertEqual(styled,self.snapshot());self.assertEqual((panel,runtime,layout,compact),(self.e.panel.read_bytes(),self.e.runtime_value(),custom.read_bytes(),(self.ui/'CompactRepresentation.qml').read_bytes()))

class NativeGlassTransforms(unittest.TestCase):
    def test_native_qml_retains_real_frame_without_overlay(self):
        full=glass.transform_native('FullRepresentation.qml',SOURCES['FullRepresentation.qml'])
        self.assertIn('win.appletInterface !== owner',full)
        self.assertIn('property: "opacity"',full);self.assertIn('1 - Math.sqrt(1 - parsGlassOpacity)',full)
        self.assertIn('Binding.RestoreBindingOrValue',full);self.assertIn('property: "backgroundHints"',full)
        self.assertIn('FRAME_READBACK V11',full);self.assertIn('NumberAnimation',full)
        for x in ('ShaderEffect {','Canvas {','ParsGlassSvg','ParsGlassWindowV9.svg','item.imagePath =','property: "title"','parsGlassMaskTarget','grabToImage','Timer {'):
            self.assertNotIn(x,full)
        self.assertIn('source: layouts[plasmoid.configuration.layout]',full)

    def test_native_aa_and_preserved_actions(self):
        output={name:glass.transform_native(name,src) for name,src in SOURCES.items()}
        for name,qml in output.items():
            self.assertIn(glass.NATIVE_MARKER,qml)
            self.assertNotIn('Canvas {',qml);self.assertNotIn('ShaderEffect {',qml)
            self.assertNotIn(glass.MARKER,qml)
        card=output['lib/Card.qml'];self.assertIn('id: cardBg;\n        antialiasing: true',card)
        self.assertIn('border.width: root.showBorders && bordr ? 1 : 0',card)
        self.assertIn('!filled ? "transparent"',card);self.assertIn('onClicked: rectangle.clicked()',card)
        self.assertIn('Qt.binding(function()',output['components/CommandRun.qml'])
        self.assertIn('onClicked: mediaPlayerPage.togglePlaying()',output['components/MediaPlayer.qml'])
        self.assertEqual(parser().parse_args(['control-glass','on']).profile,'native')
        self.assertEqual(parser().parse_args(['control-glass','on','--profile','v10']).profile,'v10')


class CupertinoTransforms(unittest.TestCase):
    def test_cupertino_native_material_and_actions(self):
        out={name:glass.transform_cupertino(name,src) for name,src in SOURCES.items()}
        for name,qml in out.items():
            self.assertIn(glass.CUPERTINO_MARKER,qml)
            self.assertNotIn(glass.NATIVE_MARKER,qml)
            for token in ('ShaderEffect {','Canvas {','grabToImage','ShaderEffectSource','parsGlassRoundedPath'):
                self.assertNotIn(token,qml)
            if name!='components/CommandRun.qml':self.assertNotIn('Timer {',qml)
        card=out['lib/Card.qml'];self.assertEqual(card.count('Rectangle {'),SOURCES['lib/Card.qml'].count('Rectangle {'))
        self.assertIn('property alias customBgColor: cardBg.color',card)
        self.assertIn('Qt.colorEqual(cardBg.color, rectangle.parsGlassNormalColor) ? parsCupertinoGradient : null',card)
        self.assertIn('rectangle.filled && root.enableTransparency && rectangle.parsGlassAlpha > 0',card)
        self.assertIn('border.width: root.showBorders && bordr ? 1 : 0',card)
        self.assertIn('!filled ? "transparent"',card);self.assertIn('onClicked: rectangle.clicked()',card)
        self.assertIn('root.themeHighlightColor',card)
        full=out['FullRepresentation.qml'];self.assertIn('Binding.RestoreBindingOrValue',full);self.assertIn('source: layouts[plasmoid.configuration.layout]',full)
        self.assertIn('onClicked: quickActionTriggered()',out['lib/Icon.qml'])
        self.assertIn('color: icon.selected ? highlightColor : root.disabledBgColor',out['lib/Icon.qml'])
        slider=out['lib/Slider.qml'];self.assertIn('root.usePlasmaSliders ? plasmaSlider : customSlider',slider);self.assertIn('onWheel: wheel => slider.increase()',slider)
        self.assertIn('anchors.left: slider.mirrored ? undefined : parent.left',slider);self.assertIn('color: highlightColor',slider)
        self.assertIn('Qt.binding(function()',out['components/CommandRun.qml'])
        self.assertIn('onClicked: mediaPlayerPage.togglePlaying()',out['components/MediaPlayer.qml'])
        self.assertEqual(parser().parse_args(['control-glass','on','--profile','cupertino']).profile,'cupertino')

    def test_existing_antialiasing_is_not_duplicated(self):
        for n,ident in [('lib/Icon.qml','rect'),('lib/Slider.qml','handle'),('lib/Slider.qml','levelIndicator')]:
            src=SOURCES[n]
            import re
            src=re.sub(r'^([ \t]*)id: '+ident+r'\s*$',r'\1id: '+ident+'\n'+r'\1antialiasing: false',src,flags=re.M)
            out=glass.transform_cupertino(n,src)
            self.assertNotIn('antialiasing: false',out)
            self.assertEqual(out.count('antialiasing: true'),1 if n=='lib/Icon.qml' else 2)

    def test_actual_qml_bindings_geometry_transparency_and_slider(self):
        import re
        full=glass.transform_cupertino('FullRepresentation.qml',SOURCES['FullRepresentation.qml'])
        card=glass.transform_cupertino('lib/Card.qml',SOURCES['lib/Card.qml'])
        slider=glass.transform_cupertino('lib/Slider.qml',SOURCES['lib/Slider.qml'])
        def expr(text,prop):return re.search(r'\b'+prop+r': ([^\n]+)',text)[1]
        formulas={ 'frame':expr(full,'parsGlassLayerOpacity'), 'base':expr(card,'parsGlassBaseAlpha'), 'alpha':expr(card,'parsGlassAlpha'),
                  'radius':next(line.split('radius: ',1)[1] for line in card.splitlines() if 'radius: Math.max(0, rectangle.roundedWidget' in line),
                  'fill':next(line.split('width: ',1)[1] for line in slider.splitlines() if 'width: Math.max(0, Math.min(parent.width' in line)}
        node=shutil.which('node');self.assertIsNotNone(node,'node is required for actual QML JavaScript expressions')
        js='''const assert=require('assert'); const f=JSON.parse(process.argv[1]);
const fn=(key,args)=>new Function(...args,'return ('+f[key]+');');
const frame=fn('frame',['parsGlassOpacity']);const base=fn('base',['root']);const alpha=fn('alpha',['parsGlassBaseAlpha']);
let lastFrame=-1,lastCard=-1,n=0;
for(let i=0;i<=1000;i++){const t=i/1000;const b=base({enableTransparency:true,transparencyLevel:t*100});const a=alpha(b);const p=frame(t);assert(a>=0&&a<=1&&p>=0&&p<=1);assert(p>=lastFrame&&a>=lastCard);assert(p<=1-Math.sqrt(1-t)+1e-12);lastFrame=p;lastCard=a;n++;}
assert.equal(frame(0),0);assert.equal(frame(1),1);assert.equal(alpha(base({enableTransparency:true,transparencyLevel:0})),0);assert.equal(alpha(base({enableTransparency:false,transparencyLevel:0})),1);
const radius=fn('radius',['width','height','rectangle','root']);for(const scale of [.75,1,1.15,1.25,1.5,2,3])for(let w=0;w<=500;w+=5)for(let h=0;h<=300;h+=5)for(const roundedWidget of [false,true])for(const noMargins of [false,true]){const r=radius(w,h,{roundedWidget,noMargins},{scale});assert(Number.isFinite(r)&&r>=0&&r<=Math.min(w,h)/2);if(roundedWidget&&noMargins)assert.equal(r,Math.min(w,h)/2);n++;}
const fill=fn('fill',['parent','slider','handle']);for(let w=0;w<=500;w+=5)for(let h=0;h<=50;h+=5)for(let i=0;i<=100;i++){const x=fill({width:w},{position:i/100},{width:h});assert(x>=0&&x<=w);n++;}console.log('Cupertino: '+n+' actual binding cases passed');'''
        r=subprocess.run([node,'-e',js,json.dumps(formulas)],text=True,capture_output=True,timeout=20)
        self.assertEqual(r.returncode,0,r.stderr);print(r.stdout.strip())


class CupertinoTransactions(unittest.TestCase):
    setUp=GlassTransactions.setUp
    snapshot=GlassTransactions.snapshot
    def prepare_accent(self):
        path=self.ui/'main.qml';path.write_text(ROOT.replace('property color themeBgColor: "black"','property color themeBgColor: "black"\n    property color themeHighlightColor: "#00bfae"'))

    def test_v11_to_cupertino_to_v10_native_and_stock(self):
        self.prepare_accent();base=self.snapshot();panel=self.e.panel.read_bytes()
        self.e.set_control_glass(True,profile='native');v11=self.snapshot()
        self.e.set_control_glass(True,profile='cupertino');v12=self.snapshot()
        status=self.e.control_glass_status()
        self.assertEqual((status['state'],status['revision'],status['profile'],status['managed']),('on','V12','cupertino',9))
        self.assertFalse(status['native_update_available']);self.assertFalse(status['update_available'])
        self.assertEqual(self.e.set_control_glass(True,profile='cupertino'),'No changes needed.')
        self.e.undo();self.assertEqual(self.snapshot(),v11)
        self.e.set_control_glass(True,profile='cupertino');self.assertEqual(self.snapshot(),v12)
        self.e.set_control_glass(True,profile='v10');self.assertEqual(self.e.control_glass_status()['profile'],'v10')
        self.e.set_control_glass(True,profile='cupertino');self.assertEqual(self.snapshot(),v12)
        self.e.set_control_glass(True,profile='native');self.assertEqual(self.snapshot(),v11)
        self.e.set_control_glass(False);self.assertEqual(self.snapshot(),base);self.assertEqual(self.e.panel.read_bytes(),panel)

    def test_preflight_failure_or_missing_accent_never_writes(self):
        self.e.set_control_glass(True,profile='native');v11=self.snapshot()
        with self.assertRaisesRegex(MotionError,'missing theme accent'):
            self.e.set_control_glass(True,profile='cupertino')
        self.assertEqual(self.snapshot(),v11)
        self.prepare_accent()
        with patch('pars_motion.control_glass.preflight',side_effect=patches.PatchError('target rejected')):
            with self.assertRaisesRegex(MotionError,'target rejected'):self.e.set_control_glass(True,profile='cupertino')
        self.assertEqual(self.snapshot(),v11)
        self.e.fail_on=glass.SOURCE_KEYS[2]
        with self.assertRaisesRegex(MotionError,'Injected write failure'):
            self.e.set_control_glass(True,profile='cupertino')
        self.assertEqual(self.snapshot(),v11);self.assertFalse(self.e.pending.exists())

