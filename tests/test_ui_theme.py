"""Contrast and interaction-state tests for the shared UI visual system."""
import unittest
from pathlib import Path
from pars_motion.ui_theme import PALETTES, contrast_ratio, palette_for, stylesheet_for


class UiThemeTests(unittest.TestCase):
    def test_text_and_control_contrast_targets(self):
        for name, colors in PALETTES.items():
            with self.subTest(palette=name):
                self.assertGreaterEqual(contrast_ratio(colors['text'], colors['surface']), 4.5)
                self.assertGreaterEqual(contrast_ratio(colors['muted'], colors['surface']), 4.5)
                self.assertGreaterEqual(contrast_ratio(colors['border'], colors['field']), 3.0)
                self.assertGreaterEqual(contrast_ratio(colors['accent'], colors['accent_soft']), 3.0)
                self.assertGreaterEqual(contrast_ratio(colors['accent_ink'], colors['accent']), 4.5)
                self.assertGreaterEqual(contrast_ratio(colors['accent_text'], colors['accent_soft']), 4.5)
                self.assertGreaterEqual(contrast_ratio(colors['danger_ink'], colors['danger']), 4.5)

    def test_palette_is_copied_for_callers(self):
        colors = palette_for(True)
        colors['accent'] = '#000000'
        self.assertNotEqual(PALETTES['dark']['accent'], '#000000')

    def test_stylesheet_has_clear_interaction_states(self):
        for dark in (True, False):
            with self.subTest(dark=dark):
                css = stylesheet_for(dark, Path('/tmp/pars-motion-ui-icons'))
                for selector in (
                    'QComboBox::drop-down', 'QComboBox::down-arrow', 'QToolButton::menu-indicator',
                    'QComboBox:focus', 'QComboBox:hover',
                    'QComboBox#grubModeBox QAbstractItemView::item:selected',
                    'QComboBox#grubModeBox QAbstractItemView::item:selected:hover',
                    'QCheckBox::indicator:checked', 'QRadioButton::indicator:checked',
                    'QPushButton#primary', 'QPushButton#secondary', 'QPushButton#danger',
                    'QPushButton#nav:checked', 'QToolButton#grubTile:checked',
                    'QSlider::handle:horizontal:hover', 'QScrollBar::handle:vertical:hover',
                ):
                    self.assertIn(selector, css)

    def test_grub_resolution_popup_uses_high_contrast_selected_text(self):
        for name, colors in PALETTES.items():
            with self.subTest(palette=name):
                self.assertGreaterEqual(contrast_ratio(colors['accent_ink'], colors['accent']), 4.5)
                self.assertGreaterEqual(contrast_ratio(colors['accent_ink'], colors['accent_hover']), 4.5)
                css = stylesheet_for(name == 'dark', Path('/tmp/pars-motion-ui-icons'))
                self.assertIn('QComboBox#grubModeBox QAbstractItemView::item:selected', css)
                self.assertIn('color: ' + colors['accent_ink'], css)

    def test_all_required_ui_icons_are_packaged(self):
        icon_dir = Path(__file__).resolve().parent.parent / 'assets' / 'ui'
        for name in ('chevron-down-dark.png', 'chevron-down-light.png',
                     'chevron-down-disabled-dark.png', 'chevron-down-disabled-light.png',
                     'chevron-up-dark.png', 'chevron-up-light.png',
                     'chevron-right-dark.png', 'chevron-right-light.png',
                     'check-dark.png', 'check-light.png', 'radio-dot-dark.png', 'radio-dot-light.png'):
            with self.subTest(icon=name):
                self.assertTrue((icon_dir / name).is_file())

    def test_stylesheet_uses_separate_dark_and_light_chevrons(self):
        dark = stylesheet_for(True, Path('/tmp/ui-icons'))
        light = stylesheet_for(False, Path('/tmp/ui-icons'))
        self.assertIn('chevron-down-dark.png', dark)
        self.assertIn('chevron-down-light.png', light)


if __name__ == '__main__':
    unittest.main()
