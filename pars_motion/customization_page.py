"""Independent icon colors and lightweight SDDM selection UI."""
from pathlib import Path
import shutil
import tempfile
from PyQt6.QtCore import Qt, QSize, QProcess, QProcessEnvironment
from PyQt6.QtGui import QColor, QPixmap, QIcon, QImageReader
from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel,
    QPushButton, QComboBox, QColorDialog, QMessageBox, QSizePolicy, QDialog, QDialogButtonBox, QFileDialog)
from .icon_colors import ColorDefaults, recommended_colors
from .custom_icons import KEYS as ARTWORK_KEYS, normalize_file
from .preview import MotionPreview
from .sddm import THEMES
from . import i18n, patches

class ColorPage(QWidget):
    def __init__(self, window, manager):
        super().__init__(); self.w=window; self.manager=manager; self.saved={}; self.values={}; self.buttons={}; self.resets={}; self.defaults=None; self.read_ok=True; self._rendered_colors={}; self.artwork_buttons={}; self.artwork_values={}; self.artwork_ok=True
        v=QVBoxLayout(self);v.setContentsMargins(0,0,0,0);v.setSpacing(12)
        f,l=window.card();v.addWidget(f)
        l.addWidget(window.label(window.t('artwork_title'),14,True))
        l.addWidget(window.label(window.t('artwork_hint'),small=True))
        icons=QGridLayout();icons.setColumnStretch(0,1)
        for row,key in enumerate(ARTWORK_KEYS):
            title,_=i18n.feature(window.language,key)
            icons.addWidget(window.label(title,bold=True),row,0)
            b=window.button('artwork_choose',lambda _=False,k=key:self.edit_artwork(k),icon='image-x-generic');b.setAccessibleName(title+' — '+window.t('artwork_choose'));self.artwork_buttons[key]=b;icons.addWidget(b,row,1)
        l.addLayout(icons)
        v.addWidget(window.label(window.t('colors_intro'),small=True))
        # The same five original recommendations are available independently in every row.
        v.addWidget(window.label(window.t('colors_recommended'),14,True))
        v.addWidget(window.label(' · '.join(window.t('palette_'+name) for name,color in patches.PALETTES.items() if color),small=True))
        for section,keys in [('apps',('folder','terminal','settings','launcher')),('tray',('wifi','sound','bluetooth','clipboard','control')),('clock_section',('clock',)),('colors_wave',('hover',))]:
            f,l=window.card();l.addWidget(window.label(window.t(section),14,True));v.addWidget(f)
            grid=QGridLayout();grid.setColumnStretch(0,1)
            for row,key in enumerate(keys):
                title,description=i18n.feature(window.language,key)
                label=window.label(title,bold=True);label.setToolTip(description);grid.addWidget(label,row,0)
                b=QComboBox();b.setMinimumContentsLength(19);b.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon);b.setAccessibleName(title+' — '+window.t('theme_choose_color'));b.setToolTip(window.t('colors_choice_hint'));b.activated.connect(lambda index,k=key:self.choose(k,index));self.buttons[key]=b;grid.addWidget(b,row,1)
                r=window.button('colors_reset_one',lambda _=False,k=key:self.reset_one(k));self.resets[key]=r;grid.addWidget(r,row,2)
            l.addLayout(grid)
        row=QHBoxLayout();row.addWidget(window.button('colors_reset_all',self.reset_all));row.addStretch(1);v.addLayout(row)
        v.addWidget(window.label(window.t('colors_scope'),small=True));v.addStretch(1)
        self.reload()

    @staticmethod
    def swatch(color):
        if not color:return QIcon()
        pix=QPixmap(18,18);pix.fill(QColor(color));return QIcon(pix)

    def refresh_defaults(self):
        self.defaults=ColorDefaults(self.manager.path.parent,self.w.engine.home,
            qt_highlight=self.palette().highlight().color().name(),qt_text=self.palette().windowText().color().name())
        self.render()

    def reload(self, *, preserve=False):
        # Never turn resolved fallback colors into saved overrides. Keep a pending
        # edit intact if the user switches tabs; a stale save is still rejected.
        if not preserve or not self.dirty():
            try:
                self.saved=self.manager.read();self.values=dict(self.saved);self.read_ok=True
            except (OSError,ValueError) as e:
                self.saved={};self.values={};self.read_ok=False;self.w.error(e)
        self.refresh_defaults()
        self.refresh_artwork()

    def refresh_artwork(self):
        try:self.artwork_values=self.w.artwork_manager.read();self.artwork_ok=True
        except (OSError,ValueError):self.artwork_values={};self.artwork_ok=False
        for key,b in self.artwork_buttons.items():
            uri=self.artwork_values.get(key);path=self.w.artwork_manager.local(uri) if uri else None
            buttons=[b,self.w.rows.get(key,{}).get('artwork_button')]
            for button in buttons:
                if button is None:continue
                button.setText(self.w.t('artwork_custom' if path else 'artwork_missing' if uri else 'artwork_choose'))
                button.setToolTip(self.w.t('artwork_hint'))
                button.setEnabled(self.artwork_ok and self.w.process is None)
            preview=self.w.rows.get(key,{}).get('preview')
            if preview is not None:preview.set_custom_artwork_path(path)

    def edit_artwork(self,key):
        if key not in ARTWORK_KEYS or self.w.process is not None or self.w.wallpaperPage.busy:return
        self.refresh_artwork()
        if not self.artwork_ok:return
        manager=self.w.artwork_manager; expected=dict(self.artwork_values)
        dialog=QDialog(self.w);title,_=i18n.feature(self.w.language,key)
        dialog.setWindowTitle(title+' — '+self.w.t('artwork_title'));dialog.setMinimumWidth(320)
        layout=QVBoxLayout(dialog);layout.addWidget(self.w.label(self.w.t('artwork_formats'),small=True))
        preview=MotionPreview(key);preview.setFixedSize(144,128);layout.addWidget(preview,0,Qt.AlignmentFlag.AlignHCenter)
        card=self.w.rows[key]['preview']
        preview.set_default_color(card.default_color);preview.set_custom_color(card.custom_color)
        if key=='launcher':preview.set_launcher_style(card.launcher_style)
        elif key=='terminal':preview.set_terminal_style(card.terminal_style)
        elif key=='control':preview.set_control_style(card.control_style)
        elif key=='settings':preview.set_gear_style(card.gear_style)
        elif key=='folder':preview.set_palette(card.folder_palette)
        uri=expected.get(key);path=manager.local(uri) if uri else None
        preview.set_custom_artwork_path(path)
        state={'changed':False,'png':None}
        info=self.w.label(self.w.t('artwork_missing' if uri and not path else 'artwork_custom' if path else 'artwork_reset'),small=True);layout.addWidget(info)
        def pick():
            name,_=QFileDialog.getOpenFileName(dialog,self.w.t('artwork_choose'),'','Images (*.png *.svg *.jpg *.jpeg *.webp *.bmp *.ico *.gif);;All files (*)')
            if not name:return
            try:
                png=normalize_file(name);pix=QPixmap()
                if not pix.loadFromData(png):raise ValueError('Image preview could not be decoded.')
                state.update(changed=True,png=png);preview.set_custom_artwork(pix);info.setText(Path(name).name);save.setEnabled(True)
            except (OSError,ValueError,ImportError) as e:QMessageBox.warning(dialog,'Pars Motion',str(e))
        def reset():
            state.update(changed=True,png=None);preview.set_custom_artwork(None);info.setText(self.w.t('artwork_reset'));save.setEnabled(True)
        layout.addWidget(self.w.button('artwork_choose',pick,icon='document-open'))
        layout.addWidget(self.w.button('artwork_reset',reset,icon='edit-undo'))
        layout.addWidget(self.w.button('try',preview.play,icon='media-playback-start'))
        actions=QDialogButtonBox(QDialogButtonBox.StandardButton.Save|QDialogButtonBox.StandardButton.Cancel);layout.addWidget(actions)
        save=actions.button(QDialogButtonBox.StandardButton.Save);save.setText(self.w.t('artwork_save'));save.setEnabled(False)
        actions.button(QDialogButtonBox.StandardButton.Cancel).setText(self.w.t('cancel'));actions.rejected.connect(dialog.reject)
        def apply():
            if not state['changed']:return
            try:manager.save_one(key,state['png'],expected)
            except (OSError,ValueError) as e:QMessageBox.warning(dialog,'Pars Motion',str(e));return
            dialog.accept()
        actions.accepted.connect(apply)
        if dialog.exec()==QDialog.DialogCode.Accepted:
            self.refresh_artwork()
            self.artwork_buttons[key].setToolTip(self.w.t('artwork_saved'))
            self.w.rows[key]['artwork_button'].setToolTip(self.w.t('artwork_saved'))
        dialog.deleteLater()

    def effective(self,key):
        return self.defaults.effective(key,self.values)

    def render(self):
        choices=[(key,b,key) for key,b in self.buttons.items()]
        inline=getattr(self.w,"controlColorBox",None)
        if inline is not None:choices.append(("control",inline,"control_inline"))
        terminal=getattr(self.w,"terminalColorBox",None)
        if terminal is not None:choices.append(("terminal",terminal,"terminal_inline"))
        for key,b,cache_key in choices:
            color=self.values.get(key); automatic=self.defaults.automatic(key)
            old=b.blockSignals(True)
            try:
                known=self.defaults.automatic_known(key)
                signature=(automatic,known,color,self.w.language)
                if self._rendered_colors.get(cache_key)!=signature:
                    b.clear();b.addItem(self.swatch(automatic if known else None),self.w.t('colors_auto')+' · '+(automatic if known and automatic else self.w.t('colors_unknown')),'auto')
                    for name,recommended in recommended_colors(key).items():
                        if recommended:b.addItem(self.swatch(recommended),self.w.t('palette_'+name)+' · '+recommended,recommended)
                    if color and b.findData(color)<0:b.addItem(self.swatch(color),color,color)
                    b.addItem(self.w.t('theme_short_custom')+'…','custom')
                    self._rendered_colors[cache_key]=signature
                b.setCurrentIndex(max(0,b.findData(color or 'auto')))
            finally:b.blockSignals(old)
            b.setEnabled(self.read_ok);self.resets[key].setEnabled(self.read_ok and bool(color))
        # Keep resolved defaults separate from explicit overrides so multicolor
        # artwork remains native and the preview reflects the panel's accent.
        previews=[(key,row.get('preview')) for key,row in self.w.rows.items()]
        previews.append(('folder',getattr(self.w,'colorPreview',None)))
        for key,preview in previews:
            if preview is not None and hasattr(preview,'set_custom_color'):
                preview.set_default_color(self.defaults.text if key=='clock' else self.defaults.accent)
                preview.set_custom_color(self.values.get(key))
        self.w.selection_changed()

    def choose(self,key,index,box=None):
        if not self.read_ok:return
        color=(self.buttons[key] if box is None else box).itemData(index)
        if color=='custom':self.pick(key)
        elif color=='auto':self.reset_one(key)
        elif color:self.values[key]=color;self.render()

    def pick(self,key):
        current=QColor(self.effective(key) or self.palette().highlight().color().name())
        color=QColorDialog.getColor(current,self,self.w.t('theme_choose_color'),QColorDialog.ColorDialogOption.DontUseNativeDialog) if key in ('control','terminal') else QColorDialog.getColor(current,self,self.w.t('theme_choose_color'))
        if color.isValid():self.values[key]=color.name().upper()
        self.render()

    def reset_one(self,key):self.values.pop(key,None);self.render()
    def reset_all(self):self.values={};self.render()
    def dirty_one(self,key):return self.read_ok and self.saved.get(key)!=self.values.get(key)
    def apply_keys(self,keys):
        # Commit just the inline effect colors; leave unrelated color-page
        # drafts intact. Both inline colors share one verified atomic write.
        pending=[key for key in keys if self.dirty_one(key)]
        if not pending:return True
        updated=dict(self.saved)
        for key in pending:
            if key in self.values:updated[key]=self.values[key]
            else:updated.pop(key,None)
        try:
            self.manager.save(updated,self.saved)
            self.saved=self.manager.read();self.refresh_defaults()
            return True
        except (OSError,ValueError) as e:self.w.error(e);return False
    def apply_one(self,key):
        return self.apply_keys((key,))
    def discard_keys(self,keys):
        for key in keys:
            if key in self.saved:self.values[key]=self.saved[key]
            else:self.values.pop(key,None)
        self.render()
    def dirty(self):return self.read_ok and self.saved!=self.values
    def snapshot(self):return dict(self.values)
    def restore_snapshot(self,data):
        if data is not None and self.read_ok:self.values=dict(data);self.render()
    def apply(self):
        if not self.dirty():return
        try:self.manager.save(self.values,self.saved);self.reload()
        except (OSError,ValueError) as e:self.w.error(e)
    def discard(self):self.reload()

