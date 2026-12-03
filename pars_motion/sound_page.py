"""Sound theme chooser and local preview, isolated from motion workers."""
from __future__ import annotations
import shutil
from pathlib import Path
from PyQt6.QtCore import Qt, QProcess
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import (QWidget,QVBoxLayout,QHBoxLayout,QGridLayout,QLabel,QPushButton,QComboBox,QCheckBox,QLineEdit,QListWidget,QListWidgetItem,QFileDialog,QMessageBox,QFrame)
from .sounds import SoundManager, COMMON, NATIVE_AUDIO

EVENT_NAMES={
 'message-new-instant':('New message','Yeni mesaj'), 'message-new-email':('New email','Yeni e-posta'), 'dialog-information':('Information','Bilgi'), 'dialog-warning':('Warning','Uyarı'), 'dialog-error':('Error','Hata'), 'dialog-question':('Question','Soru'), 'outcome-success':('Success','Başarılı işlem'), 'outcome-failure':('Failure','Başarısız işlem'), 'power-plug':('Power connected','Şarj takıldı'), 'power-unplug':('Power disconnected','Şarj çıkarıldı'), 'battery-low':('Low battery','Düşük pil'), 'battery-caution':('Critical battery','Kritik pil'), 'battery-full':('Battery full','Pil doldu'), 'device-added':('Device connected','Cihaz takıldı'), 'device-removed':('Device disconnected','Cihaz çıkarıldı'), 'desktop-login':('Login','Oturum açma'), 'desktop-logout':('Logout','Oturum kapatma'), 'desktop-screen-lock':('Screen lock','Ekran kilitleme'), 'desktop-screen-unlock':('Screen unlock','Ekran kilidini açma'), 'audio-volume-change':('Volume change','Ses seviyesi'), 'trash-empty':('Empty trash','Çöp kutusunu boşaltma'), 'complete-download':('Download complete','İndirme tamamlandı'), 'button-pressed':('Button press','Düğmeye basma'), 'button-released':('Button release','Düğmeyi bırakma'), 'menu-popup':('Open menu','Menü açma'), 'menu-popdown':('Close menu','Menü kapatma'), 'window-new':('Open window','Pencere açma'), 'window-close':('Close window','Pencere kapatma'), 'theme-demo':('Theme demo','Tema demosu')}
# Language strings use the application's five-language registry.


