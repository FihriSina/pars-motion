"""Small, independently animated artwork previews; never modify the desktop."""
from __future__ import annotations
import math
from pathlib import Path
from PyQt6.QtCore import Qt, QRectF, QPointF, QVariantAnimation, QEasingCurve
from PyQt6.QtGui import QColor, QPainter, QPainterPath, QPen, QBrush, QLinearGradient, QFont, QPalette, QPixmap
from PyQt6.QtWidgets import QWidget
from . import patches


class MotionPreview(QWidget):
    def __init__(self, key, parent=None):
        super().__init__(parent)
        self.key=key; self.phase=0.; self.copy_phase=0.; self.wifi=75.; self.volume=65.; self.folder_palette='auto'
        self.gear_style='classic'; self.gear_pixmap=None
        self.setFixedSize(86,74)
        self.setAccessibleName('Animation preview: '+key)
        self.animation=QVariantAnimation(self)
        self.animation.setDuration(480)
        self.animation.setEasingCurve(QEasingCurve.Type.InOutCubic)
        self.animation.valueChanged.connect(self._advance)
        self.level_animation=QVariantAnimation(self)
        self.level_animation.setDuration(320)
        self.level_animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.level_animation.valueChanged.connect(self._level)
        self.minute=35; self.previous_minute=34; self.clock_rolling=False

    def _advance(self, value):
        self.phase=float(value); self.copy_phase=self.phase; self.update()

    def _level(self, value):
        if self.key=='wifi': self.wifi=float(value)
        else: self.volume=float(value)
        self.update()

    def set_value(self, value):
        self.level_animation.stop()
        self.level_animation.setStartValue(self.wifi if self.key=='wifi' else self.volume)
        self.level_animation.setEndValue(float(value))
        self.level_animation.start()

    def play(self):
        self.animation.stop()
        if self.key=='clock':
            self.previous_minute=self.minute; self.minute=(self.minute+1)%60; self.clock_rolling=True
            start,end=0.,1.; self.animation.setDuration(330)
        else:
            start,end=self.phase,(0. if self.phase>.5 else 1.)
            self.animation.setDuration(1250 if self.key=='settings' and self.gear_style!='classic' else (380 if end==0 else 480))
        self.animation.setStartValue(start); self.animation.setEndValue(end); self.animation.start()

    def set_gear_style(self,key):
        key=key if key in patches.GEAR_STYLES else 'classic'
        if key==self.gear_style:return
        self.animation.stop(); self.phase=0.; self.gear_style=key
        self.gear_pixmap=QPixmap(str(Path(__file__).parent/'gear_art'/(key+'.png'))) if key!='classic' else None
        self.update()

    def set_palette(self, key):
        self.folder_palette=key; self.update()

    def paintEvent(self,event):
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w=self.width();h=self.height();p.setPen(Qt.PenStyle.NoPen);p.setBrush(QColor('#202b33'));p.drawRoundedRect(QRectF(0,0,w,h),15,15)
        accent=self.palette_accent()
        folder=QColor(patches.PALETTES.get(self.folder_palette) or self.auto_folder(accent))
        size=min(61,w-8,h-8) if self.key=='settings' and self.gear_style!='classic' else 61; p.save();p.translate((w-size)/2,(h-size)/2);p.scale(size/64,size/64)
        key=self.key;z=self.phase
        def rect(x,y,ww,hh,r,c):
            p.setPen(Qt.PenStyle.NoPen);p.setBrush(QColor(c));p.drawRoundedRect(QRectF(x,y,ww,hh),r,r)
        def line(points,color,thick):
            path=QPainterPath(QPointF(*points[0]))
            for q in points[1:]:path.lineTo(QPointF(*q))
            p.setBrush(Qt.BrushStyle.NoBrush);pen=QPen(QColor(color),thick,Qt.PenStyle.SolidLine,Qt.PenCapStyle.RoundCap,Qt.PenJoinStyle.RoundJoin);p.setPen(pen);p.drawPath(path)
        def dot(cx,cy,r,c):p.setPen(Qt.PenStyle.NoPen);p.setBrush(QColor(c));p.drawEllipse(QPointF(cx,cy),r,r)
        def qcurve(a,b,c,color,thick=4.8):
            path=QPainterPath(QPointF(*a));path.quadTo(QPointF(*b),QPointF(*c));p.setBrush(Qt.BrushStyle.NoBrush);p.setPen(QPen(QColor(color),thick,Qt.PenStyle.SolidLine,Qt.PenCapStyle.RoundCap));p.drawPath(path)
        def col(c,a):q=QColor(c);q.setAlphaF(max(0,min(1,a)));return q
        def clamp(v): return max(0,min(1,v))
        if key in ('capsule','shake'):
            # Illustrative preview, not the live cursor. Same grey and teal capsule.
            p.save();p.translate(32,32)
            if key=='shake':p.scale(0.62+z*.55,0.62+z*.55)
            else:p.setOpacity(1-z);p.scale(1-z*.35,1-z*.15)
            path=QPainterPath(QPointF(-12,-26));path.lineTo(-12,17);path.lineTo(0,7);path.lineTo(8,23);path.lineTo(15,19);path.lineTo(7,4);path.lineTo(22,-3);path.closeSubpath()
            p.setPen(QPen(QColor('#192026'),2.6,Qt.PenStyle.SolidLine,Qt.PenCapStyle.RoundCap,Qt.PenJoinStyle.RoundJoin));p.setBrush(QColor('#D7DEE4'));p.drawPath(path);p.restore()
            if key=='capsule':
                p.save();p.setOpacity(z);p.setPen(QPen(QColor('#1B1B1D'),2.8));p.setBrush(QColor('#858688'));p.drawRoundedRect(QRectF(20,5,24,54),12,12)
                rect(25,13+z*6,14,5,2.5,'#00E9D4');p.restore()
        elif key=='folder':
            path=QPainterPath(QPointF(5,17));path.quadTo(5,11,11,11);path.lineTo(28,11);path.lineTo(35,17);path.lineTo(53,17);path.quadTo(59,17,59,23);path.lineTo(59,52);path.lineTo(5,52);path.closeSubpath();p.setPen(Qt.PenStyle.NoPen);p.setBrush(folder.darker(135));p.drawPath(path)
            rect(13,27-19*z,38,35,4,col('#E2EFEC',min(1,z*3)));p.save();p.setOpacity(min(1,z*3));line([(21,35-19*z),(43,35-19*z)],folder.darker(140),2);line([(21,42-19*z),(38,42-19*z)],folder.darker(140),2);p.restore();rect(4,22+34*.35*z,56,34*(1-.35*z),6,folder)
        elif key=='terminal':
            p.translate(32,33.5-1.2*math.sin(math.pi*z));p.scale(1.12,1.12);p.translate(-32,-32)
            rect(4,9,56,46,7,'#65757d');line([(14,22),(24,32),(14,42)],'#e0e7eb',4);line([(34,42),(44,42)],'#e0e7eb',4);rect(39+8*z,32,5,13,1,col(accent,z))
        elif key=='settings' and self.gear_style!='classic' and self.gear_pixmap is not None and not self.gear_pixmap.isNull():
            p.save();p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            p.translate(32,32);p.rotate((180 if self.gear_style=='cogwheel' else 90)*z);p.translate(-32,-32)
            p.drawPixmap(QRectF(0,0,64,64),self.gear_pixmap,QRectF(self.gear_pixmap.rect()));p.restore()
        elif key=='settings':
            p.save();p.translate(32,32);p.rotate(55*z);p.translate(-32,-32);g=QPainterPath();points=[]
            for n in range(8):
                for f,r in [(0,21),(.18,21),(.27,28.4),(.73,28.4),(.82,21)]:
                    a=(n+f)*math.pi/4-math.pi/2;points.append(QPointF(32+math.cos(a)*r,32+math.sin(a)*r))
            for j,v in enumerate(points):
                a=points[(j-1)%len(points)];b=points[(j+1)%len(points)];before=QPointF(.75*v.x()+.25*a.x(),.75*v.y()+.25*a.y());after=QPointF(.75*v.x()+.25*b.x(),.75*v.y()+.25*b.y());g.moveTo(before) if j==0 else g.lineTo(before);g.quadTo(v,after)
            g.closeSubpath();g.addEllipse(QPointF(32,32),11.8,11.8);g.setFillRule(Qt.FillRule.OddEvenFill);gradient=QLinearGradient(32,3.6,32,60.4);gradient.setColorAt(0,QColor('#cbd4d9'));gradient.setColorAt(1,QColor('#8e9da7'));p.setBrush(QBrush(gradient));p.setPen(Qt.PenStyle.NoPen);p.drawPath(g);p.restore();dot(32,32,8.1,QColor('#87959e'));dot(32,32,8.1,col(accent,.55*z));dot(32,32,3.8,'#26343d')
        elif key=='control':
            for j in range(2):
                yy=13+j*25;rect(8,yy,48,18,9,col(accent,.24+.25*z));dot(17+30*(z if j==0 else 1-z),yy+9,7,'#c1cbd2')
        elif key=='hover':
            p.save();p.translate(32,32-3*z);p.scale(1+.10*z,1+.10*z);p.translate(-32,-32)
            rect(8,8,48,48,11,'#465c69')
            for yy in (19,34):
                for xx in (19,34):rect(xx,yy,11,11,3,'#c4d2dc')
            p.restore()
        elif key=='wifi':
            p.translate(32,32);p.scale(1.14,1.14);p.translate(-32,-32)
            level=self.wifi/25
            dot(32,52,3.6,col(accent,.16+.84*clamp(level)))
            for j,(half,y) in enumerate([(9,42),(17,33),(25,24)]):qcurve((32-half,y),(32,y-half*.9),(32+half,y),col(accent,.16+.84*clamp(level-j-1)))
        elif key=='sound':
            p.translate(32,32);p.scale(1.1,1.1);p.translate(-32,-32)
            path=QPainterPath(QPointF(6,24));path.lineTo(17,24);path.lineTo(31,13);path.lineTo(31,51);path.lineTo(17,40);path.lineTo(6,40);path.closeSubpath();p.setPen(Qt.PenStyle.NoPen);p.setBrush(QColor('#aebac4'));p.drawPath(path)
            if self.volume<.5:line([(40,26),(52,38)],'#aebac4',3.6);line([(52,26),(40,38)],'#aebac4',3.6)
            else:
                for j,(xx,top,ctrl) in enumerate([(38,25,44),(44,19,55),(50,13,66)]):qcurve((xx,top),(ctrl,32),(xx,64-top),col(accent,.16+.84*clamp(self.volume/34-j)))
        elif key=='bluetooth':
            p.translate(32,32);p.scale(1.12,1.12);p.translate(-32,-32)
            line([(19,19),(44,43),(32,55),(32,9),(44,21),(19,45)],'#b7c3cc',4);line([(19,19),(44,43),(32,55),(32,9),(44,21),(19,45)],col(accent,z),4);dot(12,32,2.6,col(accent,z));dot(52,32,2.6,col(accent,z))
        elif key=='clipboard':
            p.translate(32,32);p.scale(1.24,1.24);p.translate(-32,-32)
            rect(11-4*z,10+2*z,30,36,6,'#647480')
            rect(16-1*z,13+2*z,31,37,6,'#aab7c0');rect(16-z,13+2*z,31,37,6,col(accent,.14+.14*z))
            fx,fy=20+4*z,16-3*z
            rect(fx,fy,31,37,6,'#d3dbe1');rect(fx,fy,31,37,6,col(accent,.10+.55*z))
            rect(fx+9,fy-4,13,7,2.8,col('#eff4f7',.88))
            for yy,xend in [(12,24),(19,24),(26,18)]:line([(fx+7,fy+yy),(fx+xend,fy+yy)],'#536673',2.35)
            rect(fx+4,fy+10,3.8,19,1.9,col(accent,.22+.68*z))
        elif key=='clock':
            p.setPen(QColor('#e0e7eb'));f=QFont('Google Sans',17);f.setPixelSize(19);p.setFont(f)
            p.drawText(QRectF(0,10,38,44),Qt.AlignmentFlag.AlignCenter,'21:')
            old=str(self.previous_minute).zfill(2);new=str(self.minute).zfill(2)
            for i,ch in enumerate(new):
                slot=QRectF(36+i*12,19,12,26)
                p.save();p.setClipRect(slot)
                if self.clock_rolling and old[i]!=ch:
                    p.setPen(col('#e0e7eb',1-z));p.drawText(slot.translated(0,-26*z),Qt.AlignmentFlag.AlignCenter,old[i]);p.setPen(col('#e0e7eb',z));p.drawText(slot.translated(0,26*(1-z)),Qt.AlignmentFlag.AlignCenter,ch)
                else:p.drawText(slot,Qt.AlignmentFlag.AlignCenter,ch)
                p.restore()
        p.restore();p.end()

    def palette_accent(self):
        c=self.palette_color()
        return c if c.isValid() else QColor('#00BFAE')

    def palette_color(self):
        # Preview follows Qt's current highlight; the QML components read KDE's accent.
        return QWidget.palette(self).color(QPalette.ColorRole.Highlight)

    @staticmethod
    def auto_folder(c):
        h,s=c.hsvHue(),c.hsvSaturationF()
        if h<0 or s<.18:return '#9CA3AF'
        if 65<=h<155:return '#A3BE8C'
        if 155<=h<190:return '#00BFAE'
        if 190<=h<260:return '#81A1C1' if s<.52 else '#38A9DB'
        return '#9CA3AF'
