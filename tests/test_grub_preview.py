"""Safety and bundle structure checks for the offline preview candidate."""
from pathlib import Path
from unittest.mock import patch
from contextlib import redirect_stdout
import io
import json
import re
import struct
import unittest
from pars_motion.grub_preview_path import preview_path
from pars_motion.__main__ import main, parser

class GrubPreviewTests(unittest.TestCase):
    def setUp(self):
        self.root=preview_path().parent
        self.profiles=json.loads((self.root/'profiles.json').read_text())
    def test_four_brand_neutral_profiles(self):
        self.assertEqual(set(self.profiles),{'ice-glass','azure-modern','pars-glass','oled-black'})
        for p in self.profiles.values():
            self.assertNotRegex(p['name'],r'(?i)apple|windows|fluent')
    def test_preview_cli_never_initializes_desktop_engine(self):
        with patch('pars_motion.__main__.Engine',side_effect=AssertionError('Engine must not be initialized')),redirect_stdout(io.StringIO()) as out:
            self.assertEqual(main(['grub-preview']),0)
        self.assertEqual(Path(out.getvalue().strip()),preview_path())
    def test_no_grub_install_command(self):
        self.assertEqual(parser().parse_args(['grub-preview']).command,'grub-preview')
        for p in self.root.rglob('theme.txt'):
            text=p.read_text()
            self.assertEqual(text.count('+ boot_menu {'),1)
            self.assertNotRegex(text,r'(?m)^\s*(menuentry|submenu|chainloader|linux|initrd|set|insmod|configfile)\b')
            self.assertNotRegex(text,r'(?i)apple|windows boot manager')
            self.assertEqual(text.count('{'),text.count('}'))
    def test_theme_textures_exist_and_are_png(self):
        for slug in self.profiles:
            folder=self.root/'themes'/slug
            text=(folder/'theme.txt').read_text()
            names=re.findall(r'"([^"\n]+\.png)"',text)
            self.assertGreaterEqual(len(names),6)
            for name in names:
                files=[folder/name.replace('*',key) for key in ('nw','n','ne','w','c','e','sw','s','se')] if '*' in name else [folder/name]
                for f in files:
                    data=f.read_bytes();self.assertEqual(data[:8],b'\x89PNG\r\n\x1a\n')
                    w,h=struct.unpack('>II',data[16:24]);self.assertGreater(w,0);self.assertGreater(h,0)
                    self.assertLessEqual(w,1920);self.assertLessEqual(h,1080)
    def test_browser_is_local_only(self):
        text=preview_path().read_text()
        self.assertIn("connect-src 'none'",text)
        self.assertIn("default-src 'none'",text)
        self.assertNotRegex(text,r'(?i)\b(?:fetch\(|XMLHttpRequest|WebSocket|localStorage|sessionStorage|eval\(|new Function)')
        self.assertIn('span.textContent=e.title',text)
        self.assertNotIn('Windows Boot Manager',text)
    def test_no_executable_or_font_assets(self):
        self.assertTrue(all(f.suffix in ('.png','.txt','.html','.json','.md') for f in self.root.rglob('*') if f.is_file()))

    @staticmethod
    def _png_size(path):
        return struct.unpack('>II',path.read_bytes()[16:24])

    def test_grub_212_native_rows_do_not_overlap(self):
        # GRUB advances by item_height + item_spacing, but paints content plus
        # the two pixmap border pads. Both selection states need identical pads.
        for slug in self.profiles:
            with self.subTest(theme=slug):
                folder=self.root/'themes'/slug
                text=(folder/'theme.txt').read_text()
                props=dict(re.findall(r'(?m)^\s*(\w+)\s*=\s*(\d+)\s*$',text))
                spacing=int(props['item_spacing']); height=int(props['item_height']); pad=int(props['item_padding'])
                sizes=[]
                for prefix in ('row','selected'):
                    top=self._png_size(folder/f'{prefix}_n.png')[1]
                    bottom=self._png_size(folder/f'{prefix}_s.png')[1]
                    self.assertGreaterEqual(spacing-top-bottom,8)
                    sizes.append((top,bottom))
                self.assertEqual(sizes[0],sizes[1]); self.assertGreaterEqual(height,24)
                menu_edges=sum(self._png_size(folder/f'menu_{edge}.png')[1] for edge in ('n','s'))
                for pixels,minimum in ((480,2),(600,3),(768,4),(1080,5)):
                    visible=(pixels*44//100+spacing-2*pad-sum(sizes[0])-menu_edges)//(height+spacing)
                    self.assertGreaterEqual(visible,minimum)

    def test_native_scrollbar_has_positive_content_width(self):
        for slug in self.profiles:
            folder=self.root/'themes'/slug
            text=(folder/'theme.txt').read_text()
            width=int(re.search(r'scrollbar_width\s*=\s*(\d+)',text)[1])
            sides=sum(self._png_size(folder/f'{prefix}_{side}.png')[0] for prefix in ('scroll_frame','scroll_thumb') for side in ('w','e'))
            self.assertGreater(width,sides)

    def test_explicit_fonts_and_no_bundled_font_binaries(self):
        for slug in self.profiles:
            text=(self.root/'themes'/slug/'theme.txt').read_text()
            for name in ('Pars Menu Regular 20','Pars Title Bold 42','Pars Caption Regular 16'):
                self.assertIn('"'+name+'"',text)
        self.assertFalse(list(self.root.rglob('*.pf2')))

    def test_v2_browser_preview_uses_same_sliced_images(self):
        import base64
        text=preview_path().read_text()
        profiles=json.loads(text.split('const profiles=',1)[1].split(';\nconst sample=',1)[0])
        self.assertIn('aspect-ratio:4/3',text)
        for slug,profile in profiles.items():
            for name,value in profile['images'].items():
                self.assertEqual(base64.b64decode(value.split(',',1)[1]),(self.root/'themes'/slug/(name+'.png')).read_bytes())
