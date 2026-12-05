"""Production deformation parity, non-affine motion, and opt-in migration."""
import contextlib
import io
import math
import pathlib
import shutil
import subprocess
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from pars_motion.wind_shift import (WindController, DEFAULTS, STYLES, organic_frame,
    organic_point, ORGANIC_STEPS, wind_art)
from pars_motion.__main__ import parser,main

class WindOrganicTests(unittest.TestCase):
    def test_old_config_and_cli_partial_update(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg=pathlib.Path(tmp)/'config';cfg.mkdir()
            c=WindController(home=tmp,config_dir=cfg)
            c.settings_path.write_text('[General]\nstyle=kanagawa-crest\ncolor=#123456\nintensity=42\nposition=7\nsize=small\n')
            old=c.settings();self.assertFalse(old['organic'])
            self.assertIsNone(parser().parse_args(['wind','configure']).organic)
            fake=SimpleNamespace(home=pathlib.Path(tmp),config_dir=cfg)
            with patch('pars_motion.__main__.Engine',return_value=fake),contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(main(['wind','configure','--organic']),0)
                self.assertEqual(c.settings(),{**old,'organic':True})
                self.assertIn('organic=true',c.settings_path.read_text())
                self.assertEqual(main(['wind','configure','--position','9']),0)
                self.assertTrue(c.settings()['organic'])
                self.assertEqual(main(['wind','configure','--no-organic']),0)
            self.assertEqual(c.settings(),{**old,'position':9})
            before=c.settings_path.read_bytes()
            for value in ('true',1,None,[]):
                with self.assertRaises(ValueError):c.save_settings({'organic':value})
                self.assertEqual(c.settings_path.read_bytes(),before)
            c.settings_path.write_text(c.settings_path.read_text().replace('organic=false','organic=broken'))
            self.assertFalse(c.settings()['organic'])
            c.save_settings(DEFAULTS);self.assertEqual(c.settings(),DEFAULTS)

    def test_cpp_preview_parity(self):
        compiler=shutil.which('c++') or shutil.which('g++');self.assertIsNotNone(compiler)
        with tempfile.TemporaryDirectory() as tmp:
            out=pathlib.Path(tmp)/'organic';src=pathlib.Path(__file__).with_name('check_wind_organic.cpp')
            r=subprocess.run([compiler,'-std=c++17','-O2','-Wall','-Wextra','-Werror',str(src),'-o',str(out)],capture_output=True,text=True,timeout=30)
            self.assertEqual(r.returncode,0,r.stderr)
            r=subprocess.run([str(out)],capture_output=True,text=True,timeout=30);self.assertEqual(r.returncode,0,r.stderr)
        rows=iter(r.stdout.splitlines());self.assertEqual(int(next(rows)),ORGANIC_STEPS);n=0
        for style in STYLES:
            for frame in range(-1,ORGANIC_STEPS+1):
                for y in range(0,65,8):
                    for x in range(0,193,16):
                        for a,b in zip(map(float,next(rows).split()),organic_point(style,frame,x,y)):self.assertAlmostEqual(a,b,places=10)
                        n+=1
        self.assertIsNone(next(rows,None));print(f'{n} organic C++/Python point pairs matched')

    def test_every_style_has_bounded_non_affine_shape_motion(self):
        self.assertEqual(organic_frame(0),0);self.assertEqual(organic_frame(1),ORGANIC_STEPS)
        for style in STYLES:
            with self.subTest(style=style):
                # Actual vector control points, including the original three paths.
                points=[(x,y) for op,args in wind_art(style) if op in ('MOVE','CUBIC') for x,y in zip(args[::2],args[1::2])]
                if not points:points=[(5,38),(52,11),(99,40),(150,25),(174,18),(181,9),(188,13),(47,49),(72,40),(93,50),(120,44)]
                self.assertEqual([organic_point(style,-1,*p) for p in points],points)
                frames=[]
                for f in range(ORGANIC_STEPS+1):
                    coords=[organic_point(style,f,*p) for p in points];frames.append(coords)
                    self.assertTrue(all(0<=x<=192 and 0<=y<=64 for x,y in coords))
                # Relative displacement must change: no translation-only or a
                # uniform stretch. Affine maps preserve all parallelograms.
                p0,p1,p2,p3=[organic_point(style,17,*p) for p in ((48,16),(144,16),(48,48),(144,48))]
                self.assertGreater(math.hypot(p0[0]+p3[0]-p1[0]-p2[0],p0[1]+p3[1]-p1[1]-p2[1]),.5)
                self.assertGreater(max(math.dist(a,b) for a,b in zip(frames[12],frames[36])),4.)
                self.assertEqual(len({tuple(f) for f in frames}),ORGANIC_STEPS+1)
                self.assertLess(max(math.dist(a,b) for prev,now in zip(frames,frames[1:]) for a,b in zip(prev,now)),6.)
