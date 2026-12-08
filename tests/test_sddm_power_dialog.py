"""Theme-specific SDDM power confirmation design and action mapping."""
import hashlib
import json
import re
import unittest
from pars_motion.sddm import BUNDLE, THEMES


class SddmPowerDialogTests(unittest.TestCase):
    def test_each_theme_uses_its_own_power_palette(self):
        tops = set()
        for slug in THEMES:
            with self.subTest(theme=slug):
                text = (BUNDLE / "themes" / slug / "Main.qml").read_text()
                color_tokens = (
                    "powerDialogTop", "powerDialogBottom", "powerDialogBorder",
                    "powerCancelTop", "powerCancelBottom", "powerDivider",
                    "powerIconBackground", "powerScrim",
                )
                int_tokens = ("powerDialogRadius", "powerButtonRadius", "powerIconRadius", "powerAccentHeight")
                for token in color_tokens:
                    self.assertIn(f"readonly property color {token}", text)
                for token in int_tokens:
                    self.assertIn(f"readonly property int {token}", text)
                match = re.search(r'powerDialogTop: "([^"]+)"', text)
                self.assertIsNotNone(match)
                tops.add(match.group(1))
                self.assertIn("color: root.powerScrim", text)
                self.assertIn("gradient: Gradient", text)
                self.assertIn("radius: root.powerDialogRadius", text)
                self.assertNotIn('color: "#102c35"; border.color: root.accent', text)
        self.assertEqual(len(tops), len(THEMES), "Each SDDM theme must have its own dialog surface palette")

    def test_power_dialog_maps_each_action_to_its_theme_svg(self):
        for slug in THEMES:
            with self.subTest(theme=slug):
                folder = BUNDLE / "themes" / slug
                text = (folder / "Main.qml").read_text()
                self.assertIn('id: powerActionIcon', text)
                self.assertIn('root.pendingPower === "shutdown" ? "assets/power.svg"', text)
                self.assertIn('root.pendingPower === "restart" ? "assets/reboot.svg"', text)
                self.assertIn('"assets/sleep.svg"', text)
                for asset in ("power.svg", "reboot.svg", "sleep.svg"):
                    self.assertTrue((folder / "assets" / asset).is_file())
                self.assertIn('onClicked: root.doPower()', text)
                self.assertIn('onClicked: { root.pendingPower = ""; confirmOverlay.visible = false; password.forceActiveFocus() }', text)

    def test_bundle_manifest_and_payload_cover_all_updated_qml(self):
        manifest = json.loads((BUNDLE / "manifest.json").read_text())
        payload = json.loads((BUNDLE / "payload.json").read_text())
        self.assertEqual(manifest["version"], "1.0.11")
        for slug in THEMES:
            main = BUNDLE / "themes" / slug / "Main.qml"
            digest = hashlib.sha256(main.read_bytes()).hexdigest()
            self.assertEqual(digest, manifest["themes"][slug]["new_sha256"])
            self.assertEqual(digest, payload[f"themes/{slug}/Main.qml"])
            self.assertIn(manifest["themes"][slug]["previous_files"]["Main.qml"], manifest["themes"][slug]["accepted_sha256"])
