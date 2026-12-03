"""Pars Motion desktop settings: direct controls, localized and reversible.

The interface runs as the ordinary user. The existing worker owns all patch
transactions; preview controls never interact with the desktop.
"""
from __future__ import annotations
import json
import os
import shutil
import subprocess
from pathlib import Path
import sys
import tempfile

from PyQt6.QtCore import Qt, QTimer, QUrl, QEvent, QSize
from PyQt6.QtGui import QColor, QDesktopServices, QIcon, QPixmap
from PyQt6.QtWidgets import QStyleFactory
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QFrame, QLabel, QCheckBox, QColorDialog,
    QPushButton, QComboBox, QVBoxLayout, QHBoxLayout, QGridLayout,
    QScrollArea, QSlider, QMessageBox, QPlainTextEdit, QDialog,
    QDialogButtonBox, QTabWidget, QLineEdit, QProgressBar, QSizePolicy, QFileDialog,
    QFormLayout, QSpinBox, QDoubleSpinBox, QMenu,
)
from . import __version__, patches, ui_model, i18n
from .engine import Engine, MotionError, SUPPORTED
from .preview import MotionPreview
from .theme_manager import ThemeManager, ThemeError, STORE_ITEMS
from .scroll_cursor import CapsuleController, CapsuleState, ScrollCursorError
from .fast_shake import FastShakeController, SETTINGS


