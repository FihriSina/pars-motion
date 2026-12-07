"""Local visual GRUB gallery. Selection is a draft, preview never writes."""
from PyQt6.QtCore import QEvent, QSize, Qt
from PyQt6.QtGui import QIcon, QImageReader, QPixmap
from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QGridLayout, QToolButton,
                             QDialog, QDialogButtonBox, QLabel, QSizePolicy)
from .grub_native import BASE, MODES, profiles


def preview_file(slug, mode):
    if slug not in profiles() or mode not in MODES:
        raise ValueError('Unknown GRUB preview')
    return BASE/'gallery'/f'{slug}-{mode}.png'


class FitImage(QLabel):
    def __init__(self, pixmap, parent=None):
        super().__init__(parent)
        self.original=pixmap
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setSizePolicy(QSizePolicy.Policy.Ignored,QSizePolicy.Policy.Ignored)
        self.setMinimumSize(80,60)
    def resizeEvent(self,event):
        super().resizeEvent(event)
        self.setPixmap(self.original.scaled(self.size(),Qt.AspectRatioMode.KeepAspectRatio,
                                             Qt.TransformationMode.SmoothTransformation))


class GrubGallery(QWidget):
    """Twelve visual cards, independent preview and explicit draft selection."""
    def __init__(self,window,viewport):
        super().__init__(window)
        self.viewport=viewport;self.cards=[];self.columns=0
        self.w=window; self.loaded_mode=None; self.tiles={};self.previews={}
        self.catalog=profiles();self.selected_badges={}
        layout=QVBoxLayout(self);layout.setContentsMargins(0,0,0,0);layout.setSpacing(8)
        layout.addWidget(window.label(window.t('grub_gallery_hint'),small=True))
        self.grid=QGridLayout();self.grid.setContentsMargins(0,0,0,0);self.grid.setSpacing(10);layout.addLayout(self.grid)
        for idx,(slug,profile) in enumerate(self.catalog.items()):
            card,col=window.card();col.setContentsMargins(8,8,8,8)
            tile=QToolButton();tile.setText(profile['name']);tile.setObjectName('grubTile');tile.setAccessibleName(profile['name']);tile.setCheckable(True)
            tile.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon);tile.setIconSize(QSize(224,126));tile.setSizePolicy(QSizePolicy.Policy.Expanding,QSizePolicy.Policy.Preferred);tile.setToolTip(window.t('grub_gallery_tile_help'))
            tile.setCursor(Qt.CursorShape.PointingHandCursor);tile.clicked.connect(lambda _checked=False,s=slug:self.choose(s));col.addWidget(tile)
            selected=window.label(window.t('grub_selected_badge'),small=True,bold=True)
            selected.setAlignment(Qt.AlignmentFlag.AlignCenter)
            selected.setProperty('active',True)
            selected.hide();col.addWidget(selected)
            b=window.button('grub_card_preview',lambda _checked=False,s=slug:self.preview(s),icon='document-preview');b.setAccessibleName(window.t('grub_card_preview')+' — '+profile['name']);b.setToolTip(window.t('grub_card_preview_help'));col.addWidget(b)
            self.tiles[slug]=tile;self.previews[slug]=b;self.selected_badges[slug]=selected;self.cards.append(card)
        self.viewport.installEventFilter(self)
        self.reflow()
    def eventFilter(self,watched,event):
        if watched is self.viewport and event.type()==QEvent.Type.Resize:self.reflow()
        return super().eventFilter(watched,event)
    def reflow(self):
        columns=2 if self.viewport.width()>=600 else 1
        if columns==self.columns:return
        self.columns=columns
        for card in self.cards:self.grid.removeWidget(card)
        for idx,card in enumerate(self.cards):self.grid.addWidget(card,idx//columns,idx%columns)
        self.grid.setColumnStretch(0,1);self.grid.setColumnStretch(1,1 if columns==2 else 0)
    def choose(self,slug):
        index=self.w.grubThemeBox.findData(slug)
        if index>=0:self.w.grubThemeBox.setCurrentIndex(index)
        # Clicking the current tile must not uncheck the current draft.
        self.sync()
    def sync(self,load=True):
        mode=self.w.grubModeBox.currentData();slug=self.w.grubThemeBox.currentData()
        for name,tile in self.tiles.items():
            selected=(name==slug)
            tile.setChecked(selected)
            self.selected_badges[name].setVisible(selected)
        if not load or self.loaded_mode==mode:return
        if mode not in MODES:return
        for name,tile in self.tiles.items():
            reader=QImageReader(str(BASE/'gallery'/f'{name}-{mode}.png'));size=reader.size()
            if size.isValid():
                size.scale(QSize(448,336),Qt.AspectRatioMode.KeepAspectRatio);reader.setScaledSize(size)
            image=reader.read()
            tile.setIcon(QIcon(QPixmap.fromImage(image)) if not image.isNull() else QIcon())
            self.previews[name].setEnabled(not image.isNull())
        self.loaded_mode=mode
    def stop(self):
        if self.loaded_mode is None:return
        for tile in self.tiles.values():tile.setIcon(QIcon())
        self.loaded_mode=None
    def preview(self,slug):
        mode=self.w.grubModeBox.currentData()
        pixmap=QPixmap(str(preview_file(slug,mode)))
        if pixmap.isNull():self.w.error(self.w.t('grub_preview_error'));return
        dialog=QDialog(self);dialog.setWindowTitle(self.catalog[slug]['name']+' — '+self.w.t('grub_card_preview'))
        dialog.setWindowFlag(Qt.WindowType.WindowMaximizeButtonHint,True)
        layout=QVBoxLayout(dialog);layout.addWidget(self.w.label(self.w.t('grub_gallery_hint'),small=True))
        layout.addWidget(FitImage(pixmap,dialog),1)
        buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Close);buttons.rejected.connect(dialog.reject);layout.addWidget(buttons)
        geometry=self.w.screen().availableGeometry();dialog.resize(min(960,geometry.width()-40),min(680,geometry.height()-60))
        dialog.exec()
