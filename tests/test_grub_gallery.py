"""Packaged offline gallery, with no effect on native GRUB assets."""
import json,struct,unittest
from pars_motion.grub_native import BASE,profiles,MODES
class GrubGalleryTests(unittest.TestCase):
    def test_all_modes_have_preview(self):
        expected={f'{slug}-{mode}.png' for slug in profiles() for mode in MODES}
        self.assertEqual(expected,{p.name for p in (BASE/'gallery').glob('*.png')})
        resolutions=json.loads((BASE/'resolutions.json').read_text())
        for slug in profiles():
            for mode in MODES:
                data=(BASE/'gallery'/f'{slug}-{mode}.png').read_bytes()
                self.assertEqual(data[:8],b'\x89PNG\r\n\x1a\n')
                w,h=struct.unpack('>II',data[16:24]);r=resolutions[mode]
                self.assertEqual(w*r['height'],h*r['width'])
                self.assertGreaterEqual(w,1000);self.assertLessEqual(w,1200)

    def test_reference_theme_percentages_are_grub_integer_tokens(self):
        import re
        resolutions = json.loads((BASE / "resolutions.json").read_text())
        for slug in ("pars-motion", "pars-motion-secure"):
            for mode, spec in resolutions.items():
                theme = BASE / spec["folder"] / slug / "theme.txt"
                text = theme.read_text(encoding="utf-8")
                for prop in ("left", "top", "width", "height"):
                    self.assertRegex(text, rf"(?m)^\s*{prop}\s*=\s*-?\d+%$")
                self.assertNotRegex(text, r"(?m)^\s*(?:left|top|width|height)\s*=\s*-?\d+\.\d+%$")
                self.assertTrue((theme.parent / "background.png").is_file())
                self.assertTrue((theme.parent / "selected_preview.png").is_file())
