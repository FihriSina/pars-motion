"""Pars Motion desktop settings: direct controls, localized and reversible.

The interface runs as the ordinary user. The existing worker owns all patch
transactions; preview controls never interact with the desktop.
"""
from __future__ import annotations
import json
import os
import re
import shutil
import subprocess
from pathlib import Path
import sys
import tempfile

from PyQt6.QtCore import Qt, QTimer, QUrl, QEvent, QSize
from PyQt6.QtGui import QColor, QDesktopServices, QIcon, QPixmap, QImage, QImageReader, QKeySequence, QShortcut
from PyQt6.QtWidgets import QStyleFactory
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QFrame, QLabel, QCheckBox, QColorDialog,
    QPushButton, QComboBox, QVBoxLayout, QHBoxLayout, QGridLayout,
    QScrollArea, QSlider, QMessageBox, QPlainTextEdit, QDialog,
    QDialogButtonBox, QTabWidget, QLineEdit, QProgressBar, QSizePolicy, QFileDialog,
    QFormLayout, QSpinBox, QDoubleSpinBox, QMenu, QToolButton, QButtonGroup, QRadioButton,
)
from . import __version__, patches, ui_model, i18n
from .engine import Engine, MotionError, SUPPORTED
from .preview import MotionPreview
from .theme_manager import ThemeManager, ThemeError, STORE_ITEMS
from .scroll_cursor import enable_persistent, CapsuleController, CapsuleState, ScrollCursorError
from .fast_shake import FastShakeController, SETTINGS
from .wind_shift import WindController, STYLES as WIND_STYLES, COLORS as WIND_COLORS, DEFAULTS as WIND_DEFAULTS, SIZES as WIND_SIZES
from .sounds import SoundManager
from .sound_page import SoundPage
from .icon_colors import IconColors, ColorDefaults, folder_color
from .custom_icons import IconArtwork, KEYS as ARTWORK_KEYS
from .sddm import SddmManager
from .customization_page import ColorPage, SddmPage
from .wallpapers import WallpaperManager
from .wallpaper_page import WallpaperPage
from .grub_gallery import GrubGallery
from .boot_artwork import MASCOTS as BOOT_MASCOTS, PIPELINE_VERSION as BOOT_ARTWORK_PIPELINE_VERSION, render_preview as render_boot_preview, generate_frames as generate_boot_frames, color_hex as boot_color_hex
from .ui_theme import stylesheet_for


