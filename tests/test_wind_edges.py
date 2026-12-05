"""Shared soft-edge mask: byte parity, transparent borders, curved lower contour."""
from pathlib import Path
import shutil, subprocess, tempfile, unittest
from pars_motion.wind_shift import wave_edge_rgba, wave_edge_alpha

class WindEdgeTests(unittest.TestCase):
    def test_cpp_python_mask_byte_parity_and_cache(self):
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/'mask';compiler=shutil.which('c++') or shutil.which('g++')
            self.assertIsNotNone(compiler)
            r=subprocess.run([compiler,'-std=c++17','-O2','-Wall','-Wextra','-Werror',str(Path(__file__).with_name('check_wind_edges.cpp')),'-o',str(out)],capture_output=True,timeout=30)
            self.assertEqual(r.returncode,0,r.stderr)
            data=subprocess.check_output([str(out)],timeout=10)
        mask=wave_edge_rgba();self.assertIs(mask,wave_edge_rgba());self.assertEqual(len(mask),384*128*4)
        self.assertEqual(data,mask[3::4]);print(f'{len(data)} C++/Python edge alpha samples matched')

    def test_edges_are_transparent_curved_and_feathered(self):
        mask=wave_edge_rgba()[3::4];w,h=384,128
        self.assertFalse(any(mask[:w]));self.assertFalse(any(mask[-w:]))
        self.assertFalse(any(mask[::w]));self.assertFalse(any(mask[w-1::w]))
        self.assertEqual(wave_edge_alpha(96,25),1.)
        self.assertGreater(len(set(mask)),128)
        bottom=[max(y for y in range(h) if mask[y*w+x]>20) for x in range(48,336,8)]
        self.assertGreater(max(bottom)-min(bottom),9)
        self.assertLessEqual(max(abs(mask[y*w+x]-mask[y*w+x+1]) for y in range(h) for x in range(w-1)),32)
        self.assertLessEqual(max(abs(mask[y*w+x]-mask[(y+1)*w+x]) for y in range(h-1) for x in range(w)),50)
