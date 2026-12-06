import subprocess
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import patch
from pars_motion import control_glass as glass, control_rounded as rounded, control_modular as modular, patches
from pars_motion.engine import MotionError
import test_control_modular as prior
FIXTURE=prior.FIXTURE


def fake_assets():
    return {rounded.ASSET:glass.rounded_frame_svg(radius=rounded.RADIUS,padding=rounded.PADDING,marker=rounded.MARKER),
            rounded.BRIDGE:(rounded.SOURCE/'FrameBridge.qml').read_bytes(),
            rounded.MODULE:(rounded.SOURCE/'qmldir').read_bytes(),
            rounded.BINARY:b'\x7fELF fixture-only native helper '+rounded.NATIVE_MARKER.encode()}


class RoundedTransactions(unittest.TestCase):
    setUp=prior.ModularTransactions.setUp
    prepare=prior.ModularTransactions.prepare
    full_snapshot=prior.ModularTransactions.full_snapshot
    snapshot=prior.ModularTransactions.snapshot

    def complete(self):
        return self.full_snapshot()|{key:self.e.read_target(key) for key in glass.ROUNDED_KEYS}

    def test_v16_to_v17_undo_and_profiles(self):
        self.prepare();self.e.apply_live({'folder','control','launcher'});original=self.complete();panel=self.e.panel.read_bytes()
        self.e.set_control_glass(True,profile='modular');before=self.complete()
        with patch.object(rounded,'build_assets',return_value=fake_assets()) as build:
            self.e.set_control_glass(True,profile='rounded')
            self.assertEqual(build.call_count,1)
            current=self.complete();state=self.e.control_glass_status()
            self.assertEqual((state['revision'],state['profile'],state['managed']),('V17','rounded',16))
            self.assertFalse(state['update_available']);self.assertEqual(state['drift'],[])
            self.assertEqual(self.e.set_control_glass(True,profile='rounded'),'No changes needed.')
            self.assertEqual(build.call_count,1)
            self.e.undo();self.assertEqual(self.complete(),before)
            self.e.set_control_glass(True,profile='rounded');self.assertEqual(self.complete(),current)
            self.e.refresh_icons();self.assertEqual(self.complete(),current)
            self.e.set_control_glass(True,profile='modular');self.assertEqual(self.complete(),before)
            self.e.set_control_glass(True,profile='rounded');self.e.set_control_glass(True,profile='native')
            self.assertTrue(all(self.e.read_target(k) is None for k in glass.ROUNDED_KEYS))
            self.e.set_control_glass(False);self.assertEqual(self.complete(),original)
        self.assertEqual(self.e.panel.read_bytes(),panel)

    def test_build_preflight_and_write_failures_preserve_v16(self):
        self.prepare();self.e.set_control_glass(True,profile='modular');before=self.complete()
        with patch.object(rounded,'build_assets',side_effect=patches.PatchError('build failure')):
            with self.assertRaisesRegex(MotionError,'build failure'):self.e.set_control_glass(True,profile='rounded')
        self.assertEqual(before,self.complete())
        with patch.object(rounded,'build_assets',return_value=fake_assets()):
            with patch.object(glass,'preflight',side_effect=patches.PatchError('QML helper rejected')):
                with self.assertRaisesRegex(MotionError,'QML helper rejected'):self.e.set_control_glass(True,profile='rounded')
            self.assertEqual(before,self.complete())
            self.e.fail_on=glass.ROUNDED_KEYS[-1]
            with self.assertRaisesRegex(MotionError,'Injected write failure'):self.e.set_control_glass(True,profile='rounded')
            self.assertEqual(before,self.complete());self.assertFalse(self.e.pending.exists())
            self.e.fail_on=None
        foreign=self.e.target(glass.ROUNDED_KEYS[-1]);foreign.parent.mkdir(parents=True,exist_ok=True);foreign.write_bytes(b'foreign')
        with patch.object(rounded,'build_assets') as build:
            with self.assertRaisesRegex(MotionError,'Unmanaged rounded frame asset'):self.e.set_control_glass(True,profile='rounded')
            build.assert_not_called()
        self.assertEqual(foreign.read_bytes(),b'foreign')


