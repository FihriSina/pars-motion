"""Mandatory offscreen Qt interaction tests; never modify a real Plasma session."""
import os
import json
import faulthandler
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
from PyQt6.QtWidgets import QApplication, QDialog, QDialogButtonBox, QSlider, QSpinBox, QPushButton, QFileDialog
from PyQt6.QtGui import QColor, QImage
from PyQt6.QtCore import QTimer
from PyQt6.QtTest import QTest
from pars_motion.gui import Window
from pars_motion import patches, i18n
from pars_motion.scroll_cursor import CapsuleState
from pars_motion.fast_shake import SETTINGS

class GuiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.app=QApplication.instance() or QApplication([])
    def setUp(self):
        faulthandler.dump_traceback_later(180, exit=True)
        self.addCleanup(faulthandler.cancel_dump_traceback_later)
        self.tmp=tempfile.TemporaryDirectory(); root=Path(self.tmp.name)
        class Fake:
            state=root
            home=root
            config_dir=root/'.config'
            def status(self):return {'version':'6.3.6','session':'wayland','available':dict.fromkeys(patches.FEATURES,True),'features':['folder','sound'],'prepared':list(patches.FEATURES),'live':True,'managed':True,'google_available':True,'google':False,'legacy':[],'palette':'nord','undo_available':True}
        class CapsuleFake:
            state=CapsuleState(compatible=True,available=True,installed=True)
            def status(self):return self.state
            def settings(self):return {key:spec[0] for key,spec in SETTINGS.items()}
            def trigger_supported(self):return True
            def upgrade_available(self):return False
            def vector_ready(self):return True
            def save_settings(self,values):return values
            def set_loaded(self,value):
                self.state=CapsuleState(True,True,value,self.state.startup if value else False,True);return self.state
            def set_startup(self,value):
                self.state=CapsuleState(True,True,self.state.loaded,value,True);return self.state
        from pars_motion.wind_shift import WindController
        wind=WindController(home=root,config_dir=root/'.config')
        wind.status=CapsuleFake().status
        # Deterministic theme fixtures: never read/write the real desktop theme.
        current={'icons':'Breeze','cursor':'Breeze','plasma':'breeze','decoration':'','application':'Fusion','gtk':'','colorscheme':'BreezeDark','accent':'auto'}
        scan={'current':current,'icons':[{'id':'Tela','name':'Tela','path':''}], 'cursors':[], 'plasma':[], 'decorations':[], 'gtk':[], 'colorscheme':[], 'application':['Fusion']}
        tm=patch('pars_motion.gui.ThemeManager'); mock=tm.start(); self.addCleanup(tm.stop)
        mock.return_value.current.return_value=current; mock.return_value.scan.return_value=scan
        self.w=Window('tr',engine=Fake(),language_path=root/'ui.json',capsule_controller=CapsuleFake(),shake_controller=CapsuleFake(),wind_controller=wind);self.w.show();self.app.processEvents()
    def tearDown(self):
        try:
            self.w.colorPage.discard();self.w.discard();self.w.refresh_themes(preserve=False)
            with patch.object(self.w,"ask",return_value=True):self.assertTrue(self.w.close())
            self.app.processEvents()
        finally:self.tmp.cleanup()
    def test_accessible_ui_theme_styles_controls_and_disclosure_icons(self):
        from PyQt6.QtCore import Qt
        css=self.w.styleSheet()
        self.assertIn('QComboBox::down-arrow',css)
        self.assertIn('QComboBox::drop-down',css)
        self.assertIn('QPushButton#primary',css)
        self.assertIn('QPushButton#danger',css)
        self.assertIn('QCheckBox::indicator:checked',css)
        self.assertFalse(self.w.grubAdvancedToggle.icon().isNull())
        self.assertFalse(self.w.splashAdvancedToggle.icon().isNull())
        self.assertEqual(self.w.grubAdvancedToggle.arrowType(),Qt.ArrowType.NoArrow)
        self.assertEqual(self.w.splashAdvancedToggle.arrowType(),Qt.ArrowType.NoArrow)
        self.assertEqual(self.w.languageBox.cursor().shape(),Qt.CursorShape.PointingHandCursor)
        self.w.grubAdvancedToggle.click();self.app.processEvents()
        self.assertFalse(self.w.grubAdvancedToggle.icon().isNull())

    def test_boot_mascot_picker_updates_preview_and_remembers_selection(self):
        from pars_motion.boot_artwork import MASCOTS
        self.assertEqual([self.w.splashMascotBox.itemData(i) for i in range(self.w.splashMascotBox.count())],list(MASCOTS))
        self.w.splashMascotBox.setCurrentIndex(self.w.splashMascotBox.findData('golden'));self.app.processEvents()
        self.assertEqual(self.w.splash_mascot,'golden')
        self.assertIn('#f9c812',self.w.splashAccentLabel.text())
        self.assertEqual(json.loads(self.w.splash_settings_path.read_text())['mascot'],'golden')

    def test_whale_and_white_moon_boot_mascots_are_selectable_and_persisted(self):
        for choice, expected_glow in (('whale', '#2c90d1'), ('moon-white', '#ffffff')):
            with self.subTest(choice=choice):
                self.w.splashMascotBox.setCurrentIndex(self.w.splashMascotBox.findData(choice))
                self.app.processEvents()
                self.assertEqual(self.w.splash_mascot, choice)
                self.assertEqual(self.w.splashMascotBox.currentData(), choice)
                self.assertIn(expected_glow, self.w.splashAccentLabel.text())
                self.assertEqual(json.loads(self.w.splash_settings_path.read_text())['mascot'], choice)

    def test_galaxy_boot_mascots_are_individually_selectable(self):
        from pars_motion.boot_artwork import MASCOTS
        choices = ('moon-realistic', 'whale-classic', 'whale-moon-clouds',
                   'moon-crater-detail', 'whale-origami-geometric',
                   'whale-origami-blue', 'planet-orange', 'moon-pastel',
                   'whale-origami-minimal', 'planet-golden-orange')
        for choice in choices:
            index = self.w.splashMascotBox.findData(choice)
            self.assertGreaterEqual(index, 0)
            self.assertFalse(self.w.splashMascotBox.itemIcon(index).isNull())
            self.assertTrue(self.w.splashMascotBox.itemText(index))
        choice = 'whale-moon-clouds'
        self.w.splashMascotBox.setCurrentIndex(self.w.splashMascotBox.findData(choice))
        self.app.processEvents()
        self.assertEqual(self.w.splash_mascot, choice)
        self.assertEqual(json.loads(self.w.splash_settings_path.read_text())['mascot'], choice)
        self.assertTrue(self.w.splashAccentLabel.text().startswith('Algılanan parlama rengi'))
        choice = 'planet-golden-orange'
        self.w.splashMascotBox.setCurrentIndex(self.w.splashMascotBox.findData(choice))
        self.app.processEvents()
        self.assertEqual(self.w.splash_mascot, choice)
        self.assertEqual(json.loads(self.w.splash_settings_path.read_text())['mascot'], choice)
        self.assertIn('#f7b039', self.w.splashAccentLabel.text())

    def test_custom_boot_mascot_upload_is_saved_and_selected(self):
        source=Path(self.tmp.name)/'custom-logo.png'
        image=QImage(80,80,QImage.Format.Format_RGBA8888);image.fill(QColor(0,0,0,0))
        for y in range(16,64):
            for x in range(16,64):image.setPixelColor(x,y,QColor(30,190,100,255))
        self.assertTrue(image.save(str(source),'PNG'))
        with patch.object(QFileDialog,'getOpenFileName',return_value=(str(source),'PNG')):self.w.choose_splash_custom_image()
        self.assertEqual(self.w.splash_mascot,'custom')
        self.assertTrue(self.w.splash_custom_image_path.is_file())
        self.assertEqual(self.w.splashMascotBox.currentData(),'custom')
        self.assertIn('custom',self.w.splash_settings_path.read_text())
        self.assertEqual(self.w.load_splash_preferences(),'custom')
        self.assertIn('Algılanan parlama rengi',self.w.splashAccentLabel.text())

    def test_boot_and_grub_advanced_actions_are_collapsed_not_removed(self):
        from pars_motion import grub_native
        with patch.object(grub_native,'configured_selection',return_value=None),patch.object(grub_native,'legacy_selection',return_value=None):
            self.w.refresh_grub_choices(reset=True);self.w.update_controls()
            self.w.navButtons[7].click();self.app.processEvents()
            self.assertTrue(self.w.grubAdvancedPanel.isHidden())
            self.assertFalse(self.w.grubStageButton.isEnabled())
            self.w.grubAdvancedToggle.click();self.assertTrue(self.w.grubAdvancedPanel.isVisible())
            self.assertTrue(self.w.grubStageButton.isVisible())
            self.w.splashAdvancedToggle.click();self.assertTrue(self.w.splashAdvancedPanel.isVisible())
            self.assertEqual(self.w.splashCheck.text(),'Sistem durumunu yenile')
            self.assertTrue(self.w.splashTechnicalLabel.text())

    def test_sound_page_preview_and_individual_assignment(self):
        import zipfile
        from PyQt6.QtCore import Qt
        from pars_motion.sounds import SoundManager
        root=Path(self.tmp.name)
        manager=SoundManager(home=root,config_dir=root/'.config',data_dir=root/'data',system_dirs=[])
        for tid,name in [('sound-a','Theme A'),('sound-b','Theme B')]:
            path=root/(tid+'.zip')
            with zipfile.ZipFile(path,'w') as z:
                z.writestr('index.theme','[Sound Theme]\nName='+name+'\nDirectories=stereo\n[stereo]\nOutputProfile=stereo\n')
                z.writestr('stereo/dialog-error.oga',b'fixture');z.writestr('stereo/message-new-instant.oga',b'fixture')
            manager.import_archive(path)
        page=self.w.soundPage;page.manager=manager;page.reload(reset=True)
        self.w.navButtons[3].click();self.app.processEvents()
        self.assertEqual(self.w.tabs.tabText(3),'Sistem Sesleri')
        self.assertFalse(self.w.reviewButton.isVisible())
        page.base.setCurrentIndex(page.base.findData('sound-a'));self.assertTrue(self.w.applyButton.isEnabled())
        page.source.setCurrentIndex(page.source.findData('sound-b'));page.search.setText('Hata')
        self.assertEqual(page.events.count(),1)
        with patch.object(page,'play') as play:
            page.play_btn.click();play.assert_called_once()
        page.personal.setChecked(True);page.target.setCurrentIndex(page.target.findData('power-plug'));page.assign.click()
        self.assertEqual(page.overrides['power-plug'],('sound-b','dialog-error'))
        with patch.object(manager,'apply') as apply,patch.object(page,'reload'):
            self.w.applyButton.click();self.assertTrue(apply.call_args.args[0].startswith('pars-sonic-custom-'))
        self.w.discardButton.click();self.assertFalse(page.dirty())
    def test_auto_color_shows_active_blue_and_recommendations(self):
        from PyQt6.QtGui import QColor
        root=Path(self.tmp.name)/'.config';root.mkdir(exist_ok=True)
        (root/'kdeglobals').write_text('[General]\nAccentColor=30,100,220\n')
        self.w.navButtons[4].click();page=self.w.colorPage
        for key in ('wifi','bluetooth','sound'):
            box=page.buttons[key]
            self.assertEqual(box.currentData(),'auto')
            self.assertIn('#1E64DC',box.currentText())
            self.assertEqual(page.effective(key),'#1E64DC')
            for color in patches.PALETTES.values():
                if color:self.assertGreaterEqual(box.findData(color),0)
        self.assertFalse(page.dirty());self.assertFalse(self.w.applyButton.isEnabled())
        self.assertFalse(page.manager.path.exists())
        self.assertEqual(self.w.rows['wifi']['preview'].palette_accent().name().upper(),'#1E64DC')
        box=page.buttons['wifi'];box.activated.emit(box.findData('#A3BE8C'))
        self.assertEqual(page.effective('wifi'),'#A3BE8C');self.assertEqual(page.effective('bluetooth'),'#1E64DC')
        self.assertTrue(page.dirty());self.w.navButtons[0].click();self.w.navButtons[4].click();self.assertEqual(page.effective('wifi'),'#A3BE8C')
        page.reset_one('wifi');self.assertFalse(page.dirty());self.assertEqual(page.effective('wifi'),'#1E64DC')
        with patch('pars_motion.customization_page.QColorDialog.getColor',return_value=QColor()) as pick:
            page.pick('wifi');self.assertEqual(pick.call_args.args[0].name().upper(),'#1E64DC')
        self.assertFalse(page.dirty())
        (root/'pars-motionrc').write_text('[Appearance]\nAccentColor=#2244AA\n')
        self.w.navButtons[0].click();self.w.navButtons[4].click()
        self.assertIn('#2244AA',page.buttons['wifi'].currentText())
        self.assertFalse(page.dirty())
    def test_control_glass_separate_toggle_and_pending_draft(self):
        self.w.info['control_glass']={'state':'off','available':True,'managed':0}
        self.w.update_controls()
        self.assertTrue(self.w.controlGlassButton.isEnabled())
        self.assertEqual(self.w.controlGlassButton.text(),self.w.t('control_glass_on'))
        before=self.w.capture_draft()
        with patch.object(self.w,'ask',return_value=False),patch.object(self.w,'launch') as launch:
            self.w.controlGlassButton.click();launch.assert_not_called()
        with patch.object(self.w,'ask',return_value=True),patch.object(self.w,'launch') as launch:
            self.w.controlGlassButton.click();launch.assert_called_once_with(['control-glass','on','--profile','cupertino','--yes'],preserve_draft=True)
        self.assertEqual(self.w.capture_draft(),before)
        self.w.info['control_glass']={'state':'on','available':True,'managed':9,'profile':'native'}
        self.w.update_controls()
        self.assertEqual(self.w.controlGlassProfileBox.currentData(),'native')
        self.assertEqual(self.w.controlGlassButton.text(),self.w.t('control_glass_off'))
        with patch.object(self.w,'ask',return_value=True),patch.object(self.w,'launch') as launch:
            self.w.controlGlassButton.click();launch.assert_called_once_with(['control-glass','off','--yes'],preserve_draft=True)
        self.w.controlGlassProfileBox.setCurrentIndex(self.w.controlGlassProfileBox.findData('cupertino'))
        self.assertEqual(self.w.controlGlassButton.text(),self.w.t('control_glass_update'))
        with patch.object(self.w,'ask',return_value=True),patch.object(self.w,'launch') as launch:
            self.w.controlGlassButton.click();launch.assert_called_once_with(['control-glass','on','--profile','cupertino','--yes'],preserve_draft=True)
        self.w.info['control_glass']={'state':'on','available':True,'managed':5,'update_available':True}
        self.w.update_controls()
        self.assertEqual(self.w.controlGlassButton.text(),self.w.t('control_glass_update'))
        with patch.object(self.w,'ask',return_value=True),patch.object(self.w,'launch') as launch:
            self.w.controlGlassButton.click();launch.assert_called_once_with(['control-glass','on','--profile','cupertino','--yes'],preserve_draft=True)
        self.w.info['control_glass']={'state':'drift','available':True,'managed':5}
        self.w.update_controls();self.assertFalse(self.w.controlGlassButton.isEnabled())

    def test_independent_color_page_apply_and_reset(self):
        self.w.navButtons[4].click();page=self.w.colorPage
        self.assertEqual(self.w.tabs.tabText(4),'Simge Renkleri')
        page.values={'wifi':'#FF0000','folder':'#00FF00'};page.render()
        self.assertTrue(self.w.applyButton.isEnabled())
        self.w.applyButton.click();self.assertEqual(page.manager.read(),page.values)
        page.reset_one('wifi');self.w.applyButton.click()
        self.assertEqual(page.manager.read(),{'folder':'#00FF00'})
        self.assertEqual(self.w.rows['folder']['preview'].custom_color,'#00FF00')
        self.assertIsNone(self.w.rows['wifi']['preview'].custom_color)
    def test_custom_artwork_dialog_save_cancel_reset_and_color_isolation(self):
        from pars_motion.custom_icons import KEYS
        from pars_motion.preview import MotionPreview
        from PyQt6.QtGui import QImage, QColor
        root=Path(self.tmp.name);file=root/'test icon.png'
        image=QImage(96,48,QImage.Format.Format_RGBA8888);image.fill(QColor('#D01234'));self.assertTrue(image.save(str(file)))
        page=self.w.colorPage
        self.assertEqual(set(page.artwork_buttons),set(KEYS))
        for key in KEYS:self.assertIsNotNone(self.w.rows[key]['artwork_button'])
        page.values={'wifi':'#123456'};page.render()
        def interact(save):
            def execute(dialog):
                button=next(b for b in dialog.findChildren(QPushButton) if b.text()==self.w.t('artwork_choose'))
                button.click();self.assertIsNotNone(dialog.findChild(MotionPreview).custom_artwork)
                if save:dialog.findChild(QDialogButtonBox).button(QDialogButtonBox.StandardButton.Save).click()
                else:dialog.reject()
                return dialog.result()
            return execute
        with patch('pars_motion.customization_page.QFileDialog.getOpenFileName',return_value=(str(file),'')):
            with patch.object(QDialog,'exec',interact(False)):page.edit_artwork('launcher')
            self.assertEqual(self.w.artwork_manager.read(),{})
            with patch.object(QDialog,'exec',interact(True)):page.edit_artwork('launcher')
        self.assertIn('launcher',self.w.artwork_manager.read())
        self.assertIsNotNone(self.w.rows['launcher']['preview'].custom_artwork)
        self.assertEqual(page.values,{'wifi':'#123456'});self.assertEqual(self.w.color_manager.read(),{})
        self.assertEqual(len(patches.LAUNCHER_STYLES),28)
        def reset(dialog):
            next(b for b in dialog.findChildren(QPushButton) if b.text()==self.w.t('artwork_reset')).click()
            dialog.findChild(QDialogButtonBox).button(QDialogButtonBox.StandardButton.Save).click()
            return dialog.result()
        with patch.object(QDialog,'exec',reset):page.edit_artwork('launcher')
        self.assertEqual(self.w.artwork_manager.read(),{})
        self.assertIsNone(self.w.rows['launcher']['preview'].custom_artwork)
        self.assertEqual(page.values,{'wifi':'#123456'})
        page.discard()

    def test_window_layout_exposes_session_and_persistent_rules_modes(self):
        self.w.navButtons[8].click()
        self.assertTrue(self.w.windowLayoutSessionMode.isChecked())
        self.assertFalse(self.w.windowLayoutRulesMode.isChecked())
        self.assertTrue(self.w.windowLayoutMultiWindow.isChecked())
        self.assertFalse(self.w.windowLayoutLaunchMissing.isChecked())
        self.assertFalse(self.w.windowLayoutLaunchMissing.isEnabled())
        with patch.object(self.w, 'ask', return_value=True), patch.object(self.w, 'launch') as launch:
            self.w.windowLayoutRulesMode.setChecked(True)
            self.w.window_layout_save()
            launch.assert_called_once_with(['window-layout', 'save', '--mode', 'rules', '--skip-duplicate-windows', '--yes'])
            launch.reset_mock()
            self.w.windowLayoutSessionMode.setChecked(True)
            self.w.window_layout_save()
            launch.assert_called_once_with(['window-layout', 'save', '--mode', 'session', '--yes'])
    def test_sddm_page_staged_choice(self):
        from pars_motion.sddm import THEMES
        page=self.w.sddmPage
        with patch.object(page.manager,'current',return_value=('breeze','/usr/share/sddm/themes')),patch.object(page.manager,'installed',return_value=True):
            self.w.navButtons[5].click();self.app.processEvents()
            self.assertEqual(self.w.tabs.tabText(5),'Oturum Açma Ekranı')
            # Test every slug independently, including both Pure variants. Never
            # rely on the insertion order or last item of the theme catalog.
            self.assertIn('pars-flow-pure', THEMES)
            self.assertIn('pars-flow-pure-slim', THEMES)
            for slug in THEMES:
                with self.subTest(theme=slug):
                    index=page.combo.findData(slug);self.assertGreaterEqual(index,0)
                    page.combo.setCurrentIndex(index)
                    self.assertEqual(page.selected(),slug)
                    self.assertTrue(page.dirty());self.assertTrue(self.w.applyButton.isEnabled())
                    self.assertFalse(self.w.grab().isNull())
                    with patch.object(self.w,'ask',return_value=True),patch.object(self.w,'launch') as launch:
                        self.w.applyButton.click();launch.assert_called_once_with(['sddm-themes','activate',slug,'--yes'])
                    self.w.discardButton.click();self.assertFalse(page.dirty())
                    self.assertFalse(self.w.applyButton.isEnabled())
    def test_launcher_style_picker_is_staged_and_discardable(self):
        box=self.w.launcherStyleBox; preview=self.w.rows['launcher']['preview']
        self.assertEqual(box.currentData(),'pars-paw');self.assertEqual(box.count(),28)
        for style in patches.LAUNCHER_STYLES:
            box.setCurrentIndex(box.findData(style))
            self.assertEqual(preview.launcher_style,style)
            preview.animation.stop();preview.phase=1.; self.assertFalse(preview.grab().isNull())
            pixmaps=preview._launcher_pixmaps
            preview.phase=.5;self.assertFalse(preview.grab().isNull())
            self.assertIs(preview._launcher_pixmaps,pixmaps)
        self.assertTrue(self.w.draft()['launcher_changed'])
        with patch.object(self.w,'launch') as launch:
            self.w.apply();launch.assert_called_once_with(['preferences','--launcher-style','turk-bayragi'])
        self.w.discard()
        self.assertEqual(box.currentData(),'pars-paw')
        self.assertFalse(self.w.draft()['launcher_changed'])

    def test_control_style_picker_preview_apply_discard(self):
        box=self.w.controlStyleBox;preview=self.w.rows['control']['preview']
        self.assertEqual(box.currentData(),'magnet');self.assertEqual(box.count(),7)
        for style in patches.CONTROL_STYLES:
            box.setCurrentIndex(box.findData(style));self.assertEqual(preview.control_style,style)
            self.assertFalse(preview.grab().isNull())
        self.assertTrue(self.w.draft()['control_changed']);self.assertFalse(self.w.draft()['launcher_changed'])
        with patch.object(self.w,'launch') as launch:
            self.w.apply();launch.assert_called_once_with(['preferences','--control-style','reference'])
        self.w.discard();self.assertEqual(box.currentData(),'magnet');self.assertFalse(self.w.draft()['control_changed'])
    def test_inline_control_color_choice_isolated_and_synced(self):
        from PyQt6.QtGui import QColor
        page=self.w.colorPage; box=self.w.controlColorBox
        for color in ('#00BFAE','#81A1C1','#A3BE8C','#38A9DB','#9CA3AF','#D0AD72','#A78BFA'):
            self.assertGreaterEqual(box.findData(color),0)
        page.values['wifi']='#112233';page.render()
        box.activated.emit(box.findData('#D0AD72'))
        self.assertEqual(page.buttons['control'].currentData(),'#D0AD72')
        self.assertEqual(self.w.rows['control']['preview'].custom_color,'#D0AD72')
        self.assertTrue(self.w.controlColorApply.isEnabled())
        self.w.controlColorApply.click()
        self.assertEqual(page.manager.read(),{'control':'#D0AD72'})
        self.assertEqual(page.values['wifi'],'#112233');self.assertTrue(page.dirty())
        with patch('pars_motion.customization_page.QColorDialog.getColor',return_value=QColor('#AA22EE')):
            box.activated.emit(box.findData('custom'))
        self.assertEqual(box.currentData(),'#AA22EE');self.w.controlColorApply.click()
        self.assertEqual(page.manager.read(),{'control':'#AA22EE'})
        self.w.controlColorReset.click();self.w.controlColorApply.click()
        self.assertEqual(page.manager.read(),{});self.assertEqual(page.values['wifi'],'#112233')

    def test_control_preview_reverses_midflight(self):
        preview=self.w.rows['control']['preview'];preview.set_control_style('fold')
        preview.play();preview.animation.setCurrentTime(200);phase=preview.phase
        self.assertGreater(phase,0);self.assertLess(phase,1)
        preview.play();self.assertAlmostEqual(preview.phase,phase,places=4)
        preview.animation.setCurrentTime(preview.animation.duration());self.assertEqual(preview.phase,0.)
        self.assertFalse(preview.grab().isNull())

    def test_terminal_style_and_color_picker(self):
        box=self.w.terminalStyleBox;preview=self.w.rows['terminal']['preview']
        self.assertEqual(box.currentData(),'dock');self.assertEqual(box.count(),7)
        for style in patches.TERMINAL_STYLES:
            box.setCurrentIndex(box.findData(style));self.assertEqual(preview.terminal_style,style)
            preview.animation.setCurrentTime(preview.animation.duration());self.assertFalse(preview.grab().isNull())
        with patch.object(self.w,'launch') as launch:
            self.w.apply();launch.assert_called_once_with(['preferences','--terminal-style','reference'])
        self.w.discard();self.assertEqual(box.currentData(),'dock')
        color=self.w.terminalColorBox;self.assertGreaterEqual(color.findData('#D0AD72'),0);self.assertGreaterEqual(color.findData('#A78BFA'),0)
        color.activated.emit(color.findData('#D0AD72'));self.w.terminalColorApply.click()
        self.assertEqual(self.w.colorPage.manager.read(),{'terminal':'#D0AD72'})
        self.assertEqual(preview.custom_color,'#D0AD72')
    def test_wind_desktop_category_and_preview(self):
        self.w.sectionBox.setCurrentIndex(self.w.sectionBox.findData('desktop'));self.app.processEvents()
        self.assertTrue(self.w.desktopContainer.isVisible());self.assertFalse(self.w.cursorContainer.isVisible())
        preview=self.w.nativeCards['wind']['preview'];preview.play();preview.animation.setCurrentTime(260);self.assertFalse(preview.grab().isNull())
        from pars_motion.wind_shift import WIND_DURATION_MS
        self.assertEqual(preview.animation.duration(),WIND_DURATION_MS)
        preview.animation.setCurrentTime(1000);self.assertLess(preview.phase,1.);self.assertFalse(preview.grab().isNull())
        sprite=preview.wind_sprite();self.assertIs(sprite,preview.wind_sprite())
        before=dict(preview.wind_settings);preview.set_wind_settings({**before,'position':3,'intensity':45});self.assertIs(sprite,preview.wind_sprite())
        preview.set_wind_settings({**before,'color':'#123456'});self.assertIsNot(sprite,preview.wind_sprite());preview.set_wind_settings(before)
        preview.animation.setCurrentTime(preview.animation.duration());self.assertEqual(preview.phase,1.)

    def test_wind_position_dialog_cancel_save_reset_and_scopes(self):
        from PyQt6.QtWidgets import QRadioButton,QComboBox,QCheckBox
        from PyQt6.QtCore import Qt
        from pars_motion.wind_shift import DEFAULTS
        from pars_motion.preview import MotionPreview
        self.w.resize(760,600);self.app.processEvents()
        seen=[]
        def interact(save):
            dialog=self.w.findChild(QDialog,'windSettingsDialog')
            try:
                buttons=dialog.findChildren(QRadioButton)
                self.assertEqual(len(buttons),9)
                self.assertTrue(dialog.findChild(QRadioButton,'windPosition8').isChecked())
                for pos in range(1,10):
                    button=dialog.findChild(QRadioButton,'windPosition'+str(pos));self.assertTrue(button.accessibleName());button.click()
                    preview=dialog.findChild(MotionPreview,'windLivePreview');self.assertEqual(preview.wind_settings['position'],pos)
                    monitor,area=preview.wind_preview_area();self.assertTrue(monitor.contains(area))
                styles=dialog.findChild(QComboBox,'windStyle');self.assertEqual(styles.count(),12)
                detail=dialog.findChild(QCheckBox,'windDetailPreview');detail.setChecked(True);self.assertTrue(dialog.findChild(MotionPreview,'windLivePreview').wind_detail);detail.setChecked(False)
                for key in ('anime-wind','anime-waves','wave','anime-gust','tidal-crest','silk-current','blue-breaker','foam-twins','kanagawa-crest'):
                    styles.setCurrentIndex(styles.findData(key));preview=dialog.findChild(MotionPreview,'windLivePreview')
                    self.assertEqual(preview.wind_settings['style'],key);self.assertFalse(preview.wind_sprite().isNull())
                    if key in ('blue-breaker','foam-twins','kanagawa-crest'):
                        sprite=preview.wind_sprite();self.assertEqual((sprite.width(),sprite.height()),(384,128));self.assertEqual(sprite.pixelColor(0,0).alpha(),0)
                        for x in range(0,sprite.width(),8):
                            self.assertEqual(sprite.pixelColor(x,0).alpha(),0)
                            self.assertEqual(sprite.pixelColor(x,sprite.height()-1).alpha(),0)
                        for y in range(0,sprite.height(),8):
                            self.assertEqual(sprite.pixelColor(0,y).alpha(),0)
                            self.assertEqual(sprite.pixelColor(sprite.width()-1,y).alpha(),0)
                        self.assertIs(sprite,preview.wind_sprite())
                organic=dialog.findChild(QCheckBox,'windOrganic');self.assertFalse(organic.isChecked())
                organic.setChecked(True);self.assertTrue(preview.wind_settings['organic'])
                for idx in range(styles.count()):
                    styles.setCurrentIndex(idx);preview.animation.stop();preview.phase=.2;sprite=preview.wind_sprite()
                    self.assertIs(sprite,preview.wind_sprite());preview.phase=.45;self.assertNotEqual(sprite,preview.wind_sprite())
                    preview.phase=.2;self.assertIs(sprite,preview.wind_sprite())
                organic.setChecked(False);preview.animation.stop();preview.phase=.2;sprite=preview.wind_sprite();preview.phase=.45;self.assertIs(sprite,preview.wind_sprite())
                organic.setChecked(True)
                dialog.findChild(QComboBox,'windSize').setCurrentIndex(0)
                preview=dialog.findChild(MotionPreview,'windLivePreview');preview.play_wind(-1);preview.animation.setCurrentTime(280);self.assertFalse(preview.grab().isNull());self.assertEqual(preview.wind_direction,-1)
                preview.play_wind(1);self.assertEqual(preview.wind_direction,1)
                if save:dialog.accept()
                else:dialog.reject()
                seen.append(True)
            except BaseException as exc:
                seen.append(exc)
                if dialog:dialog.reject()
        QTimer.singleShot(0,lambda:interact(False));self.w.wind_settings();self.assertEqual(seen,[True]);self.assertEqual(self.w.wind.settings(),DEFAULTS)
        self.app.processEvents();seen.clear();QTimer.singleShot(0,lambda:interact(True));self.w.wind_settings();self.assertEqual(seen,[True]);self.assertEqual(self.w.wind.settings()['position'],9);self.assertEqual(self.w.wind.settings()['size'],'small');self.assertTrue(self.w.wind.settings()['organic'])
        self.app.processEvents()
        def reset():
            dialog=self.w.findChild(QDialog,'windSettingsDialog')
            try:
                button=next(b for b in dialog.findChildren(QPushButton) if b.text()==self.w.t('wind_reset'));button.click();dialog.accept()
            except BaseException as exc:
                seen.append(exc)
                if dialog:dialog.reject()
        QTimer.singleShot(0,reset);self.w.wind_settings();self.assertEqual(seen,[True]);self.assertEqual(self.w.wind.settings(),DEFAULTS)
        with patch.object(self.w,'ask',return_value=True),patch.object(self.w,'launch') as launch:
            self.w.bulk(True,'desktop');launch.assert_called_once_with(['all-effects','on','--yes','--scope','desktop'],preserve_draft=True)
        with patch.object(self.w,'ask',return_value=True),patch.object(self.w,'launch') as launch:
            self.w.bulk(True,'panel');launch.assert_called_once_with(['all-effects','on','--yes','--scope','panel'])
        with patch.object(self.w,'ask',return_value=True),patch.object(self.w,'launch') as launch:
            self.w.apply_recommended();launch.assert_called_once_with(['recommended-effects','--yes'],preserve_draft=True)

    def test_wave_style_picker_is_staged_and_discardable(self):
        self.assertEqual(self.w.waveStyleBox.currentData(),'follow')
        self.w.waveStyleBox.setCurrentIndex(self.w.waveStyleBox.findData('fixed'))
        self.assertTrue(self.w.draft()['wave_changed'])
        self.assertEqual(self.w.rows['hover']['preview'].wave_style,'fixed')
        self.assertTrue(self.w.draft()['preferences_only'])
        with patch.object(self.w,'launch') as launch:
            self.w.apply();launch.assert_called_once_with(['preferences','--wave-style','fixed'])
        self.w.discard();self.assertEqual(self.w.waveStyleBox.currentData(),'follow');self.assertFalse(self.w.draft()['dirty'])
    def test_capsule_controls(self):
        self.w.tabs.setCurrentIndex(0);self.app.processEvents()
        self.assertTrue(self.w.capsuleToggle.isEnabled());self.assertFalse(self.w.capsuleToggle.isChecked())
        self.w.capsuleToggle.click();self.assertTrue(self.w.capsuleToggle.isChecked());self.assertTrue(self.w.capsuleStartup.isEnabled())
        self.assertTrue(self.w.capsuleStartup.isChecked());self.w.capsuleStartup.click();self.assertFalse(self.w.capsuleStartup.isChecked());self.w.capsuleStartup.click();self.assertTrue(self.w.capsuleStartup.isChecked())
        self.w.capsuleToggle.click();self.assertFalse(self.w.capsuleStartup.isChecked());self.assertFalse(self.w.capsuleToggle.isChecked())
        self.assertFalse(self.w.draft()['dirty'])
    def test_shake_and_bulk_controls(self):
        self.assertFalse(self.w.shakeToggle.isChecked());self.assertFalse(self.w.shakeStartup.isChecked())
        self.w.shakeToggle.click();self.assertTrue(self.w.shakeToggle.isChecked());self.assertFalse(self.w.capsuleToggle.isChecked())
        # Enabling persists the verified startup state (since 0.1.52).
        self.assertTrue(self.w.shakeStartup.isEnabled());self.assertTrue(self.w.shakeStartup.isChecked())
        self.assertTrue(self.w.shake.status().startup)
        self.w.shakeStartup.click();self.assertFalse(self.w.shakeStartup.isChecked())
        self.assertFalse(self.w.shake.status().startup);self.assertTrue(self.w.shakeToggle.isChecked())
        self.w.shakeStartup.click();self.assertTrue(self.w.shakeStartup.isChecked())
        self.assertTrue(self.w.shake.status().startup);self.assertFalse(self.w.capsuleStartup.isChecked())
        with patch.object(self.w,'ask',return_value=True),patch.object(self.w,'launch') as launch:
            self.w.selectAll.click();launch.assert_called_once_with(['all-effects','on','--yes'])
        with patch.object(self.w,'ask',return_value=True),patch.object(self.w,'launch') as launch:
            self.w.clearAll.click();launch.assert_called_once_with(['all-effects','off','--yes'])
        self.w.shakeToggle.click();self.assertFalse(self.w.shakeToggle.isChecked())
        self.assertFalse(self.w.shakeStartup.isChecked());self.assertFalse(self.w.shake.status().startup)
        self.assertFalse(self.w.capsuleToggle.isChecked());self.assertFalse(self.w.capsuleStartup.isChecked())
    def test_shake_trigger_slider_saves_value(self):
        seen=[]
        def interact():
            dialog=self.w.findChild(QDialog,'shakeSettingsDialog')
            try:
                spin=dialog.findChild(QSpinBox,'shakeTriggerDuration'); slider=dialog.findChild(QSlider,'shakeTriggerSlider')
                seen.append((spin.value(),slider.minimum(),slider.maximum(),slider.isEnabled()))
                slider.setValue(80);seen.append(spin.value());spin.setValue(200);seen.append(slider.value())
                dialog.accept()
            except BaseException as exc:
                seen.append(exc);dialog.reject()
        with patch.object(self.w.shake,'save_settings',wraps=self.w.shake.save_settings) as save:
            QTimer.singleShot(0,interact);self.w.shake_settings()
            self.assertEqual(seen,[(120,50,600,True),80,200]);self.assertEqual(save.call_args.args[0]['TriggerDuration'],200)
    def test_old_shake_plugin_offers_update_not_fake_control(self):
        seen=[]
        def interact():
            dialog=self.w.findChild(QDialog,'shakeSettingsDialog')
            try:
                spin=dialog.findChild(QSpinBox,'shakeTriggerDuration'); slider=dialog.findChild(QSlider,'shakeTriggerSlider')
                seen.append((spin.isEnabled(),slider.isEnabled()));dialog.findChild(QPushButton,'shakeUpgrade').click()
            except BaseException as exc:
                seen.append(exc);dialog.reject()
        with patch.object(self.w.shake,'trigger_supported',return_value=False),patch.object(self.w.shake,'upgrade_available',return_value=True),patch.object(self.w,'ask',return_value=True),patch.object(self.w,'launch') as launch:
            QTimer.singleShot(0,interact);self.w.shake_settings()
            self.assertEqual(seen,[(False,False)]);launch.assert_called_once_with(['upgrade-shake','--yes'],preserve_draft=True)
    def test_icon_update_shortcut_only_when_needed(self):
        self.assertFalse(self.w.iconUpdate.isVisible())
        self.w.info['icon_update_available']=True;self.w.update_controls();self.app.processEvents()
        self.assertTrue(self.w.iconUpdate.isVisible())
        with patch.object(self.w,'ask',return_value=True),patch.object(self.w,'launch') as launch:
            self.w.iconUpdate.click();launch.assert_called_once_with(['refresh-icons','--yes'],preserve_draft=True)
    def test_direct_animation_tab_and_selection(self):
        self.assertEqual(self.w.tabs.count(),9);self.assertEqual(self.w.selected(),{'folder','sound'});self.assertEqual(self.w.tabs.tabText(0),'Efektler')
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

    def test_sidebar_navigation_and_shared_footer(self):
        self.assertTrue(self.w.navButtons[0].isChecked())
        self.w.checks['wifi'].click()
        self.w.navButtons[1].click(); self.app.processEvents()
        self.assertEqual(self.w.tabs.currentIndex(),1)
        self.assertEqual(self.w.pageTitle.text(),i18n.message('tr','appearance'))
        self.assertFalse(self.w.reviewButton.isVisible())
        self.assertFalse(self.w.applyButton.isEnabled())
        self.w.accentBox.setCurrentIndex(self.w.accentBox.findData('#00BFAE'))
        self.assertTrue(self.w.applyButton.isEnabled())
        with patch.object(self.w,'apply_appearance') as apply:
            self.w.applyButton.click(); apply.assert_called_once_with()
        self.w.discardButton.click(); self.assertFalse(self.w.theme_dirty())
        self.w.navButtons[0].click(); self.app.processEvents()
        self.assertTrue(self.w.reviewButton.isVisible())
        self.assertTrue(self.w.checks['wifi'].isChecked());self.assertTrue(self.w.applyButton.isEnabled())

    def test_grub_section_action_uses_same_confirmed_transaction(self):
        from pars_motion import grub_native
        with patch.object(grub_native,'configured_selection',return_value=None):
            self.w.navButtons[7].click();self.w.refresh_grub_choices(reset=True)
            self.assertFalse(self.w.applyButton.isEnabled())
            self.assertFalse(self.w.grubApplyButton.isEnabled());self.assertFalse(self.w.applyButton.isVisible())
            self.w.grubThemeBox.setCurrentIndex(self.w.grubThemeBox.findData('azure-modern'))
            self.w.grubModeBox.setCurrentIndex(self.w.grubModeBox.findData('fullhd'))
            self.assertTrue(self.w.grub_dirty());self.assertTrue(self.w.grubApplyButton.isEnabled());self.assertFalse(self.w.applyButton.isVisible())
            with patch.object(self.w,'ask',return_value=True),patch.object(self.w,'launch') as launch:
                self.w.grubApplyButton.click()
                expected=['grub-theme','activate','--yes','azure-modern','--resolution','fullhd']
                launch.assert_called_once_with(expected,preserve_draft=True)
                launch.reset_mock();self.w.save_current_page();launch.assert_called_once_with(expected,preserve_draft=True)
            with patch.object(self.w,'ask',return_value=False),patch.object(self.w,'launch') as launch:
                self.w.grubApplyButton.click();launch.assert_not_called();self.assertTrue(self.w.grub_dirty())
            self.w.grubClearButton.click();self.assertFalse(self.w.grub_dirty());self.assertFalse(self.w.grubApplyButton.isEnabled())
        with patch.object(grub_native,'configured_selection',return_value=('azure-modern','fullhd')):
            self.w.refresh_grub_choices(reset=True);self.assertEqual(self.w.grub_selection(),('azure-modern','fullhd'));self.assertFalse(self.w.grub_dirty())
            self.w.grubModeBox.setCurrentIndex(self.w.grubModeBox.findData('standard'));self.assertTrue(self.w.grub_dirty())
            self.w.refresh_grub_choices();self.assertEqual(self.w.grub_selection(),('azure-modern','standard'))
            self.w.grubClearButton.click();self.assertEqual(self.w.grub_selection(),('azure-modern','fullhd'));self.assertFalse(self.w.grub_dirty())
        self.w.refresh_grub_choices(reset=True)

    def test_grub_page_uses_section_local_apply_and_no_shared_footer(self):
        from pars_motion import grub_native
        with patch.object(grub_native,'configured_selection',return_value=None):
            self.w.navButtons[7].click();self.app.processEvents()
            self.assertTrue(self.w.grubThemeBox.isHidden())
            self.assertTrue(self.w.grubApplyButton.isVisible())
            self.assertFalse(self.w.applyButton.isVisible())
            self.assertFalse(self.w.activeCount.isVisible())
            self.assertTrue(self.w.grubAdvancedPanel.isHidden())
            self.w.grubGallery.tiles['azure-modern'].click();self.app.processEvents()
            self.assertTrue(self.w.grubGallery.selected_badges['azure-modern'].isVisible())
            self.assertIn('Azure Modern',self.w.grubStatus.text())
            self.assertFalse(self.w.footer.isVisible())
            self.assertIs(self.w.grubApplyButton.parent(),self.w.grubCard)
            self.assertTrue(self.w.grubApplyButton.isEnabled())
            self.assertTrue(self.w.grubClearButton.isVisible())
            self.w.grubClearButton.click();self.app.processEvents()
            self.assertFalse(self.w.grubGallery.selected_badges['azure-modern'].isVisible())
            self.assertFalse(self.w.grubApplyButton.isEnabled())

    def test_grub_gallery_preview_and_page_isolation(self):
        from pars_motion import grub_native
        with patch.object(grub_native,'configured_selection',return_value=None):
            self.w.navButtons[7].click();self.app.processEvents()
            self.assertEqual(self.w.tabs.tabText(7),'Açılış menüsü (GRUB)')
            self.assertEqual(len(self.w.grubGallery.tiles),12)
            self.assertTrue(self.w.grubModeBox.isEnabled())
            self.w.grubModeBox.setCurrentIndex(self.w.grubModeBox.findData('fullhd'))
            self.assertFalse(self.w.grub_dirty());self.assertFalse(self.w.grubApplyButton.isEnabled());self.assertFalse(self.w.applyButton.isVisible())
            self.assertTrue(all(not b.icon().isNull() for b in self.w.grubGallery.tiles.values()))
            with patch.object(QDialog,'exec',return_value=0),patch.object(self.w,'launch') as launch:
                self.w.grubGallery.previews['azure-modern'].click();launch.assert_not_called()
                self.assertIsNone(self.w.grub_selection())
            self.w.grubGallery.tiles['azure-modern'].click()
            self.assertEqual(self.w.grub_selection(),('azure-modern','fullhd'))
            self.assertTrue(self.w.grubApplyButton.isEnabled())
            self.w.navButtons[1].click();self.assertTrue(self.w.footer.isVisible());self.assertTrue(self.w.applyButton.isVisible());self.assertFalse(self.w.applyButton.isEnabled())
            self.assertIsNone(self.w.grubGallery.loaded_mode)
            self.w.navButtons[7].click();self.assertTrue(self.w.grubGallery.tiles['azure-modern'].isChecked())
            self.assertTrue(self.w.grubApplyButton.isEnabled());self.assertFalse(self.w.applyButton.isVisible())
            self.w.grubClearButton.click();self.assertFalse(self.w.grub_dirty())

    def test_boot_spinner_explicit_action_does_not_apply_grub_draft(self):
        from pathlib import Path
        from pars_motion import boot_splash,grub_native
        info={'ready':True,'theme':'bilge','kernel':'6.12.118','reason':''}
        progress_path=Path('/')/boot_splash.PROGRESS_STATE
        real_is_dir=Path.is_dir
        def isolated_is_dir(path):
            if path==progress_path:return False
            return real_is_dir(path)
        with patch.object(Path,'is_dir',autospec=True,side_effect=isolated_is_dir),patch.object(boot_splash,'status',return_value=info),patch.object(grub_native,'configured_selection',return_value=None),patch.object(grub_native,'legacy_selection',return_value=None):
            self.w.refresh_grub_choices(reset=True);self.w.refresh_boot_splash()
            self.w.navButtons[7].click();self.app.processEvents()
            self.assertTrue(self.w.splashActivate.isEnabled())
            self.assertFalse(self.w.footer.isVisible())
            self.assertTrue(self.w.splashActivate.isVisible())
            self.assertFalse(self.w.splashRestore.isVisible())
            self.w.grubThemeBox.setCurrentIndex(self.w.grubThemeBox.findData('azure-modern'))
            with patch.object(self.w,'launch') as launch,patch.object(self.w,'ask',return_value=True):
                self.w.splashActivate.click()
                launch.assert_called_once()
                progress_args=launch.call_args.args[0]
                self.assertEqual(progress_args[:3],['boot-splash','progress','--yes'])
                self.assertEqual(progress_args[3],'--artwork-dir')
                self.assertTrue(Path(progress_args[4]).is_dir())
                self.assertTrue(launch.call_args.kwargs.get('preserve_draft'))
                launch.reset_mock();self.w.splash_active=True;self.w.splashRestore.setVisible(True);self.w.splashRestore.setEnabled(True);self.w.splashRestore.click();launch.assert_called_once_with(['boot-splash','restore','--yes'],preserve_draft=True)
                launch.reset_mock();self.w.grubApplyButton.click();self.assertEqual(launch.call_args.args[0][0],'grub-theme')
            self.assertTrue(self.w.grub_dirty())
            self.w.grubClearButton.click()
            with patch.object(boot_splash,'status',return_value={**info,'ready':False,'reason':'Missing spinner'}):
                self.w.refresh_boot_splash();self.assertFalse(self.w.splashActivate.isEnabled());self.assertIn('Missing spinner',self.w.splashTechnicalLabel.text());self.assertIn('Henüz hazır değil',self.w.splashStatus.text())

    def test_effect_footer_applies_both_inline_colors_only(self):
        page=self.w.colorPage;page.values['wifi']='#112233';page.render()
        self.assertFalse(self.w.applyButton.isEnabled())
        self.w.controlColorBox.activated.emit(self.w.controlColorBox.findData('#D0AD72'))
        self.w.terminalColorBox.activated.emit(self.w.terminalColorBox.findData('#A78BFA'))
        self.assertTrue(self.w.applyButton.isEnabled())
        self.w.applyButton.click();self.assertEqual(page.manager.read(),{'control':'#D0AD72','terminal':'#A78BFA'})
        self.assertEqual(page.values['wifi'],'#112233');self.assertTrue(page.dirty());self.assertFalse(self.w.applyButton.isEnabled())
        self.w.controlColorReset.click();self.assertTrue(self.w.applyButton.isEnabled());self.w.discardButton.click()
        self.assertEqual(page.values['control'],'#D0AD72');self.assertEqual(page.values['wifi'],'#112233')
        page.discard()

    def test_glass_profile_footer_routes_to_local_action(self):
        self.w.info['control_glass']={'state':'on','available':True,'managed':9,'profile':'rounded'}
        self.w.update_controls();self.assertFalse(self.w.glass_dirty())
        self.w.controlGlassProfileBox.setCurrentIndex(self.w.controlGlassProfileBox.findData('modular'))
        self.assertTrue(self.w.glass_dirty());self.assertTrue(self.w.applyButton.isEnabled())
        with patch.object(self.w,'ask',return_value=True),patch.object(self.w,'launch') as launch:
            self.w.applyButton.click();launch.assert_called_once_with(['control-glass','on','--profile','modular','--yes'],preserve_draft=True)
        self.w.discardButton.click();self.assertFalse(self.w.glass_dirty())

    def test_category_filter_and_search_preserve_choices(self):
        self.w.checks['settings'].setChecked(True)
        self.w.sectionBox.setCurrentIndex(self.w.sectionBox.findData('tray'));self.app.processEvents()
        self.assertFalse(self.w.rows['settings']['card'].isVisible());self.assertTrue(self.w.rows['wifi']['card'].isVisible())
        self.w.searchBox.setText('wifi');self.app.processEvents();self.assertFalse(self.w.rows['sound']['card'].isVisible())
        self.w.searchBox.setText('no-such-effect');self.app.processEvents();self.assertTrue(self.w.emptySearch.isVisible())
        self.w.searchBox.clear();self.w.sectionBox.setCurrentIndex(self.w.sectionBox.findData('all'));self.app.processEvents()
        self.assertTrue(self.w.rows['settings']['card'].isVisible());self.assertTrue(self.w.checks['settings'].isChecked())

    def test_visual_gear_choices_and_no_shape_scaling(self):
        self.assertEqual(set(self.w.gearChoices),set(patches.GEAR_STYLES))
        for style,button in self.w.gearChoices.items():
            self.assertFalse(button.icon().isNull());button.click();self.app.processEvents()
            self.assertEqual(self.w.gearBox.currentData(),style)
            self.assertEqual(self.w.rows['settings']['preview'].gear_style,style)
            self.assertEqual(sum(b.isChecked() for b in self.w.gearChoices.values()),1)
        self.w.discard();self.assertTrue(self.w.gearChoices['classic'].isChecked())

    def test_theme_choices_loaded_without_implicit_changes(self):
        self.assertTrue(self.w.theme_scan['current']);self.assertFalse(self.w.theme_dirty())
        for k,combo in self.w.themeCombos.items():
            self.assertIn(combo.currentData(),(self.w.theme_scan['current'].get(k),'__keep__'))
        self.w.accentBox.setCurrentIndex(self.w.accentBox.findData('#00BFAE'))
        self.w.refresh_themes();self.assertEqual(self.w.theme_changes(),{'accent':'#00BFAE'})

    def test_language_preserves_category_and_appearance_draft(self):
        self.w.sectionBox.setCurrentIndex(self.w.sectionBox.findData('mouse'))
        self.w.accentBox.setCurrentIndex(self.w.accentBox.findData('#00BFAE'))
        self.w.gearChoices['cogwheel'].click()
        self.w.languageBox.setCurrentIndex(self.w.languageBox.findData('de'));self.app.processEvents()
        self.assertEqual(self.w.sectionBox.currentData(),'mouse');self.assertEqual(self.w.theme_changes(),{'accent':'#00BFAE'})
        self.assertTrue(self.w.gearChoices['cogwheel'].isChecked())

    def test_dock_wave_preview_and_toggle(self):
        from PyQt6.QtCore import QPoint
        preview=self.w.rows['hover']['preview']
        self.assertTrue(preview.hasMouseTracking())
        self.w.sectionBox.setCurrentIndex(self.w.sectionBox.findData('apps'))
        self.app.processEvents()
        self.assertTrue(self.w.rows['hover']['card'].isVisible())
        self.w.animationScroll.ensureWidgetVisible(preview);self.app.processEvents()
        self.assertFalse(preview.grab().isNull())
        self.w.rows['hover']['demo'].click();QTest.qWait(60)
        self.assertGreater(preview.animation.currentTime(),0)
        self.assertFalse(preview.grab().isNull())
        # Deliver a real Qt pointer event to the preview, not a synthetic phase.
        preview.animation.stop()
        QTest.mouseMove(preview,QPoint(5,5));QTest.mouseMove(preview,QPoint(preview.width()//2,preview.height()//2))
        QTest.qWait(200)
        self.assertIsNotNone(preview.wave_pointer)
        self.assertGreater(preview.wave_strength,.9)
        self.assertFalse(preview.grab().isNull())
        self.w.checks['hover'].click()
        self.assertIn('hover',self.w.selected())
        self.w.discard();self.assertNotIn('hover',self.w.selected())

    def wait_wallpaper(self,page,limit=4000):
        for _ in range(limit//10):
            if not page.busy:return
            QTest.qWait(10)
        self.fail('Wallpaper worker did not complete')

    def test_wallpaper_gallery_native_draft_and_import(self):
        from PyQt6.QtCore import Qt
        from PyQt6.QtGui import QImage, QColor
        from pars_motion.wallpapers import WallpaperManager, IMAGE, SLIDESHOW
        from test_wallpapers import FakePlasma
        root=Path(self.tmp.name);plasma=FakePlasma();manager=WallpaperManager(data_dir=root/'wall-data',runner=plasma)
        manager.ensure_library()
        for i in range(40):
            image=QImage(64,36,QImage.Format.Format_RGB32);image.fill(QColor(i,80,110));self.assertTrue(image.save(str(manager.library/f'Wallpaper {i:02d}.png')))
        page=self.w.wallpaperPage;page.manager=manager;self.w.navButtons[6].click();self.wait_wallpaper(page);self.app.processEvents()
        self.assertEqual(self.w.tabs.tabText(6),'Arka Planlar');self.assertFalse(self.w.applyButton.isEnabled());self.assertEqual(page.list.count(),36)
        page.list.setCurrentRow(0);self.assertTrue(self.w.applyButton.isEnabled());self.w.applyButton.click();self.wait_wallpaper(page);self.assertEqual(plasma.rows[0]['plugin'],IMAGE)
        page.mode.setCurrentIndex(page.mode.findData('slideshow'));page.list.item(0).setCheckState(Qt.CheckState.Checked);self.assertFalse(self.w.applyButton.isEnabled())
        page.next.click();page.list.item(0).setCheckState(Qt.CheckState.Checked);self.assertTrue(self.w.applyButton.isEnabled());self.assertEqual(len(page.values.selected),2)
        page.interval.setValue(73);page.order.setCurrentIndex(page.order.findData(1));self.w.applyButton.click();self.wait_wallpaper(page);self.assertEqual(plasma.rows[0]['plugin'],SLIDESHOW);self.assertEqual(plasma.rows[0]['interval'],73);self.assertFalse(page.dirty())
        page.search.setText('Wallpaper 01');page.select_filtered();self.assertEqual(len(page.values.selected),3);self.w.discardButton.click();self.wait_wallpaper(page);self.assertEqual(len(page.values.selected),2)
        self.w.navButtons[0].click();self.w.navButtons[6].click();self.wait_wallpaper(page);self.assertEqual(page.interval.value(),73);self.assertFalse(page.dirty())

    def test_wallpaper_workers_keep_gui_event_loop_responsive(self):
        import threading
        from PyQt6.QtGui import QImage, QColor
        from pars_motion.wallpapers import WallpaperManager
        from test_wallpapers import FakePlasma
        root=Path(self.tmp.name);gate=threading.Event();started=threading.Event()
        plasma=FakePlasma()
        def runner(script):
            started.set();gate.wait(2);return plasma(script)
        manager=WallpaperManager(data_dir=root/'async-data',runner=runner)
        manager.ensure_library();path=manager.library/'Sample.png'
        img=QImage(320,180,QImage.Format.Format_RGB32);img.fill(QColor('blue'));self.assertTrue(img.save(str(path)))
        page=self.w.wallpaperPage;page.manager=manager
        try:
            self.w.navButtons[6].click();self.assertTrue(page.busy)
            seen=[];QTimer.singleShot(0,lambda:seen.append(True));QTest.qWait(40)
            self.assertTrue(seen);self.assertTrue(started.is_set());self.assertTrue(page.busy)
        finally:gate.set()
        self.wait_wallpaper(page)
        for _ in range(200):
            if len(page._cache):break
            QTest.qWait(10)
        self.assertEqual(len(page._cache),1)
        self.assertFalse(page.list.item(0).icon().isNull())
        page.render_gallery();self.assertFalse(page._thumbs)
        source=root/'Added.png';img.fill(QColor('red'));self.assertTrue(img.save(str(source)))
        page.import_files([str(source)]);self.assertTrue(page.busy);self.wait_wallpaper(page)
        self.assertEqual(len(page.items),2);self.assertTrue(source.is_file())

    def test_all_pages_render_all_locales_and_sizes(self):
        for lang in i18n.LANGUAGES:
            self.w.languageBox.setCurrentIndex(self.w.languageBox.findData(lang));self.app.processEvents()
            for width,height in ((720,540),(1120,780)):
                self.w.resize(width,height); QTest.qWait(30)
                for index in (0,1,2,7):
                    self.w.navButtons[index].click();QTest.qWait(15)
                    self.assertEqual(self.w.tabs.currentIndex(),index)
                    self.assertFalse(self.w.grab().isNull())
                    scroll=self.w.tabs.widget(index)
                    self.assertGreater(scroll.viewport().width(),0)
                    self.assertLessEqual(scroll.widget().minimumSizeHint().width(),scroll.viewport().width()+2,(lang,width,index))

if __name__=='__main__':unittest.main()
