"""Safe user preferences, CLI and independent wind controller."""
import tempfile
import unittest
from pathlib import Path
from pars_motion.wind_shift import WindController,DEFAULTS,STYLES
from pars_motion.scroll_cursor import ScrollCursorError
from pars_motion.__main__ import parser

class WindTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.controller=WindController(home=self.tmp.name,config_dir=Path(self.tmp.name)/'config')
    def test_default_and_three_styles(self):
        self.assertEqual(self.controller.settings(),DEFAULTS)
        self.assertEqual(self.controller.effect,'parswindshift')
        for key in STYLES:
            values={'style':key,'color':'#ab12cd','intensity':55}
            self.controller.save_settings(values)
            self.assertEqual(self.controller.settings(),{**values,'color':'#AB12CD'})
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
