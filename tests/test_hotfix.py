"""SDDM release regression tests (no Node.js dependency)."""
import hashlib, json, re, shutil, subprocess, unittest
from pathlib import Path
from unittest.mock import patch
import tempfile
from pars_motion import patches
from pars_motion.sddm import BUNDLE, THEMES
import sys
sys.path.insert(0,str(BUNDLE))
import install_manager as sdm

class SddmHotfixTests(unittest.TestCase):
    def test_known_previous_theme_is_upgraded_and_rollback_is_scoped(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);conf=root/'etc/sddm.conf';conf.parent.mkdir();conf.write_text('[Theme]\nCurrent=pars-anadolu\n[General]\nInputMethod=\n');before=conf.read_bytes()
            sdm.install(root)
            old=b'fixture known 1.0.2';slug='pars-anadolu';p=root/'usr/share/sddm/themes'/slug/'Main.qml';p.write_bytes(old)
            approved=json.loads((BUNDLE/'manifest.json').read_text())['themes'];approved[slug]['accepted_sha256'].append(hashlib.sha256(old).hexdigest())
            with patch.object(sdm,'manifest',return_value=approved):sdm.install(root)
            self.assertEqual(p.read_bytes(),(BUNDLE/'themes'/slug/'Main.qml').read_bytes());self.assertEqual(p.with_name('Main.qml'+sdm.SUFFIX).read_bytes(),old)
            import update
            with patch.object(update,'manifest',return_value=approved):update.change(root,restore=True)
            self.assertEqual(p.read_bytes(),old);self.assertEqual(conf.read_bytes(),before)
            for other in set(THEMES)-{slug}:self.assertEqual((root/'usr/share/sddm/themes'/other/'Main.qml').read_bytes(),(BUNDLE/'themes'/other/'Main.qml').read_bytes())
    def test_all_greeter_themes_have_explicit_pointer_choice(self):
        for slug in THEMES:
            q=(BUNDLE/'themes'/slug/'Main.qml').read_text()
            self.assertIn('id: choiceConfirm',q);self.assertIn('text: qsTr("Seç")',q)
            self.assertIn('onClicked: { choiceList.currentIndex=option.index; root.acceptChoice(option.index) }',q)
            self.assertNotIn('text: "Pars Motion"',q);self.assertNotIn('"PARS MOTION"',q)

    def test_six_theme_collection_migrates_known_recovery_helper_and_keeps_preferences(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); conf=root/'etc/sddm.conf';conf.parent.mkdir();conf.write_text('[Theme]\nCurrent=breeze\n[General]\nInputMethod=\n')
            before=conf.read_bytes(); sdm.install(root)
            themes=root/'usr/share/sddm/themes'
            (themes/'breeze').mkdir();(themes/'breeze/metadata.desktop').write_text('[SddmGreeterTheme]\nName=Breeze\n')
            sdm.activate('pars-anadolu',root)
            original=(themes/'pars-anadolu/Main.qml').read_bytes()
            user_conf=themes/'pars-anadolu/theme.conf.user';user_conf.write_text('[General]\ncustom=1\n')
            helper=root/'usr/share/pars-sddm/restore.py'
            old=helper.read_bytes().replace(b"'pars-minimal', 'pars-fluent', 'pars-flow')",b"'pars-minimal')")
            self.assertEqual(hashlib.sha256(old).hexdigest(),'7d0897b45fb796a2efa46027280ec27e3b2d1b988818d4aedd06a20d6c8efdac')
            helper.write_bytes(old)
            for slug in ('pars-fluent','pars-flow'):shutil.rmtree(themes/slug)
            active_before=conf.read_bytes(); state=root/'var/lib/pars-sddm/previous-theme.json'; saved=state.read_bytes()
            sdm.install(root); sdm.install(root)
            self.assertEqual(conf.read_bytes(),active_before)
            self.assertEqual((themes/'pars-anadolu/Main.qml').read_bytes(),original)
            self.assertEqual(user_conf.read_text(),'[General]\ncustom=1\n')
            self.assertEqual(helper.read_bytes(),(BUNDLE/'manage.py').read_bytes())
            self.assertEqual(state.read_bytes(),saved)
            for slug in ('pars-fluent','pars-flow'):
                sdm.activate(slug,root);self.assertEqual(sdm.effective_theme(root)[0],slug)
                self.assertEqual(state.read_bytes(),saved)
            sdm.restore(root);self.assertEqual(sdm.effective_theme(root)[0],'breeze')
            self.assertEqual(conf.read_bytes(),before)

    def test_unknown_recovery_helper_or_theme_conflict_blocks_collection_install(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);sdm.install(root)
            themes=root/'usr/share/sddm/themes'
            helper=root/'usr/share/pars-sddm/restore.py';helper.write_text('externally edited')
            shutil.rmtree(themes/'pars-flow')
            with self.assertRaisesRegex(RuntimeError,'recovery helper differs'):sdm.install(root)
            self.assertFalse((themes/'pars-flow').exists())
            helper.write_bytes((BUNDLE/'manage.py').read_bytes())
            (themes/'pars-fluent/Main.qml').write_text('externally edited')
            with self.assertRaisesRegex(RuntimeError,'Unknown or old Main.qml'):sdm.install(root)
            self.assertFalse((themes/'pars-flow').exists())

    def test_flow_keeps_native_login_and_hidden_layout_access(self):
        q=(BUNDLE/'themes/pars-flow/Main.qml').read_text()
        self.assertIn('sddm.login(username, secret, sessions.currentIndex)',q)
        self.assertIn('sequence: "Alt+K"',q)
        self.assertIn('visible: false; enabled: !root.busy && root.keyboardAvailable',q)
        self.assertIn('parent: stage; x: 1125; y: 20',q)
        self.assertIn('onClicked: root.submitLogin()',q)
        self.assertIn('confirmOverlay.visible = true',q)
        self.assertNotIn('text: "Pardus"',q)

    def test_collection_assets_and_manifest(self):
        from manage import verify_payload, SLUGS
        self.assertEqual(tuple(THEMES),SLUGS)
        self.assertEqual(len(SLUGS),6)
        self.assertGreater(verify_payload(BUNDLE),100)
        approved=sdm.manifest()
        self.assertEqual(set(approved),set(THEMES))
        for slug in THEMES:
            self.assertEqual(hashlib.sha256((BUNDLE/'themes'/slug/'Main.qml').read_bytes()).hexdigest(),approved[slug]['new_sha256'])
