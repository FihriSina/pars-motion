from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import patch
from pars_motion.cursor_scroll_upgrade import MARKERS, upgrade_cursor_scroll, compatible_binary, runtime_current, scroll_pair_status
from pars_motion.scroll_cursor import ScrollCursorError
import subprocess
import shutil
import os

ROOT = Path(__file__).resolve().parents[1]

class Controller:
    def __init__(self, root, effect):
        self.state_dir = root / 'state'
        self.path = root / (effect + '.so')
        self.effect = effect
        self.path.write_bytes(b'\x7fELFold-' + effect.encode())
    def plugin_path(self): return self.path
    def status(self):
        return SimpleNamespace(error='', compatible=True, installed=self.path.exists(), available=self.path.exists())
    def command(self, *args, **kwargs):
        if args[0] == 'dpkg-query': return '6.3.6-test'
        raise AssertionError(args)


def compiled(controller, build):
    build.mkdir()
    path = build / (controller.effect + '.so')
    path.write_bytes(b'\x7fELF' + b':'.join(MARKERS[controller.effect]))
    return path


class CursorScrollUpgradeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.shake = Controller(Path(self.tmp.name), 'parsfastshake')
        self.capsule = Controller(Path(self.tmp.name), 'capsulescroll')
        self.uid = os.stat(self.shake.path).st_uid
        self.mock_uid = patch('pars_motion.cursor_scroll_upgrade.os.geteuid', return_value=self.uid or 1000)
        # CI normally runs as root; bypass only UID/path ownership guard in this fixture.
        if not self.uid:
            import pars_motion.cursor_scroll_upgrade as mod
            orig = mod.local_library
            self.guard = patch.object(mod, 'local_library', side_effect=lambda c, **kw: c.path if c.path.exists() else None)
            self.guard.start(); self.addCleanup(self.guard.stop)
        self.mock_uid.start(); self.addCleanup(self.mock_uid.stop)
        self.builder = patch('pars_motion.cursor_scroll_upgrade.compile_effect', side_effect=compiled).start()
        self.addCleanup(patch.stopall)
    def test_pair_updates_and_backups(self):
        originals = {c.path: c.path.read_bytes() for c in (self.shake, self.capsule)}
        with self.shake.path.open('rb') as live:
            backup = upgrade_cursor_scroll(self.shake, self.capsule)
            self.assertEqual(live.read(), originals[self.shake.path])
        for c in (self.shake, self.capsule):
            self.assertEqual((backup / c.path.name).read_bytes(), originals[c.path])
            for marker in MARKERS[c.effect]: self.assertIn(marker, c.path.read_bytes())
        self.assertIsNone(upgrade_cursor_scroll(self.shake, self.capsule))
        self.assertEqual(self.builder.call_count, 2)
    def test_second_build_failure_preserves_both(self):
        before = [c.path.read_bytes() for c in (self.shake, self.capsule)]
        def fail(c, build):
            if c is self.capsule: raise ScrollCursorError('build failure')
            return compiled(c, build)
        self.builder.side_effect = fail
        with self.assertRaisesRegex(ScrollCursorError, 'build failure'):
            upgrade_cursor_scroll(self.shake, self.capsule)
        self.assertEqual(before, [c.path.read_bytes() for c in (self.shake, self.capsule)])
    def test_missing_optional_capsule_not_installed(self):
        self.capsule.path.unlink()
        upgrade_cursor_scroll(self.shake, self.capsule)
        self.assertFalse(self.capsule.path.exists())
        self.assertEqual(self.builder.call_count, 1)
    def test_second_replace_failure_rolls_back_first(self):
        before = [c.path.read_bytes() for c in (self.shake, self.capsule)]
        original_replace = os.replace
        def fail(src, dest):
            if dest == self.capsule.path: raise OSError('replace failure')
            return original_replace(src, dest)
        with patch('pars_motion.cursor_scroll_upgrade.os.replace', side_effect=fail):
            with self.assertRaisesRegex(OSError, 'replace failure'):
                upgrade_cursor_scroll(self.shake, self.capsule)
        self.assertEqual(before, [c.path.read_bytes() for c in (self.shake, self.capsule)])


