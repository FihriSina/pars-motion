"""Optional offscreen Qt smoke tests; never modify a real Plasma session."""
import importlib.util
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
HAVE_QT=importlib.util.find_spec('PyQt6') is not None
if HAVE_QT:
    os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
    from PyQt6.QtWidgets import QApplication
    from pars_motion.gui import Window
    from pars_motion import patches, i18n
    from pars_motion.scroll_cursor import CapsuleState

@unittest.skipUnless(HAVE_QT,'PyQt6 runtime not installed')
class GuiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.app=QApplication.instance() or QApplication([])
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); root=Path(self.tmp.name)
        class Fake:
            state=root
            home=root
            config_dir=root/'.config'
            def status(self):return {'version':'6.3.6','session':'wayland','available':dict.fromkeys(patches.FEATURES,True),'features':['folder','sound'],'prepared':list(patches.FEATURES),'live':True,'managed':True,'google_available':True,'google':False,'legacy':[],'palette':'nord','undo_available':True}
        class CapsuleFake:
            state=CapsuleState(compatible=True,available=True,installed=True)
            def status(self):return self.state
            def set_loaded(self,value):
                self.state=CapsuleState(True,True,value,self.state.startup if value else False,True);return self.state
            def set_startup(self,value):
                self.state=CapsuleState(True,True,self.state.loaded,value,True);return self.state
        self.w=Window('tr',engine=Fake(),language_path=root/'ui.json',capsule_controller=CapsuleFake(),shake_controller=CapsuleFake());self.w.show();self.app.processEvents()
    def tearDown(self):
        self.w.discard();self.w.close();self.app.processEvents();self.tmp.cleanup()
    def test_capsule_controls(self):
        self.w.tabs.setCurrentIndex(0);self.app.processEvents()
        self.assertTrue(self.w.capsuleToggle.isEnabled());self.assertFalse(self.w.capsuleToggle.isChecked())
        self.w.capsuleToggle.click();self.assertTrue(self.w.capsuleToggle.isChecked());self.assertTrue(self.w.capsuleStartup.isEnabled())
        self.w.capsuleStartup.click();self.assertTrue(self.w.capsuleStartup.isChecked())
        self.w.capsuleToggle.click();self.assertFalse(self.w.capsuleStartup.isChecked());self.assertFalse(self.w.capsuleToggle.isChecked())
        self.assertFalse(self.w.draft()['dirty'])
    def test_shake_and_bulk_controls(self):
        self.w.shakeToggle.click();self.assertTrue(self.w.shakeToggle.isChecked());self.assertFalse(self.w.capsuleToggle.isChecked())
        self.w.shakeStartup.click();self.assertTrue(self.w.shakeStartup.isChecked())
        with patch.object(self.w,'ask',return_value=True),patch.object(self.w,'launch') as launch:
            self.w.selectAll.click();launch.assert_called_once_with(['all-effects','on','--yes'])
        with patch.object(self.w,'ask',return_value=True),patch.object(self.w,'launch') as launch:
            self.w.clearAll.click();launch.assert_called_once_with(['all-effects','off','--yes'])
    def test_icon_update_shortcut_only_when_needed(self):
        self.assertFalse(self.w.iconUpdate.isVisible())
        self.w.info['icon_update_available']=True;self.w.update_controls();self.app.processEvents()
        self.assertTrue(self.w.iconUpdate.isVisible())
        with patch.object(self.w,'ask',return_value=True),patch.object(self.w,'launch') as launch:
            self.w.iconUpdate.click();launch.assert_called_once_with(['refresh-icons','--yes'],preserve_draft=True)
    def test_direct_animation_tab_and_selection(self):
        self.assertEqual(self.w.tabs.count(),3);self.assertEqual(self.w.selected(),{'folder','sound'});self.assertEqual(self.w.tabs.tabText(0),'Efektler')
        self.assertFalse(self.w.applyButton.isEnabled());self.w.checks['wifi'].setChecked(True);self.assertTrue(self.w.applyButton.isEnabled());self.assertEqual(self.w.rows['wifi']['status'].text(),'Etkinleştirilecek')
    def test_preview_and_palette(self):
        for key,row in self.w.rows.items():
            if key in ('wifi','sound'):row['preview'].set_value(20)
            else:row['preview'].play()
            self.app.processEvents();self.assertFalse(row['preview'].grab().isNull())
        self.w.paletteBox.setCurrentIndex(self.w.paletteBox.findData('green'));self.assertEqual(self.w.rows['folder']['preview'].folder_palette,'green')
    def test_gear_selector_preview_and_save(self):
        self.assertEqual(self.w.gearBox.count(),4)
        for style in patches.GEAR_STYLES:
            self.w.gearBox.setCurrentIndex(self.w.gearBox.findData(style))
            preview=self.w.rows['settings']['preview']
            self.assertEqual(preview.gear_style,style)
            if style!='classic':self.assertFalse(preview.gear_pixmap.isNull())
            preview.play();self.app.processEvents();self.assertFalse(preview.grab().isNull())
        self.assertTrue(self.w.draft()['gear_changed']);self.assertTrue(self.w.applyButton.isEnabled());self.assertTrue(self.w.discardButton.isEnabled())
        with patch.object(self.w,'launch') as launch:
            self.w.applyButton.click();launch.assert_called_once_with(['preferences','--gear-style','settings'])
        self.w.discard();self.assertEqual(self.w.gearBox.currentData(),'classic');self.assertFalse(self.w.draft()['dirty'])

    def test_bulk_preserves_staged_artwork(self):
        self.w.gearBox.setCurrentIndex(self.w.gearBox.findData('cogwheel')); self.w.paletteBox.setCurrentIndex(self.w.paletteBox.findData('teal'))
        with patch.object(self.w,'ask',return_value=True),patch.object(self.w,'launch') as launch:
            self.w.selectAll.click();launch.assert_called_once_with(['all-effects','on','--yes','--gear-style','cogwheel','--palette','teal'])
    def test_language_switch_preserves_pending_changes(self):
        self.w.checks['wifi'].setChecked(True);self.w.paletteBox.setCurrentIndex(self.w.paletteBox.findData('teal'));self.w.tabs.setCurrentIndex(1)
        for lang in i18n.LANGUAGES:
            self.w.languageBox.setCurrentIndex(self.w.languageBox.findData(lang));self.app.processEvents()
            self.assertEqual(self.w.tabs.tabText(0),i18n.message(lang,'animations'));self.assertEqual(self.w.selected(),{'folder','sound','wifi'});self.assertEqual(self.w.paletteBox.currentData(),'teal');self.assertEqual(self.w.tabs.currentIndex(),1)
        self.assertEqual(i18n.load_mode(self.w.language_path),'es')
    def test_search_and_clear_selection(self):
        self.w.searchBox.setText('wifi');self.app.processEvents();self.assertTrue(self.w.rows['wifi']['card'].isVisible());self.assertFalse(self.w.rows['folder']['card'].isVisible())
        self.w.searchBox.clear();self.w.set_all(False);self.assertEqual(self.w.selected(),set());self.assertFalse(self.w.arrangeTray.isChecked());self.assertEqual(self.w.rows['folder']['status'].text(),'Kapatılacak')
    def test_palette_only_worker_does_not_install_modules(self):
        self.w.paletteBox.setCurrentIndex(self.w.paletteBox.findData('teal'))
        with patch.object(self.w,'launch') as launch:self.w.apply();launch.assert_called_once_with(['palette','teal','--transaction'])
    def test_discard_restores_active_state(self):
        self.w.set_all(True);self.w.arrangeTray.setChecked(True);self.w.discard();self.assertFalse(self.w.draft()['dirty']);self.assertEqual(self.w.selected(),{'folder','sound'});self.assertFalse(self.w.arrangeTray.isChecked())

if __name__=='__main__':unittest.main()
