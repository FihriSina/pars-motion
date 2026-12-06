import json
import re
import unittest
from pathlib import Path
from unittest.mock import patch
from pars_motion import control_glass as glass, control_modular as modular, patches
from pars_motion.engine import atomic, MotionError
import test_control_glass as previous

FIXTURE = Path(__file__).parent / 'fixtures/control_station_211'

class ModularTransactions(unittest.TestCase):
    setUp = previous.GlassTransactions.setUp
    snapshot = previous.GlassTransactions.snapshot

    def prepare(self):
        atomic(self.ui.parent.parent/'metadata.json', json.dumps({'KPlugin':{'Id':'KdeControlStation','Version':'2.11.0'}}).encode())
        for name in (*glass.FILES, 'main.qml', modular.DEFAULT, *modular.SLIDER_SOURCES):
            atomic(self.ui/name, (FIXTURE/name).read_bytes())

    def full_snapshot(self):
        return self.snapshot() | {key: self.e.read_target(key) for key in (glass.MODULAR_KEY,*glass.MODULAR_SLIDER_KEYS)}

    def test_real_v12_to_modular_and_all_prior_profiles(self):
        self.prepare(); self.e.apply_live({'folder','control','launcher'}); base=self.full_snapshot(); panel=self.e.panel.read_bytes()
        self.e.set_control_glass(True,profile='cupertino'); v12=self.full_snapshot()
        self.e.set_control_glass(True,profile='modular'); new=self.full_snapshot()
        self.assertEqual(self.e.control_glass_status()['revision'],'V16')
        self.assertEqual(self.e.control_glass_status()['profile'],'modular')
        self.assertEqual(self.e.control_glass_status()['managed'],12)
        self.assertNotEqual(base[glass.MODULAR_KEY],new[glass.MODULAR_KEY])
        self.assertEqual(self.e.set_control_glass(True,profile='modular'),'No changes needed.')
        self.e.undo();self.assertEqual(self.full_snapshot(),v12)
        self.e.set_control_glass(True,profile='modular');self.assertEqual(self.full_snapshot(),new)
        self.e.refresh_icons();self.assertEqual(self.full_snapshot(),new)
        self.e.set_control_glass(True,profile='v10');self.assertEqual(self.e.read_target(glass.MODULAR_KEY),base[glass.MODULAR_KEY])
        self.e.set_control_glass(True,profile='modular');self.assertEqual(self.full_snapshot(),new)
        self.e.set_control_glass(True,profile='native');self.assertEqual(self.e.read_target(glass.MODULAR_KEY),base[glass.MODULAR_KEY])
        self.e.set_control_glass(False);self.assertEqual(self.full_snapshot(),base)
        self.assertEqual(self.e.panel.read_bytes(),panel)

    def test_previous_modular_revision_markers_update_and_undo(self):
        self.prepare(); base=self.full_snapshot()
        for old in (modular.PREVIOUS_MARKER, modular.V15_MARKER):
            transform=glass.transform_modular; layout=modular.layout; slider=modular.slider_wrapper
            with patch.object(glass,'transform_modular',side_effect=lambda n,s:transform(n,s).replace(modular.MARKER,old)), \
                 patch.object(modular,'layout',side_effect=lambda s:layout(s).replace(modular.MARKER.encode(),old.encode())), \
                 patch.object(modular,'slider_wrapper',side_effect=lambda n,s:slider(n,s).replace(modular.MARKER.encode(),old.encode())):
                self.e.set_control_glass(True,profile='modular')
            before=self.full_snapshot(); status=self.e.control_glass_status()
            self.assertEqual(status['revision'],old.rsplit('_',1)[-1])
            self.assertEqual(status['profile'],'modular'); self.assertTrue(status['update_available'])
            self.e.set_control_glass(True,profile='modular')
            self.assertEqual(self.e.control_glass_status()['revision'],modular.REVISION)
            self.assertFalse(self.e.control_glass_status()['update_available'])
            self.e.undo(); self.assertEqual(before,self.full_snapshot())
            self.e.set_control_glass(False); self.assertEqual(base,self.full_snapshot())

    def test_real_layout_drift_refuses_and_preflight_failure_restores(self):
        self.prepare();self.e.set_control_glass(True,profile='cupertino');base=self.full_snapshot()
        with patch('pars_motion.control_glass.preflight',side_effect=patches.PatchError('target rejected')):
            with self.assertRaisesRegex(MotionError,'target rejected'):self.e.set_control_glass(True,profile='modular')
        self.assertEqual(self.full_snapshot(),base)
        self.e.fail_on=glass.MODULAR_KEY
        with self.assertRaisesRegex(MotionError,'Injected write failure'):self.e.set_control_glass(True,profile='modular')
        self.assertEqual(self.full_snapshot(),base);self.assertFalse(self.e.pending.exists())
        self.e.fail_on=None
        (self.ui/modular.DEFAULT).write_bytes(base[glass.MODULAR_KEY]+b'\n// local edit\n')
        with self.assertRaisesRegex(MotionError,'unverified original'):self.e.set_control_glass(True,profile='modular')
        self.assertEqual(self.snapshot(),{k:v for k,v in base.items() if k in glass.KEYS})

    def test_wrapper_failure_rollback_and_unknown_source(self):
        self.prepare();self.e.set_control_glass(True,profile='cupertino');base=self.full_snapshot()
        self.e.fail_on=glass.MODULAR_SLIDER_KEYS[-1]
        with self.assertRaisesRegex(MotionError,'Injected write failure'):
            self.e.set_control_glass(True,profile='modular')
        self.assertEqual(self.full_snapshot(),base)
        self.assertFalse(self.e.pending.exists())
        self.e.fail_on=None
        self.e.set_control_glass(True,profile='modular')
        self.e.set_control_glass(True,profile='cupertino')
        self.assertEqual(self.full_snapshot(),base)
        target=self.e.target(glass.MODULAR_SLIDER_KEYS[0]);target.write_bytes(target.read_bytes()+b'\n// unknown source\n')
        before=self.full_snapshot()
        with self.assertRaisesRegex(MotionError,'unverified original slider wrapper'):
            self.e.set_control_glass(True,profile='modular')
        self.assertEqual(self.full_snapshot(),before)

