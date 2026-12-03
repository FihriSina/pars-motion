"""User-facing state logic and terminal completion protocol, no Qt needed."""
from pathlib import Path
import json
import tempfile
import unittest
from pars_motion import patches, ui_model
from pars_motion.gui_runner import execute


class SelectionTests(unittest.TestCase):
    def setUp(self):
        self.info={'available':dict.fromkeys(patches.FEATURES,True),'features':[],'managed':False}
    def test_every_feature_has_a_description_and_category(self):
        self.assertEqual(set(ui_model.FEATURES),set(patches.FEATURES))
        keys=[k for group in ui_model.GROUPS.values() for k in group]
        self.assertCountEqual(keys,patches.FEATURES)
        for entry in ui_model.FEATURES.values():self.assertEqual(len(entry),4);self.assertTrue(all(entry))
    def test_first_launch_is_selection_not_installation(self):
        selected=ui_model.initial_selection(self.info)
        self.assertEqual(selected,set(patches.FEATURES))
        self.assertEqual(ui_model.feature_status('folder',self.info,selected),'selected')
    def test_managed_empty_stays_empty(self):
        self.info['managed']=True
        self.assertEqual(ui_model.initial_selection(self.info),set())
    def test_managed_subset_preserved(self):
        self.info.update(managed=True,features=['folder','sound'])
        self.assertEqual(ui_model.initial_selection(self.info),{'folder','sound'})
    def test_states_for_managed_and_pending_changes(self):
        self.info.update(managed=True,features=['folder','sound'])
        chosen={'folder','wifi'}
        self.assertEqual(ui_model.feature_status('folder',self.info,chosen),'installed')
        self.assertEqual(ui_model.feature_status('sound',self.info,chosen),'remove')
        self.assertEqual(ui_model.feature_status('wifi',self.info,chosen),'selected')
        self.assertEqual(ui_model.feature_status('clock',self.info,chosen),'off')
        self.assertEqual(ui_model.changes(self.info,chosen),({'wifi'},{'sound'},{'folder'}))
    def test_legacy_is_not_managed(self):
        self.info['legacy']=['system/'+patches.TASK+'Task.qml']
        self.assertEqual(ui_model.feature_status('folder',self.info,{'folder'}),'legacy_selected')
        self.assertEqual(ui_model.feature_status('settings',self.info,set()),'legacy')
        self.assertEqual(ui_model.feature_status('wifi',self.info,{'wifi'}),'selected')
    def test_gear_only_is_a_pending_preference(self):
        self.info.update(managed=True,features=['settings'],prepared=['settings'],live=True,gear_style='classic',palette='auto')
        draft=ui_model.draft_state(self.info,{'settings'},'auto',False,gear_style='gear')
        self.assertTrue(draft['dirty']);self.assertEqual(draft['count'],1);self.assertTrue(draft['gear_changed']);self.assertTrue(draft['preferences_only']);self.assertFalse(draft['palette_only'])
        self.info['icon_update_available']=True
        draft=ui_model.draft_state(self.info,{'settings'},'auto',False,gear_style='gear')
        self.assertFalse(draft['preferences_only'])
    def test_wave_style_is_a_staged_preference(self):
        self.info.update(managed=True,features=['hover'],prepared=['hover'],live=True,palette='auto')
        draft=ui_model.draft_state(self.info,{'hover'},'auto',False,wave_style='fixed')
        self.assertTrue(draft['dirty']);self.assertTrue(draft['wave_changed']);self.assertTrue(draft['preferences_only']);self.assertFalse(draft['palette_only']);self.assertEqual(draft['count'],1)
        self.info['icon_update_available']=True
        self.assertFalse(ui_model.draft_state(self.info,{'hover'},'auto',False,wave_style='fixed')['preferences_only'])
    def test_launcher_style_is_a_staged_preference(self):
        self.info.update(managed=True,features=['hover'],prepared=['hover','launcher'],live=True,palette='auto',launcher_style='pars-paw')
        draft=ui_model.draft_state(self.info,{'hover'},'auto',False,launcher_style='anadolu-ufku')
        self.assertTrue(draft['dirty']);self.assertTrue(draft['launcher_changed']);self.assertTrue(draft['preferences_only']);self.assertEqual(draft['count'],1)
        self.info['icon_update_available']=True
        self.assertFalse(ui_model.draft_state(self.info,{'hover'},'auto',False,launcher_style='anadolu-ufku')['preferences_only'])

    def test_control_style_is_staged_and_independent(self):
        self.info.update(managed=True,features=['control'],prepared=['control'],live=True,palette='auto')
        self.assertFalse(ui_model.draft_state(self.info,{'control'},'auto',False,control_style='magnet')['dirty'])
        draft=ui_model.draft_state(self.info,{'control'},'auto',False,control_style='signal')
        self.assertTrue(draft['control_changed']);self.assertTrue(draft['preferences_only']);self.assertFalse(draft['launcher_changed']);self.assertFalse(draft['palette_only']);self.assertEqual(draft['count'],1)
        self.info['icon_update_available']=True
        self.assertFalse(ui_model.draft_state(self.info,{'control'},'auto',False,control_style='signal')['preferences_only'])

    def test_terminal_style_staged_independent_of_control(self):
        self.info.update(managed=True,features=['terminal'],prepared=['terminal'],live=True,palette='auto',terminal_style='dock')
        draft=ui_model.draft_state(self.info,{'terminal'},'auto',False,terminal_style='focus')
        self.assertTrue(draft['terminal_changed']);self.assertFalse(draft['control_changed']);self.assertTrue(draft['preferences_only'])
        self.info['icon_update_available']=True
        self.assertFalse(ui_model.draft_state(self.info,{'terminal'},'auto',False,terminal_style='focus')['preferences_only'])

    def test_combined_palette_and_gear(self):
        self.info.update(managed=True,features=[],prepared=[],live=True,gear_style='classic',palette='auto')
        draft=ui_model.draft_state(self.info,set(),'nord',False,gear_style='settings')
        self.assertEqual(draft['count'],2);self.assertTrue(draft['preferences_only'])
    def test_missing_component_not_selected(self):
        self.info['available']['control']=False
        self.assertNotIn('control',ui_model.initial_selection(self.info))
        self.assertEqual(ui_model.feature_status('control',self.info,{'control'}),'unavailable')


class RunnerTests(unittest.TestCase):
    def test_success_and_error_exit_codes(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'result.json'
            for code in (0,1,2,130):
                self.assertEqual(execute(path,['apply'],command=lambda _:code),code)
                self.assertEqual(json.loads(path.read_text()),{'exit_code':code})
    def test_interruption_is_not_success(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'result.json'
            def interrupt(_):raise KeyboardInterrupt()
            self.assertEqual(execute(path,['apply'],command=interrupt),130)
            self.assertEqual(json.loads(path.read_text())['exit_code'],130)

if __name__=='__main__':unittest.main()
