"""User-local color isolation and SDDM transaction tests against temporary roots."""
import hashlib, json, os, shutil, sys, tempfile, unittest, subprocess
from pathlib import Path
from unittest.mock import patch
from pars_motion.icon_colors import IconColors, KEYS
from pars_motion.sddm import SddmManager, BUNDLE, THEMES
from pars_motion import patches, i18n
sys.path.insert(0,str(BUNDLE))
try:
    import install_manager as sdm
finally:
    sys.path.pop(0)

class IndependentColorTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name);self.colors=IconColors(self.root)
    def test_each_color_independent_and_reset(self):
        values={k:f'#{i:06X}' for i,k in enumerate(KEYS,1)}
        self.colors.save(values,{})
        for key in KEYS:
            before=self.colors.read(); changed=dict(before);changed[key]='#FF8822'
            self.colors.save(changed,before);self.assertEqual(self.colors.read(),changed)
            changed.pop(key);self.colors.save(changed,self.colors.read());self.assertEqual(self.colors.read(),changed)
            self.colors.save(values,changed)
        self.colors.save({},values);self.assertEqual(self.colors.read(),{})
    def test_preserve_global_accent_and_folder_palette(self):
        globals=self.root/'kdeglobals';pref=self.root/'pars-motionrc'
        globals.write_text('[General]\nAccentColor=22,33,44\n');pref.write_text('[Folder]\nPalette=green\n[Appearance]\nAccentColor=#00BFAE\n')
        before=(globals.read_bytes(),pref.read_bytes());self.colors.save({'wifi':'#ff0000','folder':'#00ff00'});self.colors.save({'wifi':'#ffffff','folder':'#00ff00'})
        self.assertEqual((globals.read_bytes(),pref.read_bytes()),before);self.assertEqual(self.colors.read()['folder'],'#00FF00')
    def test_bad_values_stale_and_symlink(self):
        for d in ({'bad':'#112233'},{'wifi':'red'},{'wifi':'#123456\n'}):
            with self.assertRaises(ValueError):self.colors.save(d)
        self.colors.save({'wifi':'#012345'});before=self.colors.path.read_bytes()
        with self.assertRaises(ValueError):self.colors.save({},expected={})
        self.assertEqual(self.colors.path.read_bytes(),before)
        self.colors.path.unlink();target=self.root/'target';target.write_text('keep');self.colors.path.symlink_to(target)
        with self.assertRaises(ValueError):self.colors.save({})
        self.assertEqual(target.read_text(),'keep')
    def test_qml_color_wiring(self):
        expected={'ParsMotionState.qml':['colorFor("hover",','colorFor("terminal",','colorFor("settings",'],'ParsMotionPrefs.qml':['colorFor("folder",'],'ParsMotionPanelWave.qml':['colorFor("launcher",'],'ParsMotionControl.qml':['colorFor("control",'],'ParsMotionTray.qml':['colorFor(featureKey,']}
        for f,parts in expected.items():
            for part in parts:self.assertIn(part,patches.qml(f).decode())
        self.assertIn('colorFor("clock",',Path(patches.__file__).read_text())
    def test_all_localizations(self):
        for lang in i18n.LANGUAGES:
            for key in ('colors_page','colors_intro','colors_scope','sddm_page','sddm_safety','sddm_installed','sddm_not_installed','colors_auto','sddm_preview_note'):
                self.assertTrue(i18n.message(lang,key))
            self.assertIn('Test',i18n.message(lang,'sddm_apply_confirm',name='Test'))

class SddmIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
        self.conf=self.root/'etc/sddm.conf';self.conf.parent.mkdir();self.conf.write_text('[Theme]\nCurrent=breeze\n[General]\nInputMethod=\n[Autologin]\nRelogin=false\n')
        self.breeze=self.root/'usr/share/sddm/themes/breeze';self.breeze.mkdir(parents=True);(self.breeze/'metadata.desktop').write_text('native')
        self.pam=self.root/'etc/pam.d/sddm';self.pam.parent.mkdir();self.pam.write_text('untouched')
        self.manager=SddmManager(self.root)
    def test_exact_bundle_hashes(self):
        self.assertGreater(sdm.verify_payload(BUNDLE),60)
        expected=json.loads((BUNDLE/'manifest.json').read_text())['themes']
        for slug in THEMES:
            self.assertEqual(hashlib.sha256((BUNDLE/'themes'/slug/'Main.qml').read_bytes()).hexdigest(),expected[slug]['new_sha256'])
    def test_install_is_inactive_and_repeatable(self):
        before=self.conf.read_bytes();sdm.install(self.root);self.assertEqual(self.conf.read_bytes(),before)
        self.assertEqual(self.manager.current()[0],'breeze')
        for slug in THEMES:self.assertTrue(self.manager.installed(slug))
        p=self.breeze.parent/'pars-anadolu/theme.conf.user';p.write_text('[General]\nCustom=1');sdm.install(self.root);self.assertEqual(p.read_text(),'[General]\nCustom=1')
        self.assertEqual(self.pam.read_text(),'untouched')
    def test_switch_all_and_restore(self):
        before=self.conf.read_text();sdm.install(self.root)
        for slug in THEMES:
            sdm.activate(slug,self.root);self.assertEqual(self.manager.current()[0],slug)
            self.assertEqual(self.conf.read_text().replace('Current='+slug,'Current=breeze'),before)
        sdm.restore(self.root);self.assertEqual(self.conf.read_text(),before);self.assertEqual(self.pam.read_text(),'untouched')
    def test_drift_rejected_before_any_changes(self):
        sdm.install(self.root);before=self.conf.read_bytes()
        p=self.breeze.parent/'pars-anadolu/Main.qml';p.write_text('custom content')
        with self.assertRaises(RuntimeError):sdm.install(self.root)
        with self.assertRaises(RuntimeError):sdm.activate('pars-anadolu',self.root)
        self.assertEqual(self.conf.read_bytes(),before);self.assertEqual(p.read_text(),'custom content')
    def test_unknown_theme_and_custom_directory_rejected(self):
        with self.assertRaises(ValueError):sdm.activate('untrusted',self.root)
        self.conf.write_text('[Theme]\nCurrent=breeze\nThemeDir=/other/themes\n')
        with self.assertRaises(RuntimeError):sdm.install(self.root)
        self.assertFalse((self.root/'other').exists())
    def test_install_rollback_on_failure(self):
        original=sdm.shutil.copytree; count=0
        def fail_second(*args,**kwargs):
            nonlocal count
            count+=1
            if count==2:raise OSError('fixture failure')
            return original(*args,**kwargs)
        before=self.conf.read_bytes()
        with patch.object(sdm.shutil,'copytree',fail_second):
            with self.assertRaises(OSError):sdm.install(self.root)
        self.assertEqual(self.conf.read_bytes(),before)
        self.assertFalse(any((self.breeze.parent/s).exists() for s in THEMES))