class ModularGeometry(unittest.TestCase):
    def test_exact_real_source_and_native_components(self):
        src=(FIXTURE/modular.DEFAULT).read_bytes();q=modular.layout(src).decode()
        names=re.findall(r'Components\.(\w+)\s*\{',q)
        self.assertCountEqual(names,['UserAvatar','Battery','SystemActions','NetworkBtn','BluetoothBtn','MediaPlayer','BrightnessSlider','Volume','DndButton','KDEConnect','NightLight','ColorSchemeSwitcher','ScreenshotBtn','CommandRun','CommandRun'])
        self.assertIn('root.showCmd1',q);self.assertIn('root.showCmd2',q)
        self.assertIn('root.volume_widget_title',q);self.assertIn('root.brightness_widget_title',q)
        self.assertNotIn('Timer {',q);self.assertNotIn('ShaderEffect',q);self.assertNotIn('Canvas {',q)
        with self.assertRaises(patches.PatchError):modular.layout(src+b' ')
        self.assertIn(glass.MODULAR_KEY,patches.allowed_keys())
    def test_real_component_transform_contract(self):
        for name in glass.FILES:
            src=(FIXTURE/name).read_text();out=glass.transform_modular(name,src)
            self.assertIn(glass.MODULAR_MARKER,out)
            self.assertNotIn('Canvas {',out);self.assertNotIn('ShaderEffect {',out)
            for line in src.splitlines():
                if any(key in line for key in ('onClicked:', 'onQuickActionTriggered:', 'onMoved:', 'onWheel:', 'sourceComponent: root.usePlasmaSliders', 'mediaPlayerPage.previous()', 'mediaPlayerPage.next()', 'mediaPlayerPage.togglePlaying()')):
                    self.assertIn(line.strip(),out)
        for n in range(1001):
            t=n/1000; a=1-(1-t)**.5; alpha=a+0.65*a*(1-a)**2
            self.assertGreaterEqual(alpha,0);self.assertLessEqual(alpha,1)
            self.assertLessEqual(alpha,a+1.4*a*(1-a)**2)

    def test_fit_content_height_contract_and_native_actions(self):
        q=modular.layout((FIXTURE/modular.DEFAULT).read_bytes()).decode()
        self.assertEqual(q.count('parsGlassFitContent: true'),2)
        self.assertIn('Math.max(item.implicitHeight,',q)
        self.assertIn('Layout.minimumHeight: wrapper.sliderHeight(brightnessCard, root.brightness_widget_title)',q)
        self.assertIn('Layout.minimumHeight: wrapper.sliderHeight(volumeCard, root.volume_widget_title)',q)
        self.assertNotIn('1.05 : 0.78',q)
        src=(FIXTURE/'lib/Slider.qml').read_text();out=glass.transform_modular('lib/Slider.qml',src)
        self.assertIn('sliderColumn.implicitHeight',out)
        self.assertIn('sliderColumn.parent.anchors.topMargin + sliderColumn.parent.anchors.bottomMargin',out)
        self.assertIn('item.implicitHeight',out)
        self.assertIn('clip: true',out)
        self.assertIn('property bool parsGlassFitContent: false',out)
        for name in modular.SLIDER_SOURCES:
            src=(FIXTURE/name).read_bytes();patched=modular.slider_wrapper(name,src).decode()
            self.assertIn(modular.MARKER,patched)
            self.assertIn('sliderLoader.item.implicitHeight',patched)
            self.assertIn('property bool parsGlassFitContent: false',patched)
            self.assertIn('onMoved:',patched)
            self.assertIn('onClicked:',patched)
            self.assertIn('thinSlider:',patched)
            self.assertIn('showTitle:',patched)
            self.assertIn('flat:',patched)
            self.assertNotIn('Timer {',patched)
            with self.assertRaises(patches.PatchError):modular.slider_wrapper(name,src+b' ')
        self.assertTrue(set(glass.MODULAR_SLIDER_KEYS)<=patches.allowed_keys())

    def test_height_formula_boundaries(self):
        # Pure arithmetic model, not a Qt layout or screenshot test. Measured
        # content may vary by theme, title, font and native/custom slider.
        import math
        for s in [0.5,0.65,0.8,1,1.15,1.25,1.5,1.75,2]:
            for title in (False,True):
                for height in range(0,201):
                    font=int(15*s); margin=max(3,math.floor(5*s+0.5))
                    fallback=10+2*margin+max(24,2*font)+(max(18,math.ceil(font*1.4))+1 if title else 0)
                    card=math.ceil(max(height,(84 if title else 60)*s,fallback))
                    self.assertGreaterEqual(card,height)
                    self.assertGreaterEqual(card,fallback)
                    self.assertGreaterEqual(card,10+2*margin+2*font)
                    if s==1:self.assertGreaterEqual(card,84 if title else 60)

