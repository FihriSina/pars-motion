import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile
import tarfile
import io
from pars_motion.sounds import SoundManager, SoundError, PACKS, COLLECTION

INDEX=b'[Sound Theme]\nName=Example\nDirectories=stereo\nExample=theme-demo\n\n[stereo]\nOutputProfile=stereo\n'
class SoundTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name);self.m=SoundManager(home=self.root, config_dir=self.root/'config',data_dir=self.root/'data',system_dirs=[])
    def fixture(self,name='theme',label='Example'):
        p=self.root/(name+'.zip')
        with zipfile.ZipFile(p,'w') as z:
            z.writestr('index.theme',INDEX.replace(b'Example',label.encode(),1));z.writestr('stereo/dialog-error.oga',b'fake test audio');z.writestr('stereo/desktop-login.oga',b'test login')
        return p
    def test_real_bundled_archives(self):
        for n in (COLLECTION[0],COLLECTION[2],COLLECTION[3]):self.m.import_archive(PACKS/n)
        themes=self.m.scan();self.assertEqual({t.name:len(self.m.events(t)) for t in themes.values()},{'Harmony 2':50,'FreeDawn White +1.25':83,'Modern Minimal UI':44})
        for t in themes.values():self.assertTrue(self.m.resolve(t.id,'theme-demo').is_file())
    def test_duplicate_import_preserves_existing(self):
        p=self.fixture();self.assertEqual(self.m.import_archive(p),[('theme',True)]);self.assertEqual(self.m.import_archive(p),[('theme',False)])
    def test_import_traversal_rejected(self):
        p=self.fixture()
        with zipfile.ZipFile(p,'a') as z:z.writestr('../outside',b'bad')
        with self.assertRaises(SoundError):self.m.import_archive(p)
        self.assertFalse((self.root/'outside').exists());self.assertEqual(self.m.scan(),{})
    def test_tar_symlink_materialized(self):
        p=self.root/'links.tar.gz'
        with tarfile.open(p,'w:gz') as t:
            for n,data in [('index.theme',INDEX),('stereo/dialog-error.oga',b'audio')]:
                m=tarfile.TarInfo(n);m.size=len(data);t.addfile(m,io.BytesIO(data))
            m=tarfile.TarInfo('stereo/dialog-warning.oga');m.type=tarfile.SYMTYPE;m.linkname='dialog-error.oga';t.addfile(m)
        self.m.import_archive(p);path=self.m.resolve('links','dialog-warning');self.assertEqual(path.read_bytes(),b'audio');self.assertFalse(path.is_symlink())
    def test_escape_link_rejected(self):
        p=self.root/'links.tar.gz'
        with tarfile.open(p,'w:gz') as t:
            m=tarfile.TarInfo('index.theme');m.size=len(INDEX);t.addfile(m,io.BytesIO(INDEX))
            m=tarfile.TarInfo('stereo/dialog-warning.oga');m.type=tarfile.SYMTYPE;m.linkname='../../outside';t.addfile(m)
        with self.assertRaises(SoundError):self.m.import_archive(p)
    def test_mix_no_change_to_base(self):
        self.m.import_archive(self.fixture());self.m.import_archive(self.fixture('second','Second'))
        mix=self.m.mix('theme',{'power-plug':('second','dialog-error')})
        self.assertEqual(self.m.resolve(mix,'power-plug').read_bytes(),b'fake test audio');self.assertEqual(self.m.resolve(mix,'desktop-login').read_bytes(),b'test login');self.assertFalse(self.m.resolve('theme','power-plug'));self.assertEqual(self.m.mix_data(mix),('theme',{'power-plug':('second','dialog-error')}));self.assertEqual(self.m.mix('theme',{'power-plug':('second','dialog-error')}),mix)
        self.assertEqual(self.m.mix('theme',{}),'theme')
    def test_invalid_mix_source(self):
        self.m.import_archive(self.fixture())
        with self.assertRaises(SoundError):self.m.mix('theme',{'../bad':('theme','dialog-error')})
        with self.assertRaises(SoundError):self.m.mix('theme',{'power-plug':('missing','dialog-error')})
    def test_collection_missing_and_available(self):
        result,missing,errors=self.m.collection(downloads=self.root);self.assertEqual(len(result),3);self.assertEqual(set(missing),{'Enchanted','Smooth'});self.assertFalse(errors)
        result,missing,errors=self.m.collection(downloads=self.root);self.assertEqual(result,[])
    def test_kde_write_and_rollback_on_failure(self):
        self.m.import_archive(self.fixture());self.m.config_dir.mkdir();cfg=self.m.config_dir/'kdeglobals';cfg.write_text('[Sounds]\nTheme=ocean\nEnable=true\n')
        # Fake KDE's key-specific write API; deliberately fail second write once.
        calls=[]
        def run(args,**kw):
            calls.append(args);key=args[args.index('--key')+1];value=args[-1]
            if len(calls)==2:raise OSError('test failure')
        with patch('pars_motion.sounds.shutil.which',side_effect=lambda n:'/fake/kwriteconfig6' if n=='kwriteconfig6' else None),patch('pars_motion.sounds.subprocess.run',side_effect=run):
            with self.assertRaises(SoundError):self.m.apply('theme',False)
        self.assertEqual([x[-1] for x in calls],['theme','false','ocean','true']);self.assertTrue(all('--notify' in x for x in calls))