class NativeScrollBehaviorTests(unittest.TestCase):
    def test_actual_axis_handler_and_capsule_guard(self):
        # Compile the production axis handler with minimal compositor doubles.
        # This checks control flow, not KWin ABI or rendering.
        shake = (ROOT/'pars_motion/shake_native/parsfastshake.cpp').read_text()
        capsule = (ROOT/'pars_motion/capsule_native/capsule_scroll.cpp').read_text()
        start = shake.index('    void pointerAxis(PointerAxisEvent *e) override')
        body = shake[start:shake.index('    void pointerButton(', start)].replace(' override', '')
        start = capsule.index('void CapsuleScrollEffect::beginScroll(')
        guard = capsule[start:capsule.index('    const QRectF oldGeometry', start)].split('{', 1)[1]
        source = r'''
#include <algorithm>
#include <cassert>
#include <chrono>
#include <cmath>
using Micros=std::chrono::microseconds;
namespace Qt { enum Orientation {Vertical, Horizontal}; enum Button {NoButton, LeftButton}; }
bool qFuzzyIsNull(double d){return std::abs(d)<1e-12;}
struct PointerAxisEvent {double delta=1; int deltaV120=0; Qt::Orientation orientation=Qt::Vertical; Micros timestamp{1000}; Qt::Button buttons=Qt::NoButton;};
struct Effects {bool locked=false, hidden=false; bool isScreenLocked(){return locked;} bool isCursorHidden(){return hidden;}};
Effects fx; Effects *effects=&fx;
struct Pointer {bool constrained=false; bool isConstrained(){return constrained;}};
struct Input {Pointer p; Pointer *pointer(){return &p;}};
Input i; Input *input(){return &i;}
struct Timer {int delay=0, starts=0; void start(int ms){delay=ms; ++starts;}};
struct Anim {int stops=0; void stop(){++stops;}};
struct Detector {int clears=0; void clear(){++clears;}};
struct Shake {bool m_item=true, m_ownsHide=true, valid=true; int stopped=0, m_holdMs=2000; unsigned long long m_axisEvents=0; double m_scale=2.7, m_target=1; Micros m_ignoreUntil{0}; Timer m_hold; Anim m_anim; Detector m_detector;
 bool capEnabled=true; int morphs=0; bool down=false; bool capsuleEnabled(){return capEnabled;} void beginMagnifiedScroll(bool d){++morphs;down=d;}
 bool validCursor(){return valid;} void stop(){++stopped; m_item=false; m_ownsHide=false; m_scale=m_target=1; fx.hidden=false;}
''' + body + r'''
};
struct Capsule {bool m_ready=true, m_active=false; int starts=0; void begin(){
''' + guard + r'''
 ++starts; m_active=true; fx.hidden=true;
}};
int main(){
 PointerAxisEvent event; Shake s; Capsule c; fx.hidden=true;
 c.begin(); s.pointerAxis(&event); assert(c.starts==0 && s.stopped==0 && s.m_scale==2.7 && s.m_target==2.7 && s.m_hold.delay==2000 && s.morphs==1 && s.down);
 event.delta=-1;s.pointerAxis(&event); c.begin(); assert(c.starts==0 && s.m_hold.starts==2 && s.m_anim.stops==2 && s.morphs==2 && !s.down);
 event.orientation=Qt::Horizontal; s.m_holdMs=250; s.pointerAxis(&event); assert(s.m_hold.delay==550 && s.m_scale==2.7 && s.morphs==2);
 event.delta=0; s.pointerAxis(&event); s.pointerAxis(nullptr); assert(s.m_hold.starts==3);
 event.delta=1; fx.locked=true; s.pointerAxis(&event); assert(s.stopped==1 && s.m_scale==1);
 fx.locked=false; event.orientation=Qt::Vertical; s.pointerAxis(&event); assert(s.stopped==2); c.begin(); assert(c.starts==1); c.begin(); assert(c.starts==2);
 Shake disabled;fx.hidden=true;disabled.capEnabled=false;disabled.pointerAxis(&event);assert(disabled.morphs==0 && disabled.m_scale==2.7);
 Shake dragging;event.buttons=Qt::LeftButton;dragging.pointerAxis(&event);assert(dragging.morphs==0);event.buttons=Qt::NoButton;
 Shake v120; event.delta=0;event.deltaV120=-120;v120.pointerAxis(&event);assert(v120.morphs==1&&!v120.down&&v120.m_axisEvents==1);event.delta=1;event.deltaV120=0;
 Shake other; fx.hidden=true; other.valid=false; other.pointerAxis(&event); assert(other.stopped==1);
}
'''
        compiler = shutil.which('c++') or shutil.which('g++')
        self.assertIsNotNone(compiler)
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)/'axis.cpp'; path.write_text(source)
            result = subprocess.run([compiler,'-std=c++23','-Wall','-Wextra','-Werror',str(path),'-o',str(Path(d)/'axis')],capture_output=True,text=True,timeout=30)
            self.assertEqual(result.returncode,0,result.stderr)
            result = subprocess.run([str(Path(d)/'axis')],capture_output=True,text=True,timeout=10)
            self.assertEqual(result.returncode,0,result.stderr)

    def test_production_scroll_state_machine(self):
        compiler=shutil.which('c++') or shutil.which('g++');self.assertIsNotNone(compiler)
        source=ROOT/'tests/check_magnified_scroll.cpp'
        with tempfile.TemporaryDirectory() as d:
            out=Path(d)/'test'
            p=subprocess.run([compiler,'-std=c++17','-Wall','-Wextra','-Werror',str(source),'-o',str(out)],capture_output=True,text=True,timeout=30)
            self.assertEqual(p.returncode,0,p.stderr)
            p=subprocess.run([str(out)],capture_output=True,text=True,timeout=10);self.assertEqual(p.returncode,0,p.stderr);print(p.stdout.strip())
    def test_previous_native_markers_do_not_pass_new_gate(self):
        for effect,markers in MARKERS.items():
            self.assertFalse(compatible_binary(b'\x7fELF'+b':'.join(markers[:-1]),effect))
            self.assertTrue(compatible_binary(b'\x7fELF'+b':'.join(markers),effect))

    def test_read_only_disk_and_live_revision(self):
        from dataclasses import asdict
        from pars_motion.scroll_cursor import CapsuleState
        with tempfile.TemporaryDirectory() as tmp:
            controllers=[]
            for effect,markers in MARKERS.items():
                c=Controller(Path(tmp),effect);c.path.write_bytes(b'\x7fELF'+b':'.join(markers))
                c.status=lambda:CapsuleState(True,True,True,True,True)
                c.dbus=lambda *args:'magnifiedScrollRevision: 2'
                controllers.append(c)
            first,second=controllers
            self.assertTrue(runtime_current(first));self.assertTrue(scroll_pair_status(first,second)['ready'])
            second.dbus=lambda *args:'objectName: capsule'
            result=scroll_pair_status(first,second);self.assertFalse(result['ready']);self.assertTrue(result['effects'][second.effect]['disk_current']);self.assertFalse(result['effects'][second.effect]['runtime_current'])
            self.assertTrue(result['effects'][second.effect]['startup'])
