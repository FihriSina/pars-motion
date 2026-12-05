"""Compile production timing/geometry and compare the real Python preview model."""
import pathlib
import shutil
import subprocess
import tempfile
import unittest
from pars_motion.wind_shift import WIND_DURATION_MS, wind_strokes, STYLES

class WindTimingTests(unittest.TestCase):
    def test_native_timeline_and_preview_parity(self):
        compiler=shutil.which('c++') or shutil.which('g++')
        self.assertIsNotNone(compiler)
        with tempfile.TemporaryDirectory() as tmp:
            output=pathlib.Path(tmp)/'timing'
            source=pathlib.Path(__file__).with_name('check_wind_timing.cpp')
            result=subprocess.run([compiler,'-std=c++17','-O2','-Wall','-Wextra','-Werror',str(source),'-o',str(output)],capture_output=True,text=True,timeout=30)
            self.assertEqual(result.returncode,0,result.stderr)
            result=subprocess.run([str(output)],capture_output=True,text=True,timeout=30)
            self.assertEqual(result.returncode,0,result.stderr)
        lines=result.stdout.splitlines();self.assertEqual(int(lines[0]),WIND_DURATION_MS)
        actual=iter(lines[1:]);count=0
        for style in STYLES:
            for direction in (-1,1):
                for strength in (.15,.65,1.):
                    for step in range(101):
                        for stroke in wind_strokes(step/100.,strength,direction,style):
                            cpp=list(map(float,next(actual).split()))
                            for lhs,rhs in zip(cpp,stroke):self.assertAlmostEqual(lhs,rhs,places=12)
                            count+=1
        self.assertIsNone(next(actual,None));print(f'{count} Wind Shift C++/Python stroke samples matched; timing scenarios passed')

    def test_layered_palette_cpp_preview_parity(self):
        from pars_motion.wind_shift import WAVE_STYLES,wave_palette
        compiler=shutil.which('c++') or shutil.which('g++');self.assertIsNotNone(compiler)
        with tempfile.TemporaryDirectory() as tmp:
            output=pathlib.Path(tmp)/'palette';source=pathlib.Path(__file__).with_name('check_wind_palette.cpp')
            result=subprocess.run([compiler,'-std=c++17','-O2','-Wall','-Wextra','-Werror',str(source),'-o',str(output)],capture_output=True,text=True,timeout=30)
            self.assertEqual(result.returncode,0,result.stderr)
            result=subprocess.run([str(output)],capture_output=True,text=True,timeout=30);self.assertEqual(result.returncode,0,result.stderr)
        expected=[]
        for style in WAVE_STYLES:
            for color in ('#E6F5FF','#00BFAE','#FF0000','#000000','#FFFFFF'):
                for tone in wave_palette(style,color):expected.append(tuple(int(tone[i:i+2],16) for i in (1,3,5)))
        self.assertEqual([tuple(map(int,row.split())) for row in result.stdout.splitlines()],expected)
        print(f'{len(expected)} native/preview RGB tone matches')
