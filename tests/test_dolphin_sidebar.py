"""Profile, launch isolation, filesystem and native renderer contract tests.
No Dolphin, Qt or Plasma process is started by these core tests.
"""
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from pars_motion import dolphin_sidebar as sidebar
from pars_motion.__main__ import parser, main
from pars_motion.engine import Engine, MotionError
from pars_motion import control_glass


class SidebarMaterialTests(unittest.TestCase):
    def test_six_approved_profiles_and_independent_accents(self):
        self.assertEqual([t.name for t in sidebar.THEMES.values()], [
            'Apple Light Pastel','Apple Dark Graphite','Fluent Light Acrylic',
            'Fluent Dark Acrylic','Apple Aqua Colorful','Hybrid Modern Glass'])
        self.assertEqual(len(sidebar.ACCENTS),17)
        self.assertEqual(len({sidebar.stylesheet(k) for k in sidebar.THEMES}),6)
        self.assertEqual(sidebar.stylesheet('system'),'')

    def test_all_styles_are_native_places_only(self):
        for profile in sidebar.THEMES:
            for accent in sidebar.ACCENTS:
                css=sidebar.stylesheet(profile,accent)
                selectors=re.findall(r'^([^\n{}]+)\s*\{',css,re.M)
                self.assertEqual([s.strip() for s in selectors], ['PlacesPanel','PlacesPanel::item:selected','PlacesPanel::item:hover:!selected'])
                self.assertNotRegex(css,r'url\(|@import|qproperty-|QMainWindow|QToolBar|QListView')
                self.assertIn('border-radius:',css)
                self.assertIn('selection-background-color:',css)
                self.assertIn('margin: 5px',css)
                self.assertEqual(css.count('{'),css.count('}'))

    def test_contrast_for_all_accents_and_gradient_segments(self):
        # Check both extreme backdrops, each gradient segment and the opaque
        # selection color for every accent. This is numerical, not a render test.
        for name,theme in sidebar.THEMES.items():
            for a,b in zip(theme.stops,theme.stops[1:]):
                for j in range(101):
                    color=sidebar.mix(a,b,j/100)
                    for backdrop in ('#000000','#FFFFFF'):
                        visible=sidebar.mix(backdrop,color,theme.opacity/255)
                        self.assertGreaterEqual(sidebar.contrast(theme.text,visible),4.5,(name,visible))
            for accent in sidebar.ACCENTS:
                color=sidebar.selection_color(theme,accent)
                self.assertGreaterEqual(sidebar.contrast(theme.text,color),4.5,(name,accent))

    def test_reject_unknown_values(self):
        for name,accent in [('bogus','theme'),('apple-light','x;url(file:///tmp/x)')]:
            with self.assertRaises(sidebar.SidebarError):sidebar.stylesheet(name,accent)


class SidebarControllerTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name);self.config=self.root/'config';self.config.mkdir()
        self.c=sidebar.SidebarController(self.config)
        self.binary=self.root/'dolphin';self.binary.write_text('#!/bin/sh\n');self.binary.chmod(0o755)
        self.global_files={name:self.config/name for name in ('kdeglobals','dolphinrc','user-places.xbel','kwinrc')}
        for name,p in self.global_files.items():p.write_text('unchanged '+name)

    def test_default_and_status_are_read_only(self):
        self.assertEqual(self.c.load(),sidebar.Preference())
        self.assertFalse(self.c.status()['enabled']);self.assertFalse(self.c.status()['live_verified'])
        self.assertFalse(self.c.root.exists())

    def test_all_profile_switches_and_off_are_isolated(self):
        snapshot={p:p.read_bytes() for p in self.global_files.values()}
        for profile in sidebar.THEMES:
            self.c.save(profile,'apple-teal')
            self.assertEqual(sidebar.SidebarController(self.config).load(),sidebar.Preference(profile,'apple-teal'))
        self.c.save('system');self.assertFalse(self.c.status()['enabled']);self.assertEqual(self.c.load().accent,'apple-teal')
        self.assertEqual({p:p.read_bytes() for p in snapshot},snapshot)
        self.assertEqual(set(self.c.root.iterdir()),{self.c.preference})

    def test_corrupt_preferences_refuse_overwrite(self):
        self.c.save('apple-aqua');self.c.preference.write_text('{malformed')
        with self.assertRaises(sidebar.SidebarError):self.c.save('apple-light')
        self.assertEqual(self.c.preference.read_text(),'{malformed')
        for payload in ({'schema':2,'profile':'system','accent':'theme'}, {'schema':1,'profile':'../x','accent':'theme'}, {'schema':1,'profile':[],'accent':'theme'}):
            self.c.preference.write_text(json.dumps(payload))
            with self.assertRaises(sidebar.SidebarError):self.c.load()

    def test_linked_preferences_and_directories_refused(self):
        self.c.root.mkdir(); external=self.root/'external';external.write_text('foreign')
        self.c.preference.symlink_to(external)
        with self.assertRaises((sidebar.SidebarError,OSError)):self.c.save('apple-light')
        self.assertEqual(external.read_text(),'foreign');self.c.preference.unlink()
        self.c.root.rmdir(); self.c.root.symlink_to(self.root,target_is_directory=True)
        with self.assertRaises(sidebar.SidebarError):self.c.save('apple-light')

    def test_hardlinked_and_oversized_preferences_refused(self):
        self.c.save('apple-aqua');backup=self.root/'hard';os.link(self.c.preference,backup)
        with self.assertRaises(sidebar.SidebarError):self.c.save('fluent-dark')
        backup.unlink(); self.c.preference.write_bytes(b'x'*16385)
        with self.assertRaises(sidebar.SidebarError):self.c.load()

    def test_atomic_failure_keeps_previous_preference(self):
        self.c.save('apple-aqua');before=self.c.preference.read_bytes()
        with patch('pars_motion.dolphin_sidebar.os.replace',side_effect=OSError('write failure')):
            with self.assertRaises(OSError):self.c.save('fluent-dark')
        self.assertEqual(before,self.c.preference.read_bytes())
        self.assertEqual(list(self.c.root.iterdir()),[self.c.preference])

    def launch_args(self,urls=(),version='25.04.3'):
        with patch('pars_motion.dolphin_sidebar.os.geteuid',return_value=1000),patch('pars_motion.dolphin_sidebar.shutil.which',return_value=str(self.binary)),patch.object(sidebar.SidebarController,'dolphin_version',return_value=version):
            return self.c.launch_args(urls)

    def test_real_binary_argv_and_style_cache(self):
        self.c.save('hybrid-glass','apple-purple');urls=['/tmp/space and \u00f6','smb://example.invalid/share']
        cmd=self.launch_args(urls)
        self.assertEqual(cmd[:2],[str(self.binary),'-stylesheet']);self.assertEqual(cmd[3:],['--new-window','--',*urls])
        css=Path(cmd[2]);self.assertEqual(css.read_text(),sidebar.stylesheet('hybrid-glass','apple-purple'))
        stamp=css.stat().st_mtime_ns;self.assertEqual(self.launch_args(urls),cmd);self.assertEqual(css.stat().st_mtime_ns,stamp)
        self.c.save('fluent-light');other=Path(self.launch_args()[2]);self.assertNotEqual(css,other)
        self.assertEqual(css.read_text(),sidebar.stylesheet('hybrid-glass','apple-purple'))

    def test_off_preserves_stock_cli_behavior(self):
        self.c.save('apple-aqua');self.launch_args();self.c.save('system')
        self.assertEqual(self.launch_args(['/tmp/file']),[str(self.binary),'--','/tmp/file'])
        self.assertEqual(self.launch_args(),[str(self.binary)])

    def test_foreign_css_not_overwritten_and_unknown_version_rejected(self):
        self.c.save('apple-light')
        with self.assertRaisesRegex(sidebar.SidebarError,'not source-verified'):self.launch_args(version='23.08.0')
        self.assertFalse((self.c.root/'styles').exists())
        file=Path(self.launch_args()[2]);file.write_text('foreign')
        with self.assertRaisesRegex(sidebar.SidebarError,'modified'):self.launch_args()
        self.assertEqual(file.read_text(),'foreign')

    def test_invalid_url_and_missing_binary_rejected(self):
        self.c.save('fluent-dark')
        with self.assertRaises(sidebar.SidebarError):self.launch_args(['-stylesheet'])
        with patch('pars_motion.dolphin_sidebar.os.geteuid',return_value=1000),patch('pars_motion.dolphin_sidebar.shutil.which',return_value=None):
            with self.assertRaisesRegex(sidebar.SidebarError,'not installed'):self.c.launch_args()

    def test_version_probe_no_shell_and_timeout(self):
        with patch('pars_motion.dolphin_sidebar.subprocess.run',return_value=subprocess.CompletedProcess([],0,'dolphin 25.04.3\n','')) as run:
            self.assertEqual(sidebar.SidebarController.dolphin_version(str(self.binary)),'25.04.3')
            self.assertEqual(run.call_args.args[0],[str(self.binary),'--version'])
            self.assertEqual(run.call_args.kwargs['timeout'],8)
            self.assertNotIn('shell',run.call_args.kwargs)
        with patch('pars_motion.dolphin_sidebar.subprocess.run',return_value=subprocess.CompletedProcess([],0,'unknown','')):
            with self.assertRaises(sidebar.SidebarError):sidebar.SidebarController.dolphin_version(str(self.binary))

    def test_cli_and_exec_replace_not_background_service(self):
        args=parser().parse_args(['dolphin-sidebar','set','apple-aqua','--accent','apple-indigo']);self.assertEqual(args.profile,'apple-aqua')
        self.assertEqual(parser().parse_args(['dolphin-sidebar','launch','file:///tmp/a']).urls,['file:///tmp/a'])
        with patch('pars_motion.dolphin_sidebar.SidebarController.launch_args',return_value=[str(self.binary),'--new-window']),patch('pars_motion.dolphin_sidebar.os.execv') as execute:
            self.c.launch();execute.assert_called_once_with(str(self.binary),[str(self.binary),'--new-window'])

    def test_menu_entry_is_separate_and_dbus_activation_disabled(self):
        root=Path(__file__).resolve().parents[1]
        entry=(root/'assets/pars-motion-dolphin-sidebar.desktop').read_text()
        self.assertIn('Exec=pars-motion dolphin-sidebar launch %U',entry)
        self.assertIn('DBusActivatable=false',entry)
        self.assertNotIn('MimeType=',entry)
        self.assertIn('pars-motion-dolphin-sidebar.desktop',(root/'install.py').read_text())
        self.assertIn('pars-motion-dolphin-sidebar.desktop',(root/'uninstall.py').read_text())
        self.assertIn('pars-motion-dolphin-sidebar.desktop',(root/'build-deb.sh').read_text())


class RoundedDirectoryFix(unittest.TestCase):
    def test_create_only_owned_v17_module_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);e=Engine(home=root,local=root/'plasmoids',config_dir=root/'config',system=root/'system',state=root/'state')
            key=next(k for k in control_glass.ROUNDED_KEYS if '/ParsRoundedFrame/' in k)
            target=e.target(key);target.parent.parent.mkdir(parents=True)
            self.assertFalse(target.parent.exists());e.write_target(key,None,None);self.assertFalse(target.parent.exists())
            e.write_target(key,b'fixture',None);self.assertEqual(target.read_bytes(),b'fixture');e.write_target(key,None,None);self.assertFalse(target.exists())
            target.parent.rmdir();target.parent.symlink_to(root,target_is_directory=True)
            with self.assertRaises(MotionError):e.write_target(key,b'fixture',None)
            other=control_glass.KEYS[0];path=e.target(other)
            # An unrelated missing directory is still rejected.
            e2=Engine(home=root,local=root/'other-plasmoids',config_dir=root/'config',system=root/'system',state=root/'state')
            with self.assertRaisesRegex(MotionError,'Target directory missing'):e2.write_target(other,b'fixture',None)
