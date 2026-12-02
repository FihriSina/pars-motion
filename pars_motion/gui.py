"""Qt6 desktop UI. All privileged operations run in the user's terminal."""
from __future__ import annotations
import locale
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
from PyQt6.QtCore import Qt,QRectF,QPointF,QTimer,QVariantAnimation,QEasingCurve
from PyQt6.QtGui import QColor,QPainter,QPainterPath,QPen,QBrush,QLinearGradient,QFont,QIcon,QPixmap
from PyQt6.QtWidgets import (QApplication,QMainWindow,QWidget,QFrame,QLabel,QCheckBox,QPushButton,QComboBox,QGridLayout,QVBoxLayout,QHBoxLayout,QScrollArea,QSlider,QMessageBox,QPlainTextEdit,QDialog,QDialogButtonBox,QSizePolicy)
from . import __version__, patches
from .engine import Engine,MotionError,SUPPORTED

class Preview(QWidget):
    """A local, non-system demonstration of the selected artwork."""
    def __init__(self,parent=None):
        super().__init__(parent);self.setMinimumHeight(118)
        self.phase=0.0;self.copy_phase=0.0;self.wifi=75;self.volume=65;self.palette='auto';self.enabled=set(patches.FEATURES)
        self.animation=QVariantAnimation(self);self.animation.setDuration(480);self.animation.setEasingCurve(QEasingCurve.Type.InOutCubic);self.animation.valueChanged.connect(self.on_value)
        self.copy_animation=QVariantAnimation(self)
        self.copy_animation.setDuration(1180)
        self.copy_animation.setStartValue(0.0)
        self.copy_animation.setKeyValueAt(280/1180,1.0)
        self.copy_animation.setKeyValueAt(800/1180,1.0)
        self.copy_animation.setEndValue(0.0)
        self.copy_animation.valueChanged.connect(self.on_copy_value)
    def on_copy_value(self,x):self.copy_phase=float(x);self.update()
    def play_copy(self):
        self.copy_animation.stop();self.copy_animation.start()
    def on_value(self,x):self.phase=float(x);self.update()
    def play(self):
        self.animation.stop();self.animation.setStartValue(self.phase);self.animation.setEndValue(0.0 if self.phase>.5 else 1.0);self.animation.start();self.play_copy()
    def set_palette(self,key):self.palette=key;self.update()
    def set_wifi(self,v):self.wifi=v;self.update()
    def set_volume(self,v):self.volume=v;self.update()
    def paintEvent(self,event):
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w=self.width();h=self.height();p.setPen(Qt.PenStyle.NoPen);p.setBrush(QColor('#18222a'));p.drawRoundedRect(QRectF(0,0,w,h),15,15)
        accent=QColor('#00BFAE');folder=QColor(patches.PALETTES.get(self.palette) or '#00BFAE')
        spacing=min(57,(w-34)/9);size=min(48,spacing*.86);x=(w-spacing*9)/2
        def rect(x,y,ww,hh,r,c):
            p.setPen(Qt.PenStyle.NoPen);p.setBrush(QColor(c));p.drawRoundedRect(QRectF(x,y,ww,hh),r,r)
        def line(points,color,thick):
            path=QPainterPath(QPointF(*points[0]))
            for q in points[1:]:path.lineTo(QPointF(*q))
            p.setBrush(Qt.BrushStyle.NoBrush);pen=QPen(QColor(color),thick,Qt.PenStyle.SolidLine,Qt.PenCapStyle.RoundCap,Qt.PenJoinStyle.RoundJoin);p.setPen(pen);p.drawPath(path)
        def dot(cx,cy,r,c):p.setPen(Qt.PenStyle.NoPen);p.setBrush(QColor(c));p.drawEllipse(QPointF(cx,cy),r,r)
        def qcurve(a,b,c,col,thick=4):
            path=QPainterPath(QPointF(*a));path.quadTo(QPointF(*b),QPointF(*c));p.setBrush(Qt.BrushStyle.NoBrush);p.setPen(QPen(QColor(col),thick,Qt.PenStyle.SolidLine,Qt.PenCapStyle.RoundCap));p.drawPath(path)
        def col(c,a):q=QColor(c);q.setAlphaF(max(0,min(1,a)));return q
        labels=['Dolphin','Konsole','Soft Gear','Control','Wi-Fi','Audio','Bluetooth','Clipboard','Clock']
        keys=['folder','terminal','settings','control','wifi','sound','bluetooth','clipboard','clock']
        for i,key in enumerate(keys):
            cx=x+spacing*(i+.5);p.save();p.translate(cx-size/2,h*.38-size/2);p.scale(size/64,size/64)
            if key not in self.enabled:p.setOpacity(.28)
            z=self.phase
            if key=='folder':
                path=QPainterPath(QPointF(5,17));path.quadTo(5,11,11,11);path.lineTo(28,11);path.lineTo(35,17);path.lineTo(53,17);path.quadTo(59,17,59,23);path.lineTo(59,52);path.lineTo(5,52);path.closeSubpath();p.setPen(Qt.PenStyle.NoPen);p.setBrush(folder.darker(135));p.drawPath(path)
                rect(13,27-19*z,38,35,4,col('#E2EFEC',min(1,z*3)));p.save();p.setOpacity(min(1,z*3));line([(21,35-19*z),(43,35-19*z)],folder.darker(140),2);line([(21,42-19*z),(38,42-19*z)],folder.darker(140),2);p.restore();rect(4,22+34*.35*z,56,34*(1-.35*z),6,folder)
            elif key=='terminal':
                rect(4,9,56,46,7,'#65757d');line([(14,22),(24,32),(14,42)],'#e0e7eb',4);line([(34,42),(44,42)],'#e0e7eb',4);rect(39+8*z,32,5,13,1,col(accent,z))
            elif key=='settings':
                p.save();p.translate(32,32);p.rotate(55*z);p.translate(-32,-32);g=QPainterPath();points=[]
                for n in range(8):
                    for f,r in [(0,20),(.15,20),(.25,27),(.72,27),(.84,20)]:
                        a=(n+f)*math.pi/4-math.pi/2;points.append(QPointF(32+math.cos(a)*r,32+math.sin(a)*r))
                for j,v in enumerate(points):
                    a=points[(j-1)%len(points)];b=points[(j+1)%len(points)];before=QPointF(.75*v.x()+.25*a.x(),.75*v.y()+.25*a.y());after=QPointF(.75*v.x()+.25*b.x(),.75*v.y()+.25*b.y());g.moveTo(before) if j==0 else g.lineTo(before);g.quadTo(v,after)
                g.closeSubpath();g.addEllipse(QPointF(32,32),11,11);g.setFillRule(Qt.FillRule.OddEvenFill);gradient=QLinearGradient(7,5,28,59);gradient.setColorAt(0,QColor('#f4f6f8'));gradient.setColorAt(1,QColor('#798590'));p.setBrush(QBrush(gradient));p.setPen(Qt.PenStyle.NoPen);p.drawPath(g);p.setBrush(col(accent,z));p.drawPath(g);p.restore();dot(32,32,7,QColor('#64717d'));dot(32,32,7,col(accent,z));dot(32,32,3,'#222a32')
            elif key=='control':
                for j in range(2):
                    yy=13+j*25;rect(8,yy,48,18,9,col(accent,.24+.25*z));dot(17+30*(z if j==0 else 1-z),yy+9,7,'#c1cbd2')
            elif key=='wifi':
                level=math.ceil(self.wifi/25);dot(32,52,3.5,col(accent,1 if level>0 else .16))
                for j,(half,y) in enumerate([(9,42),(17,33),(25,24)]):qcurve((32-half,y),(32,y-half*.9),(32+half,y),col(accent,1 if level>j+1 else .16))
            elif key=='sound':
                path=QPainterPath(QPointF(6,24));path.lineTo(17,24);path.lineTo(31,13);path.lineTo(31,51);path.lineTo(17,40);path.lineTo(6,40);path.closeSubpath();p.setPen(Qt.PenStyle.NoPen);p.setBrush(QColor('#aebac4'));p.drawPath(path)
                if self.volume==0:line([(40,26),(52,38)],'#aebac4',3.6);line([(52,26),(40,38)],'#aebac4',3.6)
                else:
                    for j,(xx,top,ctrl) in enumerate([(38,25,44),(44,19,55),(50,13,66)]):qcurve((xx,top),(ctrl,32),(xx,64-top),col(accent,1 if math.ceil(self.volume/34)>j else .16))
            elif key=='bluetooth':
                line([(19,19),(44,43),(32,55),(32,9),(44,21),(19,45)],'#b7c3cc',4);line([(19,19),(44,43),(32,55),(32,9),(44,21),(19,45)],col(accent,z),4);dot(12,32,2.6,col(accent,z));dot(52,32,2.6,col(accent,z))
            elif key=='clipboard':
                z=self.copy_phase
                rect(11+2.2*z,10+2.4*z,30,36,6,'#647480');p.setPen(QPen(QColor('#a7b4be'),1.2));p.setBrush(Qt.BrushStyle.NoBrush);p.drawRoundedRect(QRectF(11+2.2*z,10+2.4*z,30,36),6,6)
                rect(16+1.2*z,13+1.2*z,31,37,6,'#aab7c0');rect(16+1.2*z,13+1.2*z,31,37,6,col(accent,.14+.14*z))
                fx,fy=20-2.8*z,16-4.2*z
                rect(fx,fy,31,37,6,'#d3dbe1');rect(fx,fy,31,37,6,col(accent,.26+.34*z))
                rect(fx+9,fy-4,13,7,2.8,col('#eff4f7',.88))
                line([(fx+7,fy+12),(fx+24,fy+12)],col('#536673',.7+.18*(1-z)),2.35)
                line([(fx+7,fy+19),(fx+24,fy+19)],col('#536673',.7+.18*(1-z)),2.35)
                line([(fx+7,fy+26),(fx+18,fy+26)],col('#536673',.7+.18*(1-z)),2.35)
                rect(fx+4,fy+10,3.8,19,1.9,col(accent,.22+.68*z))
            else:
                p.setPen(QColor('#e0e7eb'));f=QFont('Google Sans',19);p.setFont(f);p.drawText(QRectF(0,10,64,44),Qt.AlignmentFlag.AlignCenter,'21:36' if z>.5 else '21:35')
            p.restore();p.setPen(QColor('#a9b8c2'));font=QFont();font.setPointSizeF(8.0);p.setFont(font);p.drawText(QRectF(cx-spacing/2,h*.67,spacing,26),Qt.AlignmentFlag.AlignCenter,labels[i])
        p.end()