class RoundedGeometry(unittest.TestCase):
    def test_existing_cards_layout_slider_byte_identity(self):
        for name in glass.FILES:
            src=(FIXTURE/name).read_text();v16=glass.transform_modular(name,src);v17=rounded.transform(name,src)
            self.assertIn(rounded.MARKER,v17)
            if name!='FullRepresentation.qml':self.assertEqual(v17,v16.replace(modular.MARKER,rounded.MARKER))
            else:
                self.assertIn('fullRep.parsRoundedReady ? 0 : fullRep.parsGlassLayerOpacity',v17)
                self.assertIn('root, parsRoundedPath);',v17)
                self.assertIn('radius: 34',v17)
                self.assertIn('enabled: false',v17)
                self.assertIn('active: fullRep.parsGlassOpen && root.enableTransparency',v17)
                self.assertNotIn('Pars Motion Control Station Glass V10',v17)
                self.assertNotIn('ShaderEffect {',v17);self.assertNotIn('Canvas {',v17)
        self.assertTrue(set(glass.ROUNDED_KEYS)<=patches.allowed_keys())
        self.assertEqual(rounded.mark(modular.layout((FIXTURE/modular.DEFAULT).read_bytes())),modular.layout((FIXTURE/modular.DEFAULT).read_bytes()).replace(modular.MARKER.encode(),rounded.MARKER.encode()))

    def test_shared_radius_and_shadow_geometry_cpp(self):
        asset=glass.rounded_frame_svg(radius=rounded.RADIUS,padding=rounded.PADDING,marker=rounded.MARKER)
        tree=ET.fromstring(asset);els={e.get('id'):e for e in tree.iter() if e.get('id')}
        self.assertIn('A 34,34',els['mask-topleft'].get('d'))
        self.assertIn('A 34,34',els['mask-bottomright'].get('d'))
        self.assertEqual(els['hint-top-margin'].get('height'),'18')
        with tempfile.TemporaryDirectory() as tmp:
            exe=Path(tmp)/'shadow-test'
            source=r'''#include "shadow_geometry.h"
#include <cassert>
#include <iostream>
using namespace parsframe;
int main(){
    static_assert(radius==34);static_assert(payload<=65536);
    int n=0;double max=0;
    for(int y=0;y<corner;++y)for(int x=0;x<corner;++x){
        auto a=cornerAlpha(x,y);assert(a>=0&&a<=74);
        assert(a==cornerAlpha(y,x));
        if(x==0||y==0)assert(a==0);
        if(x==corner-1)assert(a==(y<edge?edgeAlpha(y):0));
        max=std::max(max,double(a));++n;
    }
    assert(cornerAlpha(corner-1,corner-1)==0);
    assert(cornerAlpha(padding,padding)<edgeAlpha(padding-1)); // faint shadow away from the rounded edge
    assert(max>60);
    for(int i=0;i<edge;i++){assert(edgeAlpha(i)>=0&&edgeAlpha(i)<=74);++n;}
    std::cout<<n<<" tile samples; payload="<<payload<<" bytes\n";
}'''
            subprocess.run(['g++','-std=c++17','-O2','-I',str(rounded.SOURCE),'-x','c++','-','-o',str(exe)],input=source,text=True,check=True,timeout=20)
            subprocess.run([str(exe)],check=True,timeout=10)

    def test_native_controller_guards_and_staging_contract(self):
        src=(rounded.SOURCE/'frame.cpp').read_text();bridge=(rounded.SOURCE/'FrameBridge.qml').read_text()
        self.assertIn('win_->property("appletInterface")',src)
        self.assertIn('s->window()!=win_',src)
        self.assertIn('namedType(s->parent(),"DialogShadows")',src)
        self.assertIn('sameShadow(readShadow(shadow_),custom_)',src)
        self.assertIn('validMask()',src)
        self.assertIn('frame_->setProperty("imagePath",originalPath_)',src)
        self.assertIn('nativeRevision',bridge)
        self.assertNotIn('QTimer',src);self.assertNotIn('glReadPixels',src)
        compile(glass.PROBE,'control-glass-target-preflight','exec')
        self.assertIn('V17 helper revision or detached-window guard failed',glass.PROBE)
