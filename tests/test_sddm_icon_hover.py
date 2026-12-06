"""Check that hover bindings affect glyphs, not their surrounding containers."""
import hashlib
import json
import re
import unittest
from pars_motion.sddm import BUNDLE, THEMES

class SddmIconHoverTests(unittest.TestCase):
    def test_all_nine_use_icon_only_highlight(self):
        for slug in THEMES:
            with self.subTest(theme=slug):
                text=(BUNDLE/'themes'/slug/'Main.qml').read_text()
                self.assertIn('return control.enabled && control.hovered ? 1.0 : 0.76',text)
                for control in ('password','reveal','powerButton','control'):
                    self.assertRegex(text,rf'id: {control}\s+hoverEnabled: true')
                for control in ('password','reveal','powerButton','sessions','layouts'):
                    self.assertIn(f'opacity: root.iconOpacity({control})',text)
                for control in ('powerButton','reveal'):
                    self.assertRegex(text,rf'color: "transparent"; border.width: {control}\.visualFocus \? 1 : 0')
                self.assertIn('control.enabled && control.hovered ? Qt.lighter(root.muted, 1.25)',text)
                for control in ('powerButton','reveal','userArrow','slimSessionButton','slimLayoutButton'):
                    self.assertNotRegex(text,rf'background: Rectangle[^\n]*{control}\.hovered')
                if slug.startswith('pars-flow'):
                    self.assertRegex(text,r'text: "→"; color: login.enabled && login.hovered')
                    self.assertNotRegex(text,r'background: Rectangle[^\n]*login\.hovered')
                    self.assertIn('border.width: login.visualFocus ? 2 : 0',text)
                if slug=='pars-flow-pure-slim':
                    for control in ('slimSessionButton','slimLayoutButton'):
                        self.assertIn(f'opacity: root.iconOpacity({control})',text)
                if slug=='pars-fluent':
                    self.assertIn('opacity: root.iconOpacity(userArrow)',text)
                self.assertNotRegex(text,r'\b(?:ShaderEffect|MultiEffect|ColorOverlay|BrightnessContrast)\s*\{')
    def test_versioned_manifest_accepts_previous_release(self):
        manifest=json.loads((BUNDLE/'manifest.json').read_text())
        self.assertEqual(manifest['version'],'1.0.10')
        payload=json.loads((BUNDLE/'payload.json').read_text())
        for slug in THEMES:
            m=manifest['themes'][slug]
            self.assertIn(m['previous_files']['Main.qml'],m['accepted_sha256'])
            self.assertNotEqual(m['new_sha256'],m['previous_files']['Main.qml'])
            self.assertEqual(m['new_sha256'],hashlib.sha256((BUNDLE/'themes'/slug/'Main.qml').read_bytes()).hexdigest())
            self.assertEqual(payload[f'themes/{slug}/Main.qml'],m['new_sha256'])
