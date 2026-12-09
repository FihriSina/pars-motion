import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from pars_motion.theme_manager import ThemeManager, ThemeError, STORE_ITEMS, _write_ini


class ThemeDiscoveryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.home = self.root / 'home'
        self.data = self.home / '.local/share'
        self.config = self.home / '.config'
        self.state = self.home / '.local/state'
        for path in (self.home, self.data, self.config, self.state):
            path.mkdir(parents=True, exist_ok=True)
        self.manager = ThemeManager(home=self.home, config_dir=self.config, data_home=self.data, state_dir=self.state)

    def tearDown(self):
        self.tmp.cleanup()

    def _theme(self, root, name, files):
        path = root / name
        path.mkdir(parents=True)
        for rel, content in files.items():
            target = path / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content)
        return path

    def test_scans_user_themes(self):
        icons = self.data / 'icons'
        plasma = self.data / 'plasma/desktoptheme'
        decorations = self.data / 'aurorae/themes'
        gtk = self.home / '.themes'
        self._theme(icons, 'Tela', {'index.theme':'[Icon Theme]\nName=Tela\n', 'cursors/left_ptr':'x'})
        self._theme(plasma, 'UserPlasma', {'metadata.json':'{"KPlugin":{"Name":"User Plasma"}}'})
        self._theme(decorations, 'UserAurorae', {'metadata.desktop':'[Desktop Entry]\nName=User Aurorae\n'})
        self._theme(gtk, 'Graphite-Blue-Light-Compact', {'gtk-3.0/gtk.css':'/* test */'})
        result = self.manager.scan(['Breeze', 'Darkly'])
        self.assertIn('Tela', {x['id'] for x in result['icons']})
        self.assertIn('Tela', {x['id'] for x in result['cursors']})
        self.assertIn('UserPlasma', {x['id'] for x in result['plasma']})
        self.assertIn('UserAurorae', {x['id'] for x in result['decorations']})
        self.assertIn('Graphite-Blue-Light-Compact', {x['id'] for x in result['gtk']})
        self.assertIn('Darkly', result['application'])

    def test_store_links_keep_user_selected_ids(self):
        self.assertEqual(STORE_ITEMS['icons']['id'], '1279924')
        self.assertEqual(STORE_ITEMS['decoration']['id'], '2132516')
        self.assertEqual(STORE_ITEMS['plasma']['id'], '1464321')
        self.assertIn('1346778', STORE_ITEMS['cursor']['url'])

    def test_apply_refuses_uninstalled_theme_without_writing(self):
        with patch.object(self.manager, 'scan', return_value={
            'current': {'icons':'Breeze'}, 'icons': [], 'cursors': [],
            'plasma': [], 'decorations': [], 'gtk': [], 'application': []
        }):
            with self.assertRaises(ThemeError):
                self.manager.apply({'icons':'Tela'})
        self.assertFalse((self.config/'kdeglobals').exists())

    def test_scans_color_schemes(self):
        root = self.data / 'color-schemes'
        root.mkdir(parents=True)
        (root/'Nord.colors').write_text('[General]\nName=Nord\n')
        result = self.manager.scan([])
        self.assertIn('Nord', {x['id'] for x in result['colorscheme']})

    def test_accent_accepts_auto_or_hex(self):
        with patch.object(self.manager, 'scan', return_value={
            'current': {'accent':'auto'}, 'icons': [], 'cursors': [],
            'plasma': [], 'decorations': [], 'gtk': [], 'colorscheme': [], 'application': []
        }), patch.object(self.manager, '_write') as write:
            self.manager.apply({'accent':'#85D1BD'})
            write.assert_any_call('pars-motionrc','Appearance','AccentColor','#85D1BD')

    def test_invalid_accent_is_refused(self):
        with patch.object(self.manager, 'scan', return_value={
            'current': {'accent':'auto'}, 'icons': [], 'cursors': [],
            'plasma': [], 'decorations': [], 'gtk': [], 'colorscheme': [], 'application': []
        }):
            with self.assertRaises(ThemeError):
                self.manager.apply({'accent':'not-a-color'})

    def test_restore_replaces_graphite_created_symlink(self):
        target = self.config / 'gtk-4.0/gtk.css'
        target.parent.mkdir(parents=True)
        outside = self.root / 'graphite.css'
        outside.write_text('graphite')
        target.symlink_to(outside)
        backup = self.manager.state / 'backup-graphite-test'
        backup.mkdir(parents=True)
        (backup/'gtk4css').write_text('original css')
        (backup/'manifest.json').write_text('{"gtk4css":{"existed":true,"path":"'+str(target)+'"}}')
        self.manager.restore_backup(backup)
        self.assertFalse(target.is_symlink())
        self.assertEqual(target.read_text(), 'original css')

    def test_ini_update_preserves_unrelated_settings(self):
        target = self.config / 'gtk-3.0/settings.ini'
        target.parent.mkdir(parents=True)
        target.write_text('[Settings]\ngtk-font-name=Sans 10\ngtk-theme-name=Old\n\n[Other]\nvalue=keep\n')
        _write_ini(target, 'Settings', 'gtk-theme-name', 'Graphite-Blue-Light-Compact')
        text = target.read_text()
        self.assertIn('gtk-font-name=Sans 10', text)
        self.assertIn('gtk-theme-name=Graphite-Blue-Light-Compact', text)
        self.assertIn('[Other]\nvalue=keep', text)

    def test_restore_appearance_backup(self):
        target = self.config / 'kdeglobals'
        target.write_text('[Icons]\nTheme=Breeze\n')
        backup = self.manager.state / 'backup-test'
        backup.mkdir(parents=True)
        (backup/'kdeglobals').write_text('[Icons]\nTheme=Tela\n')
        (backup/'manifest.json').write_text('{"kdeglobals":{"existed":true,"path":"'+str(target)+'"}}')
        self.manager.restore_backup(backup)
        self.assertIn('Theme=Tela', target.read_text())


    def test_task_icons_remain_from_selected_theme_except_active_custom_art(self):
        qml = Path(__file__).parents[1] / 'pars_motion/qml/ParsMotionTask.qml'
        text = qml.read_text()
        self.assertIn('source: art.folder ? "folder" : (art.decoration ||', text)
        self.assertIn('visible: !painting.folderDrawn', text)
        self.assertIn('art.folder && folderLoader.status === Loader.Ready', text)
        self.assertIn('active: art.folder', text)

    def test_all_animation_colors_can_use_custom_accent(self):
        qml = Path(__file__).parents[1] / 'pars_motion/qml/ParsMotionPrefs.qml'
        text = qml.read_text()
        self.assertIn('pars-motionrc --group Appearance --key AccentColor', text)
        self.assertIn('readonly property color accent: customValid ? customAccent : systemAccent', text)

    def test_desktop_icon_is_registered_in_hicolor(self):
        root = Path(__file__).parents[1]
        desktop = (root/'assets/pars-motion.desktop').read_text()
        self.assertIn('Icon=pars-motion', desktop)
        self.assertIn('StartupWMClass=pars-motion', desktop)
        for size in (16,22,24,32,48,64,128,256):
            self.assertTrue((root/f'assets/icons/pars-motion-{size}.png').is_file())

    def test_system_desktop_entry_uses_absolute_launcher(self):
        desktop = (Path(__file__).parents[1]/'assets/pars-motion.desktop').read_text()
        self.assertIn('Exec=/usr/bin/pars-motion gui\n', desktop)
        self.assertNotIn('Exec=pars-motion gui\n', desktop)

    def test_theme_manager_has_no_privileged_commands(self):
        source = (Path(__file__).parents[1]/'pars_motion/theme_manager.py').read_text()
        self.assertNotIn('[\"sudo\"', source)
        self.assertIn('Graphite-gtk-theme.git', source)
        self.assertIn('Tela-icon-theme.git', source)


if __name__ == '__main__':
    unittest.main()