class Window(QMainWindow):
    def __init__(self,language=None):
        super().__init__();self.engine=Engine();self.process=None
        self.turkish=language=='tr' or (language is None and (locale.getlocale()[0] or '').startswith('tr'))
        self.T=lambda en,tr:tr if self.turkish else en
        T=self.T;self.setWindowTitle('Pars Motion');self.resize(950,750);self.setMinimumSize(750,600)
        if (Path(__file__).parent.parent/'assets/pars-motion.svg').is_file():self.setWindowIcon(QIcon(str(Path(__file__).parent.parent/'assets/pars-motion.svg')))
        root=QWidget();self.setCentralWidget(root);outer=QVBoxLayout(root);outer.setContentsMargins(22,18,22,18);outer.setSpacing(12)
        heading=QHBoxLayout();title=QLabel('Pars Motion');font=title.font();font.setPointSize(23);font.setBold(True);title.setFont(font);heading.addWidget(title);heading.addStretch();version=QLabel('v'+__version__+'  •  KDE Plasma '+SUPPORTED);heading.addWidget(version);outer.addLayout(heading)
        sub=QLabel(T('State-aware animation manager for your existing KDE panel.','Mevcut KDE panelin için duruma duyarlı animasyon yöneticisi.'));sub.setWordWrap(True);outer.addWidget(sub)
        self.statusLabel=QLabel();self.statusLabel.setWordWrap(True);self.statusLabel.setObjectName('status');outer.addWidget(self.statusLabel)
        sc=QScrollArea();sc.setWidgetResizable(True);sc.setFrameShape(QFrame.Shape.NoFrame);outer.addWidget(sc,1)
        body=QWidget();sc.setWidget(body);layout=QVBoxLayout(body);layout.setContentsMargins(0,0,6,0);layout.setSpacing(12)
        self.preview=Preview();layout.addWidget(self.preview)
        row=QHBoxLayout();demo=QPushButton(T('Play / reverse preview','Önizlemeyi oynat / tersine çevir'));demo.clicked.connect(self.preview.play);row.addWidget(demo)
        copy_demo=QPushButton(T('Copy preview','Kopyalamayı dene'));copy_demo.clicked.connect(self.preview.play_copy);row.addWidget(copy_demo)
        for name,value,cb in [('Wi-Fi',75,self.preview.set_wifi),(T('Volume','Ses'),65,self.preview.set_volume)]:
            row.addWidget(QLabel(name));s=QSlider(Qt.Orientation.Horizontal);s.setRange(0,100);s.setValue(value);s.valueChanged.connect(cb);row.addWidget(s,1)
        layout.addLayout(row)
        hint=QLabel(T('Preview is illustrative; live panel values come from Plasma.','Önizleme temsilidir; gerçek panel verileri Plasma’dan alınır.'));hint.setWordWrap(True);layout.addWidget(hint)
        section=QLabel(T('Animations','Animasyonlar'));f=section.font();f.setBold(True);f.setPointSize(14);section.setFont(f);layout.addWidget(section)
        grid=QGridLayout();grid.setHorizontalSpacing(9);grid.setVerticalSpacing(6);self.checks={}
        entries=[('folder','Dolphin · Animated folder','Dolphin · Açılan klasör','Layered cover and document','Kapak ve belge hareketi'),('terminal','Konsole · Cursor','Konsole · İmleç','Slide and reveal on open','Açılışta kayan imleç'),('settings','System Settings · Soft Gear','Sistem Ayarları · Soft Gear','Metallic, rotating gear','Metalik dönen dişli'),('hover','Task manager · Hover','Görev yöneticisi · Fare','Subtle lift and press scale','Hafif büyüme ve tıklama'),('wifi','Wi-Fi · Signal','Wi-Fi · Sinyal','Four live strength levels','Gerçek dört sinyal kademesi'),('sound','Audio · Volume','Ses · Seviye','Three waves and mute','Üç dalga ve sessiz mod'),('bluetooth','Bluetooth · Connection','Bluetooth · Bağlantı','Live device state','Bağlı cihaz durumu'),('clipboard','Clipboard · Confirmation','Pano · Onay','Sliding sheets and a drawn check','Kayan belgeler ve çizilen onay işareti'),('clock','Clock · Rolling digits','Saat · Kayan rakamlar','Keep date and time format','Tarih ve saat biçimi korunur'),('control','Control Station (optional)','Control Station (isteğe bağlı)','Existing third-party widget only','Yalnızca mevcut üçüncü taraf araç')]
        for i,(key,en,tr,den,dtr) in enumerate(entries):
            frame=QFrame();frame.setObjectName('card');v=QVBoxLayout(frame);v.setContentsMargins(11,8,11,8);v.setSpacing(3);check=QCheckBox(T(en,tr));check.setChecked(True);check.toggled.connect(self.selection_changed);self.checks[key]=check;v.addWidget(check);desc=QLabel(T(den,dtr));desc.setWordWrap(True);v.addWidget(desc);grid.addWidget(frame,i//2,i%2)
        layout.addLayout(grid)
        settings=QFrame();settings.setObjectName('card');s=QGridLayout(settings);s.setContentsMargins(12,10,12,10);s.addWidget(QLabel(T('Dolphin color','Dolphin rengi')),0,0)
        self.paletteBox=QComboBox();palette_names={'auto':T('Automatic accent mapping','Otomatik vurgu eşleştirmesi'),'teal':'Turquoise · #00BFAE','nord':'Nord Blue · #81A1C1','green':'Sage Green · #A3BE8C','blue':'Ocean Blue · #38A9DB','grey':'Soft Grey · #9CA3AF'}
        for key,hexcolor in patches.PALETTES.items():
            if hexcolor:
                px=QPixmap(16,16);px.fill(QColor(hexcolor));self.paletteBox.addItem(QIcon(px),palette_names[key],key)
            else:self.paletteBox.addItem(palette_names[key],key)
        self.paletteBox.currentIndexChanged.connect(lambda _:self.preview.set_palette(self.paletteBox.currentData()));s.addWidget(self.paletteBox,0,1);save=QPushButton(T('Save color only','Yalnız rengi kaydet'));save.clicked.connect(self.save_palette);s.addWidget(save,0,2)
        self.google=QCheckBox(T('Google Sans Regular, 11 pt (if installed)','Google Sans Regular, 11 pt (kuruluysa)'));self.google.setChecked(True);s.addWidget(self.google,1,0,1,3)
        self.pin=QCheckBox(T('Automatically pin System Settings (single task manager)','Sistem Ayarlarını otomatik sabitle (tek görev yöneticisi)'));self.pin.setChecked(True);s.addWidget(self.pin,2,0,1,3)
        self.arrangeTray=QCheckBox(T('Arrange tray icons: Wi-Fi, Audio, Bluetooth, Clipboard','Sistem çekmecesi sırası: Wi-Fi, Ses, Bluetooth, Pano'));self.arrangeTray.setChecked(True);s.addWidget(self.arrangeTray,3,0,1,3)
        self.migrate=QCheckBox(T('Migrate earlier PARS scripts using their original backups','Önceki PARS betiklerini orijinal yedeklerden taşı'));s.addWidget(self.migrate,4,0,1,3)
        layout.addWidget(settings)
        notice=QLabel(T('Experimental preview. Applying edits system QML files, asks for sudo in Konsole, and restarts Plasma. Backups are retained. The launcher and Panel Colorizer are never patched.','Deneysel ön sürüm. Uygulama sistem QML dosyalarını düzenler, Konsole’da sudo ister ve Plasma’yı yeniden başlatır. Yedekler saklanır. Başlatıcı ve Panel Colorizer değiştirilmez.'));notice.setWordWrap(True);layout.addWidget(notice);layout.addStretch()
        actions=QHBoxLayout();refresh=QPushButton(T('Refresh','Yenile'));refresh.clicked.connect(lambda:self.refresh(False));actions.addWidget(refresh);self.planButton=QPushButton(T('Review changes','Değişiklikleri incele'));self.planButton.clicked.connect(self.review);actions.addWidget(self.planButton);actions.addStretch();self.recoverButton=QPushButton(T('Recover','Kurtar'));self.recoverButton.clicked.connect(self.recover);actions.addWidget(self.recoverButton);self.restoreButton=QPushButton(T('Restore originals','Orijinalleri geri yükle'));self.restoreButton.clicked.connect(self.restore);actions.addWidget(self.restoreButton);self.applyButton=QPushButton(T('Apply animations','Animasyonları uygula'));self.applyButton.setObjectName('primary');self.applyButton.clicked.connect(self.apply);actions.addWidget(self.applyButton);outer.addLayout(actions)
        self.setStyleSheet('QFrame#card { background: palette(base); border: 1px solid palette(mid); border-radius: 9px; } QLabel#status { padding: 9px; background: palette(alternate-base); border-radius: 7px; } QPushButton { padding: 7px 12px; } QPushButton#primary { background: #007f79; color: white; border: 1px solid #00998c; border-radius: 6px; font-weight: 600; } QPushButton#primary:disabled { background: palette(mid); color: palette(text); } QCheckBox { spacing: 7px; }')
        self.timer=QTimer(self);self.timer.setInterval(700);self.timer.timeout.connect(self.poll_process)
        self.refresh(True)
    def selected(self):return {key for key,c in self.checks.items() if c.isEnabled() and c.isChecked()}
    def selection_changed(self,*_):
        if hasattr(self,'preview') and hasattr(self,'checks'):
            self.preview.enabled=self.selected();self.preview.update()
    def refresh(self,reset=False):
        T=self.T;info=self.engine.status();self.info=info
        available=info.get('available',{})
        for key,c in self.checks.items():
            c.setEnabled(bool(available.get(key)))
            if reset:
                installed=info.get('features',[]);c.setChecked(bool(available.get(key)) and (key in installed if installed else True))
        if reset:
            i=self.paletteBox.findData(info.get('palette','auto'));self.paletteBox.setCurrentIndex(max(0,i));self.migrate.setChecked(bool(info.get('legacy')));self.google.setChecked(info.get('google',False) if info.get('features') else True)
        msg=T('Detected Plasma: ','Algılanan Plasma: ')+str(info.get('version'))+' | '+T('Managed features: ','Yönetilen animasyon: ')+str(len(info.get('features',[])))
        if info.get('legacy'):msg+=' | '+T('Earlier manual installation found','Önceki manuel kurulum bulundu')
        if info.get('drift'):msg+=' | '+T('External file changes — apply blocked','Dış dosya değişikliği — uygulama engellendi')
        if info.get('pending'):msg+=' | '+T('Recovery needed','Kurtarma gerekli')
        if info.get('error'):msg+=' | '+str(info['error'])
        self.statusLabel.setText(msg);busy=self.process is not None
        self.applyButton.setEnabled(not busy and info.get('version')==SUPPORTED and not info.get('drift') and not info.get('pending') and not info.get('error'))
        self.planButton.setEnabled(not busy and not info.get('pending'))
        self.restoreButton.setEnabled(not busy and bool(info.get('features')) and not info.get('drift') and not info.get('pending'))
        self.recoverButton.setEnabled(not busy and bool(info.get('pending')))
        self.selection_changed()
    def save_palette(self):
        try:self.engine.set_palette(self.paletteBox.currentData());self.statusLabel.setText(self.T('Folder palette saved. Live change within a few seconds if installed.','Klasör paleti kaydedildi. Kuruluysa birkaç saniye içinde değişir.'))
        except (MotionError,OSError) as e:QMessageBox.warning(self,'Pars Motion',str(e))
    def args(self):
        opts=['--features',','.join(sorted(self.selected()))]
        if not self.google.isChecked():opts+=['--no-google']
        if self.migrate.isChecked():opts+=['--migrate-legacy']
        if self.pin.isChecked():opts+=['--pin-settings']
        if self.arrangeTray.isChecked():opts+=['--arrange-tray']
        return opts
    def review(self):
        try:
            plan=self.engine.plan(self.selected(),google=self.google.isChecked(),migrate=self.migrate.isChecked());notes=plan.notes.copy()
            if self.pin.isChecked() or self.arrangeTray.isChecked():notes+=self.engine.panel_plan(self.migrate.isChecked(),pin=self.pin.isChecked() and 'settings' in self.selected(),arrange_tray=self.arrangeTray.isChecked())[2]
            lines=[self.T('No system files have been changed.','Sistem dosyaları değiştirilmedi.'),'',*notes,'']+[(('DELETE ' if v is None else 'CREATE ' if plan.before[k] is None else 'MODIFY ')+k) for k,v in sorted(plan.changed.items())]
            d=QDialog(self);d.setWindowTitle(self.T('Dry run','Kurulum ön kontrolü'));d.resize(720,440);v=QVBoxLayout(d);edit=QPlainTextEdit('\n'.join(lines));edit.setReadOnly(True);v.addWidget(edit);buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Close);buttons.rejected.connect(d.reject);v.addWidget(buttons);d.exec()
        except (MotionError,OSError,ValueError) as e:QMessageBox.warning(self,'Pars Motion',str(e))
    def ask(self,text):return QMessageBox.question(self,'Pars Motion',text,QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)==QMessageBox.StandardButton.Yes
    def apply(self):
        if not self.ask(self.T('Apply selected QML patches? The panel will restart; Konsole will request your sudo password.','Seçilen QML yamaları uygulansın mı? Panel yeniden başlatılacak; Konsole sudo parolanı isteyecek.')):return
        try:self.engine.set_palette(self.paletteBox.currentData())
        except MotionError as e:QMessageBox.warning(self,'Pars Motion',str(e));return
        self.launch(['apply',*self.args(),'--yes'])
    def restore(self):
        if self.ask(self.T('Restore managed original QML files? Current layout and pinned apps will remain.','Yönetilen orijinal QML dosyaları geri yüklensin mi? Mevcut panel düzeni ve sabitlenmiş uygulamalar kalır.')):self.launch(['restore','--yes'])
    def recover(self):
        if self.ask(self.T('Recover the interrupted operation, including the saved panel layout if needed?','Yarım kalan işlem, gerekirse yedek panel düzeniyle birlikte geri alınsın mı?')):self.launch(['recover','--restore-panel','--yes'])
    def launch(self,argv):
        konsole=shutil.which('konsole')
        if not konsole:QMessageBox.warning(self,'Pars Motion',self.T('Konsole is required for interactive sudo. Use the CLI in your terminal instead.','Etkileşimli sudo için Konsole gerekli. Terminalde CLI komutunu kullan.'));return
        try:
            self.process=subprocess.Popen([konsole,'--separate','--noclose','-e',sys.executable,'-m','pars_motion',*argv],cwd=str(Path(__file__).parent.parent))
            self.timer.start();self.refresh(False)
        except OSError as e:QMessageBox.warning(self,'Pars Motion',str(e));self.process=None
    def poll_process(self):
        if self.process is not None and self.process.poll() is not None:
            self.process=None;self.timer.stop();self.refresh(True)

def main(language=None):
    app=QApplication([sys.argv[0]]);app.setApplicationName('Pars Motion');app.setOrganizationName('Pars Motion')
    window=Window(language);window.show();return app.exec()
