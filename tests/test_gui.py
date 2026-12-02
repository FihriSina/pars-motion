"""Optional Qt6 smoke tests; do not access or modify a real Plasma session."""
import importlib.util
import os
from pathlib import Path
import tempfile
import unittest

HAVE_QT=importlib.util.find_spec('PyQt6') is not None
if HAVE_QT:
    os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
    from PyQt6.QtWidgets import QApplication
    from pars_motion.gui import Window
    from pars_motion.preview import MotionPreview
    from pars_motion import patches

@unittest.skipUnless(HAVE_QT,'PyQt6 runtime not installed')
class GuiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.app=QApplication.instance() or QApplication([])
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        class Fake:
            state=Path(self.tmp.name)
            def status(self):return {'version':'6.3.6','session':'wayland','available':dict.fromkeys(patches.FEATURES,True),'features':['folder','sound'],'managed':True,'google_available':True,'google':False,'legacy':[],'palette':'nord','undo_available':True}
        self.w=Window('tr',engine=Fake());self.w.show();self.app.processEvents()
    def tearDown(self):self.w.close();self.app.processEvents();self.tmp.cleanup()
    def test_page_structure_and_selection(self):
        self.assertEqual(self.w.pages.count(),5);self.assertEqual(self.w.selected(),{'folder','sound'})
        self.w.navigate('tray');self.assertEqual(self.w.pages.currentIndex(),self.w.page_ids['tray'])
        self.w.checks['wifi'].setChecked(True);self.assertIn('wifi',self.w.selected())
        self.assertEqual(self.w.rows['wifi']['status'].text(),'Kurulacak')
    def test_preview_and_palette(self):
        for key,row in self.w.rows.items():
            if key in ('wifi','sound'):row['preview'].set_value(20)
            else:row['preview'].play()
            self.app.processEvents();self.assertFalse(row['preview'].grab().isNull())
        self.w.paletteBox.setCurrentIndex(self.w.paletteBox.findData('green'))
        self.assertEqual(self.w.rows['folder']['preview'].folder_palette,'green')
    def test_clear_and_layout_opts(self):
        self.assertFalse(self.w.arrangeTray.isChecked());self.w.set_all(False)
        self.assertEqual(self.w.selected(),set());self.assertEqual(self.w.rows['folder']['status'].text(),'Kaldırılacak')

if __name__=='__main__':unittest.main()