class Window(QMainWindow):
    def __init__(self, language=None, engine=None, language_path=None, capsule_controller=None, shake_controller=None, wind_controller=None):
        super().__init__()
        self.engine=engine or Engine()
        self.splash_settings_path=self.engine.config_dir/'pars-motion-boot-splash.json'
        self.splash_custom_image_path=self.engine.config_dir/'pars-motion-boot-splash-custom.png'
        self.splash_mascot=self.load_splash_preferences()
        self.splash_cache_root=self.engine.config_dir/'pars-motion'/'boot-splash-artwork'
        self.color_manager=IconColors(self.engine.config_dir)
        self.artwork_manager=IconArtwork(self.engine.config_dir)
        self.sddm_manager=SddmManager()
        self.sound_manager=SoundManager(home=self.engine.home,config_dir=self.engine.config_dir)
        self.wallpaper_manager=WallpaperManager(home=self.engine.home)
        self.theme_manager=ThemeManager(home=self.engine.home,config_dir=self.engine.config_dir,state_dir=self.engine.state.parent)
        self.capsule = capsule_controller or CapsuleController(home=self.engine.home, config_dir=self.engine.config_dir)
        self.capsule_state = CapsuleState()
        self.shake = shake_controller or FastShakeController(home=self.engine.home, config_dir=self.engine.config_dir)
        self.shake_state = CapsuleState()
        self.wind=wind_controller or WindController(home=self.engine.home,config_dir=self.engine.config_dir)
        self.wind_state=CapsuleState()
        self.theme_scan={}
        self.themeCombos={}
        self.language_path=Path(language_path) if language_path is not None else i18n.preference_path(getattr(self.engine,'config_dir',None))
        self.language_mode=language if language in i18n.MODES else i18n.load_mode(self.language_path)
        self.language=i18n.resolve(self.language_mode)
        self.process=None; self.result_dir=None; self.last_log=''; self.info={}
        self.result_kind=None; self._refreshing=True; self._columns=0
        self._footer_effect_followup=False
        self.setWindowTitle('Pars Motion v'+__version__); self.resize(1120,780); self.setMinimumSize(760,540)
        self.ui_icon_dir=Path(__file__).resolve().parent.parent/'assets'/'ui'
        self.ui_theme_dark=self.palette().window().color().lightness()<128
        icon=Path(__file__).parent.parent/'assets/pars-motion.svg'
        self.setWindowIcon(QIcon(str(icon)) if icon.is_file() else QIcon.fromTheme('preferences-desktop-effects'))
        self.timer=QTimer(self); self.timer.setInterval(350); self.timer.timeout.connect(self.poll_process)
        self.build()
        self.refresh(True)

    def t(self,key,**values):return i18n.message(self.language,key,**values)

    def label(self,text='',size=None,bold=False,small=False):
        l=QLabel(text); l.setTextFormat(Qt.TextFormat.PlainText); l.setWordWrap(True)
        f=l.font()
        if size is not None:f.setPointSizeF(size)
        elif small:f.setPointSizeF(max(9.,f.pointSizeF()-1))
        f.setBold(bold); l.setFont(f)
        if small:l.setProperty('secondary',True)
        return l

    def button(self,key,slot,primary=False,icon=None,danger=False):
        b=QPushButton(self.t(key)); b.clicked.connect(slot)
        b.setObjectName('primary' if primary else 'danger' if danger else 'secondary')
        if icon:b.setIcon(QIcon.fromTheme(icon))
        b.setCursor(Qt.CursorShape.PointingHandCursor); return b

    def ui_icon(self,name):
        suffix='dark' if self.ui_theme_dark else 'light'
        path=self.ui_icon_dir/(name+'-'+suffix+'.png')
        return QIcon(str(path)) if path.is_file() else QIcon()

    def apply_ui_theme(self):
        self.ui_theme_dark=self.palette().window().color().lightness()<128
        self.setStyleSheet(stylesheet_for(self.ui_theme_dark,self.ui_icon_dir))
        for name in ('grubAdvancedToggle','splashAdvancedToggle'):
            toggle=getattr(self,name,None)
            if toggle is not None:toggle.setIcon(self.ui_icon('chevron-down' if toggle.isChecked() else 'chevron-right'))
        for widget_type in (QPushButton,QToolButton,QComboBox,QCheckBox,QRadioButton,QSlider):
            for widget in self.findChildren(widget_type):
                widget.setCursor(Qt.CursorShape.PointingHandCursor)

    def card(self):
        f=QFrame(); f.setObjectName('card'); v=QVBoxLayout(f)
        v.setContentsMargins(14,12,14,12); v.setSpacing(8); return f,v

    def page(self,key,icon):
        scroll=QScrollArea(); scroll.setWidgetResizable(True); scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        content=QWidget(); scroll.setWidget(content); v=QVBoxLayout(content)
        v.setContentsMargins(2,4,8,8); v.setSpacing(14)
        self.tabs.addTab(scroll,QIcon.fromTheme(icon),self.t(key)); return scroll,v

    def build(self):
        self._refreshing=True; self.rows={}; self.checks={}; self.groups={}; self.themeCombos={}; self._columns=0; self._reflow_key=None
        if hasattr(self,'soundPage'):self.soundPage.stop()
        if hasattr(self,'sddmPage'):self.sddmPage.stop()
        if hasattr(self,'wallpaperPage'):self.wallpaperPage.stop()
        if hasattr(self,'grubGallery'):self.grubGallery.stop()
        old=self.takeCentralWidget()
        if old is not None:old.deleteLater()
        root=QWidget(); root.setObjectName('root'); self.setCentralWidget(root)
        outer=QVBoxLayout(root); outer.setContentsMargins(0,0,0,0); outer.setSpacing(0)
        body=QHBoxLayout(); body.setContentsMargins(0,0,0,0); body.setSpacing(0); outer.addLayout(body,1)
        sidebar=QFrame(); sidebar.setObjectName('sidebar'); sidebar.setFixedWidth(202)
        side=QVBoxLayout(sidebar); side.setContentsMargins(12,20,12,14); side.setSpacing(8)
        brand=QHBoxLayout(); logo=QLabel(); logo.setPixmap(self.windowIcon().pixmap(32,32)); brand.addWidget(logo)
        brand.addWidget(self.label('Pars Motion',13,True),1); side.addLayout(brand)
        side.addWidget(self.label('v'+__version__,small=True)); side.addSpacing(20)
        self.navButtons=[]; self.navGroup=QButtonGroup(sidebar); self.navGroup.setExclusive(True)
        navScroll=QScrollArea();navScroll.setWidgetResizable(True);navScroll.setFrameShape(QFrame.Shape.NoFrame);navScroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        navContent=QWidget();navScroll.setWidget(navContent);navLayout=QVBoxLayout(navContent);navLayout.setContentsMargins(0,0,0,0);navLayout.setSpacing(6)
        for i,(key,icon) in enumerate((('animations','preferences-desktop-effects'),('appearance','preferences-desktop-theme'),('maintenance','document-revert'),('sounds_page','preferences-desktop-sound'),('colors_page','preferences-desktop-color'),('sddm_page','preferences-system-login'),('wallpaper_page','preferences-desktop-wallpaper'),('grub_preview_title','computer'),('window_layout_title','view-grid'))):
            button=QPushButton(self.t(key)); button.setObjectName('nav'); button.setCheckable(True); button.setIcon(QIcon.fromTheme(icon)); button.setAccessibleName(self.t(key)); button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.clicked.connect(lambda _checked=False,index=i:self.tabs.setCurrentIndex(index)); self.navGroup.addButton(button,i); self.navButtons.append(button); navLayout.addWidget(button)
        sidebar.setFixedWidth(max(190,min(245,max(b.sizeHint().width() for b in self.navButtons)+38)))
        self.navButtons[0].setChecked(True); navLayout.addStretch(1);side.addWidget(navScroll,1)
        side.addWidget(self.label(self.t('language'),small=True))
        self.languageBox=QComboBox(); self.languageBox.setAccessibleName(self.t('language')); self.languageBox.addItem(self.t('auto_language'),'auto')
        for code,name in i18n.LANGUAGES.items():self.languageBox.addItem(name,code)
        self.languageBox.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon); self.languageBox.setMinimumContentsLength(7)
        self.languageBox.setCurrentIndex(max(0,self.languageBox.findData(self.language_mode))); self.languageBox.currentIndexChanged.connect(self.change_language); side.addWidget(self.languageBox)
        self.sidebarSystem=self.label('',small=True); side.addWidget(self.sidebarSystem); body.addWidget(sidebar)
        main=QWidget(); main.setObjectName('main'); area=QVBoxLayout(main); area.setContentsMargins(18,16,16,10); area.setSpacing(10); body.addWidget(main,1)
        heading=QHBoxLayout(); self.pageTitle=self.label(self.t('animations'),23,True); heading.addWidget(self.pageTitle,1)
        self.activeCount=self.label('',small=True); self.activeCount.setAlignment(Qt.AlignmentFlag.AlignRight); heading.addWidget(self.activeCount); area.addLayout(heading)
        self.banner=QFrame(); self.banner.setObjectName('banner'); bl=QVBoxLayout(self.banner); bl.setContentsMargins(12,7,12,7); bl.setSpacing(3)
        self.bannerTitle=self.label('',11,True); self.bannerText=self.label('',small=True); bl.addWidget(self.bannerTitle); bl.addWidget(self.bannerText); area.addWidget(self.banner)
        self.progress=QProgressBar(); self.progress.setRange(0,0); self.progress.setTextVisible(False); self.progress.setFixedHeight(4); self.progress.hide(); area.addWidget(self.progress)
        self.quickBar=QWidget(); self.quickTools=QVBoxLayout(self.quickBar); self.quickTools.setContentsMargins(0,0,0,0); self.quickTools.setSpacing(6); area.addWidget(self.quickBar)
        self.tabs=QTabWidget(); self.tabs.setDocumentMode(True); self.tabs.tabBar().hide(); area.addWidget(self.tabs,1)
        self.pages=self.tabs; self.page_ids={'home':0,'apps':0,'tray':0,'appearance':1,'backup':2,'sounds':3,'colors':4,'sddm':5,'wallpapers':6,'grub':7,'window_layout':8}
        self.build_animations(); self.build_appearance(); self.build_maintenance()
        _,sound_layout=self.page('sounds_page','preferences-desktop-sound'); self.soundPage=SoundPage(self,self.sound_manager); sound_layout.addWidget(self.soundPage); sound_layout.addStretch(1)
        _,color_layout=self.page('colors_page','preferences-desktop-color'); self.colorPage=ColorPage(self,self.color_manager);color_layout.addWidget(self.colorPage)
        _,sddm_layout=self.page('sddm_page','preferences-system-login'); self.sddmPage=SddmPage(self,self.sddm_manager);sddm_layout.addWidget(self.sddmPage)
        _,wallpaper_layout=self.page('wallpaper_page','preferences-desktop-wallpaper'); self.wallpaperPage=WallpaperPage(self,self.wallpaper_manager);wallpaper_layout.addWidget(self.wallpaperPage)
        self.build_grub()
        self.build_window_layout()
        self.tabs.currentChanged.connect(self.tab_changed)
        footer=QFrame(); footer.setObjectName('footer'); fl=QHBoxLayout(footer); fl.setContentsMargins(16,12,16,12); fl.setSpacing(8)
        self.footerText=self.label('',11,True); self.footerText.setToolTip(self.t('short_hint')); fl.addWidget(self.footerText,1)
        self.footerHint=self.label('',small=True); self.footerHint.hide()
        self.discardButton=self.button('discard',self.discard_current_page); fl.addWidget(self.discardButton)
        self.reviewButton=self.button('review',self.review,icon='document-preview'); fl.addWidget(self.reviewButton)
        self.applyButton=self.button('panel_setup',self.apply_current_page,primary=True,icon='dialog-ok-apply'); fl.addWidget(self.applyButton)
        self.footer=footer
        outer.addWidget(footer)
        self.saveShortcut=QShortcut(QKeySequence('Ctrl+S'),root); self.saveShortcut.activated.connect(self.save_current_page)
        self.findShortcut=QShortcut(QKeySequence('Ctrl+F'),root); self.findShortcut.activated.connect(self.focus_search)
        self.apply_ui_theme()
        self._refreshing=False
        self.reflow()

    def focus_search(self):
        if self.tabs.currentIndex()==3:self.soundPage.search.setFocus(); self.soundPage.search.selectAll()
        elif self.tabs.currentIndex()==6:self.wallpaperPage.search.setFocus(); self.wallpaperPage.search.selectAll()
        else:self.tabs.setCurrentIndex(0); self.searchBox.setFocus(); self.searchBox.selectAll()

    def save_current_page(self):
        if self.tabs.currentIndex()==7:self.grubApplyButton.click()
        elif self.tabs.currentIndex()==8:self.window_layout_save()
        else:self.applyButton.click()

    def apply_current_page(self):
        # The footer is page-scoped; do not silently activate system-wide
        # selections from hidden pages. Immediate action buttons remain explicit.
        if self.process is not None or self.wallpaperPage.busy:return
        page=self.tabs.currentIndex()
        if page==8:return
        if page==1:ui_model.apply_appearance_footer(self,reveal_changed=self.titlebarPage.dirty())
        elif page==3:self.soundPage.apply()
        elif page==4:self.colorPage.apply()
        elif page==5:self.sddmPage.apply()
        elif page==6:self.wallpaperPage.apply()
        elif page==7:ui_model.apply_grub_footer(self)
        elif page==0:ui_model.apply_effects_footer(self)
        else:self.apply()

    def inline_color_keys(self):
        return tuple(k for k in ('control','terminal') if self.colorPage.dirty_one(k))

    def glass_dirty(self):
        state=self.info.get('control_glass',{})
        return bool(state.get('available') and state.get('state') in ('on','off') and
                    self.controlGlassProfileBox.currentData()!=self.glass_saved_profile)

    def apply_inline_effects(self):
        if self.process is not None or self.wallpaperPage.busy:return
        keys=self.inline_color_keys()
        if keys:
            if not self.colorPage.apply_keys(keys):
                self.result_kind='failed';self.update_banner();return
            self.result_kind='saved';self.update_banner()
        if self.glass_dirty() and self.controlGlassButton.isEnabled():
            # Exactly the same confirmation and native command as the card.
            self.change_control_glass()

    def discard_current_page(self):
        page=self.tabs.currentIndex()
        if page==1:
            self.titlebarPage.refresh()
            self.refresh_themes(preserve=False)
        elif page==3:self.soundPage.discard()
        elif page==4:self.colorPage.discard()
        elif page==5:self.sddmPage.discard()
        elif page==6:self.wallpaperPage.discard()
        elif page==7:self.refresh_grub_choices(reset=True)
        else:
            self.discard()
            if page==0:
                self.colorPage.discard_keys(('control','terminal'))
                self.controlGlassProfileBox.setCurrentIndex(max(0,self.controlGlassProfileBox.findData(self.glass_saved_profile)))
                self.update_controls()

    def build_animations(self):
        self.animationScroll,v=self.page('animations','preferences-desktop-effects')
        tools=QHBoxLayout(); tools.setSpacing(7); self.quickTools.addLayout(tools)
        self.searchBox=QLineEdit(); self.searchBox.setPlaceholderText(self.t('search')); self.searchBox.setAccessibleName(self.t('search')); self.searchBox.setClearButtonEnabled(True); self.searchBox.setMinimumWidth(100); self.searchBox.textChanged.connect(self.reflow)
        self.selectAll=self.button('quick_all',lambda:self.bulk(True),primary=True,icon='dialog-ok-apply'); self.selectAll.setToolTip(self.t('quick_on_help')); tools.addWidget(self.selectAll)
        self.clearAll=self.button('quick_off',lambda:self.bulk(False),icon='media-playback-stop'); self.clearAll.setToolTip(self.t('quick_off_help')); tools.addWidget(self.clearAll)
        self.quickMenu=QToolButton();self.quickMenu.setObjectName('quickMenu');self.quickMenu.setText(self.t('quick_setup'));self.quickMenu.setAccessibleName(self.t('quick_setup'));self.quickMenu.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        menu=QMenu(self.quickMenu);menu.addAction(self.t('quick_panel'),lambda:self.bulk(True,'panel'));menu.addAction(self.t('quick_desktop'),lambda:self.bulk(True,'desktop'));menu.addAction(self.t('quick_recommended'),self.apply_recommended);self.quickMenu.setMenu(menu);tools.addWidget(self.quickMenu)
        tools.addStretch(1)
        self.iconUpdate=self.button('icon_update',self.refresh_icons,icon='view-refresh'); self.iconUpdate.setToolTip(self.t('icon_update_tip')); self.quickTools.addWidget(self.iconUpdate,0,Qt.AlignmentFlag.AlignLeft)
        self.quickRefresh=self.button('refresh',lambda:self.refresh(False),icon='view-refresh'); self.quickRefresh.setText('' if not self.quickRefresh.icon().isNull() else self.t('refresh')); self.quickRefresh.setAccessibleName(self.t('refresh')); self.quickRefresh.setToolTip(self.t('refresh')); tools.addWidget(self.quickRefresh)
        self.cursorContainer=QWidget(); cv=QVBoxLayout(self.cursorContainer); cv.setContentsMargins(0,0,0,0); cv.setSpacing(8)
        cv.addWidget(self.label(self.t('mouse_section'),16,True)); self.cursorGrid=QGridLayout(); self.cursorGrid.setContentsMargins(0,0,0,0); self.cursorGrid.setSpacing(10); cv.addLayout(self.cursorGrid)
        self.nativeCards={}
        self.build_cursor_card('capsule','Capsule Scroll','mouse_scroll_short')
        self.build_cursor_card('shake','Fast Shake Vector','mouse_shake_short')
        self.desktopContainer=QWidget(); dv=QVBoxLayout(self.desktopContainer); dv.setContentsMargins(0,0,0,0); dv.setSpacing(8)
        dv.addWidget(self.label(self.t('desktop_section'),16,True));self.desktopGrid=QGridLayout();dv.addLayout(self.desktopGrid)
        self.build_cursor_card('wind','Pars Wind Shift','wind_description')
        self.desktopGrid.addWidget(self.nativeCards['wind']['card'],0,0);v.addWidget(self.desktopContainer)
        # Keep detailed explanations on the relevant card and footer, not in the grid.
        for group,keys in [('apps',ui_model.GROUPS['apps']),('tray',ui_model.GROUPS['tray']),('clock_section',('clock',))]:
            container=QWidget(); col=QVBoxLayout(container); col.setContentsMargins(0,0,0,0); col.setSpacing(8)
            col.addWidget(self.label(self.t(group),16,True)); grid=QGridLayout(); grid.setContentsMargins(0,0,0,0); grid.setSpacing(10); col.addLayout(grid)
            self.groups[group]=(container,grid,keys)
            for key in keys:self.add_feature(key)
            v.addWidget(container)
        v.insertWidget(2,self.cursorContainer)
        self.emptySearch=self.label(self.t('empty_search'),13,True); self.emptySearch.hide(); v.addWidget(self.emptySearch); v.addStretch(1)
        jumps=QHBoxLayout(); jumps.setSpacing(8); jumps.addWidget(self.searchBox,1)
        self.sectionBox=QComboBox(); self.sectionBox.setAccessibleName(self.t('category_filter')); self.sectionBox.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon); self.sectionBox.setMinimumContentsLength(15); self.sectionBox.addItem(self.t('all_categories'),'all')
        for key,label in [('mouse','mouse_section'),('desktop','desktop_section'),('apps','apps'),('tray','tray'),('clock_section','clock_section')]:self.sectionBox.addItem(self.t(label),key)
        self.sectionBox.currentIndexChanged.connect(self.jump_selected); jumps.addWidget(self.sectionBox); self.quickTools.addLayout(jumps)
        self.animationScroll.viewport().installEventFilter(self)

    def jump_selected(self,index):
        self.reflow(); self.animationScroll.verticalScrollBar().setValue(0)

    def jump_effects(self,key):
        self.searchBox.clear(); self.sectionBox.setCurrentIndex(max(0,self.sectionBox.findData(key))); self.reflow()

    def tab_changed(self,index):
        self.quickBar.setVisible(index==0); self.pageTitle.setText(self.tabs.tabText(index)); self.navButtons[index].setChecked(True)
        # GRUB and Plymouth have separate, explicit actions inside their own
        # sections. Hide the generic page footer here so a GRUB button never
        # appears beside the Plymouth activation button while scrolling.
        if hasattr(self,'footer'):self.footer.setVisible(index not in (7,8))
        self.activeCount.setVisible(index==0)
        if not self._refreshing:
            if index==0:self.refresh_cursors()
            if index in (0,1,4):self.refresh_color_display()
            if index==7:self.refresh_grub_choices();self.refresh_boot_splash()
            else:self.grubGallery.stop()
            if index==8:self.refresh_window_layout_status()
            if index==1:self.titlebarPage.refresh(preserve=True)
            if index==3:self.soundPage.reload()
            else:self.soundPage.stop()
            if index==5:self.sddmPage.reload()
            else:self.sddmPage.stop()
            if index==6:self.wallpaperPage.reload()
            else:self.wallpaperPage.stop()
            self.update_controls()

    def add_feature(self,key):
        title,description=i18n.feature(self.language,key)
        f,c=self.card(); f.setToolTip(description); f.setSizePolicy(QSizePolicy.Policy.Expanding,QSizePolicy.Policy.Preferred)
        main=QHBoxLayout(); main.setSpacing(12)
        preview=MotionPreview(key); preview.setAccessibleName(title+' — '+self.t('demo_only')); preview.setToolTip(description)
        if key=='launcher':preview.set_launcher_style(self.info.get('launcher_style','pars-paw'))
        if key=='control':preview.set_control_style(self.info.get('control_style',patches.CONTROL_DEFAULT))
        if key=='terminal':preview.set_terminal_style(self.info.get('terminal_style',patches.TERMINAL_DEFAULT))
        if key=='hover':
            preview.setMinimumSize(78,96); preview.setMaximumSize(16777215,96)
            preview.setSizePolicy(QSizePolicy.Policy.Expanding,QSizePolicy.Policy.Fixed)
        else:
            preview.setFixedSize(78,68); main.addWidget(preview,0,Qt.AlignmentFlag.AlignVCenter)
        text=QVBoxLayout(); text.setSpacing(5); text.addWidget(self.label(title,12,True)); status=self.label('',small=True); status.setToolTip(description); text.addWidget(status); main.addLayout(text,1); c.addLayout(main)
        actions=QHBoxLayout(); actions.setSpacing(8)
        if key in ('wifi','sound'):
            slider=QSlider(Qt.Orientation.Horizontal); slider.setRange(0,100); slider.setValue(75 if key=='wifi' else 65); slider.setAccessibleName(title+' — '+self.t('demo_level')); slider.setToolTip(self.t('demo_only'))
            amount=self.label(str(slider.value())+'%',small=True); amount.setMinimumWidth(35)
            slider.valueChanged.connect(preview.set_value); slider.valueChanged.connect(lambda val,l=amount:l.setText(f'{val}%'))
            actions.addWidget(self.label(self.t('demo_level'),small=True)); actions.addWidget(slider,1); actions.addWidget(amount)
            demo=None
        else:
            demo=self.button('next_minute' if key=='clock' else 'try',preview.play,icon='media-playback-start'); demo.setToolTip(self.t('demo_only')); actions.addWidget(demo); actions.addStretch(1)
        toggle=QPushButton(self.t('off')); toggle.setObjectName('toggle'); toggle.setCheckable(True); toggle.setAccessibleName(title); toggle.setCursor(Qt.CursorShape.PointingHandCursor); toggle.toggled.connect(self.selection_changed); main.addWidget(toggle,0,Qt.AlignmentFlag.AlignVCenter)
        if key=='launcher':
            c.addWidget(self.label(self.t('launcher_style'),small=True))
            self.launcherStyleBox=QComboBox(); self.launcherStyleBox.setAccessibleName(self.t('launcher_style')); self.launcherStyleBox.setToolTip(self.t('launcher_style_tip'))
            for style in patches.LAUNCHER_STYLES:self.launcherStyleBox.addItem(i18n.launcher_style(self.language,style),style)
            self.launcherStyleBox.currentIndexChanged.connect(self.launcher_changed); c.addWidget(self.launcherStyleBox)
        if key=='control':
            c.addWidget(self.label(self.t('control_style'),small=True))
            self.controlStyleBox=QComboBox(); self.controlStyleBox.setAccessibleName(self.t('control_style')); self.controlStyleBox.setToolTip(self.t('control_style_tip'))
            for style in patches.CONTROL_STYLES:self.controlStyleBox.addItem(patches.CONTROL_LABELS[style],style)
            self.controlStyleBox.currentIndexChanged.connect(self.control_changed); c.addWidget(self.controlStyleBox)
            c.addWidget(self.label(self.t("control_color"),small=True))
            self.controlColorBox=QComboBox(); self.controlColorBox.setMinimumContentsLength(14); self.controlColorBox.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
            self.controlColorBox.setAccessibleName(self.t("control_color")); self.controlColorBox.setToolTip(self.t("colors_choice_hint"))
            self.controlColorBox.activated.connect(lambda index:self.colorPage.choose("control",index,self.controlColorBox)); c.addWidget(self.controlColorBox)
            color_actions=QHBoxLayout(); self.controlColorApply=self.button("control_color_apply",lambda:self.colorPage.apply_one("control")); color_actions.addWidget(self.controlColorApply)
            self.controlColorReset=self.button("colors_reset_one",lambda:self.colorPage.reset_one("control")); color_actions.addWidget(self.controlColorReset); color_actions.addStretch(1); c.addLayout(color_actions)
            c.addWidget(self.label(self.t('control_glass_profile'),small=True))
            self.controlGlassProfileBox=QComboBox(); self.controlGlassProfileBox.setAccessibleName(self.t('control_glass_profile'))
            for label,profile in (('Cupertino Glass V12','cupertino'),('Modular Glass V16','modular'),('Rounded Glass V17','rounded'),('Native Glass V11','native'),('Optical Glass V10','v10')):
                self.controlGlassProfileBox.addItem(label,profile)
            self._glass_profile_status=None; self.glass_saved_profile='cupertino'
            self.controlGlassProfileBox.currentIndexChanged.connect(self.selection_changed); c.addWidget(self.controlGlassProfileBox)
            self.controlGlassButton=self.button("control_glass_on",self.change_control_glass)
            self.controlGlassButton.setToolTip(self.t("control_glass_hint")); c.addWidget(self.controlGlassButton)

        if key=='terminal':
            c.addWidget(self.label(self.t('terminal_style'),small=True))
            self.terminalStyleBox=QComboBox(); self.terminalStyleBox.setAccessibleName(self.t('terminal_style')); self.terminalStyleBox.setToolTip(self.t('terminal_style_tip'))
            for style in patches.TERMINAL_STYLES:self.terminalStyleBox.addItem(patches.TERMINAL_LABELS[style],style)
            self.terminalStyleBox.currentIndexChanged.connect(self.terminal_changed); c.addWidget(self.terminalStyleBox)
            c.addWidget(self.label(self.t("terminal_color"),small=True))
            self.terminalColorBox=QComboBox(); self.terminalColorBox.setMinimumContentsLength(14); self.terminalColorBox.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
            self.terminalColorBox.setAccessibleName(self.t("terminal_color")); self.terminalColorBox.setToolTip(self.t("colors_choice_hint"))
            self.terminalColorBox.activated.connect(lambda index:self.colorPage.choose("terminal",index,self.terminalColorBox)); c.addWidget(self.terminalColorBox)
            color_actions=QHBoxLayout(); self.terminalColorApply=self.button("terminal_color_apply",lambda:self.colorPage.apply_one("terminal")); color_actions.addWidget(self.terminalColorApply)
            self.terminalColorReset=self.button("colors_reset_one",lambda:self.colorPage.reset_one("terminal")); color_actions.addWidget(self.terminalColorReset); color_actions.addStretch(1); c.addLayout(color_actions)
        if key=='hover':
            c.addWidget(preview)
            self.waveStyleBox=QComboBox(); self.waveStyleBox.setAccessibleName(self.t('wave_style')); self.waveStyleBox.setToolTip(self.t('wave_style_tip'))
            for style in patches.WAVE_STYLES:self.waveStyleBox.addItem(self.t('wave_'+style),style)
            self.waveStyleBox.currentIndexChanged.connect(lambda _i,b=self.waveStyleBox,v=preview:v.set_wave_style(b.currentData() or "follow")); self.waveStyleBox.currentIndexChanged.connect(self.selection_changed); c.addWidget(self.waveStyleBox)
        c.addLayout(actions)
        if key=='settings':
            style_row=QHBoxLayout(); self.gearBox=QComboBox(); self.gearBox.setIconSize(QSize(24,24)); self.gearBox.setAccessibleName(self.t('gear_style')); self.gearBox.setToolTip(self.t('gear_style_tip'))
            for style in patches.GEAR_STYLES:
                name=self.t('gear_classic') if style=='classic' else {'gear':'Gear','cogwheel':'Cogwheel','settings':'Settings'}[style]
                if style=='classic':self.gearBox.addItem(QIcon.fromTheme('preferences-system'),name,style)
                else:self.gearBox.addItem(QIcon(str(Path(__file__).parent/'gear_art'/(style+'.png'))),name,style)
            self.gearBox.currentIndexChanged.connect(self.gear_changed); self.gearBox.setParent(f); self.gearBox.hide()
            self.gearChoices={}; self.gearChoiceGroup=QButtonGroup(f); self.gearChoiceGroup.setExclusive(True)
            c.addWidget(self.label(self.t('gear_style'),small=True))
            for i,style in enumerate(patches.GEAR_STYLES):
                tile=QToolButton(f); tile.setObjectName('gearChoice'); tile.setCheckable(True); tile.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon); tile.setIconSize(QSize(34,34)); tile.setSizePolicy(QSizePolicy.Policy.Expanding,QSizePolicy.Policy.Fixed)
                tile.setText({'classic':'Soft Gear','gear':'Gear','cogwheel':'Cogwheel','settings':'Settings'}[style]); tile.setAccessibleName(self.gearBox.itemText(i)); tile.setToolTip(self.gearBox.itemText(i)); tile.setCursor(Qt.CursorShape.PointingHandCursor)
                if style=='classic':tile.setIcon(QIcon(preview.grab()))
                else:tile.setIcon(self.gearBox.itemIcon(i))
                tile.clicked.connect(lambda _checked=False,k=style:self.gearBox.setCurrentIndex(self.gearBox.findData(k)))
                self.gearChoiceGroup.addButton(tile,i); self.gearChoices[style]=tile; style_row.addWidget(tile,1)
            self.gearChoices['classic'].setChecked(True); c.addLayout(style_row)
        if key=='folder':
            self.colorPreview=preview; self.paletteBox=QComboBox(); self.paletteBox.setAccessibleName(self.t('folder_palette')); self.paletteBox.setToolTip(self.t('palette_hint'))
            for palette,hexcolor in patches.PALETTES.items():
                name=self.t('palette_'+palette)
                if hexcolor:
                    px=QPixmap(20,20); px.fill(QColor(hexcolor)); self.paletteBox.addItem(QIcon(px),name,palette)
                else:self.paletteBox.addItem(name,palette)
            self.paletteBox.currentIndexChanged.connect(self.palette_changed); c.addWidget(self.paletteBox)
        if key=='clock':
            self.google=QCheckBox(self.t('font_choice')); self.google.toggled.connect(self.selection_changed); c.addWidget(self.google)
            self.fontStatus=self.label('',small=True); c.addWidget(self.fontStatus)
        artwork_button=None
        if key in ARTWORK_KEYS:
            artwork_button=self.button('artwork_choose',lambda _=False,k=key:self.colorPage.edit_artwork(k),icon='image-x-generic');c.addWidget(artwork_button)
        self.checks[key]=toggle; self.rows[key]={'card':f,'status':status,'preview':preview,'demo':demo,'artwork_button':artwork_button,'search':(key+' '+title+' '+description+(' gear cogwheel' if key=='settings' else ' '+' '.join(patches.CONTROL_LABELS.values()) if key=='control' else ' '+' '.join(patches.TERMINAL_LABELS.values()) if key=='terminal' else '')).casefold()}

    def reflow(self,*_):
        if not hasattr(self,'animationScroll') or not hasattr(self,'emptySearch'):return
        query=self.searchBox.text().casefold().strip(); category=self.sectionBox.currentData() if hasattr(self,'sectionBox') else 'all'; width=self.animationScroll.viewport().width(); columns,cursor_columns=ui_model.gallery_columns(width)
        reflow_key=(query,category,columns,cursor_columns)
        if reflow_key==self._reflow_key:return
        self._reflow_key=reflow_key
        total=0
        if hasattr(self,'nativeCards'):
            mouse=[self.nativeCards[k] for k in ('capsule','shake')]
            for n in mouse:self.cursorGrid.removeWidget(n['card'])
            visible=[n for n in mouse if ui_model.matches_gallery('mouse',category,n['search'],query)]
            for n in mouse:n['card'].setVisible(n in visible)
            wind=self.nativeCards['wind'];show_wind=ui_model.matches_gallery('desktop',category,wind['search'],query)
            wind['card'].setVisible(show_wind);self.desktopContainer.setVisible(show_wind);total+=int(show_wind)
            for i,n in enumerate(visible):self.cursorGrid.addWidget(n['card'],i//cursor_columns,i%cursor_columns)
            for i in range(2):self.cursorGrid.setColumnStretch(i,1 if i<cursor_columns else 0)
            self.cursorContainer.setVisible(bool(visible));total+=len(visible)
        for group,(container,grid,keys) in self.groups.items():
            for key in keys:grid.removeWidget(self.rows[key]['card'])
            visible=[k for k in keys if ui_model.matches_gallery(group,category,self.rows[k]['search'],query)]
            for key in keys:self.rows[key]['card'].setVisible(key in visible)
            for index,key in enumerate(visible):grid.addWidget(self.rows[key]['card'],index//columns,index%columns)
            for i in range(3):grid.setColumnStretch(i,1 if i<columns else 0)
            container.setVisible(bool(visible));total+=len(visible)
        self.emptySearch.setVisible(total==0); self._columns=(columns,cursor_columns)

    def eventFilter(self,obj,event):
        if hasattr(self,'animationScroll') and obj is self.animationScroll.viewport() and event.type()==QEvent.Type.Resize:
            width=event.size().width(); columns=ui_model.gallery_columns(width)
            if columns!=self._columns:QTimer.singleShot(0,self.reflow)
        return super().eventFilter(obj,event)

    def build_appearance(self):
        _,v=self.page('appearance','preferences-desktop-theme')

        f,c=self.card(); c.addWidget(self.label(self.t('theme_accent'),16,True)); accent_row=QHBoxLayout(); self.accentBox=QComboBox(); self.accentBox.setMinimumContentsLength(10); self.accentBox.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon); self.accentBox.setAccessibleName(self.t('theme_accent'))
        self.accentBox.addItem(self.t('theme_accent_auto'),'auto')
        for name,color in patches.PALETTES.items():
            if color:self.accentBox.addItem(ColorPage.swatch(color),self.t('palette_'+name)+' · '+color,color)
        self.theme_scan=self.theme_manager.scan(QStyleFactory.keys())
        current_accent=self.theme_scan.get('current',{}).get('accent','auto'); idx=self.accentBox.findData(current_accent)
        if idx<0 and current_accent!='auto':self.accentBox.addItem(ColorPage.swatch(current_accent),current_accent,current_accent);idx=self.accentBox.findData(current_accent)
        self.accentBox.setCurrentIndex(max(0,idx));self.update_accent_swatch(self.color_defaults());self.accentBox.currentIndexChanged.connect(self.theme_selection_changed);accent_row.addWidget(self.accentBox,1)
        self.customAccentButton=self.button('theme_short_custom',self.choose_custom_accent); self.customAccentButton.setToolTip(self.t('theme_choose_color'));accent_row.addWidget(self.customAccentButton);c.addLayout(accent_row);self.accentBox.setToolTip(self.t('theme_accent_help'));v.addWidget(f)

        f,c=self.card(); c.addWidget(self.label(self.t('theme_recommendations'),16,True)); f.setToolTip(self.t('theme_intro'))
        self.themeRecommended=self.button('theme_use_recommended',self.theme_select_recommended); c.addWidget(self.themeRecommended,0,Qt.AlignmentFlag.AlignLeft)
        grid=QGridLayout(); grid.setHorizontalSpacing(12); grid.setVerticalSpacing(8)
        theme_rows=[('icons','theme_icons','icons','Tela'),('cursor','theme_cursor','cursors','Material Cursors'),('decoration','theme_decoration','decorations','__store__:decoration'),('plasma','theme_plasma','plasma','Ant-Dark'),('application','theme_application','application','Darkly'),('gtk','theme_gtk','gtk','Graphite-Blue-Light-Compact'),('colorscheme','theme_colorscheme','colorscheme',self.theme_scan.get('current',{}).get('colorscheme','BreezeDark'))]
        for row,(key,label_key,list_key,recommended) in enumerate(theme_rows):
            lab=self.label(self.t(label_key),12,True); combo=QComboBox(); combo.setMinimumContentsLength(12); combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon); combo.setAccessibleName(self.t(label_key))
            self._populate_theme_combo(combo,key,list_key,recommended)
            combo.currentIndexChanged.connect(self.theme_selection_changed)
            manage=QPushButton(self.t('theme_manage'))
            manage.setIcon(QIcon.fromTheme('configure'))
            manage.clicked.connect(lambda checked=False,k=key:self.open_theme_kcm(k))
            lab.setMaximumWidth(145); grid.addWidget(lab,row,0); grid.addWidget(combo,row,1); grid.addWidget(manage,row,2)
            self.themeCombos[key]=combo
        grid.setColumnStretch(1,1); c.addLayout(grid)
        stores=QPushButton(self.t('theme_stores')); stores.setIcon(QIcon.fromTheme('internet-web-browser')); menu=QMenu(stores)
        store_buttons=[('icons','theme_tela'),('cursor','theme_material'),('decoration','theme_decoration_store'),('plasma','theme_plasma_store'),('darkly','theme_darkly_store'),('gtk','theme_graphite_store')]
        for key,label_key in store_buttons:
            action=menu.addAction(self.t(label_key)); action.triggered.connect(lambda checked=False,k=key:self.open_theme_store(k))
        stores.setMenu(menu); stores.setToolTip(self.t('theme_unknown_store'))
        tr=QHBoxLayout(); tr.addWidget(stores); self.themeInstallButton=self.button('theme_short_install',self.install_theme_assets,icon='download'); self.themeInstallButton.setToolTip(self.t('theme_install_assets')); tr.addWidget(self.themeInstallButton); tr.addStretch(1); c.addLayout(tr)
        self.themeStatus=self.label('',small=True); self.themeStatus.setToolTip(self.t('theme_apply_help')); self.themeStatus.hide(); c.addWidget(self.themeStatus)
        theme_actions=QHBoxLayout(); self.themeRefreshButton=self.button('theme_short_refresh',lambda:self.refresh_themes(),icon='view-refresh'); self.themeRefreshButton.setToolTip(self.t('theme_refresh')); theme_actions.addWidget(self.themeRefreshButton); self.themeRestoreButton=self.button('theme_short_restore',self.restore_appearance,icon='edit-undo'); self.themeRestoreButton.setToolTip(self.t('theme_restore')); theme_actions.addWidget(self.themeRestoreButton); theme_actions.addStretch(1); c.addLayout(theme_actions)
        v.addWidget(f)
        from .titlebar_page import TitlebarPage
        self.titlebarPage=TitlebarPage(self,v)
        v.addStretch(1)

    def build_grub(self):
        grubScroll,v=self.page('grub_preview_title','computer')
        self.grubCard,c=self.card()
        c.addWidget(self.label(self.t('grub_intro'),small=True))
        c.addWidget(self.label(self.t('grub_step_choose'),13,True))
        from .grub_native import profiles as grub_profiles
        # Keep the selection model for migration and transaction logic, but
        # let the visual gallery be the only visible theme selector.
        self.grubThemeBox=QComboBox(self.grubCard)
        self.grubThemeBox.addItem(self.t('grub_keep'),None)
        for slug,profile in grub_profiles().items():
            self.grubThemeBox.addItem(profile['name'],slug)
        self.grubThemeBox.hide()
        self.grubModeBox=QComboBox(self.grubCard)
        self.grubModeBox.setObjectName('grubModeBox')
        self.grubModeBox.setAccessibleName(self.t('grub_resolution_label'))
        self.grubModeBox.setToolTip(self.t('grub_resolution_help'))
        self.grubModeBox.addItem(self.t('grub_standard'),'standard')
        self.grubModeBox.addItem(self.t('grub_fullhd'),'fullhd')
        self.grubModeBox.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.grubModeBox.setMinimumContentsLength(18)
        self.grubStatus=self.label('',small=True)
        self.grubStatus.setObjectName('grubStatus')
        self.grubStatus.setWordWrap(True)
        c.addWidget(self.grubStatus)
        self.grubGallery=GrubGallery(self,grubScroll.viewport())
        c.addWidget(self.grubGallery)
        c.addWidget(self.label(self.t('grub_step_apply'),13,True))
        self.grubApplyButton=self.button('grub_activate',lambda:self.grub_action('activate'),primary=True,icon='dialog-ok-apply')
        self.grubApplyButton.setToolTip(self.t('grub_apply_help'))
        self.grubClearButton=self.button('grub_discard_selection',lambda:self.refresh_grub_choices(reset=True),icon='edit-undo')
        self.grubClearButton.setToolTip(self.t('grub_discard_help'))
        grub_actions=QHBoxLayout();grub_actions.addStretch(1);grub_actions.addWidget(self.grubClearButton);grub_actions.addWidget(self.grubApplyButton)
        c.addLayout(grub_actions)
        self.grubRestoreButton=self.button('grub_restore',lambda:self.grub_action('restore'),icon='edit-undo')
        self.grubRestoreButton.setToolTip(self.t('grub_restore_help'))
        self.grubRestoreHelp=self.label(self.t('grub_restore_help'),small=True)
        self.grubAdvancedToggle=QToolButton()
        self.grubAdvancedToggle.setObjectName('advancedToggle')
        self.grubAdvancedToggle.setText(self.t('grub_advanced'))
        self.grubAdvancedToggle.setCheckable(True)
        self.grubAdvancedToggle.setArrowType(Qt.ArrowType.NoArrow)
        self.grubAdvancedToggle.setIcon(self.ui_icon('chevron-right'))
        self.grubAdvancedToggle.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.grubAdvancedSummary=self.label(self.t('grub_advanced_summary'),small=True)
        self.grubAdvancedPanel=QFrame()
        advanced=QVBoxLayout(self.grubAdvancedPanel)
        advanced.setContentsMargins(10,4,10,4)
        advanced.setSpacing(7)
        advanced.addWidget(self.label(self.t('grub_resolution_help'),small=True))
        resolutionRow=QHBoxLayout()
        resolutionRow.addWidget(self.label(self.t('grub_resolution_label'),small=True))
        resolutionRow.addWidget(self.grubModeBox,1)
        advanced.addLayout(resolutionRow)
        advanced.addWidget(self.label(self.t('grub_stage_help'),small=True))
        self.grubStageButton=self.button('grub_stage',lambda:self.grub_action('stage'),icon='document-preview')
        self.grubStageButton.setToolTip(self.t('grub_stage_help'))
        advanced.addWidget(self.grubStageButton,0,Qt.AlignmentFlag.AlignLeft)
        advanced.addWidget(self.grubRestoreButton,0,Qt.AlignmentFlag.AlignLeft)
        advanced.addWidget(self.grubRestoreHelp)
        self.grubAdvancedPanel.hide()
        self.grubAdvancedToggle.toggled.connect(lambda checked:(self.grubAdvancedPanel.setVisible(checked),self.grubAdvancedToggle.setIcon(self.ui_icon('chevron-down' if checked else 'chevron-right'))))
        c.addWidget(self.grubAdvancedToggle)
        c.addWidget(self.grubAdvancedSummary)
        c.addWidget(self.grubAdvancedPanel)
        v.addWidget(self.grubCard)
        self.build_boot_splash(v)
        self.refresh_grub_choices(reset=True)
        self.grubThemeBox.currentIndexChanged.connect(self.grub_selection_changed)
        self.grubModeBox.currentIndexChanged.connect(self.grub_selection_changed)

    def build_window_layout(self):
        _, layout=self.page('window_layout_title','view-grid')
        card, body=self.card()
        body.addWidget(self.label(self.t('window_layout_intro'),small=True))
        body.addWidget(self.label(self.t('window_layout_wayland_note'),small=True))
        body.addWidget(self.label(self.t('window_layout_mode_title'),bold=True))
        self.windowLayoutModeGroup=QButtonGroup(self)
        self.windowLayoutSessionMode=QRadioButton(self.t('window_layout_mode_session'))
        self.windowLayoutRulesMode=QRadioButton(self.t('window_layout_mode_rules'))
        self.windowLayoutModeGroup.setExclusive(True)
        self.windowLayoutModeGroup.addButton(self.windowLayoutSessionMode)
        self.windowLayoutModeGroup.addButton(self.windowLayoutRulesMode)
        self.windowLayoutSessionMode.setChecked(True)
        self.windowLayoutSessionMode.toggled.connect(self.window_layout_mode_changed)
        self.windowLayoutRulesMode.toggled.connect(self.window_layout_mode_changed)
        body.addWidget(self.windowLayoutSessionMode)
        body.addWidget(self.label(self.t('window_layout_mode_session_note'),small=True))
        self.windowLayoutMultiWindow=QCheckBox(self.t('window_layout_multi_window'))
        self.windowLayoutMultiWindow.setChecked(True)
        self.windowLayoutMultiWindow.setToolTip(self.t('window_layout_multi_window_note'))
        body.addWidget(self.windowLayoutMultiWindow)
        body.addWidget(self.label(self.t('window_layout_multi_window_note'),small=True))
        self.windowLayoutLaunchMissing=QCheckBox(self.t('window_layout_launch_missing'))
        self.windowLayoutLaunchMissing.setChecked(False)
        self.windowLayoutLaunchMissing.setToolTip(self.t('window_layout_launch_missing_note'))
        body.addWidget(self.windowLayoutLaunchMissing)
        body.addWidget(self.label(self.t('window_layout_launch_missing_note'),small=True))
        body.addWidget(self.windowLayoutRulesMode)
        body.addWidget(self.label(self.t('window_layout_mode_rules_note'),small=True))
        actions=QGridLayout();actions.setHorizontalSpacing(8);actions.setVerticalSpacing(8)
        self.windowLayoutSaveButton=self.button('window_layout_save',self.window_layout_save,primary=True,icon='document-save')
        self.windowLayoutApplyButton=self.button('window_layout_apply',self.window_layout_apply,icon='view-refresh')
        self.windowLayoutStatusButton=self.button('window_layout_status',self.refresh_window_layout_status,icon='view-refresh')
        self.windowLayoutRestoreButton=self.button('window_layout_restore',self.window_layout_restore,icon='edit-undo')
        actions.addWidget(self.windowLayoutSaveButton,0,0)
        actions.addWidget(self.windowLayoutApplyButton,0,1)
        actions.addWidget(self.windowLayoutStatusButton,1,0)
        actions.addWidget(self.windowLayoutRestoreButton,1,1)
        body.addLayout(actions)
        self.windowLayoutStatusText=QPlainTextEdit()
        self.windowLayoutStatusText.setReadOnly(True)
        self.windowLayoutStatusText.setMinimumHeight(150)
        self.windowLayoutStatusText.setMaximumHeight(260)
        body.addWidget(self.windowLayoutStatusText)
        layout.addWidget(card)
        layout.addStretch(1)
        self.window_layout_last_status={}
        self.refresh_window_layout_status()

    def window_layout_mode_changed(self,*_):
        if hasattr(self,'windowLayoutMultiWindow'):
            self.windowLayoutMultiWindow.setEnabled(self.windowLayoutSessionMode.isChecked() and self.process is None)
            if hasattr(self,'windowLayoutLaunchMissing'):
                self.windowLayoutLaunchMissing.setEnabled(False)

    def refresh_window_layout_status(self):
        try:
            from .window_layout import WindowLayoutManager
            self.window_layout_last_status=WindowLayoutManager().status()
            text=json.dumps(self.window_layout_last_status,ensure_ascii=False,indent=2)
        except Exception as error:
            self.window_layout_last_status={}
            text=str(error)
        if hasattr(self,'windowLayoutStatusText'):
            self.windowLayoutStatusText.setPlainText(text)
        if hasattr(self,'windowLayoutApplyButton'):
            busy=self.process is not None
            managed=bool(self.window_layout_last_status.get('managed'))
            if managed:
                mode=self.window_layout_last_status.get('mode','session')
                self.windowLayoutSessionMode.setChecked(mode!='rules')
                self.windowLayoutRulesMode.setChecked(mode=='rules')
                self.windowLayoutMultiWindow.setChecked(bool(self.window_layout_last_status.get('include_duplicate_windows', True)))
                self.windowLayoutLaunchMissing.setChecked(bool(self.window_layout_last_status.get('launch_missing_apps', False)))
            self.windowLayoutSessionMode.setEnabled(not busy)
            self.windowLayoutRulesMode.setEnabled(not busy)
            self.windowLayoutApplyButton.setEnabled(not busy and managed)
            self.windowLayoutRestoreButton.setEnabled(not busy and managed)
            self.windowLayoutStatusButton.setEnabled(not busy)
            self.windowLayoutSaveButton.setEnabled(not busy)
            self.window_layout_mode_changed()

    def window_layout_save(self):
        if self.process is not None:return
        mode='rules' if self.windowLayoutRulesMode.isChecked() else 'session'
        key='window_layout_save_rules_confirm' if mode=='rules' else 'window_layout_save_confirm'
        if self.ask(self.t('window_layout_title'),self.t(key)):
            args=['window-layout','save','--mode',mode]
            include_duplicates=(mode=='session' and self.windowLayoutMultiWindow.isChecked())
            if not include_duplicates:args.append('--skip-duplicate-windows')
            args.append('--yes')
            self.launch(args)

    def window_layout_apply(self):
        if self.process is not None:return
        if self.ask(self.t('window_layout_title'),self.t('window_layout_apply_confirm')):
            self.launch(['window-layout','apply','--yes'])

    def window_layout_restore(self):
        if self.process is not None:return
        if self.ask(self.t('window_layout_title'),self.t('window_layout_restore_confirm')):
            self.launch(['window-layout','restore','--yes'])


    def load_splash_preferences(self):
        try:
            data=json.loads(self.splash_settings_path.read_text(encoding='utf-8'))
            choice=data.get('mascot','white-line')
        except (OSError,ValueError,TypeError):
            choice='white-line'
        if choice=='custom' and not self.splash_custom_image_path.is_file():
            choice='white-line'
        return choice if choice in (*BOOT_MASCOTS.keys(),'custom') else 'white-line'

    def save_splash_preferences(self):
        self.splash_settings_path.parent.mkdir(parents=True,exist_ok=True)
        payload=json.dumps({'version':1,'mascot':self.splash_mascot},ensure_ascii=False,indent=2)+'\n'
        fd,name=tempfile.mkstemp(prefix='.pars-motion-splash-',dir=self.splash_settings_path.parent)
        try:
            with os.fdopen(fd,'w',encoding='utf-8') as stream:
                stream.write(payload);stream.flush();os.fsync(stream.fileno())
            os.replace(name,self.splash_settings_path)
        finally:
            Path(name).unlink(missing_ok=True)

    def splash_image_path(self):
        if self.splash_mascot=='custom':
            if self.splash_custom_image_path.is_file():return self.splash_custom_image_path
            self.splash_mascot='white-line'
            self.save_splash_preferences()
        return BOOT_MASCOTS.get(self.splash_mascot,BOOT_MASCOTS['white-line'])

    def populate_splash_mascots(self):
        if not hasattr(self,'splashMascotBox'):return
        box=self.splashMascotBox;previous=box.blockSignals(True)
        try:
            box.clear()
            names={'white-line':'splash_mascot_white','white-solid':'splash_mascot_white_solid','white-side':'splash_mascot_white_side','white-eyes':'splash_mascot_white_eyes','white-head-pure':'splash_mascot_white_head_pure','white-side-cheetah':'splash_mascot_white_side_cheetah','golden':'splash_mascot_gold','cream':'splash_mascot_cream','whale':'splash_mascot_whale','moon-white':'splash_mascot_moon','moon-realistic':'splash_mascot_moon_realistic','whale-classic':'splash_mascot_whale_classic','whale-moon-clouds':'splash_mascot_whale_moon_clouds','moon-crater-detail':'splash_mascot_moon_crater','whale-origami-geometric':'splash_mascot_whale_origami_geometric','whale-origami-blue':'splash_mascot_whale_origami_blue','planet-orange':'splash_mascot_planet_orange','planet-golden-orange':'splash_mascot_planet_golden_orange','moon-pastel':'splash_mascot_moon_pastel','whale-origami-minimal':'splash_mascot_whale_origami_minimal'}
            for key,path in BOOT_MASCOTS.items():
                pix=QPixmap(str(path))
                if not pix.isNull():pix=pix.scaled(42,42,Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation)
                box.addItem(QIcon(pix),self.t(names[key]),key)
            if self.splash_custom_image_path.is_file():
                pix=QPixmap(str(self.splash_custom_image_path))
                if not pix.isNull():pix=pix.scaled(42,42,Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation)
                box.addItem(QIcon(pix),self.t('splash_mascot_custom'),'custom')
            index=box.findData(self.splash_mascot)
            box.setCurrentIndex(max(0,index))
        finally:box.blockSignals(previous)

    def splash_preview_update(self,*_):
        try:
            data,color=render_boot_preview(self.splash_image_path())
            pix=QPixmap()
            if not pix.loadFromData(data,'PNG'):raise RuntimeError('Could not decode the generated Plymouth preview.')
            self.splashPreview.setPixmap(pix.scaled(400,225,Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation))
            self.splashAccentLabel.setText(self.t('splash_accent_color',color=boot_color_hex(color)))
        except (OSError,ValueError,RuntimeError) as exc:
            self.splashPreview.clear()
            self.splashAccentLabel.setText(self.t('splash_preview_error',reason=str(exc)))

    def splash_mascot_changed(self,*_):
        if not hasattr(self,'splashMascotBox'):return
        choice=self.splashMascotBox.currentData()
        if choice not in (*BOOT_MASCOTS.keys(),'custom'):return
        if choice=='custom' and not self.splash_custom_image_path.is_file():return
        self.splash_mascot=choice
        try:self.save_splash_preferences()
        except OSError as exc:self.error(exc)
        self.splash_preview_update()

    def choose_splash_custom_image(self):
        path,_=QFileDialog.getOpenFileName(self,self.t('splash_custom_dialog'),str(Path.home()),self.t('splash_custom_filter'))
        if not path:return
        reader=QImageReader(path);reader.setAutoTransform(True);dimensions=reader.size()
        if dimensions.isValid() and (dimensions.width()>12000 or dimensions.height()>12000 or dimensions.width()*dimensions.height()>24000000):
            self.error(self.t('splash_custom_too_large'));return
        image=reader.read()
        if image.isNull():
            self.error(self.t('splash_custom_invalid'));return
        if image.width()>12000 or image.height()>12000 or image.width()*image.height()>24000000:
            self.error(self.t('splash_custom_too_large'));return
        if image.width()>1024 or image.height()>1024:
            image=image.scaled(1024,1024,Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation)
        image=image.convertToFormat(QImage.Format.Format_RGBA8888)
        temp=self.splash_custom_image_path.with_name(self.splash_custom_image_path.name+'.tmp.png')
        try:
            self.splash_custom_image_path.parent.mkdir(parents=True,exist_ok=True)
            if not image.save(str(temp),'PNG'):
                temp.unlink(missing_ok=True);self.error(self.t('splash_custom_invalid'));return
            os.replace(temp,self.splash_custom_image_path);os.chmod(self.splash_custom_image_path,0o600)
            self.splash_mascot='custom'
            try:self.save_splash_preferences()
            except OSError as exc:
                self.populate_splash_mascots();self.splash_preview_update();self.error(exc);return
            self.populate_splash_mascots();self.splash_preview_update()
        except OSError as exc:
            temp.unlink(missing_ok=True);self.error(exc)

    def prepare_splash_artwork(self):
        image_path=self.splash_image_path()
        digest=__import__('hashlib').sha256(('pars-motion-boot-artwork-'+BOOT_ARTWORK_PIPELINE_VERSION+'\0').encode()+image_path.read_bytes()).hexdigest()
        target=self.splash_cache_root/digest
        from .boot_splash import progress_payload
        try:
            progress_payload(target)
        except (OSError,ValueError,RuntimeError,TypeError):
            for part in (target,*target.parents):
                if part.is_symlink():raise RuntimeError('Unsafe symbolic link in the boot artwork cache.')
            if target.exists():
                if target.is_dir():shutil.rmtree(target)
                else:target.unlink()
            target.mkdir(parents=True,exist_ok=True,mode=0o700)
            os.chmod(target,0o700)
            generate_boot_frames(image_path,target)
            progress_payload(target)
        return target

    def build_boot_splash(self,layout):
        self.splashCard,c=self.card()
        c.addWidget(self.label(self.t('splash_title'),16,True))
        c.addWidget(self.label(self.t('splash_intro'),small=True))
        c.addWidget(self.label(self.t('splash_step_choose'),13,True))
        chooser=QHBoxLayout()
        self.splashMascotBox=QComboBox();self.splashMascotBox.setAccessibleName(self.t('splash_mascot_label'))
        self.splashMascotBox.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon);self.splashMascotBox.setMinimumContentsLength(16)
        self.populate_splash_mascots();self.splashMascotBox.currentIndexChanged.connect(self.splash_mascot_changed)
        self.splashCustomButton=self.button('splash_custom_image',self.choose_splash_custom_image,icon='image-x-generic')
        self.splashCustomButton.setToolTip(self.t('splash_custom_image'))
        chooser.addWidget(self.splashMascotBox,1);chooser.addWidget(self.splashCustomButton);c.addLayout(chooser)
        self.splashAccentLabel=self.label('',small=True);c.addWidget(self.splashAccentLabel)
        c.addWidget(self.label(self.t('splash_step_preview'),13,True))
        self.splashPreview=QLabel();self.splashPreview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.splashPreview.setMinimumHeight(150);self.splashPreview.setMaximumHeight(230)
        c.addWidget(self.splashPreview)
        self.splashStatus=self.label('',12,True);self.splashStatus.setObjectName('splashStatus');c.addWidget(self.splashStatus)
        c.addWidget(self.label(self.t('splash_apply_help'),small=True))
        row=QVBoxLayout();row.setSpacing(6)
        self.splashActivate=self.button('splash_activate',lambda:self.splash_action('progress'),primary=True,icon='media-playback-start');self.splashActivate.setToolTip(self.t('splash_apply_help'))
        self.splashRestore=self.button('splash_restore',lambda:self.splash_action('restore'),icon='edit-undo')
        self.splashRestore.setToolTip(self.t('splash_restore_help'))
        row.addWidget(self.splashActivate,0,Qt.AlignmentFlag.AlignLeft)
        row.addWidget(self.splashRestore,0,Qt.AlignmentFlag.AlignLeft)
        c.addLayout(row)
        c.addWidget(self.label(self.t('splash_display_title'),13,True))
        c.addWidget(self.label(self.t('splash_display_intro'),small=True))
        self.splashQuietCheck=QCheckBox(self.t('splash_display_quiet'))
        self.splashQuietCheck.setObjectName('splashQuietCheck')
        self.splashQuietCheck.setToolTip(self.t('splash_display_intro'))
        self.splashQuietCheck.toggled.connect(self.update_controls)
        c.addWidget(self.splashQuietCheck)
        self.splashDisplayStatus=self.label('',small=True)
        self.splashDisplayStatus.setObjectName('splashDisplayStatus')
        c.addWidget(self.splashDisplayStatus)
        self.splashDisplayApply=self.button('splash_display_apply',self.splash_display_action,icon='dialog-ok-apply')
        self.splashDisplayApply.setToolTip(self.t('splash_display_intro'))
        c.addWidget(self.splashDisplayApply,0,Qt.AlignmentFlag.AlignLeft)
        self.splashAdvancedToggle=QToolButton();self.splashAdvancedToggle.setObjectName('advancedToggle');self.splashAdvancedToggle.setText(self.t('splash_advanced'))
        self.splashAdvancedToggle.setCheckable(True);self.splashAdvancedToggle.setArrowType(Qt.ArrowType.NoArrow);self.splashAdvancedToggle.setIcon(self.ui_icon('chevron-right'))
        self.splashAdvancedToggle.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.splashAdvancedPanel=QFrame();advanced=QVBoxLayout(self.splashAdvancedPanel)
        advanced.setContentsMargins(10,4,10,4);advanced.setSpacing(7)
        advanced.addWidget(self.label(self.t('splash_advanced_help'),small=True))
        self.splashTechnicalLabel=self.label('',small=True);self.splashTechnicalLabel.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        advanced.addWidget(self.splashTechnicalLabel)
        self.splashCheck=self.button('splash_check',self.refresh_boot_splash,icon='view-refresh')
        self.splashCheck.setToolTip(self.t('splash_advanced_help'));advanced.addWidget(self.splashCheck,0,Qt.AlignmentFlag.AlignLeft)
        self.splashAdvancedPanel.hide()
        self.splashAdvancedToggle.toggled.connect(lambda checked:(self.splashAdvancedPanel.setVisible(checked),self.splashAdvancedToggle.setIcon(self.ui_icon('chevron-down' if checked else 'chevron-right'))))
        c.addWidget(self.splashAdvancedToggle);c.addWidget(self.splashAdvancedPanel)
        layout.addWidget(self.splashCard);self.splash_preview_update();self.refresh_boot_splash()

    def refresh_boot_splash(self,*_):
        from .boot_splash import PROGRESS_STATE,status,display_status
        info=status();display=display_status();self.splash_status_info=info;self.splash_display_info=display;self.splash_ready=bool(info.get('ready'))
        theme=str(info.get('theme') or '')
        state_dir=Path('/')/PROGRESS_STATE
        self.splash_active=bool(state_dir.is_dir())
        self.splash_configured=bool(self.splash_active and theme.startswith('pars-progress'))
        self.splash_display_mode=display.get('mode','normal')
        previous=self.splashQuietCheck.blockSignals(True)
        self.splashQuietCheck.setChecked(bool(display.get('managed') and self.splash_display_mode=='quiet'))
        self.splashQuietCheck.blockSignals(previous)
        if display.get('managed'):
            self.splashDisplayStatus.setText(self.t('splash_display_status_quiet' if self.splash_display_mode=='quiet' else 'splash_display_status_normal'))
        else:
            self.splashDisplayStatus.setText(self.t('splash_display_status_unavailable',reason=display.get('reason') or 'Unknown reason'))
        if self.splash_configured:message=self.t('splash_active_status')
        elif self.splash_active:message=self.t('splash_recovery_status')
        elif self.splash_ready:message=self.t('splash_ready_status')
        else:message=self.t('splash_blocked_status')
        self.splashStatus.setText(message)
        technical=self.t('splash_status',theme=theme or '—',kernel=info.get('kernel','—'))
        if not self.splash_ready:technical+='\n'+self.t('splash_blocked',reason=info.get('reason') or 'Unknown reason')
        else:technical+='\n'+self.t('splash_ready')
        self.splashTechnicalLabel.setText(technical)
        self.splashActivate.setText(self.t('splash_update' if self.splash_configured else 'splash_activate'))
        self.splashRestore.setVisible(self.splash_active)
        busy=self.process is not None
        self.splashActivate.setEnabled(not busy and self.splash_ready and (not self.splash_active or self.splash_configured))
        self.splashRestore.setEnabled(not busy and self.splash_active)
        self.splashCheck.setEnabled(not busy)
        self.splashQuietCheck.setEnabled(not busy and bool(display.get('managed')))
        self.splashDisplayApply.setEnabled(not busy and bool(display.get('managed')) and self.splashQuietCheck.isChecked()!=(self.splash_display_mode=='quiet'))

    def splash_display_action(self):
        if self.process is not None or not self.splash_display_info.get('managed'):return
        mode='quiet' if self.splashQuietCheck.isChecked() else 'normal'
        if mode==self.splash_display_mode:return
        key='splash_display_confirm_quiet' if mode=='quiet' else 'splash_display_confirm_normal'
        if not self.ask(self.t('splash_display_title'),self.t(key)):
            self.splashQuietCheck.setChecked(self.splash_display_mode=='quiet')
            return
        self.launch(['boot-splash','display','--mode',mode,'--yes'],preserve_draft=True)

    def splash_action(self,action):
        if self.process is not None or self.wallpaperPage.busy:return
        if action in ('activate','progress') and not self.splash_ready:return
        if action=='restore' and not self.splash_active:return
        key='activate' if action=='progress' else action
        if not self.ask(self.t('splash_'+key),self.t('splash_'+key+'_confirm')):return
        if action=='progress':
            try:
                artwork_dir=self.prepare_splash_artwork()
                self.launch(['boot-splash','progress','--yes','--artwork-dir',str(artwork_dir)],preserve_draft=True)
            except (OSError,ValueError,RuntimeError) as exc:self.error(exc)
        else:
            self.launch(['boot-splash',action,'--yes'],preserve_draft=True)

    def grub_selection(self):
        slug=self.grubThemeBox.currentData();mode=self.grubModeBox.currentData()
        return (slug,mode) if slug else None

    def grub_dirty(self):
        selection=self.grub_selection()
        return selection is not None and selection!=self.grubSaved

    def grub_selection_changed(self,*_):
        self.grubGallery.sync(load=self.tabs.currentIndex()==7)
        self.update_grub_status()
        self.selection_changed()

    def update_grub_status(self):
        if not hasattr(self,'grubStatus'):return
        selection=self.grub_selection()
        if self.grub_dirty() and selection:
            slug,mode=selection
            name=self.grubThemeBox.itemText(self.grubThemeBox.findData(slug))
            mode_name=self.grubModeBox.itemText(self.grubModeBox.findData(mode))
            text=self.t('grub_status_selected',name=name,mode=mode_name)
        elif self.grubSaved:
            slug,mode=self.grubSaved
            name=self.grubThemeBox.itemText(self.grubThemeBox.findData(slug))
            mode_name=self.grubModeBox.itemText(self.grubModeBox.findData(mode))
            text=self.t('grub_status_active',name=name,mode=mode_name)
        elif self.grubLegacy:
            slug,mode=self.grubLegacy
            name=self.grubThemeBox.itemText(self.grubThemeBox.findData(slug))
            text=self.t('grub_legacy',name=name)
        else:text=self.t('grub_status_default')
        self.grubStatus.setText(text)

    def set_grub_selection(self,selection,mode_if_empty='standard'):
        slug,mode=selection if selection else (None,mode_if_empty)
        for box,value in ((self.grubThemeBox,slug),(self.grubModeBox,mode)):
            previous=box.blockSignals(True)
            try:box.setCurrentIndex(max(0,box.findData(value)))
            finally:box.blockSignals(previous)
        self.grubGallery.sync(load=self.tabs.currentIndex()==7)

    def refresh_grub_choices(self,reset=False):
        from .grub_native import configured_selection, legacy_selection
        old=self.grub_selection();old_mode=self.grubModeBox.currentData();pending=self.grub_dirty() if hasattr(self,'grubSaved') else False
        self.grubSaved=configured_selection();self.grubLegacy=legacy_selection()
        self.grub_restore_available=bool(self.grubSaved or self.grubLegacy)
        self.set_grub_selection(old if pending and not reset else self.grubSaved,mode_if_empty=old_mode if not reset else (self.grubLegacy[1] if self.grubLegacy else 'standard'))
        if not self.grubSaved and self.grubLegacy and reset:self.set_grub_selection(None,mode_if_empty=self.grubLegacy[1])
        self.update_grub_status()
        self.grubRestoreButton.setVisible(self.grub_restore_available);self.grubRestoreHelp.setVisible(self.grub_restore_available)
        if not self._refreshing and hasattr(self,'applyButton'):self.update_controls()

    def grub_action(self,action):
        if self.process is not None or self.wallpaperPage.busy:return
        selection=self.grub_selection()
        if action!='restore' and selection is None:return
        if action=='restore' and not getattr(self,'grub_restore_available',False):return
        prompt=self.t('grub_'+action+'_confirm')
        if not self.ask(self.t('grub_'+action),prompt):return
        argv=['grub-theme',action,'--yes']
        if action!='restore':argv.extend([selection[0],'--resolution',selection[1]])
        self.launch(argv,preserve_draft=True)

    def open_grub_preview(self):
        from .grub_preview_path import preview_path
        path=preview_path()
        if not path.is_file() or not QDesktopServices.openUrl(QUrl.fromLocalFile(str(path))):
            self.error(self.t('grub_preview_error'))

    def _populate_theme_combo(self,combo,key,list_key,recommended):
        combo.blockSignals(True); combo.clear()
        current=self.theme_scan.get('current',{}).get(key,'')
        choices=self.theme_scan.get(list_key,[])
        if key=='application':
            choices=[{'id':x,'name':x,'path':''} for x in choices]
        match=None
        if not recommended.startswith('__store__:'):
            target=recommended.casefold()
            match=next((x for x in choices if x['id'].casefold()==target or x['name'].casefold()==target),None)
            if match is None and key=='cursor' and 'material' in target:
                match=next((x for x in choices if 'material' in (x['id']+' '+x['name']).casefold()),None)
            if match is None and key=='plasma' and 'ant-dark' in target:
                match=next((x for x in choices if 'ant-dark' in (x['id']+' '+x['name']).casefold()),None)
            if match is None and key=='gtk' and 'graphite-blue-light-compact' in target:
                match=next((x for x in choices if 'graphite-blue-light' in (x['id']+' '+x['name']).casefold() and 'compact' in (x['id']+' '+x['name']).casefold()),None)
        # Keep the current system choice unless the user explicitly selects a new one.
        if current:
            combo.addItem(self.t('theme_current')+': '+current,current)
        else:
            combo.addItem(self.t('theme_keep_current'),'__keep__')
        if recommended.startswith('__store__:'):
            store_key=recommended.split(':',1)[1]
            display=STORE_ITEMS[store_key]['title']
            combo.addItem(display+' · '+self.t('theme_not_installed'),recommended)
        elif match is None:
            combo.addItem(recommended+' · '+self.t('theme_not_installed'),'__missing__:'+recommended)
        for item in choices:
            display=item['name']
            if item['id'] != display: display += '  ('+item['id']+')'
            if combo.findData(item['id']) < 0:
                combo.addItem(display,item['id'])
        target=current
        combo.setProperty('recommendedId',match['id'] if match else recommended)
        index=combo.findData(target) if target else -1
        combo.setCurrentIndex(max(0,index))
        combo.blockSignals(False)

    def theme_selection_changed(self,*_):
        if not self._refreshing and hasattr(self,'themeStatus') and hasattr(self,'applyButton'):
            self.themeStatus.setText(self.t('theme_apply_help')); self.update_controls()

    def theme_dirty(self):
        if not hasattr(self,'accentBox'):return False
        return bool(self.theme_changes())

    def theme_changes(self):
        current=self.theme_scan.get('current',{})
        values={k:c.currentData() for k,c in self.themeCombos.items()}
        values['accent']=self.accentBox.currentData() or 'auto'
        return ui_model.appearance_changes(current,values)

    def theme_select_recommended(self):
        for key,combo in self.themeCombos.items():
            recommended={'icons':'Tela','cursor':'Material Cursors','decoration':'__store__:decoration','plasma':'Ant-Dark','application':'Darkly','gtk':'Graphite-Blue-Light-Compact','colorscheme':self.theme_scan.get('current',{}).get('colorscheme','BreezeDark')}[key]
            list_key={'icons':'icons','cursor':'cursors','decoration':'decorations','plasma':'plasma','application':'application','gtk':'gtk','colorscheme':'colorscheme'}[key]
            self._populate_theme_combo(combo,key,list_key,recommended)
            if key=='colorscheme':
                idx=combo.findData(self.theme_scan.get('current',{}).get('colorscheme',''))
            elif recommended.startswith('__store__:'):
                idx=combo.findData(recommended)
            else:
                idx=combo.findData('__missing__:'+recommended)
                if idx<0:
                    idx=combo.findData(combo.property('recommendedId'))
            if idx>=0:combo.setCurrentIndex(idx)
        self.accentBox.setCurrentIndex(max(0,self.accentBox.findData('auto')))
        self.theme_selection_changed()

    def refresh_themes(self, *, preserve=True):
        selected={k:c.currentData() for k,c in self.themeCombos.items()}
        previous_current=self.theme_scan.get('current',{}); pending_accent=self.accentBox.currentData()
        self.theme_scan=self.theme_manager.scan(QStyleFactory.keys())
        for key,combo in self.themeCombos.items():
            recommended={'icons':'Tela','cursor':'Material Cursors','decoration':'__store__:decoration','plasma':'Ant-Dark','application':'Darkly','gtk':'Graphite-Blue-Light-Compact','colorscheme':self.theme_scan.get('current',{}).get('colorscheme','BreezeDark')}[key]
            list_key={'icons':'icons','cursor':'cursors','decoration':'decorations','plasma':'plasma','application':'application','gtk':'gtk','colorscheme':'colorscheme'}[key]
            self._populate_theme_combo(combo,key,list_key,recommended)
            old=selected.get(key)
            if preserve and old is not None and old!=previous_current.get(key):
                idx=combo.findData(old)
                if idx>=0:combo.setCurrentIndex(idx)
        current_accent=self.theme_scan.get('current',{}).get('accent','auto')
        if preserve and pending_accent and pending_accent!=previous_current.get('accent','auto'):current_accent=pending_accent
        idx=self.accentBox.findData(current_accent)
        if idx<0 and current_accent!='auto':self.accentBox.addItem(ColorPage.swatch(current_accent),current_accent,current_accent);idx=self.accentBox.findData(current_accent)
        self.accentBox.setCurrentIndex(max(0,idx))
        self.refresh_color_display()
        self.themeStatus.setText(self.t('theme_installed')+': '+', '.join(k for k,v in self.theme_scan.items() if isinstance(v,list)))
        self.update_controls(); self.refresh_capsule()

    def open_theme_kcm(self,key):
        modules={'icons':'kcm_icons','cursor':'kcm_cursortheme','decoration':'kcm_kwindecoration','plasma':'kcm_desktoptheme','application':'kcm_style','gtk':'kcm_gtk','colorscheme':'kcm_colors'}
        module=modules.get(key)
        if not module:return
        try:
            if shutil.which('kcmshell6'):
                subprocess.Popen(['kcmshell6',module],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True)
            elif shutil.which('systemsettings'):
                subprocess.Popen(['systemsettings'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True)
            else:
                raise RuntimeError('KDE System Settings was not found.')
        except (OSError,RuntimeError) as e:self.error(e)

    def open_theme_store(self,key):
        item=STORE_ITEMS.get(key)
        if not item:return
        QDesktopServices.openUrl(QUrl(item['url']))

    def theme_selections(self):
        values=self.theme_changes()
        missing=[]
        for key,value in values.items():
            if not value or value=='__keep__':continue
            if value.startswith('__missing__:'):
                missing.append(value.split(':',1)[1])
            elif value.startswith('__store__:'):
                missing.append(STORE_ITEMS[value.split(':',1)[1]]['title'])
        if missing:
            raise ThemeError('Install these recommended components first: '+', '.join(missing))
        return values

    def color_defaults(self):
        return ColorDefaults(self.engine.config_dir,self.engine.home,qt_highlight=self.palette().highlight().color().name(),qt_text=self.palette().windowText().color().name())

    def update_accent_swatch(self,defaults):
        index=self.accentBox.findData('auto')
        if index>=0:
            self.accentBox.setItemIcon(index,ColorPage.swatch(defaults.system if defaults.system_known else None))
            self.accentBox.setItemText(index,self.t('theme_accent_auto')+' · '+(defaults.system if defaults.system_known and defaults.system else self.t('colors_unknown')))
        if hasattr(self,'paletteBox'):
            index=self.paletteBox.findData('auto');color=folder_color(defaults.accent)
            if index>=0:
                self.paletteBox.setItemIcon(index,ColorPage.swatch(color if defaults.accent_known else None))
                self.paletteBox.setItemText(index,self.t('palette_auto')+' · '+(color if defaults.accent_known and color else self.t('colors_unknown')))

    def refresh_color_display(self):
        if getattr(self,'_refreshing_colors',False):return
        self._refreshing_colors=True
        try:
            if hasattr(self,'colorPage'):
                self.colorPage.reload(preserve=True)
                self.update_accent_swatch(self.colorPage.defaults)
            else:self.update_accent_swatch(self.color_defaults())
        finally:self._refreshing_colors=False

    def choose_custom_accent(self):
        current=self.accentBox.currentData() or 'auto'
        initial=QColor(current if current.startswith('#') else (self.color_defaults().system or self.palette().highlight().color().name()))
        color=QColorDialog.getColor(initial,self,self.t('theme_choose_color'))
        if not color.isValid():return
        value=color.name().upper()
        idx=self.accentBox.findData(value)
        if idx<0:
            self.accentBox.addItem(ColorPage.swatch(value),value,value)
            idx=self.accentBox.findData(value)
        self.accentBox.setCurrentIndex(idx)

    def apply_appearance(self):
        if self.process is not None:return False
        if not self.theme_dirty():return True
        try:
            result=self.theme_manager.apply(self.theme_selections(),QStyleFactory.keys())
            self.themeStatus.setText(self.t('theme_applied')+' '+result)
            self.refresh_themes(preserve=False)
            self.result_kind='saved'; self.update_banner();return True
        except (ThemeError,OSError,ValueError) as e:
            self.error(e);return False

    def restore_appearance(self):
        if not self.ask(self.t('theme_restore'),self.t('theme_restore_help')):return
        try:
            result=self.theme_manager.restore_backup()
            self.themeStatus.setText(result)
            self.refresh_themes(preserve=False); self.result_kind='saved'; self.update_banner()
        except (ThemeError,OSError,ValueError) as e:self.error(e)

    def install_theme_assets(self):
        if self.process is not None:return
        if not self.ask(self.t('theme_install_assets'),self.t('theme_install_assets_help')):return
        self.launch(['install-assets','--yes'],preserve_draft=True)

    def build_cursor_card(self, kind, title, description_key):
        f,c=self.card(); description=self.t(description_key); f.setToolTip(description)
        main=QHBoxLayout(); preview=MotionPreview(kind); preview.setFixedSize(70,64); preview.setAccessibleName(title); main.addWidget(preview)
        col=QVBoxLayout(); col.setSpacing(3); col.addWidget(self.label(title,13,True))
        status=self.label('',small=True); col.addWidget(status); main.addLayout(col,1)
        toggle=QPushButton(self.t('off')); toggle.setObjectName('toggle'); toggle.setCheckable(True); toggle.setAccessibleName(title)
        toggle.clicked.connect(lambda value,k=kind:self.toggle_cursor(k,value)); main.addWidget(toggle); c.addLayout(main)
        startup=QCheckBox(self.t('cursor_startup')); startup.setAccessibleName(title+' · '+self.t('cursor_startup')); startup.setToolTip(self.t('native_startup_tip')); startup.clicked.connect(lambda checked,k=kind:self.toggle_cursor_startup(k,checked)); c.addWidget(startup)
        row=QHBoxLayout(); row.addStretch(1)
        demo=self.button('try',preview.play,icon='media-playback-start'); demo.setToolTip(self.t('demo_only')); row.addWidget(demo)
        install=self.button('cursor_install_short',lambda checked=False,k=kind:self.install_cursor(k),icon='download'); row.addWidget(install)
        settings=None
        if kind=='shake':
            settings=self.button('cursor_settings',self.shake_settings,icon='configure'); row.addWidget(settings)
        if kind=='wind':
            settings=self.button('cursor_settings',self.wind_settings,icon='configure');row.addWidget(settings)
            preview.setFixedSize(112,70)
            try:preview.set_wind_settings(self.wind.settings())
            except (ScrollCursorError,OSError,ValueError):pass
        c.addLayout(row)
        self.nativeCards[kind]={'card':f,'status':status,'toggle':toggle,'startup':startup,'install':install,'settings':settings,'search':(kind+' '+title+' '+description+' '+self.t('desktop_section' if kind=='wind' else 'mouse_section')+(' '+ ' '.join(WIND_STYLES.values()) if kind=='wind' else '')).casefold(),'preview':preview}
        # Preserve stable widget names for existing integrations and tests.
        setattr(self,kind+'Status',status); setattr(self,kind+'Toggle',toggle); setattr(self,kind+'Startup',startup); setattr(self,kind+'Install',install)
        self.render_cursor_state(kind)

    def cursor_controller(self,kind):return {'capsule':self.capsule,'shake':self.shake,'wind':self.wind}[kind]

    def render_cursor_state(self,kind):
        if kind not in getattr(self,'nativeCards',{}):return
        st=getattr(self,kind+'_state'); widgets=self.nativeCards[kind]; busy=self.process is not None
        key=('cursor_unknown' if st.error else 'cursor_unsupported' if not st.compatible else
             'cursor_ready' if st.available else 'cursor_relogin' if st.installed else 'cursor_missing')
        text=self.t('enabled' if st.loaded and not st.error else key)
        if kind=='shake' and not st.loaded and st.available and not st.error and hasattr(self.shake,'vector_ready'):
            text=self.t('shake_vector_ready' if self.shake.vector_ready() else 'shake_vector_fallback')
        if kind=='wind':
            if getattr(st,'update_required',False):text=self.t('wind_upgrade')
            elif getattr(st,'pending_login',False):text=self.t('cursor_relogin')
            try:
                values=self.wind.settings();widgets['preview'].set_wind_settings(values);text+=' · '+self.t('wind_pos_'+str(values['position']))+' · '+WIND_STYLES[values['style']]+(' · '+self.t('wind_organic_short') if values['organic'] else '')
            except (ScrollCursorError,OSError,ValueError):pass
        widgets['status'].setText(text); widgets['status'].setToolTip(st.error or self.t('capsule_'+('unknown' if st.error else 'incompatible' if not st.compatible else 'active' if st.loaded else 'inactive' if st.available else 'relogin' if st.installed else 'missing')))
        toggle=widgets['toggle']; toggle.setChecked(st.loaded); toggle.setText(self.t('on' if st.loaded else 'off'))
        toggle.setEnabled(not busy and not st.error and st.compatible and st.available and (st.loaded or not (getattr(st,'update_required',False) or getattr(st,'pending_login',False))))
        startup=widgets['startup']; startup.setChecked(st.startup); startup.setEnabled(not busy and (st.startup or (not st.error and st.compatible and st.loaded and not getattr(st,'update_required',False) and not getattr(st,'pending_login',False))))
        install=widgets['install'];upgrade=kind=='wind' and getattr(st,'update_required',False)
        if kind=='wind':install.setText(self.t('wind_upgrade' if upgrade else 'cursor_install_short'))
        else:install.setText(self.t('cursor_native_update' if st.installed else 'cursor_install_short'))
        install.setVisible(st.compatible and not st.error and (upgrade or (kind!='wind' and st.installed) or (not st.available and not st.installed))); install.setEnabled(not busy)
        if widgets['settings']:widgets['settings'].setEnabled(not busy and (kind=='wind' or (st.compatible and st.installed and not st.error)))

    def render_capsule_state(self):self.render_cursor_state('capsule'); self.render_cursor_state('shake'); self.render_cursor_state('wind')
    def refresh_capsule(self,*_):self.refresh_cursors()
    def refresh_cursors(self,*_):
        if self.process is not None:return
        for kind in ('capsule','shake','wind'):
            setattr(self,kind+'_state',self.cursor_controller(kind).status()); self.render_cursor_state(kind)
        self.update_active_count()

    def update_active_count(self):
        if not hasattr(self,'activeCount'):return
        states=(self.capsule_state,self.shake_state,self.wind_state)
        active=len(self.info.get('features',[]))+sum(st.loaded for st in states)
        available=sum(bool(x) for x in self.info.get('available',{}).values())+sum(st.available or st.compatible for st in states)
        self.activeCount.setText(self.t('active_count',active=active,available=available))

    def toggle_cursor(self,kind,checked):
        try:setattr(self,kind+'_state',enable_persistent(self.cursor_controller(kind),checked))
        except (ScrollCursorError,OSError,ValueError) as e:self.refresh_cursors(); self.error(e); return
        self.render_cursor_state(kind); self.update_active_count()

    def toggle_cursor_startup(self,kind,checked):
        try:setattr(self,kind+'_state',self.cursor_controller(kind).set_startup(checked))
        except (ScrollCursorError,OSError,ValueError) as e:self.refresh_cursors(); self.error(e); return
        self.render_cursor_state(kind); self.update_active_count()

    def install_cursor(self,kind):
        if self.process is not None:return
        if kind in ('capsule','shake') and getattr(self,kind+'_state').installed:
            if self.ask(self.t('cursor_native_update'),self.t('cursor_native_update_note')):
                self.launch(['upgrade-cursor-scroll','--yes'],preserve_draft=True)
            return
        if self.ask(self.t('wind_upgrade' if kind=='wind' and getattr(self.wind_state,'update_required',False) else 'cursor_install_short'),self.t({'capsule':'capsule_install_note','shake':'shake_install_note','wind':'wind_install_note'}[kind])):
            self.launch([{'capsule':'install-capsule','shake':'install-shake','wind':'install-wind'}[kind],'--yes'],preserve_draft=True)

    def wind_settings(self):
        if self.process is not None:return
        try:values=self.wind.settings()
        except (ScrollCursorError,OSError,ValueError) as e:self.error(e);return
        dialog=QDialog(self);dialog.setObjectName('windSettingsDialog');dialog.setWindowTitle('Pars Wind Shift · v'+__version__+' · '+str(len(WIND_STYLES)));dialog.setMinimumWidth(390)
        layout=QVBoxLayout(dialog);description=self.label(self.t('wind_description'),small=True);description.setWordWrap(True);layout.addWidget(description)
        layout.addWidget(self.label(self.t('wind_position'),12,True));grid=QGridLayout();group=QButtonGroup(dialog);group.setExclusive(True)
        for position in range(1,10):
            button=QRadioButton(self.t('wind_pos_'+str(position)));button.setObjectName('windPosition'+str(position));button.setAccessibleName(self.t('wind_pos_'+str(position)));button.setStyleSheet('QRadioButton:checked { font-weight: bold; }');group.addButton(button,position);grid.addWidget(button,(position-1)//3,(position-1)%3)
        group.button(values['position']).setChecked(True);layout.addLayout(grid)
        form=QFormLayout();style=QComboBox();style.setObjectName('windStyle');color=QComboBox();color.setObjectName('windColor');strength=QSpinBox();strength.setObjectName('windIntensity');strength.setRange(15,100);strength.setSuffix(' %');strength.setValue(values['intensity']);size=QComboBox();size.setObjectName('windSize')
        for key,name in WIND_STYLES.items():style.addItem(name,key)
        if getattr(self.wind_state,'update_required',False) or getattr(self.wind_state,'pending_login',False):
            warning=self.label(self.t('wind_preview_only'),small=True);warning.setWordWrap(True);layout.addWidget(warning)
        style.setCurrentIndex(style.findData(values['style']))
        for key in WIND_SIZES:size.addItem(self.t('wind_size_'+key),key)
        size.setCurrentIndex(size.findData(values['size']))
        for name,hexcolor in WIND_COLORS.items():color.addItem(ColorPage.swatch(hexcolor),name+' · '+hexcolor,hexcolor)
        if color.findData(values['color'])<0:color.addItem(ColorPage.swatch(values['color']),values['color'],values['color'])
        color.setCurrentIndex(color.findData(values['color']))
        def pick():
            c=QColorDialog.getColor(QColor(color.currentData()),dialog,self.t('theme_choose_color'),QColorDialog.ColorDialogOption.DontUseNativeDialog)
            if c.isValid():
                h=c.name().upper()
                if color.findData(h)<0:color.addItem(ColorPage.swatch(h),h,h)
                color.setCurrentIndex(color.findData(h))
        custom=self.button('theme_short_custom',pick);row=QWidget();rl=QHBoxLayout(row);rl.setContentsMargins(0,0,0,0);rl.addWidget(color,1);rl.addWidget(custom)
        form.addRow(self.t('wind_style'),style);form.addRow(self.t('theme_choose_color'),row);form.addRow(self.t('wind_intensity'),strength);form.addRow(self.t('wind_size'),size);layout.addLayout(form)
        organic=QCheckBox(self.t('wind_organic'));organic.setObjectName('windOrganic');organic.setToolTip(self.t('wind_organic_help'));organic.setChecked(values['organic']);layout.addWidget(organic)
        preview=MotionPreview('wind');preview.setObjectName('windLivePreview');preview.setFixedSize(294,174);layout.addWidget(preview,0,Qt.AlignmentFlag.AlignCenter)
        detail=QCheckBox(self.t('wind_detail_preview'));detail.setObjectName('windDetailPreview');layout.addWidget(detail)
        def zoom(checked):
            preview.wind_detail=checked;preview.play_wind(preview.wind_direction)
        detail.toggled.connect(zoom)
        def selection():return {'style':style.currentData(),'color':color.currentData(),'intensity':strength.value(),'position':group.checkedId(),'size':size.currentData(),'organic':organic.isChecked()}
        def sample(*_):preview.set_wind_settings(selection());preview.play_wind(preview.wind_direction)
        def reset():
            group.button(WIND_DEFAULTS['position']).setChecked(True);style.setCurrentIndex(style.findData(WIND_DEFAULTS['style']));color.setCurrentIndex(color.findData(WIND_DEFAULTS['color']));strength.setValue(WIND_DEFAULTS['intensity']);size.setCurrentIndex(size.findData(WIND_DEFAULTS['size']));organic.setChecked(WIND_DEFAULTS['organic']);sample()
        group.idClicked.connect(sample);style.currentIndexChanged.connect(sample);color.currentIndexChanged.connect(sample);strength.valueChanged.connect(sample);size.currentIndexChanged.connect(sample);organic.toggled.connect(sample);preview.set_wind_settings(selection())
        row=QHBoxLayout();row.addWidget(self.button('wind_try_left',lambda:preview.play_wind(-1)));row.addWidget(self.button('wind_try_right',lambda:preview.play_wind(1)));row.addStretch();row.addWidget(self.button('wind_reset',reset));layout.addLayout(row)
        buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Save|QDialogButtonBox.StandardButton.Cancel);buttons.button(QDialogButtonBox.StandardButton.Save).setText(self.t('save'));buttons.button(QDialogButtonBox.StandardButton.Cancel).setText(self.t('cancel'))
        buttons.accepted.connect(dialog.accept);buttons.rejected.connect(dialog.reject);layout.addWidget(buttons)
        if dialog.exec()==QDialog.DialogCode.Accepted:
            try:self.wind.save_settings(selection());self.render_cursor_state('wind')
            except (ScrollCursorError,OSError,ValueError) as e:self.error(e)
        preview.animation.stop();dialog.deleteLater()

    def shake_settings(self):
        if self.process is not None:return
        try:values=self.shake.settings()
        except (ScrollCursorError,OSError,ValueError) as e:self.error(e); return
        dialog=QDialog(self); dialog.setObjectName('shakeSettingsDialog'); dialog.setWindowTitle('Fast Shake Vector · '+self.t('cursor_settings')); dialog.setMinimumWidth(380)
        layout=QVBoxLayout(dialog); form=QFormLayout(); inputs={}
        supported=self.shake.trigger_supported()
        keys={'TriggerDuration':'shake_trigger','Sensitivity':'shake_sensitivity','GrowDuration':'shake_grow','ShrinkDuration':'shake_shrink','HoldDuration':'shake_hold','Magnification':'shake_scale'}
        for key,(default,lo,hi) in SETTINGS.items():
            control=QSpinBox() if isinstance(default,int) else QDoubleSpinBox(); control.setRange(lo,hi)
            if isinstance(default,int):control.setSuffix(' ms');control.setSingleStep(10)
            else:control.setDecimals(1);control.setSingleStep(0.1)
            if key=='Sensitivity':control.setToolTip(self.t('shake_sensitivity_tip'))
            if key=='Magnification':control.setSuffix(' ×')
            control.setObjectName('shake'+key); control.setAccessibleName(self.t(keys[key]))
            control.setValue(values[key]); inputs[key]=control
            if key=='TriggerDuration':
                control.setToolTip(self.t('shake_trigger_tip')); control.setEnabled(supported)
                row=QWidget(); line=QHBoxLayout(row); line.setContentsMargins(0,0,0,0)
                slider=QSlider(Qt.Orientation.Horizontal); slider.setObjectName('shakeTriggerSlider'); slider.setAccessibleName(self.t('shake_trigger')); slider.setRange(lo,hi); slider.setSingleStep(10); slider.setValue(control.value()); slider.setEnabled(supported); slider.setToolTip(control.toolTip())
                slider.valueChanged.connect(control.setValue); control.valueChanged.connect(slider.setValue)
                line.addWidget(slider,1); line.addWidget(control); form.addRow(self.t(keys[key]),row)
            else:form.addRow(self.t(keys[key]),control)
        layout.addLayout(form)
        hint=self.label(self.t('shake_trigger_tip' if supported else 'shake_upgrade_required'),small=True); hint.setWordWrap(True); layout.addWidget(hint)
        if not supported:
            if self.shake.upgrade_available():
                upgrade=self.button('shake_upgrade',lambda:(dialog.reject(),self.upgrade_shake()),icon='system-software-update'); upgrade.setObjectName('shakeUpgrade'); layout.addWidget(upgrade)
            else:
                notice=self.label(self.t('shake_upgrade_manual'),small=True); notice.setWordWrap(True); layout.addWidget(notice)
        if not self.shake.vector_ready():
            vectors=self.button('shake_vector',lambda:(dialog.reject(),self.install_vectors()),icon='download');layout.addWidget(vectors)
        buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Save|QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Save).setText(self.t('save')); buttons.button(QDialogButtonBox.StandardButton.Cancel).setText(self.t('cancel'))
        defaults=buttons.addButton(self.t('defaults'),QDialogButtonBox.ButtonRole.ResetRole)
        defaults.clicked.connect(lambda:[inputs[key].setValue(spec[0]) for key,spec in SETTINGS.items() if inputs[key].isEnabled()]); buttons.accepted.connect(dialog.accept); buttons.rejected.connect(dialog.reject);layout.addWidget(buttons)
        if dialog.exec()==QDialog.DialogCode.Accepted:
            try:self.shake.save_settings({key:control.value() for key,control in inputs.items()})
            except (ScrollCursorError,OSError,ValueError) as e:self.error(e)
            self.refresh_cursors()

    def upgrade_shake(self):
        if self.process is None and self.ask(self.t('shake_upgrade'),self.t('shake_upgrade_required')+'\n\n'+self.t('shake_upgrade_login')):
            self.launch(['upgrade-shake','--yes'],preserve_draft=True)

    def install_vectors(self):
        if self.process is None and self.ask(self.t('shake_vector'),self.t('shake_install_note')):
            self.launch(['install-shake-vectors','--yes'],preserve_draft=True)

    def apply_recommended(self):
        if self.process is not None:return
        if self.ask(self.t('quick_recommended'),self.t('quick_recommended_help')):
            self.launch(['recommended-effects','--yes'],preserve_draft=True)

    def bulk(self,enabled,scope='all'):
        if self.process is not None:return
        text=self.t('quick_panel_help' if scope=='panel' else 'quick_desktop_help' if scope=='desktop' else 'quick_on_help' if enabled else 'quick_off_help')
        if scope!='desktop' and self.draft()['dirty']:text+='\n'+self.t('quick_pending_on' if enabled else 'quick_pending')
        if not self.ask(self.t('quick_panel' if scope=='panel' else 'quick_desktop' if scope=='desktop' else 'quick_all' if enabled else 'quick_off'),text):return
        args=['all-effects','on' if enabled else 'off','--yes']
        if scope!='all':args+=['--scope',scope]
        if scope=='desktop':self.launch(args,preserve_draft=True);return
        if enabled and self.migrate.isChecked() and self.info.get('legacy'):args.append('--migrate-legacy')
        if enabled and self.draft()['gear_changed']:args+=['--gear-style',self.gearBox.currentData()]
        if enabled and self.draft()['wave_changed']:args+=['--wave-style',self.waveStyleBox.currentData()]
        if enabled and self.draft()['launcher_changed']:args+=['--launcher-style',self.launcherStyleBox.currentData()]
        if enabled and self.draft()['control_changed']:args+=['--control-style',self.controlStyleBox.currentData()]
        if enabled and self.draft()['terminal_changed']:args+=['--terminal-style',self.terminalStyleBox.currentData()]
        if enabled and self.draft()['palette_changed']:args+=['--palette',self.paletteBox.currentData()]
        self.launch(args)

    def build_maintenance(self):
        _,v=self.page('maintenance','document-revert')
        f,c=self.card(); c.addWidget(self.label(self.t('layout_title'),16,True))
        self.pin=QCheckBox(self.t('pin')); self.pin.toggled.connect(self.selection_changed); c.addWidget(self.pin); self.pin.setToolTip(self.t('pin_help'))
        self.arrangeTray=QCheckBox(self.t('arrange')); self.arrangeTray.toggled.connect(self.selection_changed); c.addWidget(self.arrangeTray); self.arrangeTray.setToolTip(self.t('arrange_help')); self.normalSize=self.button('normal_size',self.normalize_tray); c.addWidget(self.normalSize,0,Qt.AlignmentFlag.AlignLeft); v.addWidget(f)
        f,c=self.card(); self.migrate=QCheckBox(self.t('migration')); self.migrate.toggled.connect(self.selection_changed); c.addWidget(self.migrate); self.migrate.setToolTip(self.t('migration_help')); v.addWidget(f)
        f,c=self.card(); c.addWidget(self.label(self.t('backups'),16,True))
        for attr,key,slot in [('undoButton','undo',self.undo),('restoreButton','restore',self.restore),('recoverButton','recover',self.recover)]:
            b=self.button(key,slot); b.setToolTip(self.t(key+'_help')); c.addWidget(b,0,Qt.AlignmentFlag.AlignLeft); setattr(self,attr,b)
        self.backupPath=self.label('',small=True); self.backupPath.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse); c.addWidget(self.backupPath); self.openBackup=self.button('open_backups',self.open_backups,icon='folder-open'); c.addWidget(self.openBackup,0,Qt.AlignmentFlag.AlignLeft); v.addWidget(f)
        f,c=self.card(); c.addWidget(self.label(self.t('diagnostics'),16,True)); f.setToolTip(self.t('diagnostics_help')); buttons=QHBoxLayout(); self.refreshButton=self.button('refresh',lambda:self.refresh(False)); buttons.addWidget(self.refreshButton); buttons.addWidget(self.button('diagnostics',self.diagnostics)); buttons.addStretch(); c.addLayout(buttons); v.addWidget(f); v.addStretch(1)

    def selected(self):return {k for k,c in self.checks.items() if self.info.get('available',{}).get(k) and c.isChecked()}
    def set_all(self,value):
        if self.process is not None:return
        self._refreshing=True
        for key,b in self.checks.items():b.setChecked(bool(value and self.info.get('available',{}).get(key)))
        self._refreshing=False; self.selection_changed()

    def navigate(self,key):
        self.tabs.setCurrentIndex(self.page_ids[key])
        if key in ('apps','tray'):self.jump_effects(key)

    def gear_changed(self,*_):
        if 'settings' not in self.rows or not hasattr(self,'gearBox'):return
        key=self.gearBox.currentData() or 'classic'
        preview=self.rows['settings']['preview']; changed=key!=preview.gear_style
        preview.set_gear_style(key)
        if key in self.gearChoices:self.gearChoices[key].setChecked(True)
        if changed and not self._refreshing and _:preview.play()
        self.selection_changed()

    def launcher_changed(self,*_):
        if 'launcher' not in self.rows or not hasattr(self,'launcherStyleBox'):return
        key=self.launcherStyleBox.currentData() or 'pars-paw'
        preview=self.rows['launcher']['preview']; changed=key!=preview.launcher_style
        preview.set_launcher_style(key)
        if changed and not self._refreshing and _:preview.play()
        self.selection_changed()

    def sync_glass_profile(self):
        glass=self.info.get('control_glass',{})
        signature=(glass.get('state'),glass.get('profile'))
        if signature!=self._glass_profile_status:
            self._glass_profile_status=signature
            selected=self.controlGlassProfileBox.findData(glass.get('profile')) if glass.get('state')=='on' else -1
            previous=self.controlGlassProfileBox.blockSignals(True)
            try:self.controlGlassProfileBox.setCurrentIndex(max(0,selected))
            finally:self.controlGlassProfileBox.blockSignals(previous)
            self.glass_saved_profile=self.controlGlassProfileBox.currentData()

    def glass_profile_action(self, state):
        profile=self.controlGlassProfileBox.currentData() or 'cupertino'
        current=state.get('profile')
        update=bool(state.get('update_available') or (state.get('state')=='on' and current in ('cupertino','native','v10','modular','rounded') and current!=profile))
        enable=state.get('state')!='on' or update
        return profile,enable,'control_glass_update' if update else 'control_glass_on' if enable else 'control_glass_off'

    def change_control_glass(self):
        state=self.info.get('control_glass',{})
        profile,enable,title=self.glass_profile_action(state)
        if self.ask(self.t(title),self.t('control_glass_confirm')):
            args=['control-glass','on','--profile',profile,'--yes'] if enable else ['control-glass','off','--yes']
            self.launch(args,preserve_draft=True)

    def control_changed(self,*_):
        if 'control' not in self.rows or not hasattr(self,'controlStyleBox'):return
        key=self.controlStyleBox.currentData() or patches.CONTROL_DEFAULT
        preview=self.rows['control']['preview']; changed=key!=preview.control_style
        preview.set_control_style(key)
        if changed and not self._refreshing and _:preview.play()
        self.selection_changed()

    def terminal_changed(self,*_):
        if 'terminal' not in self.rows or not hasattr(self,'terminalStyleBox'):return
        key=self.terminalStyleBox.currentData() or patches.TERMINAL_DEFAULT
        preview=self.rows['terminal']['preview']; changed=key!=preview.terminal_style
        preview.set_terminal_style(key)
        if changed and not self._refreshing and _:preview.play()
        self.selection_changed()

    def palette_changed(self,*_):
        if hasattr(self,'paletteBox') and hasattr(self,'colorPreview') and 'folder' in self.rows:
            key=self.paletteBox.currentData() or 'auto'; self.colorPreview.set_palette(key); self.rows['folder']['preview'].set_palette(key)
        self.selection_changed()

    def draft(self):
        return ui_model.draft_state(self.info,self.selected(),self.paletteBox.currentData(),self.google.isChecked(),pin=self.pin.isChecked(),arrange=self.arrangeTray.isChecked(),migrate=self.migrate.isChecked(),gear_style=self.gearBox.currentData(),wave_style=self.waveStyleBox.currentData(),launcher_style=self.launcherStyleBox.currentData(),control_style=self.controlStyleBox.currentData(),terminal_style=self.terminalStyleBox.currentData())

    def capture_draft(self):
        return {'selected':self.selected(),'palette':self.paletteBox.currentData(),'gear_style':self.gearBox.currentData(),'wave_style':self.waveStyleBox.currentData(),'launcher_style':self.launcherStyleBox.currentData(),'control_style':self.controlStyleBox.currentData(),'terminal_style':self.terminalStyleBox.currentData(),'google':self.google.isChecked(),'pin':self.pin.isChecked(),'arrange':self.arrangeTray.isChecked(),'migrate':self.migrate.isChecked(),'tab':self.tabs.currentIndex(),'search':self.searchBox.text(),'category':self.sectionBox.currentData(),'theme':{k:c.currentData() for k,c in self.themeCombos.items()},'accent':self.accentBox.currentData(),'sounds':self.soundPage.snapshot(),'colors':self.colorPage.snapshot(),'sddm':self.sddmPage.snapshot(),'wallpapers':self.wallpaperPage.snapshot(),'grub':self.grub_selection(),'grub_preview_mode':self.grubModeBox.currentData(),'glass_profile':self.controlGlassProfileBox.currentData(),'window_layout_mode':'rules' if self.windowLayoutRulesMode.isChecked() else 'session','window_layout_multi_window':self.windowLayoutMultiWindow.isChecked(),'reveal':self.titlebarPage.snapshot()}

    def load_draft(self,draft):
        self._refreshing=True
        for key,b in self.checks.items():b.setChecked(key in draft['selected'])
        self.paletteBox.setCurrentIndex(max(0,self.paletteBox.findData(draft['palette']))); self.google.setChecked(draft['google']); self.pin.setChecked(draft['pin']); self.arrangeTray.setChecked(draft['arrange']); self.migrate.setChecked(draft['migrate']); self.tabs.setCurrentIndex(draft['tab']); self.searchBox.setText(draft['search']); self.sectionBox.setCurrentIndex(max(0,self.sectionBox.findData(draft.get('category','all'))))
        for key,value in draft.get('theme',{}).items():
            combo=self.themeCombos.get(key)
            if combo is not None and combo.findData(value)>=0:combo.setCurrentIndex(combo.findData(value))
        accent=draft.get('accent')
        if accent and self.accentBox.findData(accent)<0:self.accentBox.addItem(ColorPage.swatch(accent),accent,accent)
        if accent:self.accentBox.setCurrentIndex(self.accentBox.findData(accent))
        self.gearBox.setCurrentIndex(max(0,self.gearBox.findData(draft.get('gear_style',self.info.get('gear_style','classic')))))
        self.waveStyleBox.setCurrentIndex(max(0,self.waveStyleBox.findData(draft.get('wave_style',self.info.get('wave_style','follow')))))
        self.launcherStyleBox.setCurrentIndex(max(0,self.launcherStyleBox.findData(draft.get('launcher_style',self.info.get('launcher_style','pars-paw')))))
        self.controlStyleBox.setCurrentIndex(max(0,self.controlStyleBox.findData(draft.get('control_style',self.info.get('control_style',patches.CONTROL_DEFAULT)))))
        self.terminalStyleBox.setCurrentIndex(max(0,self.terminalStyleBox.findData(draft.get('terminal_style',self.info.get('terminal_style',patches.TERMINAL_DEFAULT)))))
        self.soundPage.restore_snapshot(draft.get('sounds'))
        self.colorPage.restore_snapshot(draft.get('colors'))
        if draft.get('tab')==5:self.sddmPage.reload();self.sddmPage.restore_snapshot(draft.get('sddm'))
        self.wallpaperPage.restore_snapshot(draft.get('wallpapers'))
        if 'grub' in draft:self.set_grub_selection(draft['grub'],mode_if_empty=draft.get('grub_preview_mode','standard'))
        if 'glass_profile' in draft:self.controlGlassProfileBox.setCurrentIndex(max(0,self.controlGlassProfileBox.findData(draft['glass_profile'])))
        layout_mode=draft.get('window_layout_mode','session')
        self.windowLayoutRulesMode.setChecked(layout_mode=='rules')
        self.windowLayoutSessionMode.setChecked(layout_mode!='rules')
        self.windowLayoutMultiWindow.setChecked(draft.get('window_layout_multi_window',True))
        self.window_layout_mode_changed()
        self.titlebarPage.restore_snapshot(draft.get('reveal'))
        self._refreshing=False; self.gear_changed(); self.launcher_changed(); self.control_changed(); self.terminal_changed(); self.palette_changed(); self.update_controls()

    def change_language(self,*_):
        mode=self.languageBox.currentData()
        if self._refreshing or self.process is not None or self.wallpaperPage.busy or mode not in i18n.MODES or mode==self.language_mode:return
        draft=self.capture_draft()
        try:i18n.save_mode(self.language_path,mode)
        except OSError as e:self.error(e); self.languageBox.blockSignals(True); self.languageBox.setCurrentIndex(self.languageBox.findData(self.language_mode)); self.languageBox.blockSignals(False); return
        self.language_mode=mode; self.language=i18n.resolve(mode); self.build(); self.load_draft(draft); self.update_banner()

    def selection_changed(self,*_):
        if self._refreshing or not hasattr(self,'applyButton') or not hasattr(self,'migrate'):return
        self.update_controls()

    def update_controls(self):
        busy=self.process is not None or self.wallpaperPage.busy; info=self.info; draft=self.draft(); chosen=draft['selected']
        if hasattr(self,'titlebarPage'):self.titlebarPage.controls(busy)
        grub_page=self.tabs.currentIndex()==7
        layout_page=self.tabs.currentIndex()==8
        self.applyButton.setVisible(not grub_page and not layout_page);self.reviewButton.setVisible(not grub_page and not layout_page)
        self.grubApplyButton.setVisible(grub_page)
        if layout_page:
            self.windowLayoutSaveButton.setEnabled(not busy)
            self.window_layout_mode_changed()
            self.windowLayoutSessionMode.setEnabled(not busy)
            self.windowLayoutRulesMode.setEnabled(not busy)
            self.windowLayoutApplyButton.setEnabled(not busy and bool(self.window_layout_last_status.get('managed')))
            self.windowLayoutRestoreButton.setEnabled(not busy and bool(self.window_layout_last_status.get('managed')))
            self.windowLayoutStatusButton.setEnabled(not busy)
        self.discardButton.setVisible(not grub_page and not layout_page);self.discardButton.setText(self.t('discard'))
        statuses={'unavailable':'unavailable','installed':'enabled','remove':'will_disable','selected':'will_enable','off':'disabled','legacy_selected':'legacy_selected','legacy':'legacy'}
        for key,b in self.checks.items():
            state=ui_model.feature_status(key,info,chosen); status=self.rows[key]['status']
            status.setText(self.t(statuses[state])); active=state=='installed'
            if status.property('active')!=active:status.setProperty('active',active); status.style().unpolish(status); status.style().polish(status)
            b.setText(self.t('on' if b.isChecked() else 'off')); b.setEnabled(not busy and bool(info.get('available',{}).get(key)))
        self.update_active_count()
        safe=not busy and info.get('version')==SUPPORTED and not any(info.get(k) for k in ('drift','pending','error'))
        setup_mode=bool(draft['setup'] or (not info.get('live') and not draft['preferences_only']))
        self.iconUpdate.setVisible(bool(info.get('icon_update_available'))); self.iconUpdate.setEnabled(safe)
        self.sync_glass_profile()
        appearance=self.tabs.currentIndex()==1
        effects=self.tabs.currentIndex()==0
        glass_pending=effects and self.glass_dirty()
        inline_count=len(self.inline_color_keys()) if effects else 0
        count,dirty,can_apply=ui_model.footer_choices(self.tabs.currentIndex(),draft,appearance_changes=(len(self.theme_changes())+int(self.titlebarPage.dirty())) if appearance else 0,grub_changed=self.grub_dirty() if self.tabs.currentIndex()==7 else False,inline_colors=inline_count,glass_changed=glass_pending,busy=busy,safe=safe)
        self.applyButton.setText(self.t('panel_apply' if appearance or not setup_mode or not draft['dirty'] else 'panel_setup'))
        self.applyButton.setEnabled(can_apply); self.reviewButton.setVisible(not appearance); self.reviewButton.setEnabled(bool(safe and draft['dirty'])); self.discardButton.setEnabled(not busy and (self.theme_dirty() or self.titlebarPage.has_edits() if appearance else dirty))
        self.footerText.setText(self.t('changes_count',count=count) if count else self.t('no_changes'))
        self.footerHint.setText(self.t('footer_appearance_scope' if appearance else 'footer_effect_scope' if effects and (inline_count or glass_pending) else 'layout_hint' if draft['layout'] else 'setup_hint' if draft['setup'] else 'live_hint')); self.footerText.setToolTip(self.footerHint.text())
        self.applyButton.setToolTip(self.t('footer_page_scope'))
        self.sidebarSystem.setText('Plasma '+str(info.get('version','?')))
        self.pin.setEnabled(not busy and 'settings' in chosen); self.arrangeTray.setEnabled(not busy)
        self.google.setEnabled(not busy and 'clock' in chosen and bool(info.get('google_available'))); self.fontStatus.setText(self.t('font_present' if info.get('google_available') else 'font_missing'))
        self.migrate.setEnabled(not busy and bool(info.get('legacy'))); self.normalSize.setEnabled(safe); self.paletteBox.setEnabled(not busy)
        self.restoreButton.setEnabled(not busy and bool(info.get('prepared',info.get('features')) or info.get('control_glass',{}).get('managed')) and not any(info.get(k) for k in ('drift','pending','error')))
        self.undoButton.setEnabled(not busy and bool(info.get('undo_available')) and not any(info.get(k) for k in ('drift','pending','error'))); self.recoverButton.setEnabled(not busy and bool(info.get('pending')))
        self.openBackup.setEnabled(self.engine.state.is_dir()); self.backupPath.setText(str(self.engine.state)); self.refreshButton.setEnabled(not busy); self.languageBox.setEnabled(not busy); self.selectAll.setEnabled(safe and info.get('session')=='wayland'); self.clearAll.setEnabled(safe and info.get('session')=='wayland'); self.quickMenu.setEnabled(safe and info.get('session')=='wayland'); self.quickRefresh.setEnabled(not busy); self.progress.setVisible(busy)
        for attr in ('themeInstallButton','themeRefreshButton','themeRestoreButton','themeRecommended'):
            if hasattr(self,attr):getattr(self,attr).setEnabled(not busy)
        for combo in getattr(self,'themeCombos',{}).values():combo.setEnabled(not busy)
        if hasattr(self,'accentBox'):self.accentBox.setEnabled(not busy)
        if hasattr(self,'customAccentButton'):self.customAccentButton.setEnabled(not busy)
        self.gearBox.setEnabled(not busy)
        self.waveStyleBox.setEnabled(not busy)
        self.launcherStyleBox.setEnabled(not busy and bool(info.get('available',{}).get('launcher')))
        self.controlStyleBox.setEnabled(not busy and bool(info.get('available',{}).get('control')))
        glass=info.get('control_glass',{})
        _,_,glass_title=self.glass_profile_action(glass)
        self.controlGlassButton.setText(self.t(glass_title))
        glass_safe=safe and bool(glass.get('available')) and glass.get('state') not in ('drift','partial')
        self.controlGlassButton.setEnabled(glass_safe); self.controlGlassProfileBox.setEnabled(glass_safe)

        self.terminalStyleBox.setEnabled(not busy and bool(info.get('available',{}).get('terminal')))
        self.controlColorBox.setEnabled(not busy and self.colorPage.read_ok)
        self.terminalColorBox.setEnabled(not busy and self.colorPage.read_ok)
        self.controlColorApply.setEnabled(not busy and self.colorPage.dirty_one("control"))
        self.terminalColorApply.setEnabled(not busy and self.colorPage.dirty_one("terminal"))
        self.controlColorReset.setEnabled(not busy and self.colorPage.read_ok and "control" in self.colorPage.values)
        self.terminalColorReset.setEnabled(not busy and self.colorPage.read_ok and "terminal" in self.colorPage.values)
        for tile in self.gearChoices.values():tile.setEnabled(not busy)
        self.render_capsule_state()
        for row in self.rows.values():
            if row.get('artwork_button') is not None:row['artwork_button'].setEnabled(not busy and self.colorPage.artwork_ok)
        for page in (self.soundPage,self.colorPage,self.sddmPage,self.wallpaperPage):page.setEnabled(not busy)
        if hasattr(self,"grubCard"):
            self.grubCard.setEnabled(not busy)
            selected=self.grub_selection() is not None
            self.grubModeBox.setEnabled(not busy);self.grubThemeBox.setEnabled(not busy)
            self.grubGallery.setEnabled(not busy)
            self.grubStageButton.setEnabled(not busy and selected)
            self.grubApplyButton.setEnabled(not busy and self.grub_dirty())
            self.grubApplyButton.setToolTip(self.t('grub_apply_help'))
            self.grubClearButton.setVisible(grub_page and self.grub_dirty())
            self.grubClearButton.setEnabled(not busy and self.grub_dirty())
            self.grubRestoreButton.setEnabled(not busy and self.grub_restore_available)
            self.grubAdvancedToggle.setEnabled(not busy)
            self.splashCard.setEnabled(not busy)
            self.splashActivate.setEnabled(not busy and self.splash_ready and (not self.splash_active or self.splash_configured))
            self.splashRestore.setEnabled(not busy and self.splash_active)
            self.splashCheck.setEnabled(not busy);self.splashAdvancedToggle.setEnabled(not busy)
            self.splashQuietCheck.setEnabled(not busy and bool(self.splash_display_info.get('managed')))
            self.splashDisplayApply.setEnabled(not busy and bool(self.splash_display_info.get('managed')) and self.splashQuietCheck.isChecked()!=(self.splash_display_mode=='quiet'))
        if self.tabs.currentIndex()==3:
            sound_dirty=self.soundPage.dirty()
            self.applyButton.setText(self.t('panel_apply')); self.applyButton.setEnabled(not busy and sound_dirty)
            self.discardButton.setEnabled(not busy and sound_dirty); self.reviewButton.hide()
            self.footerText.setText(self.t('changes_count',count=1) if sound_dirty else self.t('no_changes'))
            self.footerText.setToolTip(self.t('sounds_note')); self.soundPage.setEnabled(not busy)
        if self.tabs.currentIndex() in (4,5):
            page=self.colorPage if self.tabs.currentIndex()==4 else self.sddmPage
            dirty=page.dirty();self.applyButton.setText(self.t('panel_apply'));self.applyButton.setEnabled(not busy and dirty)
            self.discardButton.setEnabled(not busy and dirty);self.reviewButton.hide();page.setEnabled(not busy)
            self.footerText.setText(self.t('changes_count',count=1) if dirty else self.t('no_changes'));self.footerText.setToolTip(self.t('colors_intro' if self.tabs.currentIndex()==4 else 'sddm_safety'))

        if self.tabs.currentIndex()==6:
            page=self.wallpaperPage;dirty=page.dirty();self.applyButton.setText(self.t('panel_apply'));self.applyButton.setEnabled(not busy and page.can_apply());self.discardButton.setEnabled(not busy and dirty);self.reviewButton.hide();self.footerText.setText(self.t('changes_count',count=1) if dirty else self.t('no_changes'));self.footerText.setToolTip(self.t('wallpaper_intro'))

        if self.tabs.currentIndex()==7:
            dirty=self.grub_dirty();self.applyButton.hide();self.grubApplyButton.show();self.reviewButton.hide()
            self.grubApplyButton.setText(self.t('grub_activate'))
            self.grubApplyButton.setToolTip(self.t('grub_apply_help'))
            self.grubApplyButton.setEnabled(not busy and dirty)
            self.grubClearButton.setVisible(dirty);self.grubClearButton.setEnabled(not busy and dirty)
            # The current/selected theme status is shown beside the GRUB action
            # inside its own card, not in the shared footer used by Plymouth.
            self.discardButton.setVisible(False)

    def update_banner(self):
        info=self.info; version=info.get('version','?')
        if self.process is not None:kind='busy'
        elif info.get('pending'):kind='recovery'
        elif info.get('drift'):kind='drift'
        elif info.get('error'):kind='error'
        elif version!=SUPPORTED:kind='incompatible'
        elif self.result_kind:kind=self.result_kind
        elif info.get('legacy'):kind='migration'
        elif not info.get('live') or not info.get('prepared'):kind='first'
        else:kind='ready'
        self.bannerTitle.setText(self.t('effect_ready' if kind=='ready' else kind+'_title')); self.bannerText.setText(self.t(kind+'_text',version=version,supported=SUPPORTED)); self.bannerText.setVisible(kind not in ('ready','saved','first')); self.banner.setVisible(kind!='ready')
        self.bannerTitle.setToolTip(self.bannerText.text())

    def refresh(self,reset=False):
        self._refreshing=True; previous_gear=self.info.get('gear_style','classic'); previous_wave=self.info.get('wave_style','follow'); previous_launcher=self.info.get('launcher_style','pars-paw'); previous_control=self.info.get('control_style',patches.CONTROL_DEFAULT); previous_terminal=self.info.get('terminal_style',patches.TERMINAL_DEFAULT); self.info=self.engine.status(); info=self.info
        if reset or self.waveStyleBox.currentData()==previous_wave:self.waveStyleBox.setCurrentIndex(max(0,self.waveStyleBox.findData(info.get('wave_style','follow'))))
        if reset or self.gearBox.currentData()==previous_gear:self.gearBox.setCurrentIndex(max(0,self.gearBox.findData(info.get('gear_style','classic'))))
        if reset or self.launcherStyleBox.currentData()==previous_launcher:self.launcherStyleBox.setCurrentIndex(max(0,self.launcherStyleBox.findData(info.get('launcher_style','pars-paw'))))
        if reset or self.controlStyleBox.currentData()==previous_control:self.controlStyleBox.setCurrentIndex(max(0,self.controlStyleBox.findData(info.get('control_style',patches.CONTROL_DEFAULT))))
        if reset or self.terminalStyleBox.currentData()==previous_terminal:self.terminalStyleBox.setCurrentIndex(max(0,self.terminalStyleBox.findData(info.get('terminal_style',patches.TERMINAL_DEFAULT))))
        if reset:
            defaults=ui_model.initial_selection(info) if info.get('managed') or info.get('legacy') else set()
            for key,b in self.checks.items():b.setChecked(key in defaults)
            self.paletteBox.setCurrentIndex(max(0,self.paletteBox.findData(info.get('palette','auto'))))
            self.google.setChecked(bool(info.get('google')) if info.get('managed') else bool(info.get('google_available')))
            self.pin.setChecked(False); self.arrangeTray.setChecked(False); self.migrate.setChecked(bool(info.get('legacy')))
        else:
            for key,b in self.checks.items():
                if not info.get('available',{}).get(key):b.setChecked(False)
        self._refreshing=False; self.gear_changed(); self.launcher_changed(); self.control_changed(); self.terminal_changed(); self.palette_changed(); self.refresh_color_display(); self.refresh_cursors(); self.update_banner()

    def discard(self):
        self.refresh(True)
        self._refreshing=True
        for key,b in self.checks.items():b.setChecked(key in self.info.get('features',()) and self.info.get('available',{}).get(key,False))
        self.migrate.setChecked(False); self.pin.setChecked(False); self.arrangeTray.setChecked(False)
        self._refreshing=False; self.selection_changed()

    def args(self):
        opts=['--live','--features',','.join(sorted(self.selected()))]
        if not self.google.isChecked():opts+=['--no-google']
        if self.migrate.isChecked() and self.info.get('legacy'):opts+=['--migrate-legacy']
        if self.pin.isChecked() and 'settings' in self.selected():opts+=['--pin-settings']
        if self.arrangeTray.isChecked():opts+=['--arrange-tray']
        if self.draft()['palette_changed']:opts+=['--palette',self.paletteBox.currentData()]
        if self.draft()['gear_changed']:opts+=['--gear-style',self.gearBox.currentData()]
        if self.draft()['wave_changed']:opts+=['--wave-style',self.waveStyleBox.currentData()]
        if self.draft()['launcher_changed']:opts+=['--launcher-style',self.launcherStyleBox.currentData()]
        if self.draft()['control_changed']:opts+=['--control-style',self.controlStyleBox.currentData()]
        if self.draft()['terminal_changed']:opts+=['--terminal-style',self.terminalStyleBox.currentData()]
        return opts

    def plan_details(self):
        t=self.t; draft=self.draft(); sel=draft['selected']; migrate=draft['migration']; layout=False; notes=[]; files={}; privileged=False
        if not draft['preferences_only']:
            plan=self.engine.live_plan(sel,google=self.google.isChecked(),migrate=migrate); notes=plan.notes.copy(); files=plan.changed; privileged=any(k.startswith('system/') for k in files)
            if draft['layout']:
                before,after,more=self.engine.panel_plan(migrate,pin=self.pin.isChecked() and 'settings' in sel,arrange_tray=self.arrangeTray.isChecked()); layout=before!=after; notes+=more
        added,removed,retained=ui_model.changes(self.info,sel)
        def names(keys):return ', '.join(i18n.feature(self.language,k)[0] for k in patches.FEATURES if k in keys) or '—'
        self._review_needs_confirmation=bool(files or layout)
        summary='\n'.join([t('enable_list',items=names(added)),t('disable_list',items=names(removed)),t('keep_list',items=names(retained)),t('file_count',count=len(files)),t('layout_change',value=t('yes' if layout else 'no')),t('auth_need',value=t('may_need' if privileged else 'none_needed')),t('restart_need',value=t('yes' if self._review_needs_confirmation else 'no'))])
        if draft['palette_changed']:summary+='\n'+t('folder_palette')+': '+t('palette_'+self.paletteBox.currentData())
        if draft['wave_changed']:summary+='\n'+t('wave_style')+': '+self.waveStyleBox.currentText()
        if draft['gear_changed']:summary+='\n'+t('gear_style')+': '+self.gearBox.currentText()
        if draft['launcher_changed']:summary+='\n'+t('launcher_style')+': '+self.launcherStyleBox.currentText()
        if draft['control_changed']:summary+='\n'+t('control_style')+': '+self.controlStyleBox.currentText()
        if draft['terminal_changed']:summary+='\n'+t('terminal_style')+': '+self.terminalStyleBox.currentText()
        details='\n'.join(notes+['']+list(sorted(files)))
        return summary,details

    def review(self):
        try:
            summary,details=self.plan_details(); self.dialog_text(self.t('review_title'),self.t('review_intro')+'\n\n'+summary,details)
        except (MotionError,OSError,ValueError) as e:self.error(e)

    def dialog_text(self,title,summary,details):
        d=QDialog(self); d.setWindowTitle(title); d.resize(710,460); v=QVBoxLayout(d); v.addWidget(self.label(summary)); edit=QPlainTextEdit(details); edit.setReadOnly(True); v.addWidget(edit,1); buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Close); buttons.button(QDialogButtonBox.StandardButton.Close).setText(self.t('close')); buttons.rejected.connect(d.reject); v.addWidget(buttons); d.exec()

    def operation_result_dialog(self,title,summary,details,command=None):
        d=QDialog(self);d.setWindowTitle(title);d.resize(680,440);v=QVBoxLayout(d);v.setSpacing(10)
        message=self.label(summary,13,True);message.setWordWrap(True);v.addWidget(message)
        if command:
            v.addWidget(self.label(self.t('grub_command_label'),small=True))
            row=QHBoxLayout();line=QLineEdit(command);line.setReadOnly(True);line.setCursorPosition(0);row.addWidget(line,1)
            copy=self.button('splash_copy_command',lambda:QApplication.clipboard().setText(command),icon='edit-copy');row.addWidget(copy);v.addLayout(row)
        toggle=QToolButton();toggle.setObjectName('advancedToggle');toggle.setText(self.t('details'));toggle.setCheckable(True);toggle.setArrowType(Qt.ArrowType.NoArrow);toggle.setIcon(self.ui_icon('chevron-right'))
        toggle.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon);v.addWidget(toggle)
        edit=QPlainTextEdit(details);edit.setReadOnly(True);edit.setMinimumHeight(130);edit.setVisible(False);v.addWidget(edit,1)
        toggle.toggled.connect(lambda checked:(edit.setVisible(checked),toggle.setIcon(self.ui_icon('chevron-down' if checked else 'chevron-right'))))
        buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Close);buttons.button(QDialogButtonBox.StandardButton.Close).setText(self.t('close'));buttons.rejected.connect(d.reject);v.addWidget(buttons)
        d.exec()

    def ask(self,title,text,details=None):
        box=QMessageBox(QMessageBox.Icon.Question,title,text,parent=self); box.setTextFormat(Qt.TextFormat.PlainText); box.setStandardButtons(QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No); box.setDefaultButton(QMessageBox.StandardButton.No)
        box.button(QMessageBox.StandardButton.Yes).setText(self.t('continue')); box.button(QMessageBox.StandardButton.No).setText(self.t('cancel'))
        if details:box.setDetailedText(details)
        return box.exec()==QMessageBox.StandardButton.Yes

    def apply(self):
        if not self.draft()['dirty'] or self.process is not None:return
        try:summary,details=self.plan_details()
        except (MotionError,OSError,ValueError) as e:self.error(e);return
        if self._review_needs_confirmation and not self.ask(self.t('apply_confirm'),summary+'\n\n'+self.t('apply_note'),details):return
        if self.draft()['palette_only']:self.launch(['palette',self.paletteBox.currentData(),'--transaction']);return
        if self.draft()['preferences_only']:
            opts=['preferences']
            if self.draft()['gear_changed']:opts+=['--gear-style',self.gearBox.currentData()]
            if self.draft()['wave_changed']:opts+=['--wave-style',self.waveStyleBox.currentData()]
            if self.draft()['launcher_changed']:opts+=['--launcher-style',self.launcherStyleBox.currentData()]
            if self.draft()['control_changed']:opts+=['--control-style',self.controlStyleBox.currentData()]
            if self.draft()['terminal_changed']:opts+=['--terminal-style',self.terminalStyleBox.currentData()]
            if self.draft()['palette_changed']:opts+=['--palette',self.paletteBox.currentData()]
            self.launch(opts);return
        self.launch(['apply',*self.args(),'--yes'])

    def refresh_icons(self):
        if self.ask(self.t('icon_update'),self.t('icon_update_tip')):self.launch(['refresh-icons','--yes'],preserve_draft=True)
    def normalize_tray(self):
        if self.ask(self.t('normal_size'),self.t('normal_confirm')):self.launch(['normal-tray-size','--yes'],preserve_draft=True)
    def restore(self):
        if self.ask(self.t('restore'),self.t('restore_help')+'\n\n'+self.t('apply_note')):self.launch(['restore','--yes'])
    def undo(self):
        args=['undo','--yes']; text=self.t('undo_help')
        if self.info.get('last_panel_changed'):text+='\n\n'+self.t('undo_layout_warning');args+=['--restore-panel']
        if self.ask(self.t('undo'),text):self.launch(args)
    def recover(self):
        if self.ask(self.t('recover'),self.t('recover_help')+'\n\n'+self.t('undo_layout_warning')):self.launch(['recover','--restore-panel','--yes'])
    def open_backups(self):
        if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.engine.state))):self.error(self.t('backup_open_error'))
    def diagnostics(self):self.dialog_text(self.t('diagnostics'),self.t('diagnostics_help'),json.dumps(self.engine.status(),ensure_ascii=False,indent=2)+'\n\n'+self.last_log)

    def error(self,e):
        raw=str(e); lower=raw.lower()
        reasons=[('is not installed','theme_not_installed'),('install it first','theme_not_installed'),('earlier hand-installed','error_legacy'),('no original legacy backup','error_backup'),('backup checksum','error_backup'),('outside pars motion','drift_text'),('one identifiable','error_layout'),('source anchor','error_source'),('incompatible source','error_source'),('interrupted transaction','recovery_text')]
        key=next((key for needle,key in reasons if needle in lower),'error_generic')
        box=QMessageBox(QMessageBox.Icon.Warning,'Pars Motion',self.t(key),parent=self); box.setTextFormat(Qt.TextFormat.PlainText); box.setDetailedText(raw); box.setStandardButtons(QMessageBox.StandardButton.Close); box.button(QMessageBox.StandardButton.Close).setText(self.t('close')); box.exec()

    def launch(self,argv,preserve_draft=False):
        if self.process is not None or self.wallpaperPage.busy:return
        self.operation=argv[0]; self.operation_args=tuple(argv); self.preserved_draft=self.capture_draft() if preserve_draft else None
        self.result_kind=None; self.result_dir=tempfile.TemporaryDirectory(prefix='pars-motion-result-'); result=Path(self.result_dir.name)/'result.json'; log=Path(self.result_dir.name)/'operation.log'
        env=os.environ.copy(); env['PARS_MOTION_GUI_AUTH']='1'; env['PARS_MOTION_LANG']=self.language; env['SUDO_ASKPASS']=str(Path(__file__).resolve().parent/'askpass')
        try:
            with log.open('wb') as output:
                self.process=subprocess.Popen([sys.executable,'-m','pars_motion.gui_runner',str(result),*argv],cwd=str(Path(__file__).parent.parent),env=env,stdin=subprocess.DEVNULL,stdout=output,stderr=subprocess.STDOUT,start_new_session=True)
            self.timer.start(); self.update_controls(); self.update_banner()
        except OSError as e:
            self.result_dir.cleanup(); self.result_dir=None; self.process=None; self.error(e)

    def poll_process(self):
        if self.process is None or self.process.poll() is None:return
        path=Path(self.result_dir.name)/'result.json';code=None
        try:code=json.loads(path.read_text()).get('exit_code')
        except (ValueError,OSError):pass
        try:self.last_log=(Path(self.result_dir.name)/'operation.log').read_text(errors='replace')
        except OSError:self.last_log=''
        followup=self._footer_effect_followup;self._footer_effect_followup=False
        self.process=None; self.timer.stop(); self.result_dir.cleanup(); self.result_dir=None; self.result_kind='saved' if code==0 else 'failed'
        self.refresh((code==0 and self.operation!='sddm-themes') or self.operation=='all-effects')
        if hasattr(self,'themeCombos'):
            self.refresh_themes()
        if self.operation=='sddm-themes' and self.tabs.currentIndex()==5:self.sddmPage.reload(reset=(code==0 and self.operation_args[1]!="install"))
        if self.operation=='window-layout':self.refresh_window_layout_status()
        if self.operation=='titlebar':self.titlebarPage.refresh(preserve=code!=0)
        desktop_only=self.operation=='all-effects' and '--scope' in self.operation_args and 'desktop' in self.operation_args
        if self.preserved_draft and (code==0 or desktop_only or self.operation=='recommended-effects'):
            if self.operation=='recommended-effects':
                # Explicit recommended action supersedes only these two panel design drafts.
                for key,default in (('control_style',patches.CONTROL_DEFAULT),('terminal_style',patches.TERMINAL_DEFAULT)):
                    self.preserved_draft[key]=self.info.get(key,default)
            if code==0 and self.operation=='control-glass':self.preserved_draft['glass_profile']=self.glass_saved_profile
            if code==0 and self.operation=='titlebar':self.preserved_draft['reveal']=self.titlebarPage.snapshot()
            self.load_draft(self.preserved_draft)
        if self.operation=='boot-splash':
            self.refresh_boot_splash()
            if code==0:
                action=self.operation_args[1]
                if action=='display':
                    mode=self.operation_args[self.operation_args.index('--mode')+1]
                    summary=self.t('splash_display_result_quiet' if mode=='quiet' else 'splash_display_result_normal')
                else:
                    summary=self.t('splash_result_restored' if action=='restore' else 'splash_result_active')
                self.operation_result_dialog(self.t('splash_title'),summary,self.last_log or '')
        if self.operation=='grub-theme':
            action=self.operation_args[1]
            self.refresh_grub_choices(reset=(code==0 and action in ('activate','restore')))
            if code==0:
                if action=='stage':
                    match=re.search(r'(?m)^\s*(source \$prefix/themes/[^\s]+/preview\.cfg)\s*$',self.last_log)
                    command=match.group(1) if match else None
                    summary=self.t('grub_stage_result' if command else 'grub_stage_result_no_command')
                elif action=='restore':summary=self.t('grub_restore_result');command=None
                else:summary=self.t('grub_activate_result');command=None
                self.operation_result_dialog(self.t('grub_preview_title'),summary,self.last_log or '',command)
        if self.operation=='all-effects' and code==0:self.dialog_text(self.t('quick_all'),self.t('quick_done'),self.last_log or '')
        if code!=0:
            if self.operation=='all-effects':self.dialog_text(self.t('quick_all'),self.t('quick_partial'),self.last_log or 'No operation result received.')
            elif self.operation in ('boot-splash','grub-theme'):
                self.operation_result_dialog(self.t('boot_change_error_title'),self.t('boot_change_error'),self.last_log or 'No operation result received.')
            else:self.error(self.last_log or 'No operation result received.')
        if code==0 and self.operation=='upgrade-shake':
            QMessageBox.information(self,self.t('shake_upgrade'),self.t('shake_upgrade_login'))
        self.preserved_draft=None; self.update_controls(); self.update_banner()
        if followup and code==0:self.apply_inline_effects()

    def changeEvent(self,event):
        super().changeEvent(event)
        if event.type()==QEvent.Type.ActivationChange and self.isActiveWindow() and hasattr(self,'colorPage') and not self._refreshing:
            # Refresh when returning from KDE settings, without discarding edits.
            self.refresh_color_display()

    def closeEvent(self,event):
        if self.process is not None or self.wallpaperPage.busy:
            QMessageBox.information(self,'Pars Motion',self.t('close_busy')); event.ignore();return
        if (self.draft()['dirty'] or self.theme_dirty() or self.titlebarPage.has_edits() or self.grub_dirty() or self.glass_dirty() or self.soundPage.dirty() or self.colorPage.dirty() or self.sddmPage.dirty() or self.wallpaperPage.dirty()) and not self.ask('Pars Motion',self.t('close_unsaved')):event.ignore();return
        self.soundPage.stop(); self.sddmPage.stop(); self.wallpaperPage.stop(); self.grubGallery.stop(); event.accept()


def main(language=None):
    app=QApplication([sys.argv[0]]); app.setApplicationName('Pars Motion'); app.setOrganizationName('Pars Motion')
    try: app.setDesktopFileName('pars-motion')
    except AttributeError: pass
    # The installer updates the desktop/icon database; launching a settings
    # window must not synchronously rebuild the entire KDE service cache.
    app.setWindowIcon(QIcon.fromTheme('pars-motion'))
    window=Window(language); window.show(); return app.exec()
