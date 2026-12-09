"""Isolated transaction tests; native compilation and Plasma hover are separate."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from pars_motion.titlebar import TitlebarManager, TitlebarError, PLUGIN, MISSING, DEFAULTS, validated
from pars_motion.__main__ import parser

class FakeManager(TitlebarManager):
    def __init__(self, home):
        super().__init__(home=home,config_dir=home/'.config',env={'XDG_SESSION_TYPE':'wayland'})
        self.library=MISSING;self.live='org.kde.breeze';self.live_path=True;self.writes=[];self.reloads=[];self.bad_reload=False
        self.build_failure=False;self.dev_version='6.3.4';self.decoration_disabled=False
    def compatible(self):return True
    def plugin_root(self):return self.home/'.local/lib/qt6/plugins'
    def _plugin_path_live(self):return self.live_path
    def _read_key(self,key,default=MISSING):
        return self.library if key=='library' else 'true' if self.decoration_disabled else 'false'
    def _write_library(self,value):self.writes.append(value);self.library=value
    def runtime(self):return self.live
    def _reload(self,expected=None):
        self.reloads.append(expected)
        if self.bad_reload and expected==PLUGIN:raise TitlebarError('Load failed')
        self.live=expected or self.live
    def command(self,*args,timeout=5):
        if args[0]=='dpkg-query':return self.dev_version if args[-1]=='libkdecorations3-dev' else '6.3.4'
        if args[:2]==('cmake','-S'):
            if self.build_failure:raise TitlebarError('Compile failed')
            self.build=Path(args[4]);self.build.mkdir(parents=True)
        elif args[:2]==('cmake','--build'):
            (self.build/(PLUGIN+'.so')).write_bytes(b'\x7fELFtest');(self.build/'parstitlebar-probe').write_text('fake probe')
        elif Path(args[0]).name=='parstitlebar-probe':return 'PARS_TITLEBAR_FACTORY_OK'
        elif args[0]=='ldd':return 'Qt6Core => /test/libQt6Core.so'
        else:raise AssertionError(args)
        return ''

class TitlebarTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.manager=FakeManager(Path(self.tmp.name));p=patch('pars_motion.titlebar.os.geteuid',return_value=1000);p.start();self.addCleanup(p.stop)
    def test_status_readonly_default(self):
        st=self.manager.status();self.assertFalse(st['installed']);self.assertFalse(st['active']);self.assertTrue(st['settings']['only_maximized']);self.assertFalse(self.manager.config.exists())
    def test_invalid_input_no_write(self):
        for kwargs in ({'duration':99},{'delay':4001},{'exceptions':'bad\npattern'},{'only_maximized':'true'}):
            with self.assertRaises(TitlebarError):self.manager.configure(**kwargs)
        self.assertFalse(self.manager.config.exists())
    def test_settings_roundtrip_and_default(self):
        self.manager.configure(duration=320,delay=900,only_maximized=False,exceptions=' *dolphin* ; *konsole* ')
        self.assertEqual(self.manager.preferences(),{'duration':320,'delay':900,'only_maximized':False,'exceptions':'*dolphin*;*konsole*'})
        self.assertEqual(self.manager.writes,[]);self.assertEqual(self.manager.reloads,[])
    def test_install_never_enables(self):
        st=self.manager.install();self.assertTrue(st['installed']);self.assertFalse(st['active']);self.assertEqual(self.manager.writes,[])
        self.assertIn('QT_PLUGIN_PATH',self.manager.envfile.read_text());self.assertFalse(self.manager.record.exists())
    def test_build_failure_leaves_existing_config(self):
        self.manager.build_failure=True
        with self.assertRaises(TitlebarError):self.manager.install()
        self.assertFalse(self.manager.plugin_path().exists());self.assertFalse(self.manager.envfile.exists());self.assertEqual(self.manager.writes,[])
    def test_dev_version_mismatch_never_builds(self):
        self.manager.dev_version='6.3.6'
        with self.assertRaises(TitlebarError):self.manager.install()
        self.assertFalse(self.manager.plugin_path().exists());self.assertEqual(self.manager.writes,[])
    def test_enable_requires_build_and_live_plugin_path(self):
        with self.assertRaises(TitlebarError):self.manager.enable()
        self.manager.install();self.manager.live_path=False
        with self.assertRaises(TitlebarError):self.manager.enable()
        self.assertEqual(self.manager.writes,[])
    def test_protected_proc_with_session_environment_allows_verified_activation(self):
        self.manager.install();self.manager.live_path=None
        with patch.object(self.manager, 'command', return_value='QT_PLUGIN_PATH='+str(self.manager.plugin_root())):
            st=self.manager.status();self.assertEqual(st['plugin_path_verification'],'session-environment-only');self.assertFalse(st['pending_login'])
            self.assertTrue(self.manager.enable()['active'])
    def test_protected_proc_without_path_remains_blocked(self):
        self.manager.install();self.manager.live_path=None
        with patch.object(self.manager, 'command', return_value='QT_PLUGIN_PATH=/unrelated'):
            self.assertTrue(self.manager.status()['pending_login'])
            with self.assertRaises(TitlebarError):self.manager.enable()
        self.assertEqual(self.manager.writes,[])
    def test_enable_disable_restores_absent_key(self):
        self.manager.install();st=self.manager.enable()
        self.assertTrue(st['active']);self.assertEqual(self.manager.library,PLUGIN);self.assertEqual(json.loads(self.manager.record.read_text())['library'],MISSING)
        st=self.manager.disable();self.assertFalse(st['active']);self.assertEqual(self.manager.library,MISSING);self.assertFalse(self.manager.record.exists())
    def test_enable_disable_restores_custom_theme_library(self):
        self.manager.library=self.manager.live='org.kde.kwin.aurorae';self.manager.install();self.manager.enable();self.manager.disable()
        self.assertEqual(self.manager.library,'org.kde.kwin.aurorae');self.assertEqual(self.manager.live,'org.kde.kwin.aurorae')
    def test_failed_activation_rolls_back(self):
        self.manager.install();self.manager.bad_reload=True
        with self.assertRaises(TitlebarError):self.manager.enable()
        self.assertEqual(self.manager.library,MISSING);self.assertFalse(self.manager.record.exists());self.assertEqual(self.manager.reloads,[PLUGIN,'org.kde.breeze'])
    def test_disable_preserves_external_theme(self):
        self.manager.install();self.manager.enable();self.manager.library=self.manager.live='org.kde.kwin.aurorae';self.manager.disable()
        self.assertEqual(self.manager.library,'org.kde.kwin.aurorae');self.assertFalse(self.manager.record.exists());self.assertEqual(self.manager.writes,[PLUGIN])
    def test_drifted_plugin_never_activates(self):
        self.manager.install();self.manager.plugin_path().write_bytes(b'changed')
        self.assertFalse(self.manager.status()['installed'])
        with self.assertRaises(TitlebarError):self.manager.enable()
        self.assertEqual(self.manager.writes,[])
    def test_no_plugin_is_respected(self):
        self.manager.install();self.manager.decoration_disabled=True
        with self.assertRaises(TitlebarError):self.manager.enable()
        self.assertEqual(self.manager.writes,[])
    def test_symlink_refused(self):
        self.manager.config.mkdir();self.manager.settings_path.symlink_to(Path(self.tmp.name)/'external')
        with self.assertRaises(TitlebarError):self.manager.configure()
    def test_cli_defaults_and_options(self):
        a=parser().parse_args(['titlebar','on','--yes','--duration','400','--no-only-maximized','--exceptions=*foo*'])
        self.assertEqual(a.duration,400);self.assertFalse(a.only_maximized);self.assertEqual(a.exceptions,'*foo*')
        self.assertTrue(parser().parse_args(['titlebar','on']).only_maximized)
        self.assertTrue(parser().parse_args(['titlebar','on']).collapse_header)
        self.assertFalse(parser().parse_args(['titlebar','on','--no-collapse-header']).collapse_header)

if __name__=='__main__':unittest.main()
