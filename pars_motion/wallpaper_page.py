"""Wallpaper gallery. Bounded thumbnails, explicit apply, native Plasma slideshow."""
from dataclasses import replace
from pathlib import Path
from PyQt6.QtCore import Qt, QSize, QTimer, QUrl, QThreadPool, pyqtSlot
from PyQt6.QtGui import QIcon, QImageReader, QPixmap, QDesktopServices
from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QFormLayout,
    QComboBox, QSpinBox, QLineEdit, QListWidget, QListWidgetItem, QListView,
    QAbstractItemView, QFileDialog, QDialog, QDialogButtonBox, QLabel, QSizePolicy)
from .wallpapers import (Settings, WallpaperError, IMAGE, SLIDESHOW, PRESETS, MIN_INTERVAL,
                         MAX_INTERVAL, local_path, friendly_name)

from .performance import BoundedCache, file_version
from .qt_jobs import Job, decode_thumbnail

PAGE_SIZE = 36
IMAGE_FILTER = 'Images (*.png *.jpg *.jpeg *.webp *.bmp *.PNG *.JPG *.JPEG *.WEBP *.BMP)'

class WallpaperPage(QWidget):
    def __init__(self, window, manager):
        super().__init__()
        self.w, self.manager = window, manager
        self.values = self.saved = Settings()
        self.items = {}; self._state = None; self._ready = False; self._loading = False
        self._page = 0; self._thumbs = []; self._icons = {}; self._visited = False
        # Retain only small decoded previews; never hold full-resolution originals.
        if not hasattr(window, '_wallpaper_thumbnail_cache'):
            window._wallpaper_thumbnail_cache=BoundedCache(12*1024*1024, 180)
        self._cache=window._wallpaper_thumbnail_cache
        self._thumbnail_pending=False; self.busy=False
        self._timer = QTimer(self); self._timer.setInterval(12); self._timer.timeout.connect(self.load_thumbnail)
        layout = QVBoxLayout(self); layout.setContentsMargins(0,0,0,0); layout.setSpacing(12)
        layout.addWidget(window.label(window.t('wallpaper_intro'),small=True))
        status_card, status_box = window.card()
        self.active = window.label(window.t('wallpaper_not_read'),bold=True)
        status_box.addWidget(self.active)
        self.status_note = window.label('',small=True); status_box.addWidget(self.status_note)
        layout.addWidget(status_card)
        settings_card, settings_box = window.card()
        form = QFormLayout(); form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        self.mode = QComboBox(); self.mode.addItem(window.t('wallpaper_single'),'single'); self.mode.addItem(window.t('wallpaper_slideshow'),'slideshow')
        self.screen = QComboBox(); self.screen.addItem(window.t('wallpaper_all_screens'),-1)
        self.fill = QComboBox()
        for key,value in [('wallpaper_crop',2),('wallpaper_fit',1),('wallpaper_stretch',0),('wallpaper_center',6)]:self.fill.addItem(window.t(key),value)
        form.addRow(window.t('wallpaper_mode'),self.mode); form.addRow(window.t('wallpaper_display'),self.screen); form.addRow(window.t('wallpaper_position'),self.fill)
        self.slide_options = QWidget(); slide = QFormLayout(self.slide_options); slide.setContentsMargins(0,0,0,0); slide.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        self.preset = QComboBox()
        for seconds in PRESETS:
            if seconds <= 120: text=window.t('wallpaper_seconds',n=seconds)
            elif seconds < 3600: text=window.t('wallpaper_minutes',n=seconds//60)
            else: text=window.t('wallpaper_hours',n=seconds//3600)
            self.preset.addItem(text,seconds)
        self.preset.addItem(window.t('wallpaper_custom'),0)
        self.interval = QSpinBox();self.interval.setRange(MIN_INTERVAL,MAX_INTERVAL);self.interval.setSuffix(' '+window.t('wallpaper_seconds_unit'));self.interval.setKeyboardTracking(False)
        interval_row=QHBoxLayout();interval_row.addWidget(self.preset,1);interval_row.addWidget(self.interval,1)
        self.order = QComboBox()
        for key,value in [('wallpaper_random',0),('wallpaper_ascending',1),('wallpaper_descending',2)]:self.order.addItem(window.t(key),value)
        slide.addRow(window.t('wallpaper_interval'),interval_row); slide.addRow(window.t('wallpaper_order'),self.order)
        settings_box.addLayout(form);settings_box.addWidget(self.slide_options)
        self.instructions=window.label('',small=True);settings_box.addWidget(self.instructions);layout.addWidget(settings_card)
        gallery_card, gallery = window.card();gallery.addWidget(window.label(window.t('wallpaper_library'),14,True))
        self.search=QLineEdit();self.search.setPlaceholderText(window.t('wallpaper_search')); gallery.addWidget(self.search)
        buttons=QHBoxLayout()
        buttons.addWidget(window.button('wallpaper_add_files',self.add_files,icon='document-open'));buttons.addWidget(window.button('wallpaper_add_folder',self.add_folder,icon='folder-new'))
        gallery.addLayout(buttons)
        buttons2=QHBoxLayout();buttons2.addWidget(window.button('wallpaper_open_library',self.open_library,icon='folder-open')); buttons2.addWidget(window.button('theme_short_refresh',self.reload,icon='view-refresh'));gallery.addLayout(buttons2)
        self.list=QListWidget();self.list.setViewMode(QListView.ViewMode.IconMode);self.list.setResizeMode(QListView.ResizeMode.Adjust);self.list.setMovement(QListView.Movement.Static)
        self.list.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection);self.list.setUniformItemSizes(True);self.list.setIconSize(QSize(150,85));self.list.setGridSize(QSize(174,120));self.list.setWordWrap(True)
        self.list.setMinimumHeight(275);self.list.setMaximumHeight(490);self.list.setSizePolicy(QSizePolicy.Policy.Expanding,QSizePolicy.Policy.Expanding);gallery.addWidget(self.list)
        self.count=window.label('',small=True);gallery.addWidget(self.count)
        pager=QHBoxLayout();self.prev=window.button('wallpaper_previous',lambda:self.turn_page(-1));self.next=window.button('wallpaper_next',lambda:self.turn_page(1));self.page_label=window.label('',small=True);pager.addWidget(self.prev);pager.addWidget(self.page_label,1);pager.addWidget(self.next);gallery.addLayout(pager)
        actions=QHBoxLayout();self.all=window.button('wallpaper_select_filtered',self.select_filtered);self.clear=window.button('wallpaper_clear',self.clear_selected);self.preview_btn=window.button('wallpaper_preview',self.preview,icon='document-preview')
        actions.addWidget(self.all);actions.addWidget(self.clear);actions.addStretch(1);actions.addWidget(self.preview_btn);gallery.addLayout(actions)
        self.empty=window.label('',small=True);gallery.addWidget(self.empty);layout.addWidget(gallery_card)
        self.message=window.label('',small=True);layout.addWidget(self.message);layout.addStretch(1)
        self.mode.currentIndexChanged.connect(self.mode_changed);self.screen.currentIndexChanged.connect(self.screen_changed);self.fill.currentIndexChanged.connect(self.options_changed)
        self.order.currentIndexChanged.connect(self.options_changed);self.interval.valueChanged.connect(self.options_changed);self.preset.activated.connect(self.preset_changed)
        self.search.textChanged.connect(self.filter_changed);self.list.currentItemChanged.connect(self.current_changed);self.list.itemChanged.connect(self.item_changed);self.list.itemDoubleClicked.connect(self.preview)
        self.render_options();self.render_gallery()

    def stop(self):
        self._timer.stop()

    def snapshot(self):
        return self.values,self.saved,self._state,self._ready,self._visited,self.search.text()

    def restore_snapshot(self, snapshot):
        if not snapshot:return
        self.values,self.saved,self._state,self._ready,self._visited,query=snapshot
        self._loading=True
        try:self.search.setText(query)
        finally:self._loading=False
        if self._visited:
            try:self.items={str(w.path):w for w in self.manager.scan()}
            except (OSError,WallpaperError):self.items={}
        self.render_options();self.render_gallery();self.render_status();self.changed()

    @staticmethod
    def effective(values):
        common=(values.mode,values.fill,values.screen)
        if values.mode=='single':return common+(values.single,)
        return common+(tuple(sorted(values.selected)),values.interval,values.order)

    def dirty(self):return self.effective(self.values)!=self.effective(self.saved)

    def valid(self):
        if not self._ready:return False
        if self.values.mode=='single':return self.values.single in self.items
        return len(self.values.selected)>=2 and all(p in self.items for p in self.values.selected)

    def can_apply(self):return not self.busy and self.dirty() and self.valid()

    @staticmethod
    def read_library(manager):
        # Filesystem traversal and the bounded Plasma D-Bus call may block.
        # Run both outside the event loop, without touching Qt widgets.
        try:items={str(w.path):w for w in manager.scan()}
        except (OSError,WallpaperError) as e:return None,None,str(e)
        try:state=manager.status()
        except (OSError,WallpaperError) as e:return items,None,str(e)
        return items,state,None

    def _start_operation(self, function, finished):
        if self.busy:return
        self.busy=True;self.message.setText(self.w.t('busy_title'));self.changed()
        job=Job(function)
        job.signals.finished.connect(finished,Qt.ConnectionType.QueuedConnection)
        QThreadPool.globalInstance().start(job)

    def reload(self, *_args, preserve=True):
        if self.busy:return
        self._visited=True;self._preserve=preserve
        manager=self.manager
        self._start_operation(lambda:WallpaperPage.read_library(manager),self._reload_finished)

    @pyqtSlot(object,object)
    def _reload_finished(self,result,error):
        self.busy=False
        self._finish_reload(result if result is not None else (None,None,error),self._preserve)

    def _finish_reload(self,result,preserve):
        items,state,error=result
        if items is None:
            self.items={};self._state=None;self._ready=False;self.message.setText(str(error));self.render_options();self.render_gallery();self.render_status();self.changed();return
        self.items=items
        try:
            if state is None:raise WallpaperError(error or 'Plasma status unavailable')
            self._state=state;self._ready=True
            scope=self.values.screen
            if scope!=-1 and scope not in {r['screen'] for r in self._state['screens']}:scope=-1
            if not preserve or not self.dirty():
                self.values=self.saved=self.manager.settings_from_status(self._state,scope)
            elif scope!=self.values.screen:
                self.values=replace(self.values,screen=scope)
            self.message.setText('');self.message.setToolTip('')
        except (OSError,WallpaperError) as e:
            self._ready=False;self._state=None;self.message.setText(self.w.t('wallpaper_unavailable'));self.message.setToolTip(str(e))
        self.render_options();self.render_gallery();self.render_status();self.changed()

    def discard(self):
        if self.busy:return
        self.values=self.saved;self.reload(preserve=False)

    def render_status(self):
        if not self._state:
            self.active.setText(self.w.t('wallpaper_not_read'));self.status_note.setText('');return
        rows=[r for r in self._state['screens'] if self.values.screen==-1 or r['screen']==self.values.screen]
        labels=[]
        for row in rows:
            plugin=row['plugin'];path=local_path(row.get('image'))
            if plugin==SLIDESHOW:
                text=self.w.t('wallpaper_active_slideshow',n=row.get('interval', '?'))
            elif plugin==IMAGE:
                if path in self.items: name=self.items[path].name
                elif path: name=friendly_name(Path(path),self.w.t('wallpaper_external'))
                else:name=self.w.t('wallpaper_external')
                text=self.w.t('wallpaper_active_image',name=name)
            else:text=self.w.t('wallpaper_other')
            labels.append(text)
        if len(set(labels))>1:self.active.setText(self.w.t('wallpaper_mixed'))
        elif labels:self.active.setText(labels[0])
        else:self.active.setText(self.w.t('wallpaper_not_read'))
        self.status_note.setText(self.w.t('wallpaper_native_note'))

    def render_options(self):
        self._loading=True
        try:
            self.screen.clear();self.screen.addItem(self.w.t('wallpaper_all_screens'),-1)
            if self._state:
                for row in self._state['screens']:self.screen.addItem(self.w.t('wallpaper_screen',n=row['screen']+1),row['screen'])
            self.screen.setCurrentIndex(max(0,self.screen.findData(self.values.screen)))
            self.mode.setCurrentIndex(self.mode.findData(self.values.mode));self.fill.setCurrentIndex(self.fill.findData(self.values.fill));self.order.setCurrentIndex(self.order.findData(self.values.order))
            self.interval.setValue(self.values.interval);index=self.preset.findData(self.values.interval);self.preset.setCurrentIndex(index if index>=0 else self.preset.findData(0))
            is_slide=self.values.mode=='slideshow';self.slide_options.setVisible(is_slide);self.all.setVisible(is_slide);self.clear.setVisible(is_slide)
            self.instructions.setText(self.w.t('wallpaper_slide_hint' if is_slide else 'wallpaper_single_hint'))
        finally:self._loading=False

    def mode_changed(self,*_):
        if self._loading:return
        self.values=replace(self.values,mode=self.mode.currentData());self.render_options();self.render_gallery();self.changed()

    def screen_changed(self,*_):
        if self._loading:return
        scope=self.screen.currentData()
        if scope is None:return
        if not self.dirty() and self._state:
            self.values=self.saved=self.manager.settings_from_status(self._state,scope)
        else:self.values=replace(self.values,screen=scope)
        self.render_options();self.render_gallery();self.render_status();self.changed()

    def preset_changed(self,*_):
        if self._loading:return
        value=self.preset.currentData()
        if value:self.interval.setValue(value)
        else:self.interval.setFocus();self.interval.selectAll()

    def options_changed(self,*_):
        if self._loading:return
        self.values=replace(self.values,interval=self.interval.value(),order=self.order.currentData(),fill=self.fill.currentData())
        index=self.preset.findData(self.values.interval);self.preset.setCurrentIndex(index if index>=0 else self.preset.findData(0));self.changed()

    def filter_changed(self,*_):
        if self._loading:return
        self._page=0;self.render_gallery()

    def filtered(self):
        query=self.search.text().casefold().strip();return [p for p,w in self.items.items() if query in w.name.casefold()]

    def turn_page(self,delta):
        self._page+=delta;self.render_gallery()

    def render_gallery(self):
        self._timer.stop();self._thumbs=[]
        keys=self.filtered();maxpage=max(0,(len(keys)-1)//PAGE_SIZE);self._page=max(0,min(self._page,maxpage));shown=keys[self._page*PAGE_SIZE:(self._page+1)*PAGE_SIZE]
        self._loading=True;self.list.blockSignals(True);self.list.setUpdatesEnabled(False)
        try:
            self.list.clear();self._icons.clear()
            selected=set(self.values.selected)
            for path in shown:
                cached=self._cache.get(file_version(path))
                item=QListWidgetItem(cached if cached is not None else QIcon.fromTheme('image-x-generic'),self.items[path].name);item.setData(Qt.ItemDataRole.UserRole,path);item.setToolTip(self.items[path].name)
                item.setTextAlignment(Qt.AlignmentFlag.AlignHCenter)
                if self.values.mode=='slideshow':
                    item.setFlags(item.flags()|Qt.ItemFlag.ItemIsUserCheckable);item.setCheckState(Qt.CheckState.Checked if path in selected else Qt.CheckState.Unchecked)
                else:item.setFlags(item.flags()&~Qt.ItemFlag.ItemIsUserCheckable)
                self.list.addItem(item);self._icons[path]=item
                if cached is None:self._thumbs.append(path)
                if path==self.values.single:self.list.setCurrentItem(item)
        finally:self.list.blockSignals(False);self.list.setUpdatesEnabled(True);self._loading=False
        self.prev.setEnabled(self._page>0);self.next.setEnabled(self._page<maxpage);self.page_label.setText(f'{self._page+1} / {maxpage+1}')
        self.empty.setText(self.w.t('wallpaper_empty') if not self.items else self.w.t('wallpaper_no_match') if not shown else '')
        self.empty.setVisible(not shown);self.update_count()
        if self._thumbs and self.isVisible() and not self._thumbnail_pending:self._timer.start()

    def showEvent(self,event):
        super().showEvent(event)
        if self._thumbs and not self._thumbnail_pending:self._timer.start()

    def hideEvent(self,event):
        self.stop();super().hideEvent(event)

    def _set_thumbnail(self, path, icon):
        item=self._icons.get(path)
        if item is None:return
        old=self.list.blockSignals(True)
        try:item.setIcon(icon)
        finally:self.list.blockSignals(old)

    def load_thumbnail(self):
        if self._thumbnail_pending or not self.isVisible():self._timer.stop();return
        # Batch cache hits; at most one decoder per gallery is in flight.
        for _ in range(6):
            if not self._thumbs:self._timer.stop();return
            path=self._thumbs.pop(0)
            if path not in self._icons:continue
            version=file_version(path)
            if version is None:continue
            cached=self._cache.get(version)
            if cached is not None:
                self._set_thumbnail(path,cached);continue
            self._thumbnail_pending=True;self._timer.stop()
            job=Job(lambda p=path,v=version:decode_thumbnail(p,v))
            job.signals.finished.connect(self._thumbnail_finished,Qt.ConnectionType.QueuedConnection)
            QThreadPool.globalInstance().start(job)
            return

    @pyqtSlot(object,object)
    def _thumbnail_finished(self,result,error):
        self._thumbnail_pending=False
        if result is not None:
            path,version,image=result
            if image is not None and file_version(path)==version:
                # QPixmap and QIcon are created exclusively on the GUI thread.
                icon=QIcon(QPixmap.fromImage(image))
                self._cache.put(version,icon,max(image.sizeInBytes(),image.width()*image.height()*4))
                if self.isVisible():self._set_thumbnail(path,icon)
                elif path in self._icons and path not in self._thumbs:self._thumbs.insert(0,path)
        if self._thumbs and self.isVisible():self._timer.start()

    def current_changed(self,item,previous):
        if self._loading:return
        if item and self.values.mode=='single':self.values=replace(self.values,single=item.data(Qt.ItemDataRole.UserRole))
        self.changed()

    def item_changed(self,item):
        if self._loading or self.values.mode!='slideshow':return
        path=item.data(Qt.ItemDataRole.UserRole);selected=set(self.values.selected)
        if item.checkState()==Qt.CheckState.Checked:selected.add(path)
        else:selected.discard(path)
        self.values=replace(self.values,selected=tuple(sorted(selected)));self.changed()

    def select_filtered(self):
        self.values=replace(self.values,selected=tuple(sorted(set(self.values.selected)|set(self.filtered()))));self.render_gallery();self.changed()

    def clear_selected(self):
        self.values=replace(self.values,selected=());self.render_gallery();self.changed()

    def update_count(self):
        count=len(self.values.selected) if self.values.mode=='slideshow' else int(self.values.single in self.items)
        self.count.setText(self.w.t('wallpaper_count',total=len(self.items),selected=count))
        self.preview_btn.setEnabled(self.list.currentItem() is not None);self.all.setEnabled(bool(self.filtered()));self.clear.setEnabled(bool(self.values.selected))

    def changed(self):
        self.update_count();self.w.selection_changed()

    def add_files(self):
        paths,_=QFileDialog.getOpenFileNames(self,self.w.t('wallpaper_add_files'),str(Path.home()),IMAGE_FILTER)
        if paths:self.import_files(paths)

    def add_folder(self):
        folder=QFileDialog.getExistingDirectory(self,self.w.t('wallpaper_add_folder'),str(Path.home()))
        if folder:self.import_files([folder])

    def import_files(self, paths):
        if self.busy:return
        manager=self.manager; sources=tuple(paths);self._visited=True
        def work():
            imported=manager.import_paths(sources)
            return imported,WallpaperPage.read_library(manager)
        self._start_operation(work,self._import_finished)

    @pyqtSlot(object,object)
    def _import_finished(self,result,error):
        self.busy=False
        if error is not None:
            self.message.setText(str(error));self.changed();self.w.error(error);return
        (added,duplicates,errors),library=result
        self._finish_reload(library,True)
        self.message.setText(self.w.t('wallpaper_import_result',added=len(added),duplicates=duplicates,errors=len(errors)))
        notes=errors+([library[2]] if library[2] else [])
        self.message.setToolTip('\n'.join(notes))

    def open_library(self):
        try:
            folder=self.manager.ensure_library()
            if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder))):raise WallpaperError(str(folder))
        except (OSError,WallpaperError) as e:self.w.error(e)

    def preview(self,*_):
        item=self.list.currentItem()
        if item is None:return
        path=item.data(Qt.ItemDataRole.UserRole)
        dialog=PreviewDialog(self,path,self.items[path].name);dialog.exec();dialog.deleteLater()

    def apply(self):
        if not self.can_apply():return
        values=self.values;manager=self.manager
        paths=[values.single] if values.mode=='single' else values.selected
        invalid={path:self.w.t('wallpaper_invalid_image',name=self.items[path].name) for path in paths}
        def work():
            for path in paths:
                reader=QImageReader(path)
                if not reader.canRead() or not reader.size().isValid():raise WallpaperError(invalid[path])
            state=manager.apply(values)
            return state,manager.settings_from_status(state,values.screen)
        self._start_operation(work,self._apply_finished)

    @pyqtSlot(object,object)
    def _apply_finished(self,result,error):
        self.busy=False
        if error is not None:
            self.changed();self.w.error(error);self.reload(preserve=True);return
        self._state,self.values=result;self.saved=self.values;self._ready=True
        self.render_options();self.render_gallery();self.render_status();self.message.setText(self.w.t('wallpaper_applied'));self.changed()


class PreviewDialog(QDialog):
    def __init__(self,page,path,name):
        super().__init__(page);self.setWindowTitle(name)
        self.invalid=page.w.t('wallpaper_invalid_image',name=name)
        v=QVBoxLayout(self);self.label=QLabel(page.w.t('busy_title'));self.label.setAlignment(Qt.AlignmentFlag.AlignCenter);v.addWidget(self.label)
        close=QDialogButtonBox(QDialogButtonBox.StandardButton.Close);close.rejected.connect(self.reject);v.addWidget(close)
        version=file_version(path)
        job=Job(lambda:decode_thumbnail(path,version,1000,600))
        job.signals.finished.connect(self.loaded,Qt.ConnectionType.QueuedConnection)
        QThreadPool.globalInstance().start(job)

    @pyqtSlot(object,object)
    def loaded(self,result,error):
        if result is None or result[2] is None:self.label.setText(error or self.invalid);return
        self.label.setPixmap(QPixmap.fromImage(result[2]));self.adjustSize()
