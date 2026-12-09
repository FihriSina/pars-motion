"""Independent GUI card for the experimental Aurorae reveal."""
from PyQt6.QtCore import Qt, QRectF, QEasingCurve, QVariantAnimation, QTimer
from PyQt6.QtGui import QColor, QPainter, QPainterPath
from PyQt6.QtWidgets import (QWidget, QCheckBox, QFormLayout, QHBoxLayout,
                             QVBoxLayout, QSpinBox, QLineEdit)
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
        p.save();p.setOpacity(self.phase if self.collapse else 1.)
        p.fillRect(QRectF(rect.x(),rect.y()-h*(1-self.phase) if self.collapse else rect.y(),rect.width(),h),QColor('#dce4ed'));p.restore()
        p.setPen(Qt.PenStyle.NoPen);p.setBrush(QColor('#d5dde6'))
        for i in range(3):p.drawRoundedRect(QRectF(rect.x()+18,rect.y()+content_top+17+i*13,max(10,rect.width()*(.65-i*.10)),5),2,2)
        p.save();p.setClipRect(QRectF(rect.x(),rect.y(),rect.width(),h),Qt.ClipOperation.IntersectClip)
        p.setOpacity(self.phase);y=rect.y()-(h if self.collapse else 12)*(1-self.phase)
        for i,c in enumerate(('#ff6059','#ffbd2e','#28c840')):
            p.setBrush(QColor(c));p.drawEllipse(QRectF(rect.x()+10+i*17,y+11,10,10))
        p.setPen(QColor('#344358'));p.drawText(QRectF(rect.x()+60,y,max(1,rect.width()-120),32),Qt.AlignmentFlag.AlignCenter,'Pars Reveal')
        p.restore();p.end()

class TitlebarPage:
    def __init__(self, window, layout):
        self.window=window;self.state={};t=window.t
        frame,body=window.card();body.addWidget(window.label(t('titlebar_title'),16,True));body.addWidget(window.label(t('titlebar_note'),small=True))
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
        buttons=QHBoxLayout();self.build=window.button('titlebar_build',lambda:self.action('install'),icon='document-new');self.on=window.button('titlebar_enable',lambda:self.action('on'),primary=True,icon='dialog-ok-apply')
        buttons.addWidget(self.build);buttons.addWidget(self.on);body.addLayout(buttons)
        buttons=QHBoxLayout();self.save=window.button('titlebar_configure',lambda:self.action('configure'),icon='document-save');self.off=window.button('titlebar_disable',lambda:self.action('off'),icon='edit-undo');buttons.addWidget(self.save);buttons.addWidget(self.off);body.addLayout(buttons)
        self.refresh_button=window.button('titlebar_status',self.refresh,icon='view-refresh');body.addWidget(self.refresh_button,0,Qt.AlignmentFlag.AlignLeft)
        layout.addWidget(frame);self.refresh()
    def refresh(self):
        self.state=AuroraeRevealManager(home=self.window.engine.home,config_dir=self.window.engine.config_dir).status()
        s=self.state;v=s['settings'];self.duration.setValue(v['duration']);self.delay.setValue(v['delay']);self.maximized.setChecked(v['only_maximized']);self.exceptions.setText(v['exceptions']);self.collapse.setChecked(v.get('collapse_header',True))
        key='titlebar_legacy' if s.get('legacy') else 'titlebar_pending' if s['configured'] else 'titlebar_unsupported' if not s['compatible'] else 'titlebar_ready' if s['installed'] else 'titlebar_not_installed'
        self.status.setText(self.window.t(key)+('\n'+s['error'] if s['error'] else ''));self.controls()
    def controls(self,busy=None):
        if busy is None:busy=self.window.process is not None
        s=self.state;ok=not busy and s.get('compatible') and not s.get('error');
        self.build.setEnabled(bool(ok and s.get('installed') and not s.get('configured') and not s.get('recoverable')))
        self.on.setEnabled(bool(ok and s.get('installed') and not s.get('configured') and not s.get('recoverable')))
        editable=bool(ok and not s.get('legacy') and (not s.get('recoverable') or s.get('configured')))
        self.save.setEnabled(editable);self.off.setEnabled(not busy and bool(s.get('recoverable') or s.get('configured')))
        self.refresh_button.setEnabled(not busy)
        for item in (self.duration,self.delay,self.maximized,self.exceptions,self.collapse):item.setEnabled(editable)
    def action(self,action):
        if self.window.process is not None:return
        t=self.window.t
        if action in ('install','on') and not self.window.ask(t('titlebar_title'),t('titlebar_build_confirm' if action=='install' else 'titlebar_confirm')):return
        args=['titlebar',action,'--yes']
        if action in ('on','configure'):
            args+=['--duration',str(self.duration.value()),'--delay',str(self.delay.value()),'--only-maximized' if self.maximized.isChecked() else '--no-only-maximized','--exceptions='+self.exceptions.text(),'--collapse-header' if self.collapse.isChecked() else '--no-collapse-header']
        self.window.launch(args,preserve_draft=True)
