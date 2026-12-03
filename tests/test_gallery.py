import unittest
from pars_motion import ui_model

class GalleryModelTests(unittest.TestCase):
    def test_responsive_columns(self):
        self.assertEqual(ui_model.gallery_columns(500),(1,1))
        self.assertEqual(ui_model.gallery_columns(759),(1,1))
        self.assertEqual(ui_model.gallery_columns(760),(2,2))
        self.assertEqual(ui_model.gallery_columns(1400),(2,2))
    def test_category_search(self):
        self.assertTrue(ui_model.matches_gallery('apps','all','Dolphin Folder','dolphin folder'))
        self.assertFalse(ui_model.matches_gallery('apps','tray','Dolphin Folder','dolphin'))
        self.assertFalse(ui_model.matches_gallery('apps','apps','Dolphin Folder','Konsole'))
        self.assertTrue(ui_model.matches_gallery('mouse','mouse','Capsule Scroll','CAPSULE'))
    def test_appearance_keeps_unchanged_choices(self):
        current={'icons':'Tela','gtk':'Graphite','accent':'auto'}
        self.assertEqual(ui_model.appearance_changes(current,{'icons':'Tela','gtk':'__keep__','accent':'#00BFAE','cursor':None}),{'accent':'#00BFAE'})
        self.assertEqual(ui_model.appearance_changes(current,current),{})
