"""Budget and opt-in contracts. Actual KWin/OpenGL integration is target-only."""
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch
from pars_motion import control_glass
from pars_motion.glass_refraction import GlassRefractionController
from pars_motion.scroll_cursor import CapsuleState, ScrollCursorError, CapsuleController
from pars_motion.__main__ import parser
from test_control_glass import SOURCES

NATIVE=Path(__file__).resolve().parents[1]/'pars_motion'/'glass_native'

class RefractionTests(unittest.TestCase):
    def test_exact_owned_popup_and_safe_fallback_contract(self):
        source=(NATIVE/'glass_refraction.cpp').read_text()
        for guard in ('isWaylandClient()','isAppletPopup()','isVisible()','isLockScreen()', 'captionMarker','isSoftwareRenderer()', 'nativeMask.boundingRect()!=local','isEffectLoaded(QStringLiteral("blur"))','target.transform()!=OutputTransform::Normal','QRegion(rect).subtracted(region).isEmpty()', 'supportsBlits()', 'm_guard.subtracted(nativeMask).isEmpty()', 'clip.rectCount()>4'):
            self.assertIn(guard,source)
        self.assertIn('return 21;',source)
        self.assertEqual(source.count('effects->drawWindow('),1)
        self.assertEqual(source.count('blitFromRenderTarget('),1)
        for prohibited in ('addRepaint','QTimer','glReadPixels','glGetTexImage'):
            self.assertNotIn(prohibited,source)
        self.assertFalse(json.loads((NATIVE/'parsglassrefraction.json').read_text())['KPlugin']['EnabledByDefault'])
        self.assertIn('find_package(KWin 6.3.6 EXACT REQUIRED CONFIG)',(NATIVE/'CMakeLists.txt').read_text())

    def test_budget_and_inward_rim_cpp(self):
        code=r'''
#include "glass_budget.h"
#include <cassert>
#include <iostream>
int main(){using namespace ParsGlass;long n=0;
for(int w=1;w<=1200;w+=7)for(int h=1;h<=1200;h+=9){
 auto s=textureSize(w,h);
 if(w<144||h<144||w>1024||h>1024)assert(s.w==0&&s.h==0);
 else {assert(s.w>0&&s.h>0&&s.w<=512&&s.h<=512&&s.w*s.h*4<=1048576);
 assert(distance(w*.5,h*.5,w,h)<-12);
 assert(distance(0,0,w,h)>0);
 assert(distance(w*.5,6,w,h)<0&&distance(w*.5,6,w,h)>-12);
 assert(distance(w*.5,h-6,w,h)<0);}
 ++n;
}
// At both supported scales, every shader-active point lies inside the
// conservative cached logical guard and one of the four rim bands.
for(int w : {144,200,451,1024})for(int h : {144,267,800,1024})for(int scale : {1,2})
for(int yi=0;yi<h*scale;++yi)for(int xi=0;xi<w*scale;++xi){
 double x=(xi+.5)/scale,y=(yi+.5)/scale,d=distance(x,y,w,h);
 if(d<-1.5&&d>-12){int row=int(y),inset=guardInset(row,h);assert(row>=1&&row<h-1&&int(x)>=inset&&int(x)<w-inset);assert(x<Band||y<Band||x>w-Band||y>h-Band);}
}
std::cout<<n<<" native budget/geometry cases passed\n";
}
'''
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);(p/'test.cpp').write_text(code)
            subprocess.run(['c++','-std=c++17','-O2','-I',str(NATIVE),str(p/'test.cpp'),'-o',str(p/'test')],check=True,timeout=30)
            subprocess.run([str(p/'test')],check=True,timeout=10)

    def test_qml_scope_and_opt_in(self):
        out=control_glass.transform('FullRepresentation.qml',SOURCES['FullRepresentation.qml'])
        self.assertIn('readonly property real parsGlassOuterExpansion: 0',out)
        self.assertIn('!fullRep.parsGlassMaskApplied',out)
        self.assertIn('value: "Pars Motion Control Station Glass V10"',out)
        self.assertIn('when: fullRep.parsGlassOpen && fullRep.parsGlassMaskApplied && fullRep.parsGlassNativeFrame !== null',out)
        self.assertIn('restoreMode: Binding.RestoreBindingOrValue',out)
        self.assertEqual(parser().parse_args(['glass-refraction','install']).action,'install')
        self.assertNotIn('parsglassrefraction',(NATIVE.parent/'bulk.py').read_text())
        self.assertNotIn('parsglassrefraction',(NATIVE.parent/'native_update.py').read_text())

    def test_startup_requires_live_frame(self):
        c=GlassRefractionController()
        state=CapsuleState(compatible=True,available=True,loaded=True,installed=True)
        with patch.object(c,'status',return_value=state),patch.object(c,'dbus',return_value='V10 experimental; draws=0 copiedTexels=0 failed=0'),patch.object(CapsuleController,'set_startup') as save:
            self.assertEqual(c.report()['rendered_rims'],0)
            with self.assertRaises(ScrollCursorError):c.set_startup(True)
            save.assert_not_called()
        with patch.object(c,'status',return_value=state),patch.object(c,'dbus',return_value='V10 experimental; draws=2 copiedTexels=1000 failed=0'),patch.object(CapsuleController,'set_startup',return_value=state) as save:
            self.assertEqual(c.report()['rendered_rims'],2)
            c.set_startup(True);save.assert_called_once_with(True)
        with patch.object(c,'status',return_value=state),patch.object(c,'dbus',return_value='V10 experimental; draws=2 copiedTexels=1000 failed=1'):
            with self.assertRaises(ScrollCursorError):c.set_startup(True)