class V16Material(unittest.TestCase):
    def test_actual_material_bindings_and_endpoints(self):
        import shutil
        import subprocess
        self.assertTrue(shutil.which('node'), 'node required for exact JS binding evaluation')
        src=lambda name: glass.transform_modular(name,(FIXTURE/name).read_text())
        card=src('lib/Card.qml'); full=src('FullRepresentation.qml'); icon=src('lib/Icon.qml')
        self.assertNotIn('parsGlassRoundedPath',full)
        self.assertNotIn('ShaderEffect {',card)
        self.assertNotIn('Canvas {',card)
        self.assertIn('border.width: root.showBorders && bordr ? 1 : 0',card)
        self.assertIn('!filled ? "transparent"',card)
        self.assertNotIn('\"#f4f9fc\"',icon)
        self.assertNotIn('Qt.darker(highlightColor',icon)
        self.assertIn('color: icon.selected ? highlightColor : sourceColor.valid ? sourceColor : root.disabledBgColor',icon)
        self.assertIn('isMask: customIcon',icon)
        self.assertIn('rectangle.parsGlassAlpha < 1 && Qt.colorEqual',card)
        self.assertIn('selected ? iconColor : Kirigami.Theme.textColor',icon)
        def expr(qml, key):
            return re.search(r'^\s*readonly property (?:real|color) '+key+r': (.+)$',qml,re.M)[1]
        # Exact production JS arithmetic; not actual Qt rendering.
        script='''const assert=require('assert'); const Qt={rgba:(r,g,b,a)=>({r,g,b,a})};
for(const dark of [true,false]) for(const enabled of [true,false]) {
let prior=-1;
for(let i=0;i<=1000;i++) {
const root={enableTransparency:enabled,transparencyLevel:i/10,isDarkTheme:dark,themeBgColor:dark?{r:.08,g:.12,b:.16}:{r:.9,g:.9,b:.9},themeHighlightColor:{r:.2,g:.65,b:.8}};
const filled=true;
'''
        for k in ('parsGlassBaseAlpha','parsGlassAlpha','parsGlassTint','parsCupertinoAccent','parsCupertinoChroma','parsCupertinoBase','parsGlassNormalColor'):
            script+=f'const {k}={expr(card,k)};\n'
        for k in ('parsGlassOpacity','parsGlassLayerOpacity'):
            script+=f'const {k}={expr(full,k)};\n'
        script+='const rectangle={parsGlassNormalColor,parsGlassAlpha};\n'
        gradients=re.findall(r'^\s*color: (Qt\.rgba\(rectangle\.parsGlassNormalColor[^\n]+)',card,re.M)
        self.assertEqual(len(gradients),2)
        script+=f'const upper={gradients[0]}; const lower={gradients[1]};\n'
        script+='''for(const x of [...Object.values(parsGlassNormalColor),...Object.values(upper),...Object.values(lower),parsGlassLayerOpacity]) assert(x>=0&&x<=1+1e-12);
assert(parsGlassAlpha>=prior-1e-12); prior=parsGlassAlpha;
if(i===0&&enabled){assert.equal(parsGlassAlpha,0);assert.equal(parsGlassLayerOpacity,0);}
if(i===1000||!enabled){assert.equal(parsGlassAlpha,1);assert.equal(parsGlassNormalColor.r,root.themeBgColor.r);}
if(i===1000)assert.equal(parsGlassLayerOpacity,1);
if(i===150&&enabled){assert(parsGlassAlpha>.11&&parsGlassAlpha<.13);assert(parsGlassLayerOpacity<.002);assert(upper.a>parsGlassAlpha&&lower.a<parsGlassAlpha);}
assert(upper.a>=parsGlassAlpha-1e-12); assert(lower.a<=parsGlassAlpha+1e-12);
}}
'''
        subprocess.run(['node','-e',script],check=True,timeout=10)

    def test_native_icon_color_pair_exactly_preserved(self):
        original=(FIXTURE/'lib/Icon.qml').read_text()
        result=glass.transform_modular('lib/Icon.qml',original)
        # Compare the actual native palette and masking bindings, not a
        # prediction of Kirigami's icon recoloring on the target theme.
        for line in original.splitlines():
            if any(x in line for x in ('property color highlightColor:', 'property color iconColor:', 'color: icon.selected ?', 'color: selected ?', 'isMask:', 'selected: false', 'onClicked: quickActionTriggered()')):
                self.assertIn(line.strip(),result)
        self.assertNotIn('#f4f9fc',result)
