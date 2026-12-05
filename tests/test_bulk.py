from pathlib import Path
import tempfile
import unittest
from pars_motion.bulk import all_effects
from pars_motion.scroll_cursor import CapsuleState, ScrollCursorError
from pars_motion.engine import MotionError

class FakeEngine:
    def __init__(self,home):
        self.home=Path(home);self.config_dir=self.home/'.config';self.config_dir.mkdir();self.calls=[]
        self.info={'version':'6.3.6','session':'wayland','features':['folder','clock'],'available':{'folder':True,'wifi':True,'clock':True,'control':False},'prepared':['folder','wifi','clock'],'live':True,'google':True}
    def status(self):return self.info
    def apply_live(self,selected,**kw):self.calls.append((selected,kw));self.info.update(features=list(selected),google=bool(kw['google'] and 'clock' in selected))

class Effect:
    def __init__(self,effect,*,available=True,installed=True,loaded=False,startup=False):self.effect=effect;self.st=CapsuleState(True,available,loaded,startup,installed);self.calls=[];self.reject=False
    def status(self):return self.st
    def install(self):self.calls.append('install');self.st=CapsuleState(True,False,False,False,True)
    def set_loaded(self,enabled):
        self.calls.append(enabled)
        if self.reject:raise ScrollCursorError('Refused')
        self.st=CapsuleState(True,self.st.available,enabled,self.st.startup if enabled else False,True);return self.st
    def set_startup(self,enabled):
        self.st=CapsuleState(True,self.st.available,self.st.loaded,enabled,self.st.installed);return self.st

class BulkTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.engine=FakeEngine(self.tmp.name)
        self.cap=Effect('capsulescroll',loaded=True,startup=True);self.shake=Effect('parsfastshake',loaded=True,startup=True)
    def test_all_enable_reuses_existing_plugins(self):
        self.assertEqual(all_effects(self.engine,True,controllers=[self.cap,self.shake]),[])
        self.assertEqual(self.engine.calls,[({'folder','wifi','clock'},{'google':True,'migrate':False})])
        self.assertEqual(self.cap.calls,[True]);self.assertEqual(self.shake.calls,[True]);self.assertTrue(self.shake.st.startup)
    def test_disable_all_and_restore_clock_choice(self):
        self.assertEqual(all_effects(self.engine,False,controllers=[self.cap,self.shake]),[])
        self.assertEqual(self.engine.calls[0][0],set());self.assertFalse(self.cap.st.startup);self.assertFalse(self.shake.st.loaded)
        self.assertEqual(all_effects(self.engine,True,controllers=[self.cap,self.shake]),[]);self.assertTrue(self.engine.calls[-1][1]['google'])
    def test_missing_effect_installed_not_forced_loaded(self):
        self.cap=Effect('capsulescroll',available=False,installed=False)
        errors=all_effects(self.engine,True,controllers=[self.cap,self.shake])
        self.assertEqual(self.cap.calls,['install']);self.assertIn('log out',errors[0]);self.assertTrue(self.shake.st.loaded)
    def test_failure_reported_and_other_effect_continues(self):
        self.cap.reject=True;self.shake.st=CapsuleState(True,True,False,False,True)
        self.assertEqual(all_effects(self.engine,True,controllers=[self.cap,self.shake]),['capsulescroll: Refused']);self.assertTrue(self.shake.st.loaded)
    def test_update_already_active_icons_and_selected_gear(self):
        self.engine.info['features']=['folder','wifi','clock'];self.engine.info['icon_update_available']=True
        self.assertEqual(all_effects(self.engine,True,controllers=[]),[])
        self.assertEqual(len(self.engine.calls),1)
        self.engine.info['icon_update_available']=False
        self.assertEqual(all_effects(self.engine,True,controllers=[],gear_style='cogwheel',palette='teal'),[])
        self.assertEqual(self.engine.calls[-1][1],{'google':True,'migrate':False,'gear_style':'cogwheel','palette':'teal'})
    def test_bulk_off_does_not_write_pending_artwork(self):
        self.assertEqual(all_effects(self.engine,False,controllers=[],gear_style='gear',palette='teal'),[])
        self.assertEqual(self.engine.calls[0][1],{'google':True,'migrate':False})
    def test_no_mutation_on_unsupported_or_drift(self):
        self.engine.info['drift']=['changed']
        with self.assertRaises(MotionError):all_effects(self.engine,True,controllers=[self.cap,self.shake])
        self.assertEqual(self.engine.calls,[]);self.assertEqual(self.cap.calls,[])

    def test_default_construction_includes_wind_on_and_off(self):
        from unittest.mock import patch
        from pars_motion.bulk import default_controllers
        wind=Effect('parswindshift')
        with patch('pars_motion.bulk.CapsuleController',return_value=self.cap),patch('pars_motion.bulk.FastShakeController',return_value=self.shake),patch('pars_motion.bulk.WindController',return_value=wind):
            self.assertEqual(default_controllers(self.engine,'all'),[self.cap,self.shake,wind])
            self.assertEqual(default_controllers(self.engine,'panel'),[])
            self.assertEqual(default_controllers(self.engine,'desktop'),[wind])
        self.assertEqual(all_effects(self.engine,True,controllers=[self.cap,self.shake,wind]),[])
        self.assertTrue(wind.st.loaded);self.assertTrue(wind.st.startup)
        self.assertEqual(all_effects(self.engine,False,controllers=[self.cap,self.shake,wind]),[])
        self.assertFalse(wind.st.loaded)
    def test_scopes_are_isolated(self):
        wind=Effect('parswindshift')
        self.assertEqual(all_effects(self.engine,True,controllers=[self.cap,self.shake,wind],scope='desktop'),[])
        self.assertEqual(self.engine.calls,[]);self.assertEqual(self.cap.calls,[]);self.assertEqual(self.shake.calls,[]);self.assertTrue(wind.st.loaded);self.assertTrue(wind.st.startup)
        self.assertEqual(all_effects(self.engine,True,controllers=[self.cap,self.shake,wind],scope='panel'),[])
        self.assertEqual(wind.calls,[True]);self.assertEqual(len(self.engine.calls),1)
    def test_wind_upgrade_and_pending_login(self):
        from pars_motion.wind_shift import WindState
        wind=Effect('parswindshift');wind.st=WindState(True,True,True,True,True,update_required=True)
        def upgrade():wind.calls.append('upgrade');wind.st=WindState(True,True,False,True,True,pending_login=True,disk_current=True)
        wind.install=upgrade
        errors=all_effects(self.engine,True,controllers=[self.cap,self.shake,wind])
        self.assertEqual(wind.calls,['upgrade']);self.assertIn('log out',errors[0]);self.assertTrue(wind.st.startup)
    def test_recommended_preserves_color_and_organic_mode(self):
        from pars_motion.bulk import recommended_effects
        from pars_motion.wind_shift import WindController,DEFAULTS
        from unittest.mock import Mock
        wind=WindController(home=self.tmp.name,config_dir=self.engine.config_dir)
        wind.save_settings({**DEFAULTS,'style':'gale','position':3,'color':'#123456','size':'small','intensity':90,'organic':True})
        self.engine.apply_preferences=Mock(return_value='tx')
        recommended_effects(self.engine,wind)
        self.engine.apply_preferences.assert_called_once_with(control_style='magnet',terminal_style='dock')
        self.assertEqual(wind.settings(),{**DEFAULTS,'color':'#123456','organic':True})

    def test_private_audit_records_native_and_panel_without_overwriting(self):
        import json
        self.engine.state=self.engine.home/'state'
        wind=Effect('parswindshift',loaded=False,startup=False)
        self.assertEqual(all_effects(self.engine,True,controllers=[wind]),[])
        files=list((self.engine.state/'bulk-operations').glob('*.json'));self.assertEqual(len(files),1)
        report=json.loads(files[0].read_text());self.assertEqual(report['panel']['before'],['clock','folder']);self.assertTrue(report['panel']['verified'])
        self.assertFalse(report['native']['parswindshift']['before']['loaded']);self.assertTrue(report['native']['parswindshift']['after']['loaded'])
        self.assertEqual(files[0].stat().st_mode&0o777,0o600)
        self.assertEqual(all_effects(self.engine,False,controllers=[wind]),[])
        self.assertEqual(len(list((self.engine.state/'bulk-operations').glob('*.json'))),2)
