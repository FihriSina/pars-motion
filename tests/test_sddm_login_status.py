"""Static status layout and the 1.0.9 migration contract; Qt mock runs on target."""
import hashlib,json,re,unittest
from pars_motion.sddm import BUNDLE,THEMES

class SddmStatusTests(unittest.TestCase):
    def test_every_theme_has_one_fixed_status_slot_and_stable_action(self):
        for slug in THEMES:
            text=(BUNDLE/'themes'/slug/'Main.qml').read_text()
            self.assertEqual(text.count('id: statusLine'),1)
            self.assertIn('anchors.fill: statusLine; radius: 8',text)
            self.assertIn('visible: root.busy && statusLine.text.length > 0',text)
            self.assertIn('textFormat: Text.PlainText',text)
            self.assertIn('horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter',text)
            self.assertNotIn('text: root.busy ? qsTr("Oturum açılıyor…")',text)
            self.assertIn('sddm.login(username, secret, sessions.currentIndex)',text)
            self.assertIn('password.clear()',text)
    def test_manifest_and_target_mock_updated(self):
        manifest=json.loads((BUNDLE/'manifest.json').read_text())
        self.assertEqual(manifest['version'],'1.0.9')
        for slug in THEMES:
            m=manifest['themes'][slug];self.assertEqual(hashlib.sha256((BUNDLE/'themes'/slug/'Main.qml').read_bytes()).hexdigest(),m['new_sha256'])
        mock=(BUNDLE/'mock-test.qmlpart').read_text()
        self.assertIn('stable status geometry',mock);self.assertIn('stable action geometry',mock)
