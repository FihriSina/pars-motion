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
