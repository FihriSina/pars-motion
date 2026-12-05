"""Core tests for local artwork storage and actual QML wiring (no Qt stubs)."""
import json, os, shutil, struct, subprocess, tempfile, unittest, zlib
from pathlib import Path
from unittest.mock import patch
from pars_motion.custom_icons import IconArtwork, KEYS, check_svg
from pars_motion.icon_colors import IconColors
from pars_motion import patches, i18n

def png(color=(255,0,0,255)):
    def chunk(name,data):return struct.pack('>I',len(data))+name+data+struct.pack('>I',zlib.crc32(name+data)&0xffffffff)
    return b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',1,1,8,6,0,0,0))+chunk(b'IDAT',zlib.compress(b'\x00'+bytes(color)))+chunk(b'IEND',b'')

class CustomIconTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)/'Turkish path; percent % : name'
        self.art=IconArtwork(self.root);self.colors=IconColors(self.root)

    def test_all_slots_save_independent_deduplicated_and_reset(self):
        self.colors.save({'folder':'#123456','launcher':'#E30A17'})
        values={}
        for key in KEYS:
            before=dict(values);values=self.art.save_one(key,png(),values)
            self.assertEqual({k:values[k] for k in before},before)
            self.assertEqual(self.art.local(values[key]).read_bytes(),png())
        self.assertEqual(set(values),set(KEYS))
        self.assertEqual(len(list(self.art.root.glob('*.png'))),1)
        self.assertEqual(self.colors.read(),{'folder':'#123456','launcher':'#E30A17'})
        # One separate image affects only the chosen slot.
        values=self.art.save_one('launcher',png((0,1,2,255)),values)
        self.assertEqual(len(set(values.values())),2)
        old=values['folder'];values=self.art.save_one('launcher',None,values)
        self.assertNotIn('launcher',values);self.assertEqual(values['folder'],old)
        self.assertEqual(IconArtwork(self.root).read(),values)

    def test_colors_and_artwork_merge_without_clobbering(self):
        self.colors.save({'wifi':'#0000FF'});prior=self.colors.read()
        v=self.art.save_one('wifi',png(),{})
        self.colors.save_one('wifi','#FFFFFF',prior)
        self.assertEqual(self.art.read(),v)
        self.colors.save({},self.colors.read());self.assertEqual(self.art.read(),v)
        self.art.save_one('wifi',None,v);self.assertEqual(self.colors.read(),{})

    def test_fail_closed_stale_symlink_bad_data_and_missing_image(self):
        with self.assertRaises(ValueError):self.art.save_one('clock',png(),{})
        with self.assertRaises(ValueError):self.art.save_one('folder',b'not image',{})
        self.assertEqual(self.art.read(),{})
        v=self.art.save_one('folder',png(),{});before=self.colors.path.read_bytes()
        with self.assertRaises(ValueError):self.art.save_one('wifi',png(),{})
        with self.assertRaises(ValueError):self.art.save_one('wifi',b'bad',v)
        self.assertEqual(self.colors.path.read_bytes(),before)
        asset=self.art.local(v['folder']);asset.unlink();self.assertIsNone(self.art.local(v['folder']))
        outside=self.root/'outside';outside.write_bytes(png());asset.symlink_to(outside)
        self.assertIsNone(self.art.local(v['folder']))
        with self.assertRaises(ValueError):self.art.save_one('folder',png(),v)
        self.assertEqual(outside.read_bytes(),png())
        asset.unlink();self.art.root.rmdir();self.art.root.symlink_to(self.root)
        with self.assertRaises(ValueError):self.art.save_one('wifi',png(),v)
        self.assertEqual(self.colors.path.read_bytes(),before)

    def test_save_failure_preserves_configuration(self):
        v=self.art.save_one('folder',png(),{});before=self.colors.path.read_bytes()
        with patch.object(self.art.colors,'write_serialized',side_effect=OSError('disk error')):
            with self.assertRaises(OSError):self.art.save_one('folder',png((1,2,3,4)),v)
        self.assertEqual(self.colors.path.read_bytes(),before);self.assertEqual(self.art.read(),v)

    def test_svg_no_external_or_interactive_content(self):
        check_svg(b'<svg xmlns="http://www.w3.org/2000/svg"><defs><linearGradient id="a"/></defs><path fill="url(#a)" d="M0 0L1 1"/></svg>')
        for content in (b'<svg><image href="file:///etc/passwd"/></svg>',b'<svg><use href="https://a.invalid/x.svg#id"/></svg>',b'<svg><script/></svg>',b'<svg><path fill="url(https://a.invalid/a)"/></svg>',b'<!DOCTYPE svg [<!ENTITY x SYSTEM "file:///etc/passwd">]><svg/>',b'<svg xml:base="https://a.invalid/"/>',b'<svg><style>@import "a";</style></svg>',b'<svg><foreignObject/></svg>',b'<svg onload="x"/>'):
            with self.subTest(content=content), self.assertRaises(ValueError):check_svg(content)

    def test_source_parser_matches_python_and_uses_existing_color_read(self):
        v=self.art.save_one('launcher',png(),{});serialized=self.colors.serialized()
        prefs=patches.qml('ParsMotionPrefs.qml').decode()
        self.assertEqual(prefs.count('kreadconfig6 --file pars-motion-colors.rc'),1)
        self.assertNotIn('kreadconfig6 --file pars-motion-artwork',prefs)
        if shutil.which('node'):
            parse='function parseArtwork(serialized) {'+prefs.split('function parseArtwork(serialized) {',1)[1].split('\n    function artworkFor',1)[0]
            data=serialized+';art-wifi:https://a.invalid/x.png;art-clock:'+v['launcher']
            out=subprocess.run(['node','-e',parse+'\nconsole.log(JSON.stringify(parseArtwork('+json.dumps(data)+')));'],text=True,capture_output=True,check=True,timeout=5)
            self.assertEqual(json.loads(out.stdout),v)
        icon=patches.qml('ParsMotionCustomIcon.qml').decode()
        for marker in ('item.status === Image.Ready','active: artworkUrl !== ""','asynchronous: true','cache: true','Image.PreserveAspectFit'):self.assertIn(marker,icon)
        for filename,marker in [('ParsMotionTask.qml','artworkFor("folder")'),('ParsMotionTask.qml','artworkFor("terminal")'),('ParsMotionTask.qml','artworkFor("settings")'),('ParsMotionTray.qml','prefs.artworkFor(featureKey)'),('ParsMotionPanelWave.qml','prefs.artworkFor("launcher")'),('ParsMotionControl.qml','prefs.artworkFor("control")')]:self.assertIn(marker,patches.qml(filename).decode())
        for folder in ('system/'+patches.TASK,'system/'+patches.PANEL,'user/'+patches.CONTROL,*('system/'+name+'/contents/ui/' for name in patches.TRAY.values())):
            self.assertIn(folder+'ParsMotionCustomIcon.qml',patches.allowed_keys())
        for lang in i18n.LANGUAGES:
            for key in ('artwork_title','artwork_choose','artwork_reset','artwork_formats'):self.assertTrue(i18n.message(lang,key))