class Window(QMainWindow):
    def __init__(self, language=None, engine=None, language_path=None, capsule_controller=None, shake_controller=None):
        super().__init__()
        self.engine=engine or Engine()
        self.theme_manager=ThemeManager(home=self.engine.home,config_dir=self.engine.config_dir,state_dir=self.engine.state.parent)
        self.capsule = capsule_controller or CapsuleController(home=self.engine.home, config_dir=self.engine.config_dir)
        self.capsule_state = CapsuleState()
        self.shake = shake_controller or FastShakeController(home=self.engine.home, config_dir=self.engine.config_dir)
        self.shake_state = CapsuleState()
        self.theme_scan={}
        self.themeCombos={}
        self.language_path=Path(language_path) if language_path is not None else i18n.preference_path(getattr(self.engine,'config_dir',None))
        self.language_mode=language if language in i18n.MODES else i18n.load_mode(self.language_path)
        self.language=i18n.resolve(self.language_mode)
        self.process=None; self.result_dir=None; self.last_log=''; self.info={}
        self.result_kind=None; self._refreshing=True; self._columns=0
        self.setWindowTitle('Pars Motion'); self.resize(1110,810); self.setMinimumSize(720,520)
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

    def button(self,key,slot,primary=False,icon=None):
        b=QPushButton(self.t(key)); b.clicked.connect(slot)
        if primary:b.setObjectName('primary')
        if icon:b.setIcon(QIcon.fromTheme(icon))
        b.setCursor(Qt.CursorShape.PointingHandCursor); return b

    def card(self):
        f=QFrame(); f.setObjectName('card'); v=QVBoxLayout(f)
        v.setContentsMargins(12,10,12,10); v.setSpacing(6); return f,v

    def page(self,key,icon):
        scroll=QScrollArea(); scroll.setWidgetResizable(True); scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        content=QWidget(); scroll.setWidget(content); v=QVBoxLayout(content)
        v.setContentsMargins(2,12,6,6); v.setSpacing(12)
        self.tabs.addTab(scroll,QIcon.fromTheme(icon),self.t(key)); return scroll,v

    def build(self):
        self._refreshing=True; self.rows={}; self.checks={}; self.groups={}; self._columns=0
        old=self.takeCentralWidget()
        if old is not None:old.deleteLater()
        root=QWidget(); root.setObjectName('root'); self.setCentralWidget(root)
        outer=QVBoxLayout(root); outer.setContentsMargins(20,14,20,12); outer.setSpacing(10)
        header=QHBoxLayout(); header.setSpacing(12)
        logo=QLabel(); logo.setPixmap(self.windowIcon().pixmap(48,48)); header.addWidget(logo,0,Qt.AlignmentFlag.AlignTop)
        heading=QVBoxLayout(); heading.setSpacing(2); heading.addWidget(self.label('Pars Motion',22,True)); header.addLayout(heading,1)
        lang=QVBoxLayout(); lang.setSpacing(3); lang.addWidget(self.label(self.t('language'),small=True))
        self.languageBox=QComboBox(); self.languageBox.setAccessibleName(self.t('language'))
        self.languageBox.addItem(self.t('auto_language'), 'auto')
        for code,name in i18n.LANGUAGES.items():self.languageBox.addItem(name,code)
        self.languageBox.setCurrentIndex(max(0,self.languageBox.findData(self.language_mode)))
        self.languageBox.setMinimumWidth(150); self.languageBox.currentIndexChanged.connect(self.change_language); lang.addWidget(self.languageBox); header.addLayout(lang)
        outer.addLayout(header)
        banner=QFrame(); banner.setObjectName('banner'); bl=QHBoxLayout(banner); bl.setContentsMargins(14,10,14,10); bl.setSpacing(16)
        desc=QVBoxLayout(); desc.setSpacing(3); self.bannerTitle=self.label('',13,True); self.bannerText=self.label('',small=True)
        desc.addWidget(self.bannerTitle); desc.addWidget(self.bannerText); bl.addLayout(desc,1)
        meta=QVBoxLayout(); self.sidebarSystem=self.label('',small=True); self.sidebarSystem.setAlignment(Qt.AlignmentFlag.AlignRight); self.activeCount=self.label('',small=True); self.activeCount.setAlignment(Qt.AlignmentFlag.AlignRight)
        meta.addWidget(self.sidebarSystem); meta.addWidget(self.activeCount); bl.addLayout(meta); outer.addWidget(banner)
        self.progress=QProgressBar(); self.progress.setRange(0,0); self.progress.setTextVisible(False); self.progress.setFixedHeight(4); self.progress.hide(); outer.addWidget(self.progress)
        self.quickBar=QWidget(); self.quickTools=QHBoxLayout(self.quickBar); self.quickTools.setContentsMargins(0,0,0,0); self.quickTools.setSpacing(8); outer.addWidget(self.quickBar)
        self.tabs=QTabWidget(); self.tabs.setDocumentMode(True); self.tabs.setIconSize(QSize(17,17)); outer.addWidget(self.tabs,1)
        # These aliases keep the navigation API small and familiar to existing tests.
        self.pages=self.tabs; self.page_ids={'home':0,'apps':0,'tray':0,'appearance':1,'backup':2}
        self.build_animations(); self.build_appearance(); self.build_maintenance()
        self.tabs.currentChanged.connect(self.tab_changed)
        footer=QFrame(); footer.setObjectName('footer'); fl=QHBoxLayout(footer); fl.setContentsMargins(0,12,0,0); fl.setSpacing(9)
        ftext=QVBoxLayout(); ftext.setSpacing(3); self.footerText=self.label('',12,True); self.footerHint=self.label('',small=True); ftext.addWidget(self.footerText); self.footerText.setToolTip(self.t('short_hint')); self.footerHint.hide(); fl.addLayout(ftext,1)
        self.discardButton=self.button('discard',self.discard); fl.addWidget(self.discardButton)
        self.reviewButton=self.button('review',self.review,icon='document-preview'); fl.addWidget(self.reviewButton)
        self.applyButton=self.button('panel_setup',self.apply,primary=True,icon='dialog-ok-apply'); fl.addWidget(self.applyButton); outer.addWidget(footer)
        self.setStyleSheet('''
            QFrame#card { background: palette(base); border: 1px solid palette(mid); border-radius: 13px; }
            QFrame#banner { background: palette(alternate-base); border: 1px solid palette(mid); border-radius: 12px; }
            QFrame#footer { border-top: 1px solid palette(mid); }
            QLabel[secondary="true"] { color: palette(text); }
            QLabel[active="true"] { color: palette(highlight); font-weight: 600; }
            QTabWidget::pane { border: 0; }
            QTabBar::tab { background: transparent; padding: 12px 20px; margin-right: 6px; border: 1px solid transparent; border-radius: 9px; }
            QTabBar::tab:selected { background: palette(alternate-base); border: 1px solid palette(mid); font-weight: 600; }
            QTabBar::tab:hover { background: palette(alternate-base); }
            QPushButton { padding: 7px 12px; min-height: 20px; }
            QPushButton#primary, QPushButton#toggle:checked { background: palette(highlight); color: palette(highlighted-text); border: 1px solid palette(highlight); border-radius: 8px; font-weight: 600; }
            QPushButton#toggle { min-width: 68px; border: 1px solid palette(mid); border-radius: 8px; padding: 6px 10px; }
            QPushButton#toggle:disabled, QPushButton#primary:disabled { background: palette(alternate-base); color: palette(mid); border: 1px solid palette(mid); }
            QPushButton#primary:focus, QPushButton#toggle:focus { border: 2px solid palette(text); }
            QScrollArea { border: none; background: transparent; }
            QLineEdit, QComboBox { min-height: 25px; padding: 5px 8px; }
            QCheckBox { spacing: 8px; }
        ''')
        self._refreshing=False
        self.reflow()

    def build_animations(self):
        self.animationScroll,v=self.page('animations','preferences-desktop-effects')
        tools=self.quickTools
        self.searchBox=QLineEdit(); self.searchBox.setPlaceholderText(self.t('search')); self.searchBox.setAccessibleName(self.t('search')); self.searchBox.setClearButtonEnabled(True); self.searchBox.setMinimumWidth(100); self.searchBox.textChanged.connect(self.reflow)
        self.selectAll=self.button('quick_all',lambda:self.bulk(True),primary=True,icon='dialog-ok-apply'); self.selectAll.setToolTip(self.t('quick_on_help')); tools.addWidget(self.selectAll)
        self.clearAll=self.button('quick_off',lambda:self.bulk(False),icon='media-playback-stop'); self.clearAll.setToolTip(self.t('quick_off_help')); tools.addWidget(self.clearAll)
        tools.addStretch(1)
        self.iconUpdate=self.button('icon_update',self.refresh_icons,icon='view-refresh'); self.iconUpdate.setToolTip(self.t('icon_update_tip')); tools.addWidget(self.iconUpdate)
        self.quickRefresh=self.button('refresh',lambda:self.refresh(False),icon='view-refresh'); self.quickRefresh.setText('' if not self.quickRefresh.icon().isNull() else self.t('refresh')); self.quickRefresh.setAccessibleName(self.t('refresh')); self.quickRefresh.setToolTip(self.t('refresh')); tools.addWidget(self.quickRefresh)
        self.cursorContainer=QWidget(); cv=QVBoxLayout(self.cursorContainer); cv.setContentsMargins(0,0,0,0); cv.setSpacing(8)
        cv.addWidget(self.label(self.t('mouse_section'),16,True)); self.cursorGrid=QGridLayout(); self.cursorGrid.setContentsMargins(0,0,0,0); self.cursorGrid.setSpacing(10); cv.addLayout(self.cursorGrid)
        self.nativeCards={}
        self.build_cursor_card('capsule','Capsule Scroll','mouse_scroll_short')
        self.build_cursor_card('shake','Fast Shake Vector','mouse_shake_short')
        v.addWidget(self.cursorContainer)
        # Keep detailed explanations on the relevant card and footer, not in the grid.
        for group,keys in [('apps',ui_model.GROUPS['apps']),('tray',ui_model.GROUPS['tray']),('clock_section',('clock',))]:
            container=QWidget(); col=QVBoxLayout(container); col.setContentsMargins(0,0,0,0); col.setSpacing(8)
            col.addWidget(self.label(self.t(group),16,True)); grid=QGridLayout(); grid.setContentsMargins(0,0,0,0); grid.setSpacing(10); col.addLayout(grid)
            self.groups[group]=(container,grid,keys)
            for key in keys:self.add_feature(key)
            v.addWidget(container)
        self.emptySearch=self.label(self.t('empty_search'),13,True); self.emptySearch.hide(); v.addWidget(self.emptySearch); v.addStretch(1)
        jumps=QHBoxLayout(); jumps.setSpacing(8); jumps.addWidget(self.searchBox,1)
        self.sectionBox=QComboBox(); self.sectionBox.setAccessibleName(self.t('jump_section')); self.sectionBox.addItem(self.t('jump_section'),None)
        for key,label in [('mouse','mouse_section'),('apps','apps'),('tray','tray'),('clock_section','clock_section')]:self.sectionBox.addItem(self.t(label),key)
        self.sectionBox.activated.connect(self.jump_selected); jumps.addWidget(self.sectionBox); v.insertLayout(0,jumps)
        self.animationScroll.viewport().installEventFilter(self)

    def jump_selected(self,index):
        key=self.sectionBox.itemData(index)
        if key:self.jump_effects(key)
        self.sectionBox.setCurrentIndex(0)

    def jump_effects(self,key):
        self.searchBox.clear(); self.reflow(); target=self.cursorContainer if key=='mouse' else self.groups[key][0]
        QTimer.singleShot(0,lambda:self.animationScroll.verticalScrollBar().setValue(max(0,target.y()-8)))

    def tab_changed(self,index):
        self.quickBar.setVisible(index==0)
        if index==0 and not self._refreshing:self.refresh_cursors()

    def add_feature(self,key):
        title,description=i18n.feature(self.language,key)
        f,c=self.card(); f.setToolTip(description); f.setSizePolicy(QSizePolicy.Policy.Expanding,QSizePolicy.Policy.Preferred)
        main=QHBoxLayout(); main.setSpacing(12)
        preview=MotionPreview(key); preview.setFixedSize(66,58); preview.setAccessibleName(title+' — '+self.t('demo_only')); preview.setToolTip(description); main.addWidget(preview,0,Qt.AlignmentFlag.AlignVCenter)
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
        toggle=QPushButton(self.t('off')); toggle.setObjectName('toggle'); toggle.setCheckable(True); toggle.setAccessibleName(title); toggle.setCursor(Qt.CursorShape.PointingHandCursor); toggle.toggled.connect(self.selection_changed); actions.addWidget(toggle)
        c.addLayout(actions)
        if key=='settings':
            style_row=QHBoxLayout(); self.gearBox=QComboBox(); self.gearBox.setIconSize(QSize(24,24)); self.gearBox.setAccessibleName(self.t('gear_style')); self.gearBox.setToolTip(self.t('gear_style_tip'))
            for style in patches.GEAR_STYLES:
                name=self.t('gear_classic') if style=='classic' else {'gear':'Gear','cogwheel':'Cogwheel','settings':'Settings'}[style]
                if style=='classic':self.gearBox.addItem(QIcon.fromTheme('preferences-system'),name,style)
                else:self.gearBox.addItem(QIcon(str(Path(__file__).parent/'gear_art'/(style+'.png'))),name,style)
            self.gearBox.currentIndexChanged.connect(self.gear_changed);style_row.addWidget(self.gearBox,1)
            c.addLayout(style_row)
        self.checks[key]=toggle; self.rows[key]={'card':f,'status':status,'preview':preview,'demo':demo,'search':(key+' '+title+' '+description+(' gear cogwheel' if key=='settings' else '')).casefold()}

    def reflow(self,*_):
        if not hasattr(self,'animationScroll') or not hasattr(self,'emptySearch'):return
        query=self.searchBox.text().casefold().strip(); width=self.animationScroll.viewport().width(); columns=3 if width>=1080 else 2 if width>=790 else 1; cursor_columns=2 if width>=900 else 1
        total=0
        if hasattr(self,'nativeCards'):
            for n in self.nativeCards.values():self.cursorGrid.removeWidget(n['card'])
            visible=[n for n in self.nativeCards.values() if all(word in n['search'] for word in query.split())]
            for n in self.nativeCards.values():n['card'].setVisible(n in visible)
            for i,n in enumerate(visible):self.cursorGrid.addWidget(n['card'],i//cursor_columns,i%cursor_columns)
            for i in range(2):self.cursorGrid.setColumnStretch(i,1 if i<cursor_columns else 0)
            self.cursorContainer.setVisible(bool(visible));total+=len(visible)
        for _,(container,grid,keys) in self.groups.items():
            for key in keys:grid.removeWidget(self.rows[key]['card'])
            visible=[k for k in keys if all(word in self.rows[k]['search'] for word in query.split())]
            for key in keys:self.rows[key]['card'].setVisible(key in visible)
            for index,key in enumerate(visible):grid.addWidget(self.rows[key]['card'],index//columns,index%columns)
            for i in range(3):grid.setColumnStretch(i,1 if i<columns else 0)
            container.setVisible(bool(visible));total+=len(visible)
        self.emptySearch.setVisible(total==0); self._columns=(columns,cursor_columns)

    def eventFilter(self,obj,event):
        if hasattr(self,'animationScroll') and obj is self.animationScroll.viewport() and event.type()==QEvent.Type.Resize:
            width=event.size().width(); columns=(3 if width>=1080 else 2 if width>=790 else 1,2 if width>=900 else 1)
            if columns!=self._columns:QTimer.singleShot(0,self.reflow)
        return super().eventFilter(obj,event)

    def build_appearance(self):
        _,v=self.page('appearance','preferences-desktop-theme')

        f,c=self.card(); c.addWidget(self.label(self.t('folder_palette'),16,True)); self.colorPreview=MotionPreview('folder'); self.colorPreview.setFixedSize(112,96)
        r=QHBoxLayout(); r.addWidget(self.colorPreview,0,Qt.AlignmentFlag.AlignVCenter); col=QVBoxLayout()
        self.paletteBox=QComboBox(); self.paletteBox.setAccessibleName(self.t('folder_palette'))
        for key,hexcolor in patches.PALETTES.items():
            name=self.t('palette_'+key)
            if hexcolor:
                px=QPixmap(24,24);px.fill(QColor(hexcolor));self.paletteBox.addItem(QIcon(px),name+'  '+hexcolor,key)
            else:self.paletteBox.addItem(name,key)
        self.paletteBox.currentIndexChanged.connect(self.palette_changed); col.addWidget(self.paletteBox); self.paletteBox.setToolTip(self.t('palette_hint')); col.addWidget(self.button('try',self.colorPreview.play,icon='media-playback-start'),0,Qt.AlignmentFlag.AlignLeft); r.addLayout(col,1); c.addLayout(r)
        f.setToolTip(self.t('palette_saved')); v.addWidget(f)

        f,c=self.card(); c.addWidget(self.label(self.t('font_title'),16,True)); self.google=QCheckBox(self.t('font_choice')); self.google.toggled.connect(self.selection_changed); c.addWidget(self.google); self.fontStatus=self.label('',small=True); c.addWidget(self.fontStatus); v.addWidget(f)

        f,c=self.card(); c.addWidget(self.label(self.t('theme_accent'),16,True)); accent_row=QHBoxLayout(); self.accentBox=QComboBox(); self.accentBox.setMinimumWidth(260); self.accentBox.setAccessibleName(self.t('theme_accent'))
        self.accentBox.addItem(self.t('theme_accent_auto'),'auto')
        for name,color in [('Turquoise','#00BFAE'),('Nord Blue','#81A1C1'),('Sage Green','#A3BE8C'),('Ocean Blue','#38A9DB'),('Soft Grey','#9CA3AF')]:
            pix=QPixmap(22,22);pix.fill(QColor(color));self.accentBox.addItem(QIcon(pix),name+'  '+color,color)
        current_accent=self.theme_manager.current().get('accent','auto'); idx=self.accentBox.findData(current_accent)
        if idx<0 and current_accent!='auto':self.accentBox.addItem(current_accent,current_accent);idx=self.accentBox.findData(current_accent)
        self.accentBox.setCurrentIndex(max(0,idx));self.accentBox.currentIndexChanged.connect(self.theme_selection_changed);accent_row.addWidget(self.accentBox,1)
        self.customAccentButton=self.button('theme_choose_color',self.choose_custom_accent);accent_row.addWidget(self.customAccentButton);c.addLayout(accent_row);self.accentBox.setToolTip(self.t('theme_accent_help'));v.addWidget(f)

        f,c=self.card(); c.addWidget(self.label(self.t('theme_recommendations'),16,True)); f.setToolTip(self.t('theme_intro'))
        self.themeRecommended=self.button('theme_use_recommended',self.theme_select_recommended); c.addWidget(self.themeRecommended,0,Qt.AlignmentFlag.AlignLeft)
        self.themeScan=self.theme_manager.scan(QStyleFactory.keys())
        grid=QGridLayout(); grid.setHorizontalSpacing(12); grid.setVerticalSpacing(8)
        theme_rows=[('icons','theme_icons','icons','Tela'),('cursor','theme_cursor','cursors','Material Cursors'),('decoration','theme_decoration','decorations','__store__:decoration'),('plasma','theme_plasma','plasma','Ant-Dark'),('application','theme_application','application','Darkly'),('gtk','theme_gtk','gtk','Graphite-Blue-Light-Compact'),('colorscheme','theme_colorscheme','colorscheme',self.theme_scan.get('current',{}).get('colorscheme','BreezeDark'))]
        for row,(key,label_key,list_key,recommended) in enumerate(theme_rows):
            lab=self.label(self.t(label_key),12,True); combo=QComboBox(); combo.setMinimumWidth(260); combo.setAccessibleName(self.t(label_key))
            self._populate_theme_combo(combo,key,list_key,recommended)
            combo.currentIndexChanged.connect(self.theme_selection_changed)
            manage=QPushButton(self.t('theme_manage'))
            manage.setIcon(QIcon.fromTheme('configure'))
            manage.clicked.connect(lambda checked=False,k=key:self.open_theme_kcm(k))
            grid.addWidget(lab,row,0); grid.addWidget(combo,row,1); grid.addWidget(manage,row,2)
            self.themeCombos[key]=combo
        c.addLayout(grid)
        stores=QPushButton(self.t('theme_stores')); stores.setIcon(QIcon.fromTheme('internet-web-browser')); menu=QMenu(stores)
        store_buttons=[('icons','theme_tela'),('cursor','theme_material'),('decoration','theme_decoration_store'),('plasma','theme_plasma_store'),('darkly','theme_darkly_store'),('gtk','theme_graphite_store')]
        for key,label_key in store_buttons:
            action=menu.addAction(self.t(label_key)); action.triggered.connect(lambda checked=False,k=key:self.open_theme_store(k))
        stores.setMenu(menu); stores.setToolTip(self.t('theme_unknown_store'))
        tr=QHBoxLayout(); tr.addWidget(stores); self.themeInstallButton=self.button('theme_install_assets',self.install_theme_assets,icon='download'); tr.addWidget(self.themeInstallButton); tr.addStretch(1); c.addLayout(tr)
        self.themeStatus=self.label(self.t('theme_apply_help'),small=True); c.addWidget(self.themeStatus)
        theme_actions=QHBoxLayout(); self.themeRefreshButton=self.button('theme_refresh',self.refresh_themes,icon='view-refresh'); theme_actions.addWidget(self.themeRefreshButton); self.themeRestoreButton=self.button('theme_restore',self.restore_appearance,icon='edit-undo'); theme_actions.addWidget(self.themeRestoreButton); theme_actions.addStretch(1); self.themeApplyButton=self.button('theme_apply',self.apply_appearance,primary=True,icon='dialog-ok-apply'); theme_actions.addWidget(self.themeApplyButton); c.addLayout(theme_actions)
        v.addWidget(f)
        v.addStretch(1)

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
        target=match['id'] if match else current
        if recommended.startswith('__store__:'):
            target=current
        elif match is None:
            target=current
        index=combo.findData(target) if target else -1
        combo.setCurrentIndex(max(0,index))
        combo.blockSignals(False)

    def theme_selection_changed(self,*_):
        if hasattr(self,'themeStatus'):
            self.themeStatus.setText(self.t('theme_apply_help'))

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
                    idx=next((i for i in range(combo.count()) if combo.itemData(i)==recommended or combo.itemData(i) and str(combo.itemData(i)).casefold()==recommended.casefold()),-1)
            if idx>=0:combo.setCurrentIndex(idx)
        self.accentBox.setCurrentIndex(max(0,self.accentBox.findData('auto')))
        self.theme_selection_changed()

    def refresh_themes(self):
        selected={k:c.currentData() for k,c in self.themeCombos.items()}
        self.theme_scan=self.theme_manager.scan(QStyleFactory.keys())
        for key,combo in self.themeCombos.items():
            recommended={'icons':'Tela','cursor':'Material Cursors','decoration':'__store__:decoration','plasma':'Ant-Dark','application':'Darkly','gtk':'Graphite-Blue-Light-Compact','colorscheme':self.theme_scan.get('current',{}).get('colorscheme','BreezeDark')}[key]
            list_key={'icons':'icons','cursor':'cursors','decoration':'decorations','plasma':'plasma','application':'application','gtk':'gtk','colorscheme':'colorscheme'}[key]
            self._populate_theme_combo(combo,key,list_key,recommended)
            old=selected.get(key)
            if old is not None:
                idx=combo.findData(old)
                if idx>=0:combo.setCurrentIndex(idx)
        current_accent=self.theme_manager.current().get('accent','auto')
        idx=self.accentBox.findData(current_accent)
        if idx<0 and current_accent!='auto':self.accentBox.addItem(current_accent,current_accent);idx=self.accentBox.findData(current_accent)
        self.accentBox.setCurrentIndex(max(0,idx))
        self.themeStatus.setText(self.t('theme_installed')+': '+', '.join(k for k,v in self.theme_scan.items() if isinstance(v,list)))
        self.refresh_capsule()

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
        values={k:c.currentData() for k,c in self.themeCombos.items()}
        values={k:v for k,v in values.items() if v!='__keep__'}
        values['accent']=self.accentBox.currentData() or 'auto'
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

    def choose_custom_accent(self):
        current=self.accentBox.currentData() or 'auto'
        initial=QColor(current if current.startswith('#') else '#00BFAE')
        color=QColorDialog.getColor(initial,self,self.t('theme_choose_color'))
        if not color.isValid():return
        value=color.name().upper()
        idx=self.accentBox.findData(value)
        if idx<0:
            self.accentBox.addItem(value+'  '+value,value)
            idx=self.accentBox.findData(value)
        self.accentBox.setCurrentIndex(idx)

    def apply_appearance(self):
        try:
            result=self.theme_manager.apply(self.theme_selections(),QStyleFactory.keys())
            self.themeStatus.setText(self.t('theme_applied')+' '+result)
            self.refresh_themes()
            QMessageBox.information(self,'Pars Motion',self.t('theme_applied')+'\n\n'+result)
        except (ThemeError,OSError,ValueError) as e:
            self.error(e)

    def restore_appearance(self):
        if not self.ask(self.t('theme_restore'),self.t('theme_restore_help')):return
        try:
            result=self.theme_manager.restore_backup()
            self.themeStatus.setText(result)
            self.refresh_themes()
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
        startup=QCheckBox(self.t('cursor_startup')); startup.setAccessibleName(title+' · '+self.t('cursor_startup')); startup.setToolTip(self.t('capsule_startup')); startup.clicked.connect(lambda checked,k=kind:self.toggle_cursor_startup(k,checked)); c.addWidget(startup)
        row=QHBoxLayout(); row.addStretch(1)
        demo=self.button('try',preview.play,icon='media-playback-start'); demo.setToolTip(self.t('demo_only')); row.addWidget(demo)
        install=self.button('cursor_install_short',lambda checked=False,k=kind:self.install_cursor(k),icon='download'); row.addWidget(install)
        settings=None
        if kind=='shake':
            settings=self.button('cursor_settings',self.shake_settings,icon='configure'); row.addWidget(settings)
        c.addLayout(row)
        self.nativeCards[kind]={'card':f,'status':status,'toggle':toggle,'startup':startup,'install':install,'settings':settings,'search':(kind+' '+title+' '+description+' '+self.t('mouse_section')).casefold()}
        # Preserve stable widget names for existing integrations and tests.
        setattr(self,kind+'Status',status); setattr(self,kind+'Toggle',toggle); setattr(self,kind+'Startup',startup); setattr(self,kind+'Install',install)
        self.render_cursor_state(kind)

    def cursor_controller(self,kind):return self.capsule if kind=='capsule' else self.shake

    def render_cursor_state(self,kind):
        if kind not in getattr(self,'nativeCards',{}):return
        st=getattr(self,kind+'_state'); widgets=self.nativeCards[kind]; busy=self.process is not None
        key=('cursor_unknown' if st.error else 'cursor_unsupported' if not st.compatible else
             'cursor_ready' if st.available else 'cursor_relogin' if st.installed else 'cursor_missing')
        text=self.t(key)
        if kind=='shake' and st.available and not st.error and hasattr(self.shake,'vector_ready'):
            text=self.t('shake_vector_ready' if self.shake.vector_ready() else 'shake_vector_fallback')
        widgets['status'].setText(text); widgets['status'].setToolTip(st.error or self.t('capsule_'+('unknown' if st.error else 'incompatible' if not st.compatible else 'active' if st.loaded else 'inactive' if st.available else 'relogin' if st.installed else 'missing')))
        toggle=widgets['toggle']; toggle.setChecked(st.loaded); toggle.setText(self.t('on' if st.loaded else 'off'))
        toggle.setEnabled(not busy and not st.error and st.compatible and st.available)
        startup=widgets['startup']; startup.setChecked(st.startup); startup.setEnabled(not busy and (st.startup or (not st.error and st.compatible and st.loaded)))
        install=widgets['install']; install.setVisible(st.compatible and not st.available and not st.installed and not st.error); install.setEnabled(not busy)
        if widgets['settings']:widgets['settings'].setEnabled(not busy and st.compatible and st.installed and not st.error)

    def render_capsule_state(self):self.render_cursor_state('capsule'); self.render_cursor_state('shake')
    def refresh_capsule(self,*_):self.refresh_cursors()
    def refresh_cursors(self,*_):
        if self.process is not None:return
        for kind in ('capsule','shake'):
            setattr(self,kind+'_state',self.cursor_controller(kind).status()); self.render_cursor_state(kind)
        self.update_active_count()

    def update_active_count(self):
        if not hasattr(self,'activeCount'):return
        states=(self.capsule_state,self.shake_state)
        active=len(self.info.get('features',[]))+sum(st.loaded for st in states)
        available=sum(bool(x) for x in self.info.get('available',{}).values())+sum(st.available or st.compatible for st in states)
        self.activeCount.setText(self.t('active_count',active=active,available=available))

    def toggle_cursor(self,kind,checked):
        try:setattr(self,kind+'_state',self.cursor_controller(kind).set_loaded(checked))
        except (ScrollCursorError,OSError,ValueError) as e:self.refresh_cursors(); self.error(e); return
        self.render_cursor_state(kind); self.update_active_count()

    def toggle_cursor_startup(self,kind,checked):
        try:setattr(self,kind+'_state',self.cursor_controller(kind).set_startup(checked))
        except (ScrollCursorError,OSError,ValueError) as e:self.refresh_cursors(); self.error(e); return
        self.render_cursor_state(kind); self.update_active_count()

    def install_cursor(self,kind):
        if self.process is not None:return
        if self.ask(self.t('cursor_install_short'),self.t('capsule_install_note' if kind=='capsule' else 'shake_install_note')):
            self.launch(['install-capsule' if kind=='capsule' else 'install-shake','--yes'],preserve_draft=True)

    def shake_settings(self):
        if self.process is not None:return
        try:values=self.shake.settings()
        except (ScrollCursorError,OSError,ValueError) as e:self.error(e); return
        dialog=QDialog(self); dialog.setWindowTitle('Fast Shake Vector · '+self.t('cursor_settings')); dialog.setMinimumWidth(380)
        layout=QVBoxLayout(dialog); form=QFormLayout(); inputs={}
        keys={'Sensitivity':'shake_sensitivity','GrowDuration':'shake_grow','ShrinkDuration':'shake_shrink','HoldDuration':'shake_hold','Magnification':'shake_scale'}
        for key,(default,lo,hi) in SETTINGS.items():
            control=QSpinBox() if isinstance(default,int) else QDoubleSpinBox(); control.setRange(lo,hi)
            if isinstance(default,int):control.setSuffix(' ms');control.setSingleStep(10)
            else:control.setDecimals(1);control.setSingleStep(0.1)
            if key=='Sensitivity':control.setToolTip(self.t('shake_sensitivity_tip'))
            if key=='Magnification':control.setSuffix(' ×')
            control.setValue(values[key]); form.addRow(self.t(keys[key]),control); inputs[key]=control
        layout.addLayout(form)
        if not self.shake.vector_ready():
            vectors=self.button('shake_vector',lambda:(dialog.reject(),self.install_vectors()),icon='download');layout.addWidget(vectors)
        buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Save|QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Save).setText(self.t('save')); buttons.button(QDialogButtonBox.StandardButton.Cancel).setText(self.t('cancel'))
        defaults=buttons.addButton(self.t('defaults'),QDialogButtonBox.ButtonRole.ResetRole)
        defaults.clicked.connect(lambda:[inputs[key].setValue(spec[0]) for key,spec in SETTINGS.items()]); buttons.accepted.connect(dialog.accept); buttons.rejected.connect(dialog.reject);layout.addWidget(buttons)
        if dialog.exec()==QDialog.DialogCode.Accepted:
            try:self.shake.save_settings({key:control.value() for key,control in inputs.items()})
            except (ScrollCursorError,OSError,ValueError) as e:self.error(e)
            self.refresh_cursors()

    def install_vectors(self):
        if self.process is None and self.ask(self.t('shake_vector'),self.t('shake_install_note')):
            self.launch(['install-shake-vectors','--yes'],preserve_draft=True)

    def bulk(self,enabled):
        if self.process is not None:return
        text=self.t('quick_on_help' if enabled else 'quick_off_help')
        if self.draft()['dirty']:text+='\n'+self.t('quick_pending_on' if enabled else 'quick_pending')
        if not self.ask(self.t('quick_all' if enabled else 'quick_off'),text):return
        args=['all-effects','on' if enabled else 'off','--yes']
        if enabled and self.migrate.isChecked() and self.info.get('legacy'):args.append('--migrate-legacy')
        if enabled and self.draft()['gear_changed']:args+=['--gear-style',self.gearBox.currentData()]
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
        if key=='tray':self.animationScroll.ensureWidgetVisible(self.groups['tray'][0])

    def gear_changed(self,*_):
        if 'settings' not in self.rows or not hasattr(self,'gearBox'):return
        key=self.gearBox.currentData() or 'classic'
        preview=self.rows['settings']['preview']; changed=key!=preview.gear_style
        preview.set_gear_style(key)
        if changed and not self._refreshing and _:preview.play()
        self.selection_changed()

    def palette_changed(self,*_):
        if hasattr(self,'paletteBox') and hasattr(self,'colorPreview') and 'folder' in self.rows:
            key=self.paletteBox.currentData() or 'auto'; self.colorPreview.set_palette(key); self.rows['folder']['preview'].set_palette(key)
        self.selection_changed()

    def draft(self):
        return ui_model.draft_state(self.info,self.selected(),self.paletteBox.currentData(),self.google.isChecked(),pin=self.pin.isChecked(),arrange=self.arrangeTray.isChecked(),migrate=self.migrate.isChecked(),gear_style=self.gearBox.currentData())

    def capture_draft(self):
        return {'selected':self.selected(),'palette':self.paletteBox.currentData(),'gear_style':self.gearBox.currentData(),'google':self.google.isChecked(),'pin':self.pin.isChecked(),'arrange':self.arrangeTray.isChecked(),'migrate':self.migrate.isChecked(),'tab':self.tabs.currentIndex(),'search':self.searchBox.text()}

    def load_draft(self,draft):
        self._refreshing=True
        for key,b in self.checks.items():b.setChecked(key in draft['selected'])
        self.paletteBox.setCurrentIndex(max(0,self.paletteBox.findData(draft['palette']))); self.google.setChecked(draft['google']); self.pin.setChecked(draft['pin']); self.arrangeTray.setChecked(draft['arrange']); self.migrate.setChecked(draft['migrate']); self.tabs.setCurrentIndex(draft['tab']); self.searchBox.setText(draft['search'])
        self.gearBox.setCurrentIndex(max(0,self.gearBox.findData(draft.get('gear_style',self.info.get('gear_style','classic')))))
        self._refreshing=False; self.gear_changed(); self.palette_changed(); self.update_controls()

    def change_language(self,*_):
        mode=self.languageBox.currentData()
        if self._refreshing or self.process is not None or mode not in i18n.MODES or mode==self.language_mode:return
        draft=self.capture_draft()
        try:i18n.save_mode(self.language_path,mode)
        except OSError as e:self.error(e); self.languageBox.blockSignals(True); self.languageBox.setCurrentIndex(self.languageBox.findData(self.language_mode)); self.languageBox.blockSignals(False); return
        self.language_mode=mode; self.language=i18n.resolve(mode); self.build(); self.load_draft(draft); self.update_banner()

    def selection_changed(self,*_):
        if self._refreshing or not hasattr(self,'applyButton') or not hasattr(self,'migrate'):return
        self.update_controls()

    def update_controls(self):
        busy=self.process is not None; info=self.info; draft=self.draft(); chosen=draft['selected']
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
        self.applyButton.setText(self.t('panel_setup' if setup_mode else 'panel_apply'))
        self.applyButton.setEnabled(bool(safe and draft['dirty'])); self.reviewButton.setEnabled(bool(safe and draft['dirty'])); self.discardButton.setEnabled(not busy and draft['dirty'])
        self.footerText.setText(self.t('changes_count',count=draft['count']) if draft['count'] else self.t('no_changes'))
        self.footerHint.setText(self.t('layout_hint' if draft['layout'] else 'setup_hint' if draft['setup'] else 'live_hint'))
        self.sidebarSystem.setText('Plasma '+str(info.get('version','?'))+'  ·  '+__version__)
        self.pin.setEnabled(not busy and 'settings' in chosen); self.arrangeTray.setEnabled(not busy)
        self.google.setEnabled(not busy and 'clock' in chosen and bool(info.get('google_available'))); self.fontStatus.setText(self.t('font_present' if info.get('google_available') else 'font_missing'))
        self.migrate.setEnabled(not busy and bool(info.get('legacy'))); self.normalSize.setEnabled(safe); self.paletteBox.setEnabled(not busy)
        self.restoreButton.setEnabled(not busy and bool(info.get('prepared',info.get('features'))) and not any(info.get(k) for k in ('drift','pending','error')))
        self.undoButton.setEnabled(not busy and bool(info.get('undo_available')) and not any(info.get(k) for k in ('drift','pending','error'))); self.recoverButton.setEnabled(not busy and bool(info.get('pending')))
        self.openBackup.setEnabled(self.engine.state.is_dir()); self.backupPath.setText(str(self.engine.state)); self.refreshButton.setEnabled(not busy); self.languageBox.setEnabled(not busy); self.selectAll.setEnabled(safe and info.get('session')=='wayland'); self.clearAll.setEnabled(safe and info.get('session')=='wayland'); self.quickRefresh.setEnabled(not busy); self.progress.setVisible(busy)
        for attr in ('themeApplyButton','themeInstallButton','themeRefreshButton','themeRestoreButton','themeRecommended'):
            if hasattr(self,attr):getattr(self,attr).setEnabled(not busy)
        for combo in getattr(self,'themeCombos',{}).values():combo.setEnabled(not busy)
        if hasattr(self,'accentBox'):self.accentBox.setEnabled(not busy)
        if hasattr(self,'customAccentButton'):self.customAccentButton.setEnabled(not busy)
        self.gearBox.setEnabled(not busy)
        self.render_capsule_state()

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
        self.bannerTitle.setText(self.t('effect_ready' if kind=='ready' else kind+'_title')); self.bannerText.setText(self.t(kind+'_text',version=version,supported=SUPPORTED)); self.bannerText.setVisible(kind not in ('ready','saved','first'))
        self.bannerTitle.setToolTip(self.bannerText.text())

    def refresh(self,reset=False):
        self._refreshing=True; previous_gear=self.info.get('gear_style','classic'); self.info=self.engine.status(); info=self.info
        if reset or self.gearBox.currentData()==previous_gear:self.gearBox.setCurrentIndex(max(0,self.gearBox.findData(info.get('gear_style','classic'))))
        if reset:
            defaults=ui_model.initial_selection(info) if info.get('managed') or info.get('legacy') else set()
            for key,b in self.checks.items():b.setChecked(key in defaults)
            self.paletteBox.setCurrentIndex(max(0,self.paletteBox.findData(info.get('palette','auto'))))
            self.google.setChecked(bool(info.get('google')) if info.get('managed') else bool(info.get('google_available')))
            self.pin.setChecked(False); self.arrangeTray.setChecked(False); self.migrate.setChecked(bool(info.get('legacy')))
        else:
            for key,b in self.checks.items():
                if not info.get('available',{}).get(key):b.setChecked(False)
        self._refreshing=False; self.gear_changed(); self.palette_changed(); self.refresh_cursors(); self.update_banner()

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
        if draft['gear_changed']:summary+='\n'+t('gear_style')+': '+self.gearBox.currentText()
        details='\n'.join(notes+['']+list(sorted(files)))
        return summary,details

    def review(self):
        try:
            summary,details=self.plan_details(); self.dialog_text(self.t('review_title'),self.t('review_intro')+'\n\n'+summary,details)
        except (MotionError,OSError,ValueError) as e:self.error(e)

    def dialog_text(self,title,summary,details):
        d=QDialog(self); d.setWindowTitle(title); d.resize(710,460); v=QVBoxLayout(d); v.addWidget(self.label(summary)); edit=QPlainTextEdit(details); edit.setReadOnly(True); v.addWidget(edit,1); buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Close); buttons.button(QDialogButtonBox.StandardButton.Close).setText(self.t('close')); buttons.rejected.connect(d.reject); v.addWidget(buttons); d.exec()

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
        if self.process is not None:return
        self.operation=argv[0]; self.preserved_draft=self.capture_draft() if preserve_draft else None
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
        self.process=None; self.timer.stop(); self.result_dir.cleanup(); self.result_dir=None; self.result_kind='saved' if code==0 else 'failed'
        self.refresh(code==0 or self.operation=='all-effects')
        if hasattr(self,'themeCombos'):
            self.refresh_themes()
        if code==0 and self.preserved_draft:self.load_draft(self.preserved_draft)
        if code!=0:
            if self.operation=='all-effects':self.dialog_text(self.t('quick_all'),self.t('quick_partial'),self.last_log or 'No operation result received.')
            else:self.error(self.last_log or 'No operation result received.')
        self.preserved_draft=None; self.update_banner()

    def closeEvent(self,event):
        if self.process is not None:
            QMessageBox.information(self,'Pars Motion',self.t('close_busy')); event.ignore();return
        if self.draft()['dirty'] and not self.ask('Pars Motion',self.t('close_unsaved')):event.ignore();return
        event.accept()


def main(language=None):
    app=QApplication([sys.argv[0]]); app.setApplicationName('Pars Motion'); app.setOrganizationName('Pars Motion')
    try: app.setDesktopFileName('pars-motion')
    except AttributeError: pass
    if shutil.which('kbuildsycoca6'):
        try: subprocess.run(['kbuildsycoca6','--noincremental'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=15,check=False)
        except (OSError,subprocess.TimeoutExpired): pass
    app.setWindowIcon(QIcon.fromTheme('pars-motion'))
    window=Window(language); window.show(); return app.exec()