class SddmPage(QWidget):
    def __init__(self,window,manager):
        super().__init__();self.w=window;self.manager=manager;self.active='';self.ready={};self._loaded=False;self._temp=None
        self.process=QProcess(self);self.process.finished.connect(self.preview_finished);self.process.errorOccurred.connect(self.preview_error)
        v=QVBoxLayout(self);v.setContentsMargins(0,0,0,0);v.setSpacing(12)
        f,l=window.card();v.addWidget(f);self.status=window.label('',13,True);l.addWidget(self.status)
        row=QHBoxLayout();self.combo=QComboBox();self.combo.setAccessibleName(window.t('sddm_page'));self.combo.addItem(window.t('sddm_keep'),None)
        for slug,name in THEMES.items():self.combo.addItem(name,slug)
        self.combo.currentIndexChanged.connect(self.changed);row.addWidget(self.combo,1)
        self.refresh_btn=window.button('refresh',self.reload,icon='view-refresh');row.addWidget(self.refresh_btn);l.addLayout(row)
        self.image=QLabel();self.image.setAlignment(Qt.AlignmentFlag.AlignCenter);self.image.setMinimumHeight(190);self.image.setMaximumHeight(330);self.image.setSizePolicy(QSizePolicy.Policy.Ignored,QSizePolicy.Policy.Preferred);l.addWidget(self.image)
        self.detail=window.label('',small=True);l.addWidget(self.detail)
        row=QHBoxLayout();self.install_btn=window.button('sddm_install',self.install,icon='folder-download');row.addWidget(self.install_btn);self.preview_btn=window.button('sddm_preview',self.preview,icon='media-playback-start');row.addWidget(self.preview_btn);l.addLayout(row)
        f,l=window.card();v.addWidget(f);l.addWidget(window.label(window.t('sddm_safety'),small=True));l.addWidget(window.label(window.t('sddm_lockscreen_sync'),small=True))
        row=QHBoxLayout();self.restore_btn=window.button('sddm_restore',self.restore,icon='edit-undo');row.addWidget(self.restore_btn);row.addStretch(1);l.addLayout(row);l.addWidget(window.button('sddm_kde',self.open_kde,icon='preferences-system-login'));v.addStretch(1)
    def selected(self):return self.combo.currentData()
    def dirty(self):return bool(self.selected() and self.selected()!=self.active and self.ready.get(self.selected()))
    def snapshot(self):return self.selected()
    def restore_snapshot(self,slug):
        if slug in THEMES:self.combo.setCurrentIndex(self.combo.findData(slug))
    def reload(self,*_,reset=False):
        prior=self.selected() if self._loaded and not reset and self.selected()!=self.active else None
        self.active,_=self.manager.current();self.ready={slug:self.manager.installed(slug) for slug in THEMES};self._loaded=True
        self.status.setText(self.w.t('sddm_active',name=THEMES.get(self.active,self.active or self.w.t('sddm_default'))))
        self.combo.blockSignals(True);self.combo.setCurrentIndex(max(0,self.combo.findData(prior or self.active)));self.combo.blockSignals(False)
        self.changed()
    def changed(self,*_):
        if not self._loaded:return
        slug=self.selected();self.image.clear();self.preview_btn.setEnabled(bool(slug));self.install_btn.setEnabled(not all(self.ready.values()));self.restore_btn.setEnabled(self.active in THEMES)
        if slug:
            path=self.manager.preview_path(slug)/'preview.jpg'
            if self.w.tabs.currentIndex()==5:
                reader=QImageReader(str(path));size=reader.size()
                if size.isValid():
                    size.scale(QSize(min(640,max(120,self.w.tabs.widget(5).viewport().width()-65)),330),Qt.AspectRatioMode.KeepAspectRatio);reader.setScaledSize(size)
                img=reader.read()
                if not img.isNull():self.image.setPixmap(QPixmap.fromImage(img))
            detail=self.w.t('sddm_installed') if self.ready.get(slug) else self.w.t('sddm_not_installed')
            if slug in THEMES:detail+='\n'+self.w.t('sddm_concept_preview')
            self.detail.setText(detail)
        else:self.detail.setText(self.w.t('sddm_choose'))
        self.w.selection_changed()
    def install(self):
        if self.w.ask(self.w.t('sddm_install'),self.w.t('sddm_install_confirm')):self.w.launch(['sddm-themes','install','--yes'])
    def apply(self):
        slug=self.selected()
        if self.dirty() and self.w.ask(self.w.t('sddm_page'),self.w.t('sddm_apply_confirm',name=THEMES[slug])):self.w.launch(['sddm-themes','activate',slug,'--yes'])
    def discard(self):self.reload(reset=True)
    def restore(self):
        if self.w.ask(self.w.t('sddm_restore'),self.w.t('sddm_restore_confirm')):self.w.launch(['sddm-themes','restore','--yes'])
    def open_kde(self):
        program=shutil.which('kcmshell6')
        if program:QProcess.startDetached(program,['kcm_sddm'])
        else:self.w.error('KDE SDDM settings module is unavailable.')
    def preview(self):
        slug=self.selected();binary=shutil.which('sddm-greeter-qt6');timeout=shutil.which('timeout')
        if not slug or not binary or not timeout:self.w.error('sddm-greeter-qt6 or timeout unavailable.');return
        if not self.w.ask(self.w.t('sddm_preview'),self.w.t('sddm_preview_note')):return
        self.stop();self._temp=tempfile.TemporaryDirectory(prefix='pars-sddm-preview-');env=QProcessEnvironment.systemEnvironment();env.insert('QT_IM_MODULE','');self.process.setProcessEnvironment(env)
        self.process.setStandardOutputFile('/dev/null');self.process.setStandardErrorFile('/dev/null')
        self.process.start(timeout,['-k','2s','30s',binary,'--test-mode','--theme',str(self.manager.preview_path(slug)),'--socket',str(Path(self._temp.name)/'unused')])
    def preview_finished(self,*_):
        if self._temp:self._temp.cleanup();self._temp=None
    def preview_error(self,*_):self.preview_finished();self.detail.setText(self.w.t('sddm_preview_failed'))
    def stop(self):
        if self.process.state()!=QProcess.ProcessState.NotRunning:
            self.process.terminate()
            if not self.process.waitForFinished(1000):self.process.kill();self.process.waitForFinished(500)
        self.preview_finished();self.image.clear()