class SoundPage(QWidget):
    def __init__(self, window, manager):
        super().__init__(); self.w=window; self.manager=manager; self.themes={};self.overrides={};self._loading=True
        self.player=QProcess(self);self.player.finished.connect(self.finished);self.player.errorOccurred.connect(self.play_error);self.stopping=False
        self.setObjectName('soundPage')
        v=QVBoxLayout(self);v.setContentsMargins(0,0,0,0);v.setSpacing(12)
        t=self.w.t
        f,l=self.w.card();v.addWidget(f)
        row=QHBoxLayout();self.active=self.w.label('',12,True);row.addWidget(self.active,1);self.enabled=QCheckBox(t('sounds_enable'));self.enabled.setObjectName('soundEnabled');row.addWidget(self.enabled);l.addLayout(row)
        row=QHBoxLayout();row.addWidget(self.w.label(t('sounds_theme'),bold=True));self.base=QComboBox();self.base.setObjectName('soundTheme');self.base.setAccessibleName(t('sounds_theme'));row.addWidget(self.base,1);l.addLayout(row)
        row=QHBoxLayout();self.install=self.w.button('sounds_collection',self.install_collection,icon='folder-download');self.install.setToolTip(t('sounds_collection_tip'));row.addWidget(self.install);self.import_btn=self.w.button('sounds_import',self.import_files,icon='document-open');row.addWidget(self.import_btn);row.addStretch(1);self.refresh_btn=self.w.button('refresh',self.reload,icon='view-refresh');row.addWidget(self.refresh_btn);l.addLayout(row)
        self.library_status=self.w.label('',small=True);l.addWidget(self.library_status)
        f,l=self.w.card();v.addWidget(f);l.addWidget(self.w.label(t('sounds_preview'),15,True))
        row=QHBoxLayout();self.source=QComboBox();self.source.setObjectName('soundPreviewTheme');self.source.setAccessibleName(t('sounds_preview'));row.addWidget(self.source,1);self.demo=self.w.button('sounds_demo',self.play_demo,icon='media-playback-start');row.addWidget(self.demo);l.addLayout(row)
        self.search=QLineEdit();self.search.setPlaceholderText(t('sounds_search'));self.search.setClearButtonEnabled(True);l.addWidget(self.search)
        self.events=QListWidget();self.events.setObjectName('soundEvents');self.events.setAccessibleName(t('sounds_preview'));self.events.setMinimumHeight(132);self.events.setMaximumHeight(210);l.addWidget(self.events)
        row=QHBoxLayout();self.play_btn=self.w.button('sounds_play',self.play_selected,primary=True,icon='media-playback-start');row.addWidget(self.play_btn);self.stop_btn=self.w.button('sounds_stop',self.stop,icon='media-playback-stop');row.addWidget(self.stop_btn);self.status=self.w.label('',small=True);row.addWidget(self.status,1);l.addLayout(row)
        f,l=self.w.card();v.addWidget(f);self.personal=QCheckBox(t('sounds_mix'));self.personal.setObjectName('soundPersonalize');l.addWidget(self.personal)
        self.mix_area=QWidget();ml=QVBoxLayout(self.mix_area);ml.setContentsMargins(0,0,0,0);ml.setSpacing(6);ml.addWidget(self.w.label(t('sounds_mix_tip'),small=True))
        row=QHBoxLayout();self.target=QComboBox();self.target.setObjectName('soundTargetEvent');self.target.setAccessibleName(t('sounds_target'));row.addWidget(self.target,1);self.assign=self.w.button('sounds_assign',self.assign_sound,icon='list-add');row.addWidget(self.assign);ml.addLayout(row)
        self.assigned=QListWidget();self.assigned.setObjectName('soundAssignments');self.assigned.setMaximumHeight(115);ml.addWidget(self.assigned);self.remove=self.w.button('sounds_remove',self.remove_sound,icon='list-remove');ml.addWidget(self.remove,0,Qt.AlignmentFlag.AlignLeft);l.addWidget(self.mix_area);self.mix_area.hide()
        row=QHBoxLayout();row.addWidget(self.w.label(t('sounds_note'),small=True),1);row.addWidget(self.w.button('sounds_kde',self.open_kde,icon='preferences-desktop-sound'));v.addLayout(row)
        self.enabled.toggled.connect(self.changed);self.base.currentIndexChanged.connect(self.base_changed);self.source.currentIndexChanged.connect(self.populate);self.search.textChanged.connect(self.populate);self.events.currentItemChanged.connect(self.buttons);self.events.itemDoubleClicked.connect(lambda _:self.play_selected());self.personal.toggled.connect(self.mix_area.setVisible);self.assigned.currentItemChanged.connect(self.buttons)
        self.saved=(None,True,{});self._loaded=False;self._loading=False
    def text(self,event):
        pair=EVENT_NAMES.get(event)
        if pair:return pair[self.w.language=='tr']
        return event.replace('-',' ').replace('_',' ').capitalize()
    def state(self):return (self.base.currentData(),self.enabled.isChecked(),dict(self.overrides))
    def dirty(self):return bool(self.base.currentData() and self.state()!=self.saved)
    def changed(self,*_):
        if not self._loading:self.w.selection_changed()
    def snapshot(self):return {'state':self.state(),'source':self.source.currentData(),'personal':self.personal.isChecked()} if self._loaded else None
    def restore_snapshot(self,data):
        if not data:return
        if not self._loaded:self.reload(reset=True)
        base,enabled,overrides=data['state'];self._loading=True
        if self.base.findData(base)>=0:self.base.setCurrentIndex(self.base.findData(base))
        self.enabled.setChecked(enabled);self.overrides=dict(overrides);self.render_mix();self.personal.setChecked(data['personal']);self._loading=False
        if self.source.findData(data['source'])>=0:self.source.setCurrentIndex(self.source.findData(data['source']))
        self.changed()
    def reload(self,*_,reset=False):
        prior=self.state() if hasattr(self,'saved') and not reset and self.state()!=self.saved and self.base.currentData() else None
        self._loading=True;self._loaded=True;self.themes=self.manager.scan();active,enabled=self.manager.current();saved_mix=self.manager.mix_data(active)
        base,overrides=saved_mix if saved_mix and saved_mix[0] in self.themes else (active,{})
        self.saved=(base,enabled,dict(overrides));self.active.setText(self.w.t('sounds_current',name=self.themes[active].name if active in self.themes else active))
        self.base.clear();self.source.clear();self.base.addItem(self.w.t('sounds_choose'),None);self.source.addItem(self.w.t('sounds_choose'),None)
        for tid,theme in sorted(self.themes.items(),key=lambda x:x[1].name.casefold()):
            if not tid.startswith('pars-sonic-custom-'):self.base.addItem(theme.name,tid)
            self.source.addItem(theme.name,tid)
        chosen=prior or self.saved;self.base.setCurrentIndex(max(0,self.base.findData(chosen[0])));self.enabled.setChecked(chosen[1]);self.overrides=dict(chosen[2]);self.source.setCurrentIndex(max(0,self.source.findData(chosen[0])));self.personal.setChecked(bool(self.overrides));self.mix_area.setVisible(self.personal.isChecked());self.render_mix();self.populate();self._loading=False;self.changed()
        self.library_status.setText(self.w.t('sounds_installed',count=len(self.themes)))
    def base_changed(self,*_):
        if self._loading:return
        self.overrides.clear(); self.render_mix()
        self.source.setCurrentIndex(max(0,self.source.findData(self.base.currentData())))
        self.changed()
    def populate(self,*_):
        current=self.events.currentItem(); old=current.data(Qt.ItemDataRole.UserRole) if current else None;self.events.clear();tid=self.source.currentData();theme=self.themes.get(tid);files=self.manager.events(theme) if theme else {};self.files=files
        search=self.search.text().casefold();visible=[]
        for e in sorted(files,key=lambda x:(x not in COMMON, COMMON.index(x) if x in COMMON else 0,self.text(x).casefold())):
            if search not in (e+' '+self.text(e)).casefold():continue
            item=QListWidgetItem(self.text(e));item.setToolTip(e);item.setData(Qt.ItemDataRole.UserRole,e);self.events.addItem(item);visible.append(e)
        if visible:self.events.setCurrentRow(visible.index(old) if old in visible else 0)
        self.status.setText(self.w.t('sounds_count',count=len(files)) if files else self.w.t('sounds_empty'));self.buttons()
    def buttons(self,*_):
        item=self.events.currentItem();e=item.data(Qt.ItemDataRole.UserRole) if item else None;p=getattr(self,'files',{}).get(e)
        self.play_btn.setEnabled(bool(p));theme=self.themes.get(self.source.currentData());self.demo.setEnabled(bool(theme and (self.manager.resolve(theme.id,theme.demo,self.themes) or self.manager.resolve(theme.id,'desktop-login',self.themes))))
        self.assign.setEnabled(bool(p and p.suffix.lower() in NATIVE_AUDIO and self.base.currentData()));self.remove.setEnabled(self.assigned.currentItem() is not None)
    def play(self,path,name):
        if not path:return
        self.stop();program=shutil.which('paplay');args=[str(path)]
        if not program:program=shutil.which('ffplay');args=['-nodisp','-autoexit','-loglevel','error',str(path)]
        if not program:self.status.setText(self.w.t('sounds_no_player'));return
        self.stopping=False;self.status.setText(self.w.t('sounds_playing',name=name));self.player.start(program,args)
    def play_selected(self):
        item=self.events.currentItem()
        if item:self.play(self.files.get(item.data(Qt.ItemDataRole.UserRole)),item.text())
    def play_demo(self):
        theme=self.themes.get(self.source.currentData())
        if theme:self.play(self.manager.resolve(theme.id,theme.demo,self.themes) or self.manager.resolve(theme.id,'desktop-login',self.themes),theme.name)
    def stop(self):
        if self.player.state()!=QProcess.ProcessState.NotRunning:
            self.stopping=True;self.player.kill();self.player.waitForFinished(300)
    def finished(self,code,status):
        if not self.stopping:self.status.setText(self.w.t('sounds_count',count=len(getattr(self,'files',{}))) if code==0 else self.w.t('sounds_failed'))
    def play_error(self,*_):
        if not self.stopping:self.status.setText(self.w.t('sounds_failed'))
    def render_mix(self):
        prev=self.target.currentData();self.target.clear()
        # Include all events seen across the collection, not only common events.
        events=set(COMMON)
        for theme in self.themes.values():events.update(self.manager.events(theme))
        events.discard('theme-demo')
        for e in sorted(events,key=lambda e:(e not in COMMON,COMMON.index(e) if e in COMMON else 0,self.text(e).casefold())):self.target.addItem(self.text(e),e)
        self.target.setCurrentIndex(max(0,self.target.findData(prev)));self.assigned.clear()
        for e,(tid,source) in sorted(self.overrides.items()):
            item=QListWidgetItem(f'{self.text(e)}  ←  {self.themes[tid].name if tid in self.themes else tid} / {self.text(source)}');item.setData(Qt.ItemDataRole.UserRole,e);self.assigned.addItem(item)
        self.personal.setText(self.w.t('sounds_mix')+(f' ({len(self.overrides)})' if self.overrides else ''))
        self.buttons()
    def assign_sound(self):
        item=self.events.currentItem();target=self.target.currentData()
        if item and target:
            self.overrides[target]=(self.source.currentData(),item.data(Qt.ItemDataRole.UserRole));self.render_mix();self.changed()
    def remove_sound(self):
        item=self.assigned.currentItem()
        if item:self.overrides.pop(item.data(Qt.ItemDataRole.UserRole),None);self.render_mix();self.changed()
    def install_collection(self):
        try:
            results,missing,errors=self.manager.collection();self.reload();msg=self.w.t('sounds_installed',count=len(self.themes))
            if missing:msg+='\n'+self.w.t('sounds_missing',names=', '.join(missing))
            if errors:msg+='\n'+'\n'.join(errors)
            self.library_status.setText(msg)
        except Exception as exc:self.w.error(exc)
    def import_files(self):
        files,_=QFileDialog.getOpenFileNames(self,self.w.t('sounds_import'),str(self.manager.home),'Sound themes (*.zip *.tar.gz *.tar.xz *.tar.bz2 *.tar)')
        errors=[]
        for path in files:
            try:self.manager.import_archive(path)
            except Exception as exc:errors.append(f'{Path(path).name}: {exc}')
        self.reload()
        if errors: self.library_status.setText('\n'.join(errors))
    def apply(self):
        try:
            tid=self.manager.mix(self.base.currentData(),self.overrides);self.manager.apply(tid,self.enabled.isChecked());self.reload(reset=True);self.status.setText(self.w.t('sounds_applied'))
        except Exception as exc:self.w.error(exc)
    def discard(self):self.reload(reset=True)
    def open_kde(self):
        app=shutil.which('kcmshell6')
        if app:QProcess.startDetached(app,['kcm_soundtheme'])
