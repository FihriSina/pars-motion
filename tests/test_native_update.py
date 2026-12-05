"""Maintenance tests with fake installed plugins; no target machine mutations."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock,patch
from pars_motion.native_update import report,update_existing
from pars_motion.scroll_cursor import CapsuleState,ScrollCursorError
from pars_motion.wind_shift import WindState,STYLES,DEFAULTS,WindController
from pars_motion.cursor_scroll_upgrade import MARKERS
from pars_motion.__main__ import parser
from pars_motion import __version__

class NativeMaintenanceTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.controllers=[]
        for effect in ('parsfastshake','capsulescroll','parswindshift'):
            c=Mock();c.effect=effect;c.plugin_path.return_value=Path(self.tmp.name)/(effect+'.so')
            c.status.return_value=CapsuleState(True,True,True,True,True) if effect!='parswindshift' else WindState(True,True,True,True,True,disk_current=True,runtime_current=True)
            c.dbus.return_value='magnifiedScrollRevision: 2\nmagnifiedAxisEvents: 7\nmagnifiedCapsuleFrames: 32\nwindArtworkRevision: 3\nwindOrganicRevision: 1\norganicWindActive: true\norganicWindUploads: 24\nwindStyleCount: 12\nwindPaintFrames: 18'
            if effect in MARKERS:c.plugin_path().write_bytes(b'\x7fELF'+b':'.join(MARKERS[effect]))
            self.controllers.append(c)
        self.shake,self.capsule,self.wind=self.controllers
        self.wind.settings.return_value=dict(DEFAULTS)
    def test_report_identifies_source_catalog_and_runtime_counters(self):
        data=report(*self.controllers)
        self.assertEqual(data['app_version'],__version__);self.assertEqual(data['wind_styles'],STYLES)
        self.assertEqual(len(data['wind_styles']),12);self.assertTrue(data['cursor']['ready'])
        self.assertEqual(data['cursor']['effects']['parsfastshake']['magnifiedAxisEvents'],'7')
        self.assertEqual(data['wind']['windPaintFrames'],'18');self.assertEqual(data['wind']['windOrganicRevision'],'1');self.assertEqual(data['wind']['organicWindActive'],'true');self.assertEqual(data['wind']['organicWindUploads'],'24');self.assertEqual(data['wind']['settings'],DEFAULTS)
        self.shake.dbus.return_value='magnifiedScrollRevision: 1'
        self.assertFalse(report(*self.controllers)['cursor']['ready'])
    def test_only_existing_effects_updated(self):
        with patch('pars_motion.native_update.upgrade_cursor_scroll') as upgrade:
            self.assertEqual(update_existing(*self.controllers),[]);upgrade.assert_called_once_with(self.shake,self.capsule,require_shake=False);self.wind.install.assert_called_once()
            for c in self.controllers:c.status.return_value=CapsuleState(compatible=True);c.reset_mock()
            upgrade.reset_mock();self.assertEqual(update_existing(*self.controllers),[]);upgrade.assert_not_called();self.wind.install.assert_not_called()
            for c in self.controllers:c.set_loaded.assert_not_called();c.write_startup.assert_not_called()
    def test_errors_do_not_mask_independent_native_updates(self):
        with patch('pars_motion.native_update.upgrade_cursor_scroll',side_effect=ScrollCursorError('build failed')):
            self.assertEqual(update_existing(*self.controllers),['Cursor: build failed']);self.wind.install.assert_called_once()
        self.wind.install.side_effect=ScrollCursorError('wind failed')
        with patch('pars_motion.native_update.upgrade_cursor_scroll') as upgrade:
            self.assertEqual(update_existing(*self.controllers),['Wind Shift: wind failed']);upgrade.assert_called_once()
    def test_live_demo_checks_runtime_before_request(self):
        controller=WindController(home=self.tmp.name,config_dir=Path(self.tmp.name)/'config')
        with patch.object(controller,'status',return_value=WindState(compatible=True,loaded=True,runtime_current=True)),patch.object(controller,'dbus',return_value='started') as dbus:
            self.assertEqual(controller.demo('left'),'started');dbus.assert_called_once_with('debug','parswindshift','preview-left')
        with patch.object(controller,'status',return_value=WindState(compatible=True,loaded=True,runtime_current=False)),patch.object(controller,'dbus') as dbus:
            with self.assertRaises(ScrollCursorError):controller.demo('right')
            dbus.assert_not_called()
        self.assertEqual(parser().parse_args(['wind','demo','--direction','left']).direction,'left')
        self.assertTrue(parser().parse_args(['native-update','--yes']).yes)
