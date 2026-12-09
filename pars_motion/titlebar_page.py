"""Independent GUI card for the experimental Aurorae reveal."""
from PyQt6.QtCore import Qt, QRectF, QEasingCurve, QVariantAnimation, QTimer
from PyQt6.QtGui import QColor, QPainter, QPainterPath
from PyQt6.QtWidgets import (QWidget, QCheckBox, QFormLayout, QSpinBox, QLineEdit)
from .ui_model import reveal_draft_action
from .aurorae_reveal import AuroraeRevealManager, REVEAL_DEFAULTS as DEFAULTS

class RevealPreview(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent);self.setMinimumHeight(145);self.setMouseTracking(True)
        self.phase=0.;self.duration=240;self.delay=750;self.hover=False;self.collapse=True
        self.animation=QVariantAnimation(self);self.animation.setEasingCurve(QEasingCurve.Type.InOutCubic)
        self.animation.valueChanged.connect(self.step)
        self.timer=QTimer(self);self.timer.setSingleShot(True);self.timer.timeout.connect(lambda:self.animate(0.))
    def step(self,value):self.phase=float(value);self.update()
    def animate(self,target):
        self.animation.stop()
        old=self.animation.blockSignals(True)
        self.animation.setStartValue(self.phase);self.animation.setEndValue(target)
        self.animation.setEasingCurve(QEasingCurve.Type.OutCubic if target>self.phase else QEasingCurve.Type.InOutCubic)
        self.animation.setDuration(max(1,round(self.duration*abs(target-self.phase))));self.animation.setCurrentTime(0)
        self.animation.blockSignals(old);self.animation.start()
    def pointer(self,pos):
        hover=12<=pos.y()<=54 and 16<=pos.x()<=self.width()-16
        if hover==self.hover:return
        self.hover=hover;self.timer.stop()
        if hover:self.animate(1.)
        else:self.timer.start(self.delay)
    def mouseMoveEvent(self,event):self.pointer(event.position());super().mouseMoveEvent(event)
    def leaveEvent(self,event):self.hover=False;self.timer.start(self.delay);super().leaveEvent(event)
    def paintEvent(self,event):
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect=QRectF(16,12,max(1,self.width()-32),self.height()-24)
        path=QPainterPath();path.addRoundedRect(rect,9,9);p.fillPath(path,QColor('#182334'));p.setClipPath(path)
        h=32
        content_top = 3 if self.collapse and self.phase <= 0.001 else h
        p.fillRect(QRectF(rect.x(),rect.y()+content_top,rect.width(),rect.height()-content_top),QColor('#edf1f5'))
        p.save();p.setOpacity(self.phase)
        p.fillRect(QRectF(rect.x(),rect.y()-h*(1-self.phase),rect.width(),h),QColor('#dce4ed'));p.restore()
        p.setPen(Qt.PenStyle.NoPen);p.setBrush(QColor('#d5dde6'))
        for i in range(3):p.drawRoundedRect(QRectF(rect.x()+18,rect.y()+content_top+17+i*13,max(10,rect.width()*(.65-i*.10)),5),2,2)
        p.save();p.setClipRect(QRectF(rect.x(),rect.y(),rect.width(),h),Qt.ClipOperation.IntersectClip)
        p.setOpacity(self.phase);y=rect.y()-h*(1-self.phase)
        for i,c in enumerate(('#ff6059','#ffbd2e','#28c840')):
            p.setBrush(QColor(c));p.drawEllipse(QRectF(rect.x()+10+i*17,y+11,10,10))
        p.setPen(QColor('#344358'));p.drawText(QRectF(rect.x()+60,y,max(1,rect.width()-120),32),Qt.AlignmentFlag.AlignCenter,'Pars Reveal')
        p.restore();p.end()

