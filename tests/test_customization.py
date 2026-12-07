"""User-local color isolation and SDDM transaction tests against temporary roots."""
import hashlib, json, os, shutil, sys, tempfile, unittest, subprocess
from pathlib import Path
from unittest.mock import patch
from pars_motion.icon_colors import IconColors, KEYS, ColorDefaults, parse_color, folder_color, recommended_colors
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
    def defaults(self, **kw):
        return ColorDefaults(self.root, self.root, qt_highlight='#00BFAE', qt_text='#EEEEEE',
                             config_roots=[], data_roots=[self.root/'data'], **kw)
    def test_active_blue_not_qt_green_on_first_launch(self):
        (self.root/'kdeglobals').write_text('[General]\nAccentColor=30,100,220\n')
        before=(self.root/'kdeglobals').read_bytes()
        defaults=self.defaults()
        for key in ('wifi','bluetooth','sound','clipboard','control','terminal','hover','launcher','settings'):
            self.assertEqual(defaults.effective(key,{}),'#1E64DC')
        self.assertFalse(self.colors.path.exists())
        self.assertEqual((self.root/'kdeglobals').read_bytes(),before)
    def test_custom_accent_override_reset_and_isolation(self):
        (self.root/'kdeglobals').write_text('[General]\nAccentColor=48,95,190\n')
        (self.root/'pars-motionrc').write_text('[Appearance]\nAccentColor=#1234AB\n[Folder]\nPalette=green\n')
        self.colors.save({'wifi':'#AABBCC'})
        defaults=self.defaults();stored=self.colors.read()
        self.assertEqual(defaults.system,'#305FBE');self.assertEqual(defaults.accent,'#1234AB')
        self.assertEqual(defaults.effective('wifi',stored),'#AABBCC')
        self.assertEqual(defaults.effective('bluetooth',stored),'#1234AB')
        self.assertEqual(defaults.effective('wifi',{}),'#1234AB')
        self.assertEqual(defaults.effective('folder',stored),'#A3BE8C')
        self.assertEqual(defaults.effective('clock',stored),'#EEEEEE')
        self.assertEqual(self.colors.read(),stored)
    def test_theme_palette_when_accent_auto_or_transparent(self):
        (self.root/'kdeglobals').write_text('[General]\nAccentColor=0,0,0,0\n[Colors:Selection]\nBackgroundNormal=20,150,40\n')
        (self.root/'plasmarc').write_text('[Theme]\nname=example\n')
        theme=self.root/'data/plasma/desktoptheme/example/colors';theme.parent.mkdir(parents=True)
        theme.write_text('[Colors:Selection]\nBackgroundNormal=12,78,220\n[Colors:Window]\nForegroundNormal=230,231,232\n')
        defaults=self.defaults()
        self.assertEqual(defaults.accent,'#0C4EDC');self.assertEqual(defaults.text,'#E6E7E8')
        theme.unlink();self.assertEqual(self.defaults().accent,'#149628')
    def test_reopen_refresh_reflects_external_change(self):
        path=self.root/'pars-motionrc'
        path.write_text('[Appearance]\nAccentColor=#0055CC\n');self.assertEqual(self.defaults().automatic('wifi'),'#0055CC')
        path.write_text('[Appearance]\nAccentColor=#AABBCC\n');self.assertEqual(self.defaults().automatic('wifi'),'#AABBCC')
    def test_unavailable_color_is_not_claimed_as_active(self):
        defaults=self.defaults()
        self.assertEqual(defaults.accent,'#00BFAE')
        self.assertFalse(defaults.automatic_known('wifi'))
        self.assertFalse(defaults.automatic_known('clock'))
        self.assertEqual(defaults.effective('wifi',{'wifi':'#0044AA'}),'#0044AA')
        self.assertFalse(self.colors.path.exists())
    def test_parse_color_and_original_palette(self):
        for val,expected in [(' #12aB34 ','#12AB34'),('0, 10, 255','#000AFF'),('1,2,3,255','#010203'),('1,2,3,0',None),('256,0,0',None),('auto',None)]:
            self.assertEqual(parse_color(val),expected)
        for key,color in patches.PALETTES.items():
            if color:self.assertEqual(folder_color('#FF0000',key),color)
        self.assertEqual(folder_color('#2266DD'),'#38A9DB');self.assertEqual(folder_color('#8899AA'),'#81A1C1')
        self.assertEqual(folder_color('#AAAAAA'),'#9CA3AF')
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
    def test_control_palette_isolation_and_independent_save(self):
        for name,value in patches.PALETTES.items():
            self.assertEqual(recommended_colors('control')[name],value)
        self.assertEqual(recommended_colors('control')['pars_gold'],'#D0AD72')
        self.assertEqual(recommended_colors('control')['violet'],'#A78BFA')
        self.assertNotIn('pars_gold',recommended_colors('wifi'))
        initial={'wifi':'#112233','folder':'#445566'}
        self.colors.save(initial,{})
        saved=self.colors.save_one('control','#AB12CD',initial)
        self.assertEqual(saved,{**initial,'control':'#AB12CD'})
        with self.assertRaises(ValueError):self.colors.save_one('control',None,initial)
        self.assertEqual(self.colors.save_one('control',None,saved),initial)
        for lang in i18n.LANGUAGES:
            for key in ('control_color','control_color_apply','palette_pars_gold','palette_violet'):
                self.assertTrue(i18n.message(lang,key))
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
            for key in ('colors_page','colors_intro','colors_scope','colors_recommended','colors_reset_one','colors_choice_hint','sddm_page','sddm_safety','sddm_installed','sddm_not_installed','colors_auto','sddm_preview_note','sddm_lockscreen_sync'):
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

    def test_versioned_file_upgrade_and_rollback(self):
        import copy
        import update
        sdm.install(self.root)
        slug='pars-glass'; directory=self.breeze.parent/slug
        accepted=copy.deepcopy(sdm.manifest())
        old={rel:('fixture old '+rel).encode() for rel in ('Main.qml','metadata.desktop','preview.jpg')}
        for rel,data in old.items():
            (directory/rel).write_bytes(data)
            accepted[slug]['previous_files'][rel]=hashlib.sha256(data).hexdigest()
        before=self.conf.read_bytes();pure=(self.breeze.parent/'pars-flow-pure/Main.qml').read_bytes()
        with patch.object(sdm,'manifest',return_value=accepted),patch.object(update,'manifest',return_value=accepted):
            sdm.install(self.root);self.assertTrue(self.manager.installed(slug))
            for rel,data in old.items():self.assertEqual((directory/(rel+update.SUFFIX)).read_bytes(),data)
            self.assertEqual(update.change(self.root,True),3)
            for rel,data in old.items():self.assertEqual((directory/rel).read_bytes(),data)
            sdm.install(self.root);self.assertTrue(self.manager.installed(slug))
        self.assertEqual(self.conf.read_bytes(),before)
        self.assertEqual((self.breeze.parent/'pars-flow-pure/Main.qml').read_bytes(),pure)
        self.assertTrue(self.manager.installed('pars-flow-pure-slim'))

    def test_known_old_theme_gains_only_approved_vector_assets(self):
        import copy
        import update
        sdm.install(self.root)
        slug='pars-glass';directory=self.breeze.parent/slug
        approved=copy.deepcopy(sdm.manifest())
        old=b'known previous QML fixture'
        digest=hashlib.sha256(old).hexdigest()
        approved[slug]['accepted_sha256'].append(digest)
        approved[slug]['previous_files']['Main.qml']=digest
        added=list(approved[slug]['added_files'])
        for rel in added:(directory/rel).unlink()
        (directory/'Main.qml').write_bytes(old)
        before=self.conf.read_bytes()
        with patch.object(sdm,'manifest',return_value=approved),patch.object(update,'manifest',return_value=approved):
            write=sdm.atomic_write
            def fail_main(path,data,mode):
                if path==directory/'Main.qml' and data!=old:raise OSError('fixture write failed')
                return write(path,data,mode)
            with patch.object(sdm,'atomic_write',side_effect=fail_main):
                with self.assertRaises(OSError):sdm.install(self.root)
            self.assertTrue(all(not (directory/rel).exists() for rel in added))
            self.assertEqual((directory/'Main.qml').read_bytes(),old)
            sdm.install(self.root);self.assertTrue(self.manager.installed(slug))
            self.assertEqual(update.change(self.root,True),1)
            self.assertEqual((directory/'Main.qml').read_bytes(),old)
            sdm.install(self.root);self.assertTrue(self.manager.installed(slug))
        self.assertEqual(self.conf.read_bytes(),before)

    def test_missing_vector_in_current_theme_is_not_silently_repaired(self):
        sdm.install(self.root);path=self.breeze.parent/'pars-flow/assets/power.svg';path.unlink()
        before=self.conf.read_bytes()
        with self.assertRaises(RuntimeError):sdm.install(self.root)
        self.assertFalse(path.exists());self.assertEqual(self.conf.read_bytes(),before)

    def test_all_managed_files_required_for_ready(self):
        sdm.install(self.root);p=self.breeze.parent/'pars-flow/preview.jpg';p.write_bytes(b'external')
        self.assertFalse(self.manager.installed('pars-flow'))
        with self.assertRaises(RuntimeError):sdm.install(self.root)
        self.assertEqual(p.read_bytes(),b'external')
