"""Page-scoped Apply behavior, without Qt or host settings writes."""
import unittest
from unittest.mock import Mock
from pars_motion import ui_model as m

class FooterTests(unittest.TestCase):
    def test_grub_only_selection_enables_footer(self):
        panel={'count':0,'dirty':False}
        self.assertEqual(m.footer_choices(7,panel,grub_changed=True),(1,True,True))
        self.assertEqual(m.footer_choices(1,panel,appearance_changes=2,grub_changed=True),(2,True,True))
        self.assertEqual(m.footer_choices(7,panel,grub_changed=True,busy=True),(1,True,False))
    def test_inline_colors_and_glass_are_pending(self):
        self.assertEqual(m.footer_choices(0,{'count':0,'dirty':False},inline_colors=2,glass_changed=True),(3,True,True))
        self.assertEqual(m.footer_choices(0,{'count':0,'dirty':False},inline_colors=2,safe=False),(2,True,True))
        self.assertEqual(m.footer_choices(0,{'count':0,'dirty':False},glass_changed=True,safe=False),(1,True,False))
    def test_setup_only_and_other_page_isolation(self):
        panel={'count':0,'dirty':True}
        self.assertEqual(m.footer_choices(0,panel),(1,True,True))
        self.assertEqual(m.footer_choices(1,panel,inline_colors=2,glass_changed=True),(0,False,False))
        self.assertEqual(m.footer_choices(2,{'count':0,'dirty':False},inline_colors=2,grub_changed=True,glass_changed=True),(0,False,False))
    def test_grub_uses_same_confirmed_action(self):
        w=Mock();w.theme_dirty.return_value=False;w.grub_dirty.return_value=True
        m.apply_grub_footer(w);w.apply_appearance.assert_not_called();w.grub_action.assert_called_once_with('activate')
    def test_desktop_failure_does_not_apply_grub(self):
        w=Mock();w.theme_dirty.return_value=True;w.grub_dirty.return_value=True;w.apply_appearance.return_value=False
        m.apply_appearance_footer(w);w.apply_appearance.assert_called_once();w.grub_action.assert_not_called()
    def test_desktop_success_then_grub(self):
        w=Mock();w.theme_dirty.return_value=True;w.grub_dirty.return_value=True;w.apply_appearance.return_value=True
        m.apply_appearance_footer(w)
        self.assertEqual([x[0] for x in w.method_calls],['theme_dirty','apply_appearance']);w.grub_action.assert_not_called()
    def test_inline_only_or_panel_followup(self):
        w=Mock();w.draft.return_value={'dirty':False};m.apply_effects_footer(w);w.apply_inline_effects.assert_called_once();w.apply.assert_not_called()
        w=Mock();w.draft.return_value={'dirty':True};w.process=None;m.apply_effects_footer(w);self.assertFalse(w._footer_effect_followup);w.apply_inline_effects.assert_not_called()
        w=Mock();w.draft.return_value={'dirty':True};w.process=object();m.apply_effects_footer(w);self.assertTrue(w._footer_effect_followup);w.apply_inline_effects.assert_not_called()
