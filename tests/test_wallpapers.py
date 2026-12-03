"""No live desktop writes: fixture files and a mocked Plasma scripting API."""
import base64
from dataclasses import replace
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch
from pars_motion.wallpapers import (WallpaperManager, WallpaperError, Settings, STATUS_SCRIPT, IMAGE, SLIDESHOW,
    apply_script, friendly_name, local_path, image_file, sha_file, _dbus, PRESETS)

PNG = base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jK1cAAAAASUVORK5CYII=')

class FakePlasma:
    def __init__(self):
        self.activity='current';self.calls=[]
        self.rows=[{'id':1,'screen':0,'plugin':IMAGE,'image':'file:///outside.png','paths':[],'unchecked':[],'interval':900,'order':0,'fill':2},
                   {'id':2,'screen':1,'plugin':IMAGE,'image':'file:///outside.png','paths':[],'unchecked':[],'interval':900,'order':0,'fill':2}]
        self.fail=False
    def __call__(self, script):
        self.calls.append(script)
        if script==STATUS_SCRIPT:return json.dumps({'activity':self.activity,'screens':self.rows})
        if self.fail:return 'unexpected reply'
        line=script.splitlines()[1]; match=re.fullmatch(r'\s*var activity = (.*?), ids = (.*?), plugin = (.*?), config = (.*);',line)
        activity,ids,plugin,config=[json.loads(x) for x in match.groups()]
        assert activity==self.activity
        for row in self.rows:
            if row['screen'] not in ids:continue
            row['plugin']=plugin
            for k,v in config.items():
                key={'Image':'image','SlidePaths':'paths','SlideInterval':'interval','SlideshowMode':'order','FillMode':'fill','UncheckedSlides':'unchecked'}.get(k)
                if key:row[key]=v
        return f'PARS_WALLPAPER_OK:{len(ids)}'

class WallpaperTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
        self.plasma=FakePlasma();self.m=WallpaperManager(data_dir=self.root/'data',runner=self.plasma)
        self.m.ensure_library();self.paths=[]
        for i,name in enumerate(('Gece İpeği.png','Pastel Ufuk.png','Deniz.png')):
            p=self.m.library/name;p.write_bytes(PNG+bytes([i]));self.paths.append(str(p))
    def test_scan_only_reads_and_never_calls_plasma(self):
        self.assertEqual(len(self.m.scan()),3);self.assertEqual(self.plasma.calls,[])
        (self.m.library/'invalid.jpg').write_bytes(b'no image');(self.m.library/'link.png').symlink_to(self.paths[0]);self.assertEqual(len(self.m.scan()),3)
    def test_nested_import_cleans_names_and_deduplicates(self):
        root=self.root/'downloads';root.mkdir();nested=root/'nested';nested.mkdir()
        a=root/'ChatGPT Image 2026-12-03.png';a.write_bytes(PNG+b'new')
        (nested/'same.png').write_bytes(a.read_bytes());(nested/'unique.png').write_bytes(PNG+b'another')
        added,duplicates,errors=self.m.import_paths([root]);self.assertEqual((len(added),duplicates,errors),(2,1,[]))
        self.assertTrue(a.exists());self.assertTrue(all('chatgpt' not in p.name.lower() for p in added))
        self.assertEqual(self.m.import_paths([root])[:2],([],3))
    def test_known_original_content_has_own_name(self):
        source=self.root/'ChatGPT Image.png';source.write_bytes(PNG+b'name')
        with patch('pars_motion.wallpapers.HASH_NAMES',{sha_file(source):'Sessiz Ufuk'}):
            added,_,_=self.m.import_paths([source]);self.assertEqual(added[0].name,'Sessiz Ufuk.png')
    def test_duplicate_title_does_not_overwrite(self):
        source=self.root/'Deniz.png';source.write_bytes(PNG+b'different')
        added,_,_=self.m.import_paths([source]);self.assertEqual(added[0].name,'Deniz 02.png');self.assertNotEqual(added[0].read_bytes(),Path(self.paths[2]).read_bytes())
    def test_single_current_activity_one_monitor_and_readback(self):
        after=self.m.apply(Settings(single=self.paths[0],screen=1,fill=1))
        self.assertEqual(after['screens'][0]['image'],'file:///outside.png');self.assertEqual(local_path(after['screens'][1]['image']),self.paths[0]);self.assertEqual(after['screens'][1]['fill'],1)
        self.assertEqual(self.m.settings_from_status(after,1).single,self.paths[0]);self.assertEqual(self.m.settings_from_status(after).single,'')
    def test_native_slideshow_selected_subset_links_and_persistence(self):
        values=Settings(mode='slideshow',selected=tuple(self.paths[:2]),interval=73,order=1,fill=2)
        after=self.m.apply(values);p=Path(after['screens'][0]['paths'][0]);links=list(p.iterdir());self.assertEqual(len(links),2);self.assertTrue(all(l.is_symlink() for l in links));self.assertEqual({str(l.resolve()) for l in links},set(self.paths[:2]));self.assertEqual(after['screens'][1]['interval'],73)
        restarted=WallpaperManager(data_dir=self.m.data,runner=self.plasma);current=restarted.settings_from_status(restarted.status());self.assertEqual(set(current.selected),set(values.selected));self.assertEqual(current.interval,73);self.assertEqual(current.order,1)
        self.m.apply(replace(values,selected=tuple(self.paths[1:])));self.assertTrue(p.is_dir());self.assertEqual(len(list(p.iterdir())),2)
    def test_switch_to_single_stops_native_slideshow(self):
        self.m.apply(Settings(mode='slideshow',selected=tuple(self.paths),interval=30));after=self.m.apply(Settings(single=self.paths[2]));self.assertTrue(all(r['plugin']==IMAGE for r in after['screens']))
    def test_preconditions_fail_without_writes(self):
        for values in (Settings(single='/etc/passwd'),Settings(mode='slideshow',selected=(self.paths[0],)),Settings(mode='slideshow',selected=tuple(self.paths),interval=0),Settings(single=self.paths[0],interval=86401),Settings(single=self.paths[0],fill=99)):
            with self.assertRaises(WallpaperError):self.m.apply(values)
        self.assertEqual(self.plasma.calls,[])
    def test_unconfirmed_or_missing_screen_no_success(self):
        with self.assertRaises(WallpaperError):self.m.apply(Settings(single=self.paths[0],screen=8))
        self.plasma.fail=True
        with self.assertRaises(WallpaperError):self.m.apply(Settings(single=self.paths[0]))
    def test_external_slideshow_is_not_misrepresented(self):
        self.plasma.rows[0].update(plugin=SLIDESHOW,paths=['/somewhere'],interval=120,order=2)
        settings=self.m.settings_from_status(self.m.status(),0);self.assertEqual(settings.mode,'slideshow');self.assertEqual(settings.interval,120);self.assertEqual(settings.selected,())
    def test_symlinked_library_rejected(self):
        target=self.root/'other';target.mkdir();other=self.root/'another';other.mkdir();(other/'wallpapers').symlink_to(target)
        with self.assertRaises(WallpaperError):WallpaperManager(data_dir=other).ensure_library()
    def test_js_escaping_and_scope(self):
        script=apply_script('current',[0],IMAGE,{'Image':'file:///tmp/a";throw Error("bad");☃.png','FillMode':2})
        self.assertIn('\\u2603',script);self.assertIn('\\"',script)
        self.assertIn('currentActivity() !== activity',script)
    def test_busctl_json_string_transport(self):
        from subprocess import CompletedProcess
        with patch('pars_motion.wallpapers.shutil.which',return_value='/usr/bin/busctl'),patch('pars_motion.wallpapers.subprocess.run',return_value=CompletedProcess([],0,json.dumps({'type':'s','data':['hello']}),'')) as run:
            self.assertEqual(_dbus('test;script'),'hello');self.assertEqual(run.call_args.args[0][-1],'test;script')
    def test_preset_seconds(self):
        self.assertTrue({30,60,120}.issubset(PRESETS));self.assertTrue(86400 in PRESETS)

if __name__=='__main__':unittest.main()
