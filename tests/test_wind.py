"""Safe user preferences, CLI and independent wind controller."""
import tempfile
import io
import contextlib
from unittest.mock import patch
from types import SimpleNamespace
import subprocess
import shutil
import unittest
from pathlib import Path
from pars_motion.wind_shift import WindController,DEFAULTS,STYLES,wind_area,wind_art,wind_strokes,WAVE_STYLES,wave_palette
from pars_motion.scroll_cursor import ScrollCursorError
from pars_motion.__main__ import parser, main

class WindTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.controller=WindController(home=self.tmp.name,config_dir=Path(self.tmp.name)/'config')
    def test_default_and_all_styles(self):
        self.assertEqual(self.controller.settings(),DEFAULTS)
        self.assertEqual(self.controller.effect,'parswindshift')
        for key in STYLES:
            values={'style':key,'color':'#ab12cd','intensity':55}
            self.controller.save_settings(values)
            self.assertEqual(self.controller.settings(),{**DEFAULTS,**values,'color':'#AB12CD'})
    def test_invalid_inputs_never_write(self):
        for key,value in [('style','unknown'),('color','#bad'),('intensity',101),('intensity',0),('color','red')]:
            with self.assertRaises(ValueError):self.controller.save_settings({**DEFAULTS,key:value})
        self.assertFalse(self.controller.settings_path.exists())
    def test_config_symlink_refused(self):
        target=Path(self.tmp.name)/'outside';target.write_text('keep')
        self.controller.settings_path.parent.mkdir();self.controller.settings_path.symlink_to(target)
        with self.assertRaises(ScrollCursorError):self.controller.settings()
        with self.assertRaises(ScrollCursorError):self.controller.save_settings(DEFAULTS)
        self.assertEqual(target.read_text(),'keep')
    def test_cli(self):
        args=parser().parse_args(['wind','configure','--style','veil','--color','#123456','--intensity','45'])
        self.assertEqual((args.style,args.color,args.intensity),('veil','#123456',45))
        args=parser().parse_args(['preferences','--terminal-style','dock']);self.assertEqual(args.terminal_style,'dock')

    def test_legacy_preferences_and_every_position(self):
        p=self.controller.settings_path;p.parent.mkdir();p.write_text('[General]\nstyle=gale\ncolor=#123456\nintensity=42\n')
        self.assertEqual(self.controller.settings(),{**DEFAULTS,'style':'gale','color':'#123456','intensity':42})
        for position in range(1,10):
            for size in ('small','medium'):
                self.controller.save_settings({'position':position,'size':size})
                reopened=WindController(home=self.tmp.name,config_dir=p.parent)
                self.assertEqual(reopened.settings(),{**DEFAULTS,'style':'gale','color':'#123456','intensity':42,'position':position,'size':size})
    def test_invalid_position_size_and_legacy_fallback(self):
        p=self.controller.settings_path;p.parent.mkdir();p.write_text('[General]\nstyle=veil\ncolor=#123456\nintensity=42\nposition=broken\nsize=huge\n')
        self.assertEqual(self.controller.settings(),{**DEFAULTS,'style':'veil','color':'#123456','intensity':42})
        old=p.read_bytes()
        for key,value in [('position',0),('position',10),('position',True),('position','8'),('size','huge'),('size',[]),('intensity',True)]:
            with self.assertRaises(ValueError):self.controller.save_settings({key:value})
            self.assertEqual(old,p.read_bytes())
    def test_partial_cli_and_failed_atomic_write(self):
        self.controller.save_settings({'style':'veil','color':'#123456','intensity':40})
        p=self.controller.settings_path
        fake=SimpleNamespace(home=Path(self.tmp.name),config_dir=p.parent)
        with patch('pars_motion.__main__.Engine',return_value=fake),contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(main(['wind','configure','--position','2','--size','small']),0)
        wanted={**DEFAULTS,'style':'veil','color':'#123456','intensity':40,'position':2,'size':'small'}
        self.assertEqual(self.controller.settings(),wanted)
        with patch('pars_motion.wind_shift.atomic',side_effect=OSError('write failed')):
            with self.assertRaises(OSError):self.controller.save_settings({'position':3})
        self.assertEqual(self.controller.settings(),wanted)
        self.controller.save_settings(DEFAULTS);self.assertEqual(self.controller.settings(),DEFAULTS)
    def test_python_geometry_and_cpp_production_geometry(self):
        for x,y in ((0,0),(-2560.25,-720.5),(1920,0)):
            for w,h in ((320,240),(1920,1080),(720,1280),(7680,600),(1366.5,768.25)):
                for pos in range(1,10):
                    for size in ('small','medium'):
                        a,b,c,d=wind_area(x,y,w,h,pos,size);col,row=(pos-1)%3,(pos-1)//3
                        self.assertAlmostEqual(a+c/2,x+(col+.5)*w/3);self.assertAlmostEqual(b+d/2,y+(row+.5)*h/3)
                        self.assertGreaterEqual(a,x+col*w/3);self.assertLessEqual(a+c,x+(col+1)*w/3+1e-8)
                        self.assertGreaterEqual(b,y+row*h/3);self.assertLessEqual(b+d,y+(row+1)*h/3+1e-8)
        compiler=shutil.which('c++') or shutil.which('g++');self.assertIsNotNone(compiler)
        source=Path(__file__).with_name('check_wind_geometry.cpp');out=Path(self.tmp.name)/'geometry'
        result=subprocess.run([compiler,'-std=c++17','-O2','-Wall','-Wextra','-Werror',str(source),'-o',str(out)],capture_output=True,text=True,timeout=30)
        self.assertEqual(result.returncode,0,result.stderr)
        result=subprocess.run([str(out)],capture_output=True,text=True,timeout=30);self.assertEqual(result.returncode,0,result.stderr);print(result.stdout.strip())

    def test_new_vector_artworks_and_cli(self):
        expected={'anime-wind':'Anime Wind','anime-waves':'Anime Waves','wave':'Wave Flow','anime-gust':'Anime Gust Arc','tidal-crest':'Tidal Crest','silk-current':'Silk Current','blue-breaker':'Blue Breaker','foam-twins':'Foam Twins','kanagawa-crest':'Kanagawa Crest'}
        self.assertEqual(len(STYLES),12)
        drawings=[]
        for style,name in expected.items():
            self.assertEqual(STYLES[style],name)
            self.assertEqual(parser().parse_args(['wind','configure','--style',style]).style,style)
            art=wind_art(style);self.assertGreater(len(art),8);drawings.append(art)
            for op,args in art:
                if op in ('MOVE','CUBIC'):
                    self.assertEqual(len(args),2 if op=='MOVE' else 6)
                    self.assertTrue(all(0<=x<=192 for x in args[::2]));self.assertTrue(all(0<=y<=64 for y in args[1::2]))
                elif op=='STROKE':self.assertTrue(0<args[0]<=5)
                elif op=='FILL':self.assertEqual(args,(1.,))
                elif op=='CLOSE':self.assertEqual(args,())
                elif op=='TONE':self.assertEqual(len(args),1);self.assertIn(args[0],range(6))
                elif op=='LINE':self.assertEqual(len(args),2);self.assertIn(args[0],range(6));self.assertTrue(0<args[1]<=5)
        self.assertEqual(len(set(drawings)),9)
        self.assertEqual(wind_art('aero'),())

    def test_new_wave_artwork_tint_and_swell(self):
        for style in WAVE_STYLES:
            self.assertGreater(len(wind_art(style)),150)
            tones={int(args[0]) for op,args in wind_art(style) if op=='TONE'}
            self.assertEqual(tones,set(range(6)))
            natural=wave_palette(style,DEFAULTS['color'])
            custom=wave_palette(style,'#00BFAE')
            self.assertEqual(len(natural),6);self.assertEqual(len(set(natural)),6)
            self.assertNotEqual(natural,custom)
            self.assertIs(natural,wave_palette(style,DEFAULTS['color']))
            self.assertEqual(len({wave_palette(key,DEFAULTS['color']) for key in WAVE_STYLES}),3)
            self.controller.save_settings({'style':style,'color':'#00BFAE'})
            self.assertEqual(self.controller.settings()['style'],style)
            samples=[list(wind_strokes(t,.65,1,style))[0] for t in (0,.15,.40,.75,1)]
            self.assertEqual(samples[0][4],0);self.assertEqual(samples[-1][4],0)
            self.assertGreater(samples[2][3],samples[1][3]);self.assertGreater(samples[2][3],samples[3][3]);self.assertGreater(samples[2][3],samples[-1][3])
            self.assertGreater(samples[3][0],samples[2][0]);self.assertAlmostEqual(samples[2][4],.65)
            self.assertTrue(all(s[4]==0 for s in list(wind_strokes(.4,.65,1,style))[1:]))
            for t in (0,.1,.3,.5,.7,.95,1):
                r=list(wind_strokes(t,.65,1,style))[0];l=list(wind_strokes(t,.65,-1,style))[0]
                self.assertAlmostEqual(r[0]+r[2]+l[0],1);self.assertEqual(r[1:],l[1:])
