"""Safety, geometry and bundle structure checks for offline GRUB V9."""
from pathlib import Path
from unittest.mock import patch
from contextlib import redirect_stdout
import base64
import io
import json
import re
import struct
import unittest
from PIL import Image, ImageChops, ImageOps
from pars_motion.grub_preview_path import preview_path
from pars_motion import grub_native as g
from pars_motion.__main__ import main, parser

class GrubPreviewTests(unittest.TestCase):
    def setUp(self):
        self.root=preview_path().parent
        self.profiles=json.loads((self.root/'profiles.json').read_text())
        self.modes=json.loads((self.root/'resolutions.json').read_text())
    def themes(self):
        for mode,m in self.modes.items():
            for slug in self.profiles:
                yield mode,m,slug,self.root/m['folder']/slug
    def test_twelve_brand_neutral_profiles(self):
        self.assertEqual(set(self.profiles),{'ice-glass','azure-modern','pars-glass','oled-black','forest-mist','violet-haze','amber-dawn','ember-night','lunar-shore','crystal-blue','pars-motion','pars-motion-secure'})
        for p in self.profiles.values():self.assertNotRegex(p['name'],r'(?i)apple|windows|fluent')
        self.assertEqual(self.profiles['oled-black']['name'],'Graphite Black')
        self.assertEqual(self.profiles['pars-motion']['name'],'Pars Motion')
        self.assertEqual(self.profiles['pars-motion-secure']['name'],'Pars Motion Secure')
        self.assertIn('layout',self.profiles['pars-motion'])
    def test_preview_cli_never_initializes_desktop_engine(self):
        with patch('pars_motion.__main__.Engine',side_effect=AssertionError('Engine must not be initialized')),redirect_stdout(io.StringIO()) as out:
            self.assertEqual(main(['grub-preview']),0)
        self.assertEqual(Path(out.getvalue().strip()),preview_path())
    def test_visual_assets_have_no_boot_commands(self):
        self.assertEqual(parser().parse_args(['grub-preview']).command,'grub-preview')
        for _,_,_,folder in self.themes():
            text=(folder/'theme.txt').read_text()
            self.assertEqual(text.count('+ boot_menu {'),1)
            self.assertNotRegex(text,r'(?m)^\s*(menuentry|submenu|chainloader|linux|initrd|set|insmod|configfile)\b')
            self.assertNotRegex(text,r'(?i)apple|windows boot manager')
            self.assertEqual(text.count('{'),text.count('}'))
    def test_theme_textures_exist_and_are_png(self):
        for _,m,_,folder in self.themes():
            text=(folder/'theme.txt').read_text()
            names=re.findall(r'"([^"\n]+\.png)"',text)
            self.assertGreaterEqual(len(names),6)
            for name in names:
                files=[folder/name.replace('*',key) for key in ('nw','n','ne','w','c','e','sw','s','se')] if '*' in name else [folder/name]
                for f in files:
                    data=f.read_bytes();self.assertEqual(data[:8],b'\x89PNG\r\n\x1a\n')
                    w,h=struct.unpack('>II',data[16:24]);self.assertGreater(w,0);self.assertGreater(h,0)
                    self.assertLessEqual(w,m['width']);self.assertLessEqual(h,m['height'])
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
    def test_native_resolution_assets(self):
        self.assertEqual(set(self.modes),{'standard','fullhd'})
        self.assertEqual((self.modes['standard']['width'],self.modes['standard']['height']),(1024,768))
        self.assertEqual((self.modes['fullhd']['width'],self.modes['fullhd']['height']),(1920,1080))
        for mode,m,slug,folder in self.themes():
            self.assertEqual(self._png_size(folder/'background.png'),(m['width'],m['height']))
            if slug in ('pars-motion','pars-motion-secure'):
                self.assertEqual(self._png_size(folder/'terminal-background.png'),(m['width'],m['height']))
            else:
                self.assertFalse((folder/'terminal-background.png').exists())
            icon_size=self.profiles[slug]['layout'][mode]['icon'] if slug in ('pars-motion','pars-motion-secure') else m['icon']
            for path in (folder/'icons').glob('*.png'):
                self.assertEqual(self._png_size(path),(icon_size,icon_size))


    def test_reference_header_and_footer_are_not_modified_by_inpainting(self):
        geometry={
            'pars-motion':(337,347,1311,605),
            'pars-motion-secure':(305,325,1343,600),
        }
        for slug in ('pars-motion','pars-motion-secure'):
            source=Image.open(Path(__file__).resolve().parents[1]/'tools'/'grub_design_refs'/(slug+'.webp')).convert('RGB')
            for mode,m in self.modes.items():
                folder=self.root/m['folder']/slug
                generated=Image.open(folder/'background.png').convert('RGB')
                if mode=='fullhd':
                    direct=source.resize((m['width'],m['height']),Image.Resampling.LANCZOS)
                    header=(0,0,m['width'],round(m['height']*.30))
                    footer=(0,round(m['height']*.78),m['width'],m['height'])
                else:
                    direct=ImageOps.fit(source,(m['width'],m['height']),method=Image.Resampling.LANCZOS,centering=(.5,.5))
                    header=(0,0,m['width'],round(m['height']*.30))
                    footer=(0,round(m['height']*.78),m['width'],m['height'])
                for crop in (header,footer):
                    self.assertIsNone(ImageChops.difference(generated.crop(crop),direct.crop(crop)).getbbox(),
                                      f'{slug}/{mode} changed untouched header/footer pixels')

    def test_runtime_gfx_modes_match_preview_and_fit_bundled_assets(self):
        self.assertEqual({name:(m['folder'],m['gfx_modes']) for name,m in self.modes.items()},g.MODES)
        for name,m in self.modes.items():
            for mode in m['gfx_modes'].split(','):
                if mode=='auto':continue
                width,height=map(int,mode.split('x'))
                self.assertLessEqual(width,m['width'],name)
                self.assertLessEqual(height,m['height'],name)
        self.assertEqual(self.modes['fullhd']['gfx_modes'].split(',')[0],'1920x1080')
        self.assertNotIn('2560x1600',self.modes['fullhd']['gfx_modes'])

    def test_distribution_icons_are_semantically_distinct_and_native_size(self):
        for mode,m,slug,folder in self.themes():
            icons=folder/'icons'
            hashes={name:(icons/f'{name}.png').read_bytes() for name in ('pardus','linux','gnu','debian','windows','os')}
            self.assertEqual(len(set(hashes.values())),len(hashes))
            icon_size=self.profiles[slug]['layout'][mode]['icon'] if slug in ('pars-motion','pars-motion-secure') else m['icon']
            for name,data in hashes.items():
                self.assertEqual(data[:8],b'\x89PNG\r\n\x1a\n')
                self.assertEqual(self._png_size(icons/f'{name}.png'),(icon_size,icon_size))
    def test_grub_212_native_rows_do_not_overlap(self):
        # GRUB advances by content height + spacing, including neither edge.
        # See gfxmenu/gui_list.c get_num_shown_items and draw_menu.
        for mode,m,slug,folder in self.themes():
            with self.subTest(mode=mode,theme=slug):
                text=(folder/'theme.txt').read_text()
                if slug in ('pars-motion','pars-motion-secure'):
                    layout=self.profiles[slug]['layout'][mode]
                    props=dict(re.findall(r'(?m)^\s*(\w+)\s*=\s*(\d+)\s*$',text))
                    self.assertEqual(int(props['item_height']),layout['item_height'])
                    self.assertEqual(int(props['item_spacing']),layout['spacing'])
                    row_edges=self._png_size(folder/'row_n.png')[1]+self._png_size(folder/'row_s.png')[1]
                    selected_edges=self._png_size(folder/'selected_n.png')[1]+self._png_size(folder/'selected_s.png')[1]
                    self.assertEqual(row_edges,selected_edges)
                    panel=m['height']*layout['height']//100
                    # The panel is now a 9-slice background, not an inset
                    # terminal frame; only row slices and item padding consume
                    # the boot-menu viewport.
                    visible=(panel+layout['spacing']-2*layout['pad']-row_edges)//(layout['item_height']+layout['spacing'])
                    self.assertEqual(visible,3)
                    continue
                props=dict(re.findall(r'(?m)^\s*(\w+)\s*=\s*(\d+)\s*$',text))
                spacing=int(props['item_spacing']); height=int(props['item_height']); pad=int(props['item_padding'])
                edges=[]
                for prefix in ('row','selected'):
                    top=self._png_size(folder/f'{prefix}_n.png')[1]
                    bottom=self._png_size(folder/f'{prefix}_s.png')[1]
                    self.assertGreaterEqual(spacing-top-bottom,6)
                    self.assertLessEqual(height+top+bottom,44 if mode=='standard' else 58)
                    edges.append((top,bottom))
                self.assertEqual(edges[0],edges[1]); self.assertGreaterEqual(height,m['menu_font']+5)
                menu_edges=sum(self._png_size(folder/f'menu_{edge}.png')[1] for edge in ('n','s'))
                panel=m['height']*m['menu_height']//100
                visible=(panel+spacing-2*pad-sum(edges[0])-menu_edges)//(height+spacing)
                self.assertEqual(visible,3)
                if mode=='standard':
                    for fallback in (480,600):
                        self.assertGreaterEqual((fallback*m['menu_height']//100+spacing-2*pad-sum(edges[0])-menu_edges)//(height+spacing),2)
                self.assertLess(m['panel_width'],88)
                self.assertLess(m['menu_height'],44)
                self.assertEqual(m['center']*2+m['panel_width'],100)
                self.assertEqual(m['azure']*2+m['panel_width'],100)
                # Reserve enough text width for a long kernel/recovery entry.
                # The standard font is 16 px so the compact 68% panel still fits.
                available=m['width']*m['panel_width']//100-2*m['menu_edge']-2*pad-2*m['row_edge']-m['icon']-m['icon_gap']-m['scrollbar']-m['scroll_gap']
                self.assertGreaterEqual(available,590 if mode=='standard' else 940)
    def test_all_theme_content_is_horizontally_centered(self):
        for mode,m,slug,folder in self.themes():
            text=(folder/'theme.txt').read_text()
            blocks=re.findall(r'\+ (?:label|boot_menu) \{([^}]+)\}',text)
            if slug in ('pars-motion','pars-motion-secure'):
                layout=self.profiles[slug]['layout'][mode]
                props=dict(re.findall(r'(?m)^\s*(\w+)\s*=\s*(.*?)\s*$',blocks[0]))
                self.assertAlmostEqual(float(props['left'].rstrip('%'))+float(props['width'].rstrip('%'))/2,50,delta=1.2)
                self.assertEqual(float(props['top'].rstrip('%')),round(layout['top']))
                continue
            main=[]
            for body in blocks[:3]:
                props=dict(re.findall(r'(?m)^\s*(\w+)\s*=\s*(.*?)\s*$',body))
                main.append((int(props['left'].rstrip('%')),int(props['width'].rstrip('%'))))
            expected=((100-m['panel_width'])//2,m['panel_width'])
            self.assertEqual(main,[expected]*3)

    def test_reference_menus_are_compact_and_symmetrically_centered(self):
        expected={
            'pars-motion':{'standard':(15,70),'fullhd':(24,52)},
            'pars-motion-secure':{'standard':(13,74),'fullhd':(22,56)},
        }
        for slug,modes in expected.items():
            for mode,(left,width) in modes.items():
                layout=self.profiles[slug]['layout'][mode]
                self.assertEqual((layout['left'],layout['width']),(left,width))
                self.assertEqual(left*2+width,100)
                folder=self.root/self.modes[mode]['folder']/slug
                self.assertTrue((folder/'terminal_n.png').is_file())
                self.assertTrue((folder/'menu_n.png').is_file())

    def test_every_theme_preview_uses_transparent_terminal_colors_and_box(self):
        for slug in self.profiles:
            normal,highlight=g.terminal_colors(slug)
            for mode in self.modes:
                preview=g.preview_text(slug,mode).decode()
                self.assertIn(f'set color_normal={normal}',preview)
                self.assertIn(f'set color_highlight={highlight}',preview)
                wallpaper='terminal-background.png' if slug in ('pars-motion','pars-motion-secure') else 'background.png'
                wallpaper_line=f'background_image "$prefix/themes/{g.slug_path(slug,mode)}/{wallpaper}"'
                self.assertIn(wallpaper_line,preview)
                if slug in ('pars-motion','pars-motion-secure'):
                    self.assertGreater(preview.index(wallpaper_line),preview.index('export theme'))
                else:
                    self.assertLess(preview.index(wallpaper_line),preview.index('set theme='))
                if slug in ('pars-motion','pars-motion-secure'):
                    self.assertIn('terminal-background.png',preview)
                    self.assertIn(f'background_image "$prefix/themes/{g.slug_path(slug,mode)}/background.png"',
                                  g.preview_text(slug,mode,terminal_background=False).decode())
                self.assertIn('insmod gfxmenu',preview)
                self.assertIn('insmod png',preview)
                theme=(self.root/self.modes[mode]['folder']/slug/'theme.txt').read_text()
                self.assertIn('terminal-box: "terminal_*.png"',theme)
                for suffix in ('nw','n','ne','w','c','e','sw','s','se'):
                    self.assertTrue((self.root/self.modes[mode]['folder']/slug/f'terminal_{suffix}.png').is_file())

    def test_azure_terminal_font_and_contrast_are_upgraded(self):
        for mode in self.modes:
            text=(self.root/self.modes[mode]['folder']/'azure-modern'/'theme.txt').read_text()
            self.assertIn(f'Pars V9 Terminal Regular {self.modes[mode]["terminal_font"]}',text)
            self.assertIn('message-color: "#ffffff"',text)
            self.assertIn('message-bg-color: "#071a32"',text)

    def test_native_scrollbar_has_positive_content_width(self):
        for mode,m,slug,folder in self.themes():
            text=(folder/'theme.txt').read_text()
            width=int(re.search(r'scrollbar_width\s*=\s*(\d+)',text)[1])
            sides=sum(self._png_size(folder/f'{prefix}_{side}.png')[0] for prefix in ('scroll_frame','scroll_thumb') for side in ('w','e'))
            self.assertGreater(width,sides)
            expected=self.profiles[slug]['layout'][mode]['scrollbar'] if slug in ('pars-motion','pars-motion-secure') else m['scrollbar']
            self.assertEqual(width,expected)
    def test_explicit_fonts_and_no_bundled_font_binaries(self):
        for _,m,slug,folder in self.themes():
            text=(folder/'theme.txt').read_text()
            if slug in ('pars-motion','pars-motion-secure'):
                names=(f"Pars V6 Menu Regular {m['menu_font']}",f"Pars V9 Terminal Regular {m['terminal_font']}")
            else:
                names=(f"Pars V6 Menu Regular {m['menu_font']}",f"Pars V6 Caption Regular {m['caption_font']}",f"Pars V6 Title Regular {m['title_font']}",f"Pars V9 Terminal Regular {m['terminal_font']}")
            for name in names:self.assertIn(f'"{name}"',text)
            self.assertNotIn(' Bold ',text)
        self.assertFalse(list(self.root.rglob('*.pf2')))
    def test_v4_browser_preview_uses_same_native_images_and_modes(self):
        text=preview_path().read_text()
        profiles=json.loads(text.split('const profiles=',1)[1].split(';\nconst modes=',1)[0])
        modes=json.loads(text.split('const modes=',1)[1].split(';\nconst sample=',1)[0])
        self.assertEqual(modes,self.modes)
        for mode,m,slug,folder in self.themes():
            for name,value in profiles[slug]['variants'][mode]['images'].items():
                self.assertEqual(base64.b64decode(value.split(',',1)[1]),(folder/(name+'.png')).read_bytes())
    def test_qemu_helper_is_host_non_destructive_and_uses_v9(self):
        root=Path(__file__).resolve().parents[1]
        script=(root/'pars-grub-vm-test.sh').read_text()
        self.assertIn('qemu-system-x86_64',script)
        self.assertIn('-no-reboot',script)
        self.assertIn('-nic none',script)
        self.assertIn('-cdrom "$target/test.iso"',script)
        self.assertIn('Pars V9 Terminal Regular',script)
        self.assertIn('first_system_layout',script)
        self.assertIn('terminal_input at_keyboard',script)
        self.assertIn('terminal_input usb_keyboard',script)
        self.assertIn('keymap /boot/grub/keymaps/system.gkb',script)
        self.assertIn('from pars_motion.grub_native import terminal_colors',script)
        self.assertIn('set color_normal=$normal_color',script)
        self.assertIn('set color_highlight=$highlight_color',script)
        self.assertIn('insmod gfxmenu',script)
        self.assertIn('terminal_background=terminal-background.png',script)
        self.assertIn('terminal_theme_lines=$(printf',script)
        self.assertIn('set theme="/boot/grub/themes/%s/theme.txt"',script)
        self.assertIn('background_image "/boot/grub/themes/%s/%s"',script)
        self.assertIn('[[ "$profile" == pars-motion || "$profile" == pars-motion-secure ]]',script)
        self.assertIn('insmod png',script)
        self.assertIn('OVMF_VARS.fd',script)
        self.assertNotRegex(script,r'(?m)^\s*(?:sudo|dd)\b')
        installer=(root/'install.py').read_text()
        self.assertIn("shutil.copy2(root/'pars-grub-vm-test.sh',stage/'pars-grub-vm-test.sh')",installer)

    def test_graphite_palette_is_not_near_black(self):
        p=self.profiles['oled-black']
        self.assertTrue(all(int(c[1:3],16)>=16 and int(c[3:5],16)>=24 for c in p['bg']))
        self.assertGreater(int(p['muted'][1:3],16),160)