class TitlebarPage:
    """One master checkbox; the existing Appearance footer commits the draft."""
    def __init__(self, window, layout):
        self.window=window;self.state={};self._loading=True;t=window.t
        frame,body=window.card();body.addWidget(window.label(t('titlebar_title'),16,True));body.addWidget(window.label(t('titlebar_note'),small=True))
        self.enabled=QCheckBox(t('titlebar_master'));body.addWidget(self.enabled)
        self.preview=RevealPreview(frame);body.addWidget(self.preview);body.addWidget(window.label(t('titlebar_preview'),small=True))
        form=QFormLayout();self.duration=QSpinBox();self.duration.setRange(100,600);self.duration.setSingleStep(20)
        self.delay=QSpinBox();self.delay.setRange(250,4000);self.delay.setSingleStep(100)
        self.duration.setValue(DEFAULTS['duration']);self.delay.setValue(DEFAULTS['delay'])
        form.addRow(t('titlebar_duration'),self.duration);form.addRow(t('titlebar_delay'),self.delay)
        self.duration.valueChanged.connect(lambda v:setattr(self.preview,'duration',v));self.delay.valueChanged.connect(lambda v:setattr(self.preview,'delay',v))
        body.addLayout(form);self.maximized=QCheckBox(t('titlebar_maximized'));self.maximized.setChecked(DEFAULTS['only_maximized']);body.addWidget(self.maximized)
        self.collapse=QCheckBox(t('titlebar_collapse'));self.collapse.setChecked(DEFAULTS['collapse_header']);body.addWidget(self.collapse)
        def preview_mode(value):self.preview.collapse=value;self.preview.update()
        self.collapse.toggled.connect(preview_mode)
        body.addWidget(window.label(t('titlebar_collapse_note'),small=True))
        body.addWidget(window.label(t('titlebar_exceptions'),small=True));self.exceptions=QLineEdit();self.exceptions.setPlaceholderText('*Dolphin*;*Konsole*');self.exceptions.setMaxLength(1000);body.addWidget(self.exceptions)
        self.status=window.label('',small=True);self.status.setWordWrap(True);body.addWidget(self.status)
        for widget,signal in ((self.enabled,'toggled'),(self.maximized,'toggled'),(self.collapse,'toggled'),(self.duration,'valueChanged'),(self.delay,'valueChanged'),(self.exceptions,'textChanged')):
            getattr(widget,signal).connect(self.changed)
        layout.addWidget(frame);self.refresh()
    def snapshot(self):
        return {'enabled':self.enabled.isChecked(),'settings':{'duration':self.duration.value(),'delay':self.delay.value(),'only_maximized':self.maximized.isChecked(),'exceptions':self.exceptions.text(),'collapse_header':self.collapse.isChecked()}}
    def restore_snapshot(self,draft):
        if not draft:return
        self._loading=True
        try:
            v=draft['settings'];self.enabled.setChecked(draft['enabled']);self.duration.setValue(v['duration']);self.delay.setValue(v['delay']);self.maximized.setChecked(v['only_maximized']);self.exceptions.setText(v['exceptions']);self.collapse.setChecked(v.get('collapse_header',True))
        finally:self._loading=False
        self.controls()
    def dirty(self):
        return bool(reveal_draft_action(self.state,self.snapshot()))
    def has_edits(self):
        # A package upgrade can offer a new revision without unsaved user edits.
        return bool(reveal_draft_action({**self.state,'needs_update':False},self.snapshot()))
    def refresh(self,preserve=False):
        draft=self.snapshot() if preserve and self.state and self.has_edits() else None
        self.state=AuroraeRevealManager(home=self.window.engine.home,config_dir=self.window.engine.config_dir).status()
        s=self.state
        self.restore_snapshot(draft or {'enabled':bool(s.get('configured') or s.get('legacy') or s.get('recoverable')),'settings':s['settings']})
        key='titlebar_legacy' if s.get('legacy') else 'titlebar_update' if s.get('configured') and s.get('needs_update') else 'titlebar_pending' if s['configured'] else 'titlebar_unsupported' if not s['compatible'] else 'titlebar_ready' if s['installed'] else 'titlebar_not_installed'
        self.status.setText(self.window.t(key)+('\n'+s['error'] if s['error'] else ''));self.controls()
    def changed(self,*_):
        if self._loading:return
        self.controls()
        self.window.selection_changed()
    def controls(self,busy=None):
        if busy is None:busy=self.window.process is not None
        s=self.state;ok=bool(not busy and s.get('compatible') and s.get('installed') and not s.get('error') and not s.get('legacy'))
        self.enabled.setEnabled(bool(not busy and (ok or s.get('recoverable') or s.get('configured'))))
        editable=ok and self.enabled.isChecked()
        for item in (self.duration,self.delay,self.maximized,self.exceptions,self.collapse):item.setEnabled(editable)
    def apply(self):
        if self.window.process is not None:return
        # Re-evaluate against current renderer, including any theme change made
        # by the same Appearance footer. Preserve the user's draft if refused.
        desired=self.snapshot()
        self.refresh(preserve=True)
        self.restore_snapshot(desired)
        action=reveal_draft_action(self.state,desired)
        if not action:
            if self.state.get('error'):self.window.error(self.state['error'])
            self.window.update_controls();return
        t=self.window.t
        if action=='on' and not self.window.ask(t('titlebar_title'),t('titlebar_confirm')):return
        args=['titlebar',action,'--yes']
        if action in ('on','configure'):
            v=desired['settings'];args+=['--duration',str(v['duration']),'--delay',str(v['delay']),'--only-maximized' if v['only_maximized'] else '--no-only-maximized','--exceptions='+v['exceptions'],'--collapse-header' if v['collapse_header'] else '--no-collapse-header']
        self.window.launch(args,preserve_draft=True)
