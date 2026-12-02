"""Accessible Qt6 settings UI with graphical authorization and a hidden worker."""
from __future__ import annotations
import json
import locale
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from PyQt6.QtCore import Qt, QTimer, QUrl
from PyQt6.QtGui import QColor, QDesktopServices, QIcon, QPixmap
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QFrame, QLabel, QCheckBox,
    QPushButton, QComboBox, QVBoxLayout, QHBoxLayout, QScrollArea,
    QSlider, QMessageBox, QPlainTextEdit, QDialog, QDialogButtonBox,
    QSizePolicy, QStackedWidget, QButtonGroup,
)
from . import __version__, patches, ui_model
from .engine import Engine, MotionError, SUPPORTED
from .preview import MotionPreview


class Window(QMainWindow):
    def __init__(self, language=None, engine=None):
        super().__init__()
        self.engine=engine or Engine()
        self.process=None; self.result_dir=None; self.last_log=""; self.info={}; self.rows={}; self.checks={}
        self._refreshing=True
        self.turkish=language=='tr' or (language is None and (locale.getlocale()[0] or '').startswith('tr'))
        self.T=lambda en,tr: tr if self.turkish else en
        T=self.T
        self.setWindowTitle('Pars Motion'); self.resize(1040,760); self.setMinimumSize(790,570)
        icon=Path(__file__).parent.parent/'assets/pars-motion.svg'
        self.setWindowIcon(QIcon(str(icon)) if icon.is_file() else QIcon.fromTheme('preferences-desktop-effects'))
        root=QWidget(); self.setCentralWidget(root)
        outer=QVBoxLayout(root); outer.setContentsMargins(0,0,0,0); outer.setSpacing(0)
        main=QHBoxLayout(); main.setContentsMargins(0,0,0,0); main.setSpacing(0); outer.addLayout(main,1)
        sidebar=QFrame(); sidebar.setObjectName('sidebar'); sidebar.setFixedWidth(210)
        left=QVBoxLayout(sidebar); left.setContentsMargins(14,20,14,14); left.setSpacing(8)
        branding=QHBoxLayout(); logo=QLabel(); logo.setPixmap(self.windowIcon().pixmap(37,37)); branding.addWidget(logo)
        brand=QVBoxLayout(); brand.setSpacing(0); brand.addWidget(self.label('Pars Motion',size=15,bold=True)); brand.addWidget(self.label('v'+__version__,small=True)); branding.addLayout(brand,1); left.addLayout(branding)
        left.addSpacing(14)
        left.addWidget(self.label(T('CUSTOMIZE','ÖZELLEŞTİR'),small=True))
        self.nav=QButtonGroup(self); self.nav.setExclusive(True)
        self.pages=QStackedWidget(); self.page_ids={}; self.nav_buttons={}
        pages=[('home','view-dashboard',T('Overview','Genel bakış')),('apps','preferences-desktop-icons',T('App icons','Uygulama simgeleri')),('tray','preferences-system-network',T('System tray','Sistem tepsisi')),('appearance','preferences-desktop-theme',T('Colors & clock','Renkler ve saat')),('backup','document-revert',T('Backup & help','Yedekleme ve yardım'))]
        for i,(key,icon_name,name) in enumerate(pages):
            b=QPushButton(name); b.setObjectName('nav'); b.setCheckable(True); b.setIcon(QIcon.fromTheme(icon_name)); b.setMinimumHeight(40)
            b.setCursor(Qt.CursorShape.PointingHandCursor); self.nav.addButton(b,i); left.addWidget(b); self.nav_buttons[key]=b; self.page_ids[key]=i
        self.nav.idClicked.connect(self.pages.setCurrentIndex)
        left.addStretch(1)
        self.sidebarSystem=self.label('',small=True); left.addWidget(self.sidebarSystem)
        refresh=QPushButton(T('Refresh status','Durumu yenile')); refresh.setIcon(QIcon.fromTheme('view-refresh')); refresh.clicked.connect(lambda:self.refresh(False)); left.addWidget(refresh); self.refreshButton=refresh
        main.addWidget(sidebar)
        body=QWidget(); bodyLayout=QVBoxLayout(body); bodyLayout.setContentsMargins(24,20,24,12); bodyLayout.setSpacing(12); main.addWidget(body,1)
        self.banner=QFrame(); self.banner.setObjectName('banner'); bannerLayout=QVBoxLayout(self.banner); bannerLayout.setContentsMargins(13,10,13,10); bannerLayout.setSpacing(4)
        self.bannerTitle=self.label('',bold=True); self.bannerText=self.label(''); bannerLayout.addWidget(self.bannerTitle); bannerLayout.addWidget(self.bannerText); bodyLayout.addWidget(self.banner)
        bodyLayout.addWidget(self.pages,1)
        self.build_home(); self.build_apps(); self.build_tray(); self.build_appearance(); self.build_backup()
        self.nav_buttons['home'].setChecked(True); self.pages.setCurrentIndex(0)
        footer=QFrame(); footer.setObjectName('footer'); fl=QHBoxLayout(footer); fl.setContentsMargins(18,12,18,12); fl.setSpacing(10)
        self.footerText=self.label(''); fl.addWidget(self.footerText,1)
        self.reviewButton=QPushButton(T('Review changes','Değişiklikleri incele')); self.reviewButton.clicked.connect(self.review); fl.addWidget(self.reviewButton)
        self.applyButton=QPushButton(T('Apply changes','Değişiklikleri uygula')); self.applyButton.setObjectName('primary'); self.applyButton.clicked.connect(self.apply); fl.addWidget(self.applyButton)
        outer.addWidget(footer)
        self.timer=QTimer(self); self.timer.setInterval(400); self.timer.timeout.connect(self.poll_process)
        self.setStyleSheet('''
            QFrame#sidebar { background: palette(alternate-base); border-right: 1px solid palette(mid); }
            QFrame#card, QFrame#featureCard { background: palette(base); border: 1px solid palette(mid); border-radius: 12px; }
            QFrame#banner { background: palette(alternate-base); border: 1px solid palette(mid); border-radius: 10px; }
            QFrame#footer { background: palette(alternate-base); border-top: 1px solid palette(mid); }
            QPushButton { padding: 8px 12px; min-height: 19px; }
            QPushButton#nav { text-align: left; padding: 8px 10px; border: 1px solid transparent; border-radius: 7px; background: transparent; }
            QPushButton#nav:hover { background: palette(base); border: 1px solid palette(mid); }
            QPushButton#nav:checked, QPushButton#primary { background: palette(highlight); color: palette(highlighted-text); border: 1px solid palette(highlight); border-radius: 8px; font-weight: 600; }
            QPushButton#primary:disabled { background: palette(mid); border-color: palette(mid); color: palette(text); }
            QPushButton#primary:focus, QPushButton#nav:focus { border: 2px solid palette(text); }
            QCheckBox { spacing: 7px; }
            QScrollArea { border: 0px; background: transparent; }
            QComboBox { padding: 4px; min-height: 24px; }
        ''')
        self._refreshing=False; self.refresh(True)

    def label(self,text,size=None,bold=False,small=False):
        l=QLabel(text); l.setTextFormat(Qt.TextFormat.PlainText); l.setWordWrap(True)
        font=l.font()
        if size is not None:font.setPointSizeF(size)
        elif small:font.setPointSizeF(max(9.,font.pointSizeF()-1))
        font.setBold(bold); l.setFont(font); return l

    def frame(self, name='card'):
        f=QFrame(); f.setObjectName(name); v=QVBoxLayout(f); v.setContentsMargins(15,13,15,13); v.setSpacing(8); return f,v

    def page(self,title,subtitle):
        scroll=QScrollArea(); scroll.setWidgetResizable(True); scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        content=QWidget(); scroll.setWidget(content); v=QVBoxLayout(content); v.setContentsMargins(0,0,5,4); v.setSpacing(12)
        v.addWidget(self.label(title,22,True)); v.addWidget(self.label(subtitle)); self.pages.addWidget(scroll); return v

    def navigate(self,key):
        self.nav_buttons[key].setChecked(True); self.pages.setCurrentIndex(self.page_ids[key])

    def build_home(self):
        T=self.T; v=self.page(T('Make your panel yours','Panelini özelleştir'),T('Choose an animation, try it, then apply it to your existing KDE panel.','Animasyonu seç, önizlemesini dene, ardından mevcut KDE paneline uygula.'))
        stats=QHBoxLayout(); stats.setSpacing(10); self.stats={}
        for key,title in [('available',T('Available','Kullanılabilir')),('installed',T('Enabled','Etkin')),('selected',T('Selected','Seçili'))]:
            f,col=self.frame(); col.addWidget(self.label(title,small=True)); val=self.label('–',25,True); col.addWidget(val); self.stats[key]=val; stats.addWidget(f,1)
        v.addLayout(stats)
        card,c=self.frame(); c.addWidget(self.label(T('Get started in three steps','3 adımda başla'),14,True))
        for title,desc in [(T('1. Choose','1. Seç'),T('Enable the features you want in the categories on the left.','Soldaki kategorilerden istediğin animasyonları işaretle.')),(T('2. Try','2. Dene'),T('Each preview works without changing your actual panel.','Her animasyonu panelini değiştirmeden kendi kartında deneyebilirsin.')),(T('3. Apply','3. Uygula'),T('Review and apply. First-time system setup may request a password in a graphical dialog; routine changes do not.','İncele ve uygula. İlk sistem kurulumu grafiksel parola penceresi açabilir; normal ayar değişiklikleri parola istemez.'))]:
            r=QHBoxLayout(); a=self.label(title,bold=True); a.setMinimumWidth(100); r.addWidget(a); r.addWidget(self.label(desc),1); c.addLayout(r)
        v.addWidget(card)
        for key,title,desc in [('apps',T('App icons','Uygulama simgeleri'),T('Dolphin, Konsole, System Settings and task motion','Dolphin, Konsole, Sistem Ayarları ve uygulama hareketleri')),('tray',T('System tray','Sistem tepsisi'),T('Wi-Fi, sound, Bluetooth and clipboard history','Wi-Fi, ses, Bluetooth ve pano geçmişi')),('appearance',T('Colors & clock','Renkler ve saat'),T('Five folder palettes, Google Sans and clock animation','Beş klasör paleti, Google Sans ve saat animasyonu'))]:
            f,c=self.frame(); r=QHBoxLayout(); col=QVBoxLayout(); col.addWidget(self.label(title,13,True)); col.addWidget(self.label(desc,small=True)); r.addLayout(col,1)
            b=QPushButton(T('Open','Aç')); b.clicked.connect(lambda _,k=key:self.navigate(k)); r.addWidget(b); c.addLayout(r); v.addWidget(f)
        r=QHBoxLayout(); self.selectAll=QPushButton(T('Select all available','Uygun olanların tümünü seç')); self.selectAll.clicked.connect(lambda:self.set_all(True)); r.addWidget(self.selectAll)
        self.clearAll=QPushButton(T('Clear selection','Seçimi temizle')); self.clearAll.clicked.connect(lambda:self.set_all(False)); r.addWidget(self.clearAll); r.addStretch(); v.addLayout(r)
        v.addWidget(self.label(T('Selections only stage changes. Existing animations remain unchanged until Apply.','İşaretlemek veya işareti kaldırmak yalnızca bir seçimdir. Uygula demeden panel değişmez.'),small=True)); v.addStretch()

    def add_feature(self,v,key):
        T=self.T; en,tr,desc_en,desc_tr=ui_model.FEATURES[key]
        f,c=self.frame('featureCard'); row=QHBoxLayout(); row.setSpacing(13)
        preview=MotionPreview(key); preview.setAccessibleName(T(en,tr)+' '+T('preview','önizlemesi')); row.addWidget(preview,0,Qt.AlignmentFlag.AlignVCenter)
        details=QVBoxLayout(); details.setSpacing(4); details.addWidget(self.label(T(en,tr),13,True)); details.addWidget(self.label(T(desc_en,desc_tr)))
        if key in ('wifi','sound'):
            control=QHBoxLayout(); control.setSpacing(8)
            control.addWidget(self.label(T('Demo','Demo'),small=True)); slider=QSlider(Qt.Orientation.Horizontal); slider.setRange(0,100); slider.setValue(75 if key=='wifi' else 65); slider.setAccessibleName(T('Demo signal strength','Örnek sinyal gücü') if key=='wifi' else T('Demo volume','Örnek ses seviyesi'))
            amount=self.label(str(slider.value())+'%',small=True); amount.setMinimumWidth(38); control.addWidget(slider,1); control.addWidget(amount)
            slider.valueChanged.connect(preview.set_value); slider.valueChanged.connect(lambda value,l=amount:l.setText(f'{value}%')); details.addLayout(control)
        row.addLayout(details,1)
        right=QVBoxLayout(); right.setSpacing(6); status=self.label('',small=True); status.setAlignment(Qt.AlignmentFlag.AlignRight|Qt.AlignmentFlag.AlignVCenter); right.addWidget(status)
        check=QCheckBox(T('Enable','Etkinleştir')); check.setAccessibleName(T(en,tr)+' – '+T('enable animation','animasyonu etkinleştir')); check.toggled.connect(self.selection_changed); right.addWidget(check,0,Qt.AlignmentFlag.AlignRight)
        demo=None
        if key not in ('wifi','sound'):
            demo=QPushButton(T('Try animation','Animasyonu dene') if key!='clock' else T('Next minute','Dakikayı değiştir')); demo.setToolTip(T('Preview only; does not change the actual panel','Yalnızca önizleme; gerçek paneli değiştirmez')); demo.clicked.connect(preview.play); right.addWidget(demo)
        right.addStretch(1); rw=QWidget(); rw.setLayout(right); rw.setMinimumWidth(147); rw.setMaximumWidth(172); row.addWidget(rw)
        c.addLayout(row); v.addWidget(f); self.checks[key]=check; self.rows[key]={'status':status,'preview':preview,'demo':demo}

    def build_apps(self):
        T=self.T; v=self.page(T('Application icons','Uygulama simgeleri'),T('Animations for your existing task manager. No extra dock or launcher.','Mevcut görev yöneticisindeki simgeler. Yeni dock veya başlatıcı eklenmez.'))
        for key in ui_model.GROUPS['apps']: self.add_feature(v,key)
        f,c=self.frame(); c.addWidget(self.label(T('System Settings placement','Sistem Ayarları konumu'),13,True))
        self.pin=QCheckBox(T('Pin System Settings automatically','Sistem Ayarları simgesini otomatik sabitle')); c.addWidget(self.pin)
        c.addWidget(self.label(T('Optional layout change. With legacy migration, this can also remove the old separate settings widget from the panel.','İsteğe bağlı panel değişikliği. Eski betikten geçiş de seçilirse ayrı Sistem Ayarları aracı panelden kaldırılabilir.'),small=True)); v.addWidget(f); v.addStretch()

    def build_tray(self):
        T=self.T; v=self.page(T('System tray','Sistem tepsisi'),T('These controls demonstrate the animations only. Your actual volume, connections and clipboard are not changed.','Buradaki deneme kontrolleri yalnızca animasyonu gösterir. Gerçek sesin, bağlantıların veya pano içeriğin değişmez.'))
        for key in ui_model.GROUPS['tray']: self.add_feature(v,key)
        f,c=self.frame(); c.addWidget(self.label(T('Tray layout (optional)','Tepsi yerleşimi (isteğe bağlı)'),13,True))
        self.arrangeTray=QCheckBox(T('Try the preferred tray layout','Tercih edilen tepsi düzenini dene')); c.addWidget(self.arrangeTray)
        c.addWidget(self.label(T('Wi-Fi → Volume → Bluetooth → Clipboard → other apps','Wi-Fi → Ses → Bluetooth → Pano → diğer uygulamalar'),bold=True))
        c.addWidget(self.label(T('Experimental ordering request. Icon sizes are never changed by this option. Plasma determines final order.','Deneysel sıralama isteği. Bu seçenek simge boyutlarını değiştirmez. Son sırayı Plasma belirler.'),small=True)); v.addWidget(f)
        f,c=self.frame(); c.addWidget(self.label(T('Tray icon size','Tepsi simge boyutu'),13,True)); c.addWidget(self.label(T('Restore KDE normal size if an earlier version enlarged every tray icon. Keeps all animations, layout and visibility.','Önceki sürüm tepsi simgelerini büyüttüyse KDE normal boyutuna dön. Animasyonlar, sıralama ve görünürlük korunur.'),small=True)); self.normalSize=QPushButton(T('Restore normal tray size','Normal simge boyutuna dön')); self.normalSize.clicked.connect(self.normalize_tray); c.addWidget(self.normalSize); v.addWidget(f); v.addStretch()

    def build_appearance(self):
        T=self.T; v=self.page(T('Colors and clock','Renkler ve saat'),T('Choose a folder palette. Other active icons continue to follow the KDE accent color.','Klasörün rengini seç. Diğer aktif simgeler KDE vurgu rengini takip etmeye devam eder.'))
        f,c=self.frame(); c.addWidget(self.label(T('Dolphin folder color','Dolphin klasör rengi'),14,True)); row=QHBoxLayout(); self.colorPreview=MotionPreview('folder'); row.addWidget(self.colorPreview)
        cv=QVBoxLayout(); self.paletteBox=QComboBox(); self.paletteBox.setAccessibleName(T('Folder palette','Klasör renk paleti'))
        palette_names={'auto':T('Automatic — follow accent color','Otomatik — vurgu rengini takip et'),'teal':T('Turquoise','Turkuaz'),'nord':'Nord Blue','green':'Sage Green','blue':'Ocean Blue','grey':'Soft Grey'}
        for key,hexcolor in patches.PALETTES.items():
            if hexcolor:
                px=QPixmap(20,20); px.fill(QColor(hexcolor)); self.paletteBox.addItem(QIcon(px),palette_names[key]+'  '+hexcolor,key)
            else:self.paletteBox.addItem(palette_names[key],key)
        self.paletteBox.currentIndexChanged.connect(self.palette_changed); cv.addWidget(self.paletteBox)
        cv.addWidget(self.label(T('Automatic mode picks one of the five palettes; manual mode keeps your chosen color.','Otomatik mod beş paletten uygun olanı seçer; manuel mod seçtiğin rengi sabit tutar.'),small=True)); row.addLayout(cv,1); c.addLayout(row)
        r=QHBoxLayout(); b=QPushButton(T('Try folder animation','Klasör animasyonunu dene')); b.clicked.connect(self.colorPreview.play); r.addWidget(b); r.addStretch()
        self.saveColor=QPushButton(T('Save color only','Yalnızca rengi kaydet')); self.saveColor.clicked.connect(self.save_palette); r.addWidget(self.saveColor); c.addLayout(r); v.addWidget(f)
        self.add_feature(v,'clock')
        f,c=self.frame(); c.addWidget(self.label(T('Clock typography','Saat yazı tipi'),13,True)); self.google=QCheckBox(T('Use Google Sans Regular · 11 pt','Google Sans Regular · 11 pt kullan')); c.addWidget(self.google)
        self.fontStatus=self.label('',small=True); c.addWidget(self.fontStatus); c.addWidget(self.label(T('If not installed, your current font remains. Date, time format and orientation are preserved. Rolling digits require a supported horizontal time format.','Kurulu değilse mevcut font korunur. Tarih, saat biçimi ve yön korunur. Kayan rakamlar desteklenen yatay saat biçiminde çalışır.'),small=True)); v.addWidget(f); v.addStretch()

    def build_backup(self):
        T=self.T; v=self.page(T('Backups and help','Yedekleme ve yardım'),T('Changes are backed up automatically. Restore before updating Plasma.','Her işlem otomatik yedeklenir. Plasma sürümünü yükseltmeden önce orijinalleri geri yükle.'))
        f,c=self.frame(); c.addWidget(self.label(T('Earlier terminal installation','Önceki terminal kurulumu'),14,True)); self.legacyStatus=self.label(''); c.addWidget(self.legacyStatus)
        self.migrate=QCheckBox(T('Migrate detected legacy scripts using original backups','Eski betikleri orijinal yedeklerden bu uygulamaya taşı')); self.migrate.setToolTip(T('Requires the original KDE backup files.','Orijinal KDE yedek dosyaları gerekir.')); c.addWidget(self.migrate)
        c.addWidget(self.label(T('Keep your old KDE-Dock and DynamicTray backup directories. If a clean baseline is missing, migration stops.','Eski KDE-Dock ve DynamicTray yedek klasörlerini silme. Temiz dosya bulunamazsa geçiş durdurulur.'),small=True)); v.addWidget(f)
        f,c=self.frame(); c.addWidget(self.label(T('Recovery options','Geri alma seçenekleri'),14,True))
        actions=[('undoButton',T('Undo last operation','Son işlemi geri al'),T('Return to the files saved immediately before the last successful operation.','Son başarılı işlemden hemen önceki duruma dön.'),self.undo),('restoreButton',T('Restore original icons','Orijinal simgeleri geri yükle'),T('Disable all managed animations; keep the current panel layout and pinned applications.','Uygulamanın yönettiği animasyonları kaldır; mevcut panel yerleşimini ve sabitlenen uygulamaları koru.'),self.restore),('recoverButton',T('Recover interrupted operation','Yarım kalan işlemi kurtar'),T('Use the saved transaction if installation was interrupted.','Kurulum yarıda kaldıysa kaydedilen işlem yedeğini kullan.'),self.recover)]
        for attr,title,desc,fn in actions:
            row=QHBoxLayout(); col=QVBoxLayout(); col.addWidget(self.label(title,bold=True)); col.addWidget(self.label(desc,small=True)); row.addLayout(col,1); b=QPushButton(T('Open','Aç')); b.setAccessibleName(title); b.clicked.connect(fn); row.addWidget(b); setattr(self,attr,b); c.addLayout(row)
        self.backupPath=self.label('',small=True); c.addWidget(self.backupPath); self.openBackup=QPushButton(T('Open backup folder','Yedek klasörünü aç')); self.openBackup.clicked.connect(self.open_backups); c.addWidget(self.openBackup); v.addWidget(f)
        f,c=self.frame(); c.addWidget(self.label(T('Compatibility and diagnostics','Uyumluluk ve teknik bilgiler'),13,True)); c.addWidget(self.label(T('Experimental release for Plasma 6.3.6. System QML edits can affect other users on the same computer. Source changes and backup checks are verified before installation; live visual behavior still needs testing.','Plasma 6.3.6 için deneysel sürüm. Sistem QML değişiklikleri aynı bilgisayardaki diğer kullanıcıları da etkileyebilir. Dosya ve yedek kontrolleri yapılır; görsel davranışın gerçek KDE oturumunda denenmesi gerekir.'),small=True)); b=QPushButton(T('Show technical information','Teknik bilgileri göster')); b.clicked.connect(self.diagnostics); c.addWidget(b); v.addWidget(f); v.addStretch()

    def selected(self):
        return {k for k,c in self.checks.items() if self.info.get('available',{}).get(k) and c.isChecked()}

    def set_all(self,value):
        for k,c in self.checks.items(): c.setChecked(bool(value and c.isEnabled()))

    def palette_changed(self,*_):
        if hasattr(self,'paletteBox') and self.paletteBox.currentData():
            key=self.paletteBox.currentData(); self.colorPreview.set_palette(key); self.rows['folder']['preview'].set_palette(key)

    def selection_changed(self,*_):
        if self._refreshing:return
        T=self.T; selected=self.selected(); installed=set(self.info.get('features',[])); added,removed,_=ui_model.changes(self.info,selected)
        labels={'unavailable':T('Unavailable','Bileşen yok'),'installed':T('Installed','Kurulu'),'remove':T('Will be removed','Kaldırılacak'),'selected':T('Will be enabled','Kurulacak'),'off':T('Not installed','Kapalı'),'legacy_selected':T('Legacy · selected','Eski betik · seçili'),'legacy':T('Legacy detected','Eski betik var')}
        if self.info.get('live'):
            labels.update(installed=T('Enabled','Etkin'),remove=T('Will be disabled','Devre dışı kalacak'),selected=T('Will be enabled','Etkinleştirilecek'),off=T('Disabled','Kapalı'))
        for key,data in self.rows.items():
            state=ui_model.feature_status(key,self.info,selected); data['status'].setText(labels[state]); data['status'].setToolTip(T('Installed status is based on the managed files, not the preview.','Kurulu bilgisi önizlemeye değil, yönetilen dosyalara dayanır.'))
        self.stats['available'].setText(str(sum(bool(x) for x in self.info.get('available',{}).values()))); self.stats['installed'].setText(str(len(installed))); self.stats['selected'].setText(str(len(selected)))
        self.footerText.setText(T(f'{len(selected)} selected · {len(added)} to enable · {len(removed)} to disable',f'{len(selected)} seçili · {len(added)} etkinleşecek · {len(removed)} kapanacak'))
        for group,keys in ui_model.GROUPS.items():
            b=self.nav_buttons[group]; title={'apps':T('App icons','Uygulama simgeleri'),'tray':T('System tray','Sistem tepsisi'),'appearance':T('Colors & clock','Renkler ve saat')}[group]; b.setText(f'{title}  {len(selected.intersection(keys))}')
        busy=self.process is not None; info=self.info
        safe=not busy and not any(info.get(k) for k in ('drift','pending','error')) and info.get('version')==SUPPORTED
        # Reapply is always available for existing managed selections, e.g. after a manager upgrade.
        self.applyButton.setEnabled(bool(safe and (selected or installed))); self.reviewButton.setEnabled(bool(not busy and not info.get('pending') and (selected or installed)))
        self.pin.setEnabled(not busy and 'settings' in selected)
        self.google.setEnabled(not busy and 'clock' in selected and bool(info.get('google_available')))

    def refresh(self,reset=False):
        T=self.T; self._refreshing=True; info=self.engine.status(); self.info=info; busy=self.process is not None
        defaults=ui_model.initial_selection(info)
        for key,c in self.checks.items():
            available=bool(info.get('available',{}).get(key)); c.setEnabled(available and not busy)
            if reset:c.setChecked(key in defaults)
            elif not available:c.setChecked(False)
        if reset:
            self.paletteBox.setCurrentIndex(max(0,self.paletteBox.findData(info.get('palette','auto')))); self.google.setChecked(info.get('google',False) if info.get('managed') or info.get('features') else bool(info.get('google_available'))); self.migrate.setChecked(bool(info.get('legacy')))
            if not info.get('legacy'):self.migrate.setChecked(False)
            if not info.get('managed') and not info.get('features') and info.get('legacy'):self.pin.setChecked(bool(info.get('available',{}).get('settings')))
        self.palette_changed()
        version=str(info.get('version','?')); self.sidebarSystem.setText('Plasma '+version+'\n'+str(info.get('session','unknown'))+' · '+T('Experimental','Deneysel'))
        if busy:title,detail=T('Operation running','İşlem devam ediyor'),T('Please respond to the graphical authorization dialog if shown. The result will appear here.','Grafiksel izin penceresi açılırsa onayla. İşlem sonucu burada görünecek.')
        elif info.get('pending'):title,detail=T('Recovery needed','Kurtarma gerekli'),T('Go to Backup & help to recover the interrupted operation before applying more changes.','Yeni işlem yapmadan önce Yedekleme ve yardım bölümünden yarım kalan işlemi kurtar.')
        elif info.get('drift'):title,detail=T('System files changed','Sistem dosyaları değişmiş'),T('Applying is blocked to protect external edits or a newer KDE version. See technical information.','KDE güncellemesini veya dış değişiklikleri korumak için uygulama engellendi. Teknik bilgileri incele.')
        elif info.get('error'):title,detail=T('Status could not be read','Durum okunamadı'),str(info['error'])
        elif version!=SUPPORTED:title,detail=T('Preview mode · incompatible Plasma','Önizleme modu · uyumsuz Plasma'),T(f'Detected {version}. Installation requires exactly {SUPPORTED}. You can still try the demos.',f'Algılanan sürüm: {version}. Kurulum için {SUPPORTED} gerekir. Önizlemeleri deneyebilirsin.')
        elif info.get('legacy'):title,detail=T('Earlier animations detected','Önceki animasyonlar algılandı'),T('Legacy migration is available under Backup & help. Keep the original backups; review before applying.','Eski betiklerden geçiş Yedekleme ve yardım bölümünde hazır. Orijinal yedekleri sakla; uygulamadan önce incele.')
        elif not info.get('managed'):title,detail=T('Ready to personalize','Özelleştirmeye hazır'),T('Available animations are selected as a starting point. Nothing has been installed yet.','Uygun animasyonlar başlangıç için seçili. Henüz hiçbir animasyon kurulmadı.')
        else:title,detail=T('Ready','Hazır'),T('Select, preview, or reapply animations. Backups are retained.','Animasyonları seç, dene veya güncellemek için yeniden uygula. Yedekler korunur.')
        self.bannerTitle.setText(title); self.bannerText.setText(detail)
        self.fontStatus.setText(T('Google Sans Regular is available.','Google Sans Regular kurulu.') if info.get('google_available') else T('Google Sans not found — current font will be kept.','Google Sans bulunamadı — mevcut font korunacak.'))
        self.legacyStatus.setText(T('Earlier manual QML changes detected.','Önceki manuel QML değişiklikleri algılandı.') if info.get('legacy') else T('No known legacy patches detected.','Bilinen eski betik değişikliği algılanmadı.'))
        self.backupPath.setText(T('Backups: ','Yedekler: ')+str(self.engine.state))
        self.migrate.setEnabled(bool(info.get('legacy')) and not busy); self.arrangeTray.setEnabled(not busy); self.normalSize.setEnabled(not busy and version==SUPPORTED and not any(info.get(k) for k in ('pending','drift','error'))); self.paletteBox.setEnabled(not busy); self.saveColor.setEnabled(not busy and version==SUPPORTED)
        self.selectAll.setEnabled(not busy); self.clearAll.setEnabled(not busy); self.refreshButton.setEnabled(not busy)
        self.restoreButton.setEnabled(not busy and bool(info.get('prepared',info.get('features'))) and not any(info.get(k) for k in ('drift','pending','error')))
        self.undoButton.setEnabled(not busy and bool(info.get('undo_available')) and not any(info.get(k) for k in ('drift','pending','error')))
        self.recoverButton.setEnabled(not busy and bool(info.get('pending'))); self.openBackup.setEnabled(self.engine.state.is_dir())
        self._refreshing=False; self.selection_changed()

    def save_palette(self):
        try:
            self.engine.set_palette(self.paletteBox.currentData()); self.info['palette']=self.paletteBox.currentData()
            self.bannerTitle.setText(self.T('Color saved','Renk kaydedildi')); self.bannerText.setText(self.T('An installed Pars Motion folder updates within a few seconds. Otherwise apply the folder animation first.','Pars Motion klasör animasyonu kuruluysa birkaç saniye içinde renk değişir. Kurulu değilse önce animasyonu uygula.'))
        except (MotionError,OSError) as e:self.error(e)

    def args(self):
        opts=['--live','--features',','.join(sorted(self.selected()))]
        if not self.google.isChecked():opts+=['--no-google']
        if self.migrate.isChecked() and self.info.get('legacy'):opts+=['--migrate-legacy']
        if self.pin.isChecked() and 'settings' in self.selected():opts+=['--pin-settings']
        if self.arrangeTray.isChecked():opts+=['--arrange-tray']
        return opts

    def plan_details(self):
        sel=self.selected(); migrate=self.migrate.isChecked() and bool(self.info.get('legacy'))
        plan=self.engine.live_plan(sel,google=self.google.isChecked(),migrate=migrate)
        notes=plan.notes.copy(); layout=False
        pin=self.pin.isChecked() and 'settings' in sel; tray=self.arrangeTray.isChecked()
        if pin or tray:
            before,after,layout_notes=self.engine.panel_plan(migrate,pin=pin,arrange_tray=tray); layout=before!=after; notes+=layout_notes
        T=self.T; added,removed,retained=ui_model.changes(self.info,sel)
        def names(keys):return ', '.join(T(*ui_model.FEATURES[k][:2]) for k in patches.FEATURES if k in keys) or '—'
        summary='\n'.join([T('Enable: ','Etkinleştirilecek: ')+names(added),T('Disable: ','Devre dışı kalacak: ')+names(removed),T('Keep / update: ','Korunacak / güncellenecek: ')+names(retained),T('QML file changes: ','Değişecek QML dosyası: ')+str(len(plan.changed)),T('Panel layout change: ','Panel yerleşimi değişikliği: ')+(T('Yes','Evet') if layout else T('No','Hayır'))])
        privileged=any(k.startswith('system/') for k in plan.changed)
        self._review_needs_confirmation=bool(plan.changed or layout)
        summary+='\n'+T('Administrator authorization: ','Yönetici izni: ')+(T('May be requested','Gerekebilir') if privileged else T('Not needed','Gerekmiyor'))
        summary+='\n'+T('Plasma restart: ','Plasma yeniden başlatma: ')+(T('Yes','Evet') if self._review_needs_confirmation else T('No','Hayır'))
        details='\n'.join(notes+['']+[(('DELETE ' if val is None else 'CREATE ' if plan.before[k] is None else 'MODIFY ')+k) for k,val in sorted(plan.changed.items())])
        return summary,details

    def review(self):
        try:
            summary,details=self.plan_details(); self.dialog_text(self.T('Review changes','Değişiklikleri incele'),self.T('Nothing has been changed yet.','Henüz hiçbir dosya değiştirilmedi.')+'\n\n'+summary,details)
        except (MotionError,OSError,ValueError) as e:self.error(e)

    def dialog_text(self,title,summary,details):
        d=QDialog(self); d.setWindowTitle(title); d.resize(690,480); v=QVBoxLayout(d); v.addWidget(self.label(summary)); edit=QPlainTextEdit(details); edit.setReadOnly(True); v.addWidget(edit,1); buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Close); buttons.rejected.connect(d.reject); v.addWidget(buttons); d.exec()

    def ask(self,title,text,details=None):
        box=QMessageBox(QMessageBox.Icon.Question,title,text,parent=self); box.setTextFormat(Qt.TextFormat.PlainText); box.setStandardButtons(QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No); box.setDefaultButton(QMessageBox.StandardButton.No)
        box.button(QMessageBox.StandardButton.Yes).setText(self.T('Continue','Devam et')); box.button(QMessageBox.StandardButton.No).setText(self.T('Cancel','Vazgeç'))
        if details:box.setDetailedText(details)
        return box.exec()==QMessageBox.StandardButton.Yes

    def apply(self):
        T=self.T
        try:summary,details=self.plan_details()
        except (MotionError,OSError,ValueError) as e:self.error(e);return
        if self._review_needs_confirmation and not self.ask(T('Apply animations?','Animasyonlar uygulansın mı?'),summary+'\n\n'+T('The first application prepares available native animation modules together. Only system-file changes require graphical administrator authorization; routine toggles and colors use your own settings without restarting Plasma.','İlk uygulamada uygun KDE animasyon modülleri birlikte hazırlanır. Yalnızca sistem dosyası değişikliği grafiksel yönetici izni gerektirir; normal aç/kapat ve renk seçimleri Plasma yeniden başlatılmadan uygulanır.'),details):return
        try:self.engine.set_palette(self.paletteBox.currentData())
        except (MotionError,OSError) as e:self.error(e);return
        self.launch(['apply',*self.args(),'--yes'])

    def normalize_tray(self):
        T=self.T
        if self.ask(T('Restore normal tray sizing?','Normal tepsi boyutuna dönülsün mü?'),T('Only full-height tray scaling will be disabled. Animations, panel layout and pinned apps stay in place. Plasma restarts; no administrator password is needed.','Yalnızca tepsi simgelerinin panel yüksekliğine göre büyütülmesi kapatılacak. Animasyonlar, panel düzeni ve sabit uygulamalar korunur. Plasma yeniden başlar; yönetici parolası gerekmez.')):
            self.launch(['normal-tray-size','--yes'])

    def restore(self):
        T=self.T
        if self.ask(T('Restore original icons?','Orijinal simgeler geri yüklensin mi?'),T('All managed animations will be removed. Your current panel layout and pinned apps remain. Plasma restarts.','Yönetilen tüm animasyonlar kaldırılacak. Mevcut panel düzenin ve sabitlenen uygulamalar korunacak. Plasma yeniden başlatılacak.')): self.launch(['restore','--yes'])

    def undo(self):
        T=self.T; args=['undo','--yes']
        text=T('Restore the state before the last successful operation?','Son başarılı işlemden önceki durum geri yüklensin mi?')
        if self.info.get('last_panel_changed'):
            text+='\n\n'+T('This also restores the saved panel layout and can discard later panel edits.','Bu işlem kaydedilen panel yerleşimini de geri yükler; daha sonra yaptığın panel değişiklikleri kaybolabilir.'); args+=['--restore-panel']
        if self.ask(T('Undo last operation','Son işlemi geri al'),text):self.launch(args)

    def recover(self):
        T=self.T
        if self.ask(T('Recover installation','Kurulumu kurtar'),T('Restore the saved pre-operation files, including the saved panel layout if needed?','İşlem öncesi dosyalar, gerekiyorsa kaydedilen panel yerleşimiyle birlikte geri yüklensin mi?')):self.launch(['recover','--restore-panel','--yes'])

    def open_backups(self):
        if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.engine.state))):self.error(self.T('Could not open the backup folder.','Yedek klasörü açılamadı.'))

    def diagnostics(self):self.dialog_text(self.T('Technical information','Teknik bilgiler'),self.T('Local status, compatibility and file checks.','Yerel durum, uyumluluk ve dosya kontrolleri.'),json.dumps(self.engine.status(),ensure_ascii=False,indent=2)+'\n\n'+self.last_log)

    def error(self,e):
        T=self.T; raw=str(e); lower=raw.lower()
        explanations=[('earlier hand-installed',T('Enable legacy migration under Backup & help.','Yedekleme ve yardım bölümünden eski betiklerden geçişi etkinleştir.')),('no original legacy backup',T('The original backup files are required. No installation was performed.','Orijinal yedek dosyaları gerekli. Kurulum yapılmadı.')),('outside pars motion',T('A file was changed outside the manager. No overwrite was attempted.','Bir dosya uygulama dışında değişmiş. Üzerine yazılmadı.')),('one identifiable',T('Disable automatic layout changes; your layout has multiple or unknown targets.','Otomatik panel düzenini kapat. Panelinde birden fazla veya tanımlanamayan hedef var.')),('source anchor',T('This KDE component has an incompatible source layout.','Bu KDE bileşeninin dosya yapısı uyumlu değil.')),('interrupted transaction',T('Open Backup & help and recover the interrupted operation.','Yedekleme ve yardım bölümünden yarım kalan işlemi kurtar.'))]
        message=next((v for k,v in explanations if k in lower),T('The operation could not be completed. See the technical detail.','İşlem tamamlanamadı. Teknik ayrıntıyı incele.'))
        box=QMessageBox(QMessageBox.Icon.Warning,'Pars Motion',message,parent=self); box.setTextFormat(Qt.TextFormat.PlainText); box.setDetailedText(raw); box.exec()

    def launch(self,argv):
        if self.process is not None:return
        self.result_dir=tempfile.TemporaryDirectory(prefix='pars-motion-result-')
        result=Path(self.result_dir.name)/'result.json'
        log=Path(self.result_dir.name)/'operation.log'
        env=os.environ.copy(); env['PARS_MOTION_GUI_AUTH']='1'; env['PARS_MOTION_LANG']='tr' if self.turkish else 'en'
        helper=Path(__file__).resolve().parent/'askpass'
        env['SUDO_ASKPASS']=str(helper)
        try:
            with log.open('wb') as output:
                self.process=subprocess.Popen([sys.executable,'-m','pars_motion.gui_runner',str(result),*argv],cwd=str(Path(__file__).parent.parent),env=env,stdin=subprocess.DEVNULL,stdout=output,stderr=subprocess.STDOUT,start_new_session=True)
            self.timer.start(); self.refresh(False)
        except OSError as e:
            self.result_dir.cleanup(); self.result_dir=None; self.process=None; self.error(e)

    def poll_process(self):
        if self.process is None or self.process.poll() is None:return
        path=Path(self.result_dir.name)/'result.json';code=None
        try:code=json.loads(path.read_text()).get('exit_code')
        except (ValueError,OSError):pass
        self.last_log=(Path(self.result_dir.name)/'operation.log').read_text(errors='replace')
        self.process=None; self.timer.stop(); self.result_dir.cleanup(); self.result_dir=None; self.refresh(code==0)
        T=self.T
        if code==0:
            self.bannerTitle.setText(T('Operation completed','İşlem tamamlandı')); self.bannerText.setText(T('Settings saved. Changes to prepared animations appear within a few seconds.','Ayarlar kaydedildi. Hazırlanmış animasyonlardaki değişiklikler birkaç saniye içinde görünür.'))
            self.pin.setChecked(False); self.arrangeTray.setChecked(False)
        else:
            self.bannerTitle.setText(T('Operation failed or cancelled','İşlem başarısız veya iptal edildi')); self.bannerText.setText(T('See technical details under Backup & help.','Yedekleme ve yardım bölümünden teknik ayrıntıları incele.'))
            self.error(self.last_log or 'No operation result received.')

    def closeEvent(self,event):
        if self.process is not None:
            QMessageBox.information(self,'Pars Motion',self.T('An operation is still running. Complete or cancel the authorization dialog first.','İşlem sürüyor. Önce varsa izin penceresini tamamla veya iptal et.')); event.ignore()
        else:event.accept()


def main(language=None):
    app=QApplication([sys.argv[0]]); app.setApplicationName('Pars Motion'); app.setOrganizationName('Pars Motion')
    window=Window(language); window.show(); return app.exec()
