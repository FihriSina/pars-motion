"""Small, independently animated artwork previews; never modify the desktop."""
from __future__ import annotations
import math
from pathlib import Path
from PyQt6.QtCore import Qt, QRectF, QPointF, QVariantAnimation, QEasingCurve
from PyQt6.QtGui import QColor, QPainter, QPainterPath, QPen, QBrush, QLinearGradient, QRadialGradient, QFont, QPalette, QPixmap, QImage
from PyQt6.QtWidgets import QWidget
from . import patches, wave_math, control_math, launcher_math
from .wind_shift import DEFAULTS as WIND_DEFAULTS, wind_area, WindController, WIND_DURATION_MS, wind_strokes, wind_art, wave_palette, WAVE_STYLES, organic_frame, organic_point, wave_edge_rgba


class MotionPreview(QWidget):
    def __init__(self, key, parent=None):
        super().__init__(parent)
        self.key=key; self.custom_artwork=None; self._artwork_path=None; self.custom_color=None; self.default_color=None; self.phase=0.; self.copy_phase=0.; self.wifi=75.; self.volume=65.; self.folder_palette='auto'
        self.gear_style='classic'; self.gear_pixmap=None; self.launcher_style='pars-paw'; self.launcher_target=0.; self._launcher_cache_key=None; self._launcher_pixmaps=None; self.control_style=patches.CONTROL_DEFAULT; self.control_target=0.; self.terminal_style=patches.TERMINAL_DEFAULT; self.terminal_target=0.
        self.wind_detail=False;self.wind_settings=dict(WIND_DEFAULTS);self.wind_direction=-1;self._wind_sprite_key=None;self._wind_sprites={};self.setFixedSize(86,74)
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
        self.wave_pointer=None; self.wave_strength=0.; self.wave_style="follow"
        if key=='hover':
            self.setMouseTracking(True)
            self.wave_fade=QVariantAnimation(self); self.wave_fade.setDuration(170)
            self.wave_fade.setEasingCurve(QEasingCurve.Type.OutCubic)
            self.wave_fade.valueChanged.connect(self._wave_strength_changed)
            self.wave_follow=QVariantAnimation(self); self.wave_follow.setDuration(100)
            self.wave_follow.setEasingCurve(QEasingCurve.Type.OutCubic)
            self.wave_follow.valueChanged.connect(self._wave_pointer_changed)

    def _wave_strength_changed(self,value):
        self.wave_strength=float(value); self.update()

    def _wave_pointer_changed(self,value):
        self.wave_pointer=float(value); self.update()

    def wave_slots(self):
        # Mixed task and widget artwork, shown at normal panel size.
        pitch=max(1.,min(42.,(self.width()-24)/9.5))
        return (self.width()-8*pitch)/2,pitch

    def mouseMoveEvent(self,event):
        if self.key=='hover':
            self.animation.stop()
            left,pitch=self.wave_slots()
            pointer=(event.position().x()-left)/pitch-.5
            if self.wave_pointer is None or self.wave_strength<.01:
                self.wave_pointer=pointer
            self.wave_follow.stop(); self.wave_follow.setStartValue(self.wave_pointer)
            self.wave_follow.setEndValue(pointer); self.wave_follow.start()
            if self.wave_fade.endValue()!=1. or self.wave_strength<.01:
                self.wave_fade.stop(); self.wave_fade.setStartValue(self.wave_strength)
                self.wave_fade.setEndValue(1.); self.wave_fade.start()
        super().mouseMoveEvent(event)

    def leaveEvent(self,event):
        if self.key=='hover':
            self.wave_follow.stop(); self.wave_fade.stop()
            self.wave_fade.setStartValue(self.wave_strength); self.wave_fade.setEndValue(0.)
            self.wave_fade.start()
        super().leaveEvent(event)

    def set_wave_style(self,style):
        if style not in patches.WAVE_STYLES:raise ValueError('Unknown wave style')
        self.wave_style=style; self.update()

    def paint_wave(self,p):
        left,pitch=self.wave_slots()
        cell_h=max(1.,min(45.,self.height()*.44))
        top=self.height()-cell_h-7
        p.setPen(Qt.PenStyle.NoPen); p.setBrush(QColor('#34434f'))
        p.drawRoundedRect(QRectF(left-3,top-2,8*pitch+6,cell_h+4),12,12)
        if self.animation.state()==QVariantAnimation.State.Running:
            focus=-2+11*self.phase
            strength=min(1., self.phase*8, (1-self.phase)*8)
        else:
            focus=self.wave_pointer if self.wave_pointer is not None else 2.
            strength=self.wave_strength
        native=max(1.,min(pitch-4,cell_h-7))
        items=[dict(cx=left+(i+.5)*pitch,w=native,extra=1,pitch=pitch) for i in range(8)]
        geometry=wave_math.positions(items,left+(focus+.5)*pitch,strength,3,self.width()-3)
        colors=('#546886','#00bfae','#647480','#62adf5','#1b7676','#247a99','#667784','#8597a1')
        for i,color in enumerate(colors):
            g=geometry[i]
            size=native*g['scale']; x=g['cx']-size/2
            y=top+cell_h/2+native/2-size
            running=i in (1,2,3)
            mag=max(0.,min(1.,(g['scale']-1)/.7))
            baseline=top+cell_h-1
            marker_x=items[i]['cx'] if self.wave_style=='fixed' else g['cx']
            bridge_amount=max(mag,min(.8,abs(items[i]['cx']-g['cx'])/max(1.,native*.65)))
            if i<4 and self.wave_style=='fixed':y-=8*bridge_amount*g['scale']
            if i<4 and bridge_amount>.01 and self.wave_style=='fixed' and y+size<baseline:
                mark_w=10 if i==3 else 7
                tip=y+size-max(1.5,size*.12)
                bridge=QPainterPath(QPointF(x+size*.02,tip))
                bridge.lineTo(x+size*.98,tip)
                bridge.lineTo(marker_x+mark_w/2,baseline)
                bridge.lineTo(marker_x-mark_w/2,baseline);bridge.closeSubpath()
                grad=QLinearGradient(0,baseline,0,tip)
                alpha=min(1.,bridge_amount*1.45)
                grad.setColorAt(0,QColor(0,0,0,int(163*alpha)))
                grad.setColorAt(1,QColor(0,0,0,int(117*alpha)))
                p.setPen(Qt.PenStyle.NoPen);p.setBrush(QBrush(grad));p.drawPath(bridge)
            elif running and mag>.01 and self.wave_style=='follow':
                cx=(marker_x+g['cx'])/2; radius=max(6.,size*.36+abs(marker_x-g['cx'])/2)
                sy=baseline-3; p.save();p.translate(cx,sy);p.scale(1,.32)
                grad=QRadialGradient(0.,0.,radius);grad.setColorAt(0,QColor(0,0,0,int(150*mag)));grad.setColorAt(1,QColor(0,0,0,0))
                p.setPen(Qt.PenStyle.NoPen);p.setBrush(QBrush(grad));p.drawEllipse(QPointF(0,0),radius,radius);p.restore()
            if running:
                mark_y=baseline if self.wave_style=='fixed' else y+size+2
                p.setPen(Qt.PenStyle.NoPen);p.setBrush(QColor((self.custom_color or self.default_color or '#00bfae') if i==3 else '#b8c7d2'))
                mark_w=10 if i==3 else 7
                if self.wave_style=='follow':mark_w*=g['scale']
                p.drawRoundedRect(QRectF(marker_x-mark_w/2,mark_y,mark_w,2),1,1)
            p.save();p.translate(x,y);p.scale(size/32,size/32)
            p.setPen(Qt.PenStyle.NoPen);p.setBrush(QColor(color))
            p.drawRoundedRect(QRectF(0,0,32,32),7,7)
            p.setBrush(QColor('#e4edf0'))
            if i==0:
                for row in range(2):
                    for col in range(2):p.drawRoundedRect(QRectF(7+col*10,7+row*10,8,8),2,2)
            elif i==1:
                p.drawRoundedRect(QRectF(5,9,22,17),3,3);p.drawRoundedRect(QRectF(5,6,11,8),2,2)
            elif i==2:
                p.setPen(QPen(QColor('#e4edf0'),2.5,Qt.PenStyle.SolidLine,Qt.PenCapStyle.RoundCap))
                p.drawLine(QPointF(7,10),QPointF(13,16));p.drawLine(QPointF(13,16),QPointF(7,22));p.drawLine(QPointF(17,22),QPointF(24,22))
            elif i==3:
                p.drawEllipse(QPointF(16,16),10,10);p.setBrush(QColor(color));p.drawEllipse(QPointF(16,16),4,4)
                p.setBrush(QColor('#e4edf0'))
                for j in range(8):
                    p.save();p.translate(16,16);p.rotate(j*45);p.drawRoundedRect(QRectF(-2,-13,4,6),1,1);p.restore()
            elif i==4:
                p.setBrush(Qt.BrushStyle.NoBrush);p.setPen(QPen(QColor('#e4edf0'),2.4,Qt.PenStyle.SolidLine,Qt.PenCapStyle.RoundCap))
                for radius in (6,11,16):
                    p.drawArc(QRectF(16-radius,27-radius,radius*2,radius*2),45*16,90*16)
                p.setPen(Qt.PenStyle.NoPen);p.setBrush(QColor('#e4edf0'));p.drawEllipse(QPointF(16,27),1.8,1.8)
            elif i==5:
                p.setPen(QPen(QColor('#e4edf0'),2.4,Qt.PenStyle.SolidLine,Qt.PenCapStyle.RoundCap,Qt.PenJoinStyle.RoundJoin))
                path=QPainterPath(QPointF(16,4));path.lineTo(16,28);path.lineTo(23,21);path.lineTo(9,9);path.moveTo(16,4);path.lineTo(23,11);path.lineTo(9,23);p.drawPath(path)
            elif i==6:
                path=QPainterPath(QPointF(5,12));path.lineTo(10,12);path.lineTo(17,6);path.lineTo(17,26);path.lineTo(10,20);path.lineTo(5,20);path.closeSubpath();p.drawPath(path)
                p.setBrush(Qt.BrushStyle.NoBrush);p.setPen(QPen(QColor('#e4edf0'),2,Qt.PenStyle.SolidLine,Qt.PenCapStyle.RoundCap));p.drawArc(QRectF(11,8,16,16),-65*16,130*16)
            else:
                p.setBrush(Qt.BrushStyle.NoBrush);p.setPen(QPen(QColor('#e4edf0'),2.2,Qt.PenStyle.SolidLine,Qt.PenCapStyle.RoundCap));p.drawEllipse(QPointF(16,16),10,10);p.drawLine(QPointF(16,16),QPointF(16,9));p.drawLine(QPointF(16,16),QPointF(22,19))
            p.restore()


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
        if self.key=='wind':
            self.play_wind(-self.wind_direction);return
        if self.key=='hover':
            self.wave_fade.stop(); self.wave_follow.stop(); self.wave_pointer=None; self.wave_strength=0.
            self.animation.setDuration(1600); self.animation.setEasingCurve(QEasingCurve.Type.Linear)
            self.animation.setStartValue(0.); self.animation.setEndValue(1.); self.animation.start(); return
        if self.key=='control':
            start=self.phase; self.control_target=1.-self.control_target; end=self.control_target
            self.animation.setEasingCurve(QEasingCurve.Type.Linear)
            self.animation.setDuration(max(1,round(control_math.DURATIONS[self.control_style]*abs(end-start))))
        elif self.key=='terminal':
            start=self.phase;self.terminal_target=1-self.terminal_target;end=self.terminal_target
            times={'dock':(420,350),'trace':(460,380),'fold':(510,420),'relay':(560,430),'roll':(480,380),'focus':(500,400),'reference':(420,360)}
            self.animation.setEasingCurve(QEasingCurve.Type.Linear)
            self.animation.setDuration(max(1,round(times[self.terminal_style][0 if end else 1]*abs(end-start))))
        elif self.key=='launcher':
            start=self.phase; self.launcher_target=1.-self.launcher_target; end=self.launcher_target
            self.animation.setEasingCurve(QEasingCurve.Type.Linear)
            self.animation.setDuration(max(1,round((launcher_math.OPEN_MS if end else launcher_math.CLOSE_MS)*abs(end-start))))
        elif self.key=='clock':
            self.previous_minute=self.minute; self.minute=(self.minute+1)%60; self.clock_rolling=True
            start,end=0.,1.; self.animation.setDuration(330)
        else:
            start,end=self.phase,(0. if self.phase>.5 else 1.)
            self.animation.setDuration(1250 if self.key=='settings' and self.gear_style!='classic' else (380 if end==0 else 480))
        self.animation.setStartValue(start); self.animation.setEndValue(end); self.animation.start()

    def set_control_style(self,key):
        if key not in patches.CONTROL_STYLES:raise ValueError('Unknown control style')
        if key==self.control_style:return
        self.animation.stop(); self.phase=0.; self.control_target=0.; self.control_style=key; self.update()

    def set_launcher_style(self,key):
        if key not in patches.LAUNCHER_STYLES:raise ValueError('Unknown launcher style')
        if key==self.launcher_style:return
        self.animation.stop(); self.phase=0.; self.launcher_target=0.; self.launcher_style=key; self.update()

    def set_gear_style(self,key):
        key=key if key in patches.GEAR_STYLES else 'classic'
        if key==self.gear_style:return
        self.animation.stop(); self.phase=0.; self.gear_style=key
        self.gear_pixmap=QPixmap(str(Path(__file__).parent/'gear_art'/(key+'.png'))) if key!='classic' else None
        self.update()

    def set_palette(self, key):
        if self.folder_palette!=key:self.folder_palette=key; self.update()

    @staticmethod
    def _smooth(value):
        c=max(0.,min(1.,value))
        return c*c*(3-2*c)

    @staticmethod
    def _sub(progress,start,end):
        if end<=start:return 1. if progress>=end else 0.
        return max(0.,min(1.,(progress-start)/(end-start)))

    @staticmethod
    def _mix(a,b,t):
        return a+(b-a)*t

    def _paint_terminal_motion(self,p,accent,progress,line,rect,col):
        pval=max(0.,min(1.,progress)); q=self._smooth(pval); pulse=math.sin(math.pi*pval)
        a=[18.,24.,27.,32.]; b=[27.,32.,18.,40.]; u=[33.,40.,44.,40.]
        a_o=b_o=u_o=q; cursor=[43.,30.,5.,12.,0.]; normal_o=1-q; normal_y=0.; fg_y=0.; frame_o=0.; frame_scale=1.; marks=[]
        style=self.terminal_style
        if style=='trace':
            t=self._smooth(self._sub(pval,.08,.4)); s2=self._smooth(self._sub(pval,.4,.73)); h=self._smooth(self._sub(pval,.67,1.))
            a=[18.,24.,self._mix(18.,27.,t),self._mix(24.,32.,t)]
            b=[27.,32.,self._mix(27.,18.,s2),self._mix(32.,40.,s2)]
            u=[33.,40.,self._mix(33.,44.,h),40.]
            a_o=self._smooth(self._sub(pval,0.,.14)); b_o=self._smooth(self._sub(pval,.38,.5)); u_o=h
            normal_o=1-self._smooth(self._sub(pval,0.,.26)); cursor=[43.,30.,5.,12.,0.]
        elif style=='dock':
            h=1-(1-self._sub(pval,.08,.83))**3; u_o=0.; w=self._mix(11.,5.,h); ht=self._mix(3.5,12.,h); cursor=[self._mix(38.5,44.5,h)-w/2,self._mix(40.,35.5,h)-ht/2,w,ht,self._smooth(self._sub(pval,0.,.18))]
        elif style=='fold':
            k=6.5*pulse; a=[18.+k,24.+k,27.,32.]; b=[27.,32.,18.+k,40.-k]
            a_o=self._smooth(self._sub(pval,0.,.12)); b_o=self._smooth(self._sub(pval,0.,.12)); normal_o=1-self._smooth(self._sub(pval,0.,.16))
            h=self._smooth(self._sub(pval,.42,1.)); u=[33.,40.,self._mix(33.,44.,h),40.]; u_o=h; cursor=[43.,30.,5.,12.,0.]
        elif style=='relay':
            h=self._smooth(self._sub(pval,.64,1.)); u_o=0.; cursor=[43.,30.,5.,12.,h]
            for idx in range(3):
                t=self._sub(pval,.1+idx*.11,.66+idx*.1); marks.append((self._mix(28.,43.,self._smooth(t)),32.+idx*2.5,math.sin(math.pi*t)*.95))
        elif style=='roll':
            normal_o=1-self._smooth(self._sub(pval,.1,.72)); normal_y=-21*q; fg_y=21*(1-q); a_o=self._smooth(self._sub(pval,.02,.6)); b_o=a_o; u_o=a_o; cursor=[43.,30.,5.,12.,0.]
        elif style=='focus':
            frame_o=self._smooth(self._sub(pval,.16,.88)); frame_scale=1+.16*(1-q); cursor=[43.,30.,5.,12.,0.]

        p.save();p.setClipRect(QRectF(11,15,42,34)); p.translate(0,normal_y); p.setOpacity(normal_o)
        if normal_o>0.001:
            line([(18,24),(27,32),(18,40)],'#c6d3dd',3.5)
            line([(33,40),(44,40)],'#c6d3dd',3.5)
        p.restore()

        p.save();p.setClipRect(QRectF(11,15,42,34)); p.translate(0,fg_y)
        if a_o>0.001: line([(a[0],a[1]),(a[2],a[3])], col(accent,a_o), 3.5)
        if b_o>0.001: line([(b[0],b[1]),(b[2],b[3])], col(accent,b_o), 3.5)
        if u_o>0.001: line([(u[0],u[1]),(u[2],u[3])], col(accent,u_o), 3.5)
        if cursor[4]>0.001: rect(cursor[0],cursor[1],cursor[2],cursor[3],1,col(accent,cursor[4]))
        for x,y,op in marks:
            if op>0.001: rect(x,y,3.1,1.9,.8,col(accent,op))
        p.restore()

        if frame_o>0.001:
            p.save(); p.translate(32,32); p.scale(frame_scale,frame_scale); p.translate(-32,-32); p.setOpacity(frame_o)
            line([(22,20),(14,20),(14,28)],accent,1.8)
            line([(50,36),(50,44),(42,44)],accent,1.8)
            p.restore()

    def set_terminal_style(self,key):
        if key not in patches.TERMINAL_STYLES:raise ValueError('Unknown terminal style')
        if key!=self.terminal_style:
            self.animation.stop();self.phase=0.;self.terminal_target=0.;self.terminal_style=key;self.update()

    def set_wind_settings(self,values):
        self.wind_settings=WindController.validate(values);self.update()

    def play_wind(self,direction):
        self.wind_direction=1 if direction>0 else -1
        self.animation.stop();self.phase=0.;self.update()
        self.animation.setEasingCurve(QEasingCurve.Type.Linear);self.animation.setDuration(WIND_DURATION_MS)
        self.animation.setStartValue(0.);self.animation.setEndValue(1.);self.animation.start()

    def wind_preview_area(self):
        # Scale the same logical geometry onto a 16:9 reference monitor.
        scale=max(0.,min((self.width()-12)/1280.,(self.height()-12)/720.))
        w,h=1280*scale,720*scale;x,y=(self.width()-w)/2,(self.height()-h)/2
        cx,cy,cw,ch=wind_area(0,0,1280,720,self.wind_settings['position'],self.wind_settings['size'])
        return QRectF(x,y,w,h),QRectF(x+cx*scale,y+cy*scale,cw*scale,ch*scale)

    def paint_wind(self,p):
        monitor,area=self.wind_preview_area();x,y,w,h=monitor.x(),monitor.y(),monitor.width(),monitor.height()
        pos=self.wind_settings['position']-1
        if self.wind_detail:
            # Same normalized artwork geometry, magnified only in the settings preview.
            ratio=300/145 if self.wind_settings['size']=='medium' else 210/100
            dw=min(self.width()-16,(self.height()-16)*ratio);dh=dw/ratio
            area=QRectF((self.width()-dw)/2,(self.height()-dh)/2,dw,dh)
            # No visible artwork rectangle in the detail preview.
            p.setPen(Qt.PenStyle.NoPen);p.setBrush(QColor('#17232d'));p.drawRoundedRect(QRectF(0,0,self.width(),self.height()),4,4)
        else:
            p.setPen(QPen(QColor('#52626e'),1));p.setBrush(QColor('#17232d'));p.drawRoundedRect(monitor,3,3)
            cell=QRectF(x+(pos%3)*w/3,y+(pos//3)*h/3,w/3,h/3).adjusted(1,1,-1,-1)
            p.setPen(QPen(QColor('#00BFAE'),1));p.setBrush(QColor(0,191,174,26));p.drawRect(cell)
            p.setPen(QPen(QColor('#52626e'),.7))
            for k in (1,2):
                p.drawLine(QPointF(x+w*k/3,y),QPointF(x+w*k/3,y+h));p.drawLine(QPointF(x,y+h*k/3),QPointF(x+w,y+h*k/3))
        p.save();p.setClipRect(area);p.translate(area.x(),area.y());p.scale(area.width(),area.height())
        style=self.wind_settings['style'];strength=self.wind_settings['intensity']/100
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        sprite=None
        for xx,yy,ww,hh,alpha in wind_strokes(self.phase,strength,self.wind_direction,style):
            if alpha<.004:continue
            p.save();p.translate(xx,yy);p.scale(ww/192,hh/64)
            if self.wind_direction<0:p.translate(192,0);p.scale(-1,1)
            if sprite is None:sprite=self.wind_sprite()
            p.setOpacity(alpha);p.drawImage(QRectF(0,0,192,64),sprite);p.restore()
        p.restore()

    def wind_sprite(self):
        # Identical small artwork to the native texture. Reuse across all
        # strokes/frames; position, size and intensity do not invalidate it.
        key=(self.wind_settings['style'],self.wind_settings['color'],self.wind_settings['organic'])
        if key!=self._wind_sprite_key:self._wind_sprites.clear();self._wind_sprite_key=key
        style,color,organic=key;frame=organic_frame(self.phase) if organic else -1
        if frame in self._wind_sprites:return self._wind_sprites[frame]
        base=QColor(color)
        resolution=2 if style in WAVE_STYLES else 1
        image=QImage(192*resolution,64*resolution,QImage.Format.Format_ARGB32_Premultiplied);image.fill(Qt.GlobalColor.transparent)
        p=QPainter(image);p.setRenderHint(QPainter.RenderHint.Antialiasing);p.scale(resolution,resolution)
        tones=tuple(QColor(value) for value in wave_palette(style,color))
        fade=QLinearGradient(0,0,192,0);transparent=QColor(base);transparent.setAlpha(0);bright=QColor(base);bright.setAlpha(230)
        for at,c in ((0,transparent),(.28,bright),(.76,bright),(1,transparent)):fade.setColorAt(at,c)
        brush=QBrush(fade);path=QPainterPath(QPointF(5,38));path.cubicTo(52,11,99,40,150,25);path.cubicTo(174,18,181,9,188,13)
        def deform(path):
            if frame<0:return path
            shape=QPainterPath(path)
            for i in range(shape.elementCount()):
                e=shape.elementAt(i);x,y=organic_point(style,frame,e.x,e.y);shape.setElementPositionAt(i,x,y)
            return shape
        def stroke(path,width):
            pen=QPen(brush,width);pen.setCapStyle(Qt.PenCapStyle.RoundCap);p.setPen(pen);p.setBrush(Qt.BrushStyle.NoBrush);p.drawPath(deform(path))
        artwork=wind_art(style)
        if artwork:
            art=QPainterPath()
            for op,args in artwork:
                if op=='MOVE':art=QPainterPath(QPointF(*args))
                elif op=='CUBIC':art.cubicTo(*args)
                elif op=='CLOSE':art.closeSubpath()
                elif op=='FILL':p.fillPath(deform(art),brush)
                elif op=='STROKE':stroke(art,*args)
                elif op=='TONE':p.fillPath(deform(art),tones[int(args[0])])
                elif op=='LINE':
                    pen=QPen(tones[int(args[0])],args[1]);pen.setCapStyle(Qt.PenCapStyle.RoundCap);p.setPen(pen);p.setBrush(Qt.BrushStyle.NoBrush);p.drawPath(deform(art))
        elif style=='gale':
            stroke(path,13);path.translate(0,13);stroke(path,3)
        elif style=='veil':
            veil=QPainterPath(path);veil.cubicTo(135,54,65,50,5,38);soft=QColor(base);soft.setAlpha(85);p.fillPath(deform(veil),soft);stroke(path,2.5)
        else:
            stroke(path,3.8);short=QPainterPath(QPointF(47,49));short.cubicTo(72,40,93,50,120,44);stroke(short,2)
        if style in WAVE_STYLES:
            # The cached bytes outlive this QImage view. Apply once per cached sprite.
            mask=QImage(wave_edge_rgba(),384,128,384*4,QImage.Format.Format_RGBA8888_Premultiplied)
            p.resetTransform();p.setCompositionMode(QPainter.CompositionMode.CompositionMode_DestinationIn)
            p.drawImage(0,0,mask)
        p.end();self._wind_sprites[frame]=image
        return image

    def set_custom_artwork_path(self,path):
        identity=str(path) if path else None
        if identity==self._artwork_path:return
        self._artwork_path=identity
        pix=QPixmap(identity) if identity else None
        self.set_custom_artwork(pix)

    def set_custom_artwork(self,pixmap):
        self.custom_artwork=pixmap if pixmap is not None and not pixmap.isNull() else None
        self._launcher_cache_key=None
        self.update()

    def draw_custom_artwork(self,p,center_x,center_y,side):
        pix=self.custom_artwork
        if pix is None:return
        factor=side/max(pix.width(),pix.height())
        w,h=pix.width()*factor,pix.height()*factor
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        p.drawPixmap(QRectF(center_x-w/2,center_y-h/2,w,h),pix,QRectF(pix.rect()))

    def paintEvent(self,event):
        p=QPainter(self);p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w=self.width();h=self.height();p.setPen(Qt.PenStyle.NoPen);p.setBrush(QColor('#202b33'));p.drawRoundedRect(QRectF(0,0,w,h),15,15)
        if self.key=='wind':
            self.paint_wind(p);p.end();return
        if self.key=='hover':
            self.paint_wave(p); p.end(); return
        if self.key=='launcher':
            self.paint_launcher(p); p.end(); return
        accent=self.palette_accent()
        folder=QColor((self.custom_color if self.key=="folder" else None) or patches.PALETTES.get(self.folder_palette) or self.auto_folder(accent))
        size=max(1,min(61,w-8,h-8)); p.save();p.translate((w-size)/2,(h-size)/2);p.scale(size/64,size/64)
        key=self.key;z=self.phase
        if self.custom_artwork is not None:
            # The full built-in motion remains as a readable state badge.
            p.save();p.translate(32,32)
            zoom=1+.045*math.sin(math.pi*z) if key in ('folder','terminal','settings','control') else 1
            p.scale(zoom,zoom)
            if key=='settings':p.rotate(12*z)
            self.draw_custom_artwork(p,0,0,60);p.restore()
            ratio=.48 if key in ('folder','terminal','settings') else .52
            offset=64*(1-ratio)
            p.setPen(Qt.PenStyle.NoPen);p.setBrush(QColor('#D0253039'))
            p.drawRoundedRect(QRectF(offset,offset,64*ratio,64*ratio),7,7)
            p.translate(offset,offset);p.scale(ratio,ratio)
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
            if self.terminal_style=='reference':
                rect(4,9,56,46,7,'#65757d');line([(14,22),(24,32),(14,42)],'#e0e7eb',4);line([(34,42),(44,42)],'#e0e7eb',4);rect(39+8*z,32,5,13,1,col(accent,z))
            else:
                rect(7,11,50,42,7,'#52626e');rect(8.7,12.7,46.6,38.6,5.5,'#17232d');rect(11,15,42,34,4,'#101a23')
                self._paint_terminal_motion(p,accent,z,line,rect,col)
        elif key=='settings' and self.gear_style!='classic' and self.gear_pixmap is not None and not self.gear_pixmap.isNull():
            p.save();p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            p.translate(32,32);p.rotate((180 if self.gear_style=='cogwheel' else 90)*z);p.translate(-32,-32)
            p.drawPixmap(QRectF(0,0,64,64),self.gear_pixmap,QRectF(self.gear_pixmap.rect()))
            if self.custom_color:
                p.setBrush(Qt.BrushStyle.NoBrush);p.setPen(QPen(QColor(self.custom_color),3.5));p.drawEllipse(QPointF(32,32),12,12)
            p.restore()
        elif key=='settings':
            p.save();p.translate(32,32);p.rotate(55*z);p.translate(-32,-32);g=QPainterPath();points=[]
            for n in range(8):
                for f,r in [(0,21),(.18,21),(.27,28.4),(.73,28.4),(.82,21)]:
                    a=(n+f)*math.pi/4-math.pi/2;points.append(QPointF(32+math.cos(a)*r,32+math.sin(a)*r))
            for j,v in enumerate(points):
                a=points[(j-1)%len(points)];b=points[(j+1)%len(points)];before=QPointF(.75*v.x()+.25*a.x(),.75*v.y()+.25*a.y());after=QPointF(.75*v.x()+.25*b.x(),.75*v.y()+.25*b.y());g.moveTo(before) if j==0 else g.lineTo(before);g.quadTo(v,after)
            g.closeSubpath();g.addEllipse(QPointF(32,32),11.8,11.8);g.setFillRule(Qt.FillRule.OddEvenFill);gradient=QLinearGradient(32,3.6,32,60.4);gradient.setColorAt(0,QColor('#cbd4d9'));gradient.setColorAt(1,QColor('#8e9da7'));p.setBrush(QBrush(gradient));p.setPen(Qt.PenStyle.NoPen);p.drawPath(g);p.restore();dot(32,32,8.1,QColor('#87959e'));dot(32,32,8.1,col(accent,.55*z));dot(32,32,3.8,'#26343d')
        elif key=='control':
            neutral=accent if self.custom_color else QColor('#c9d3dc'); blend=QColor.fromRgbF(neutral.redF()+(accent.redF()-neutral.redF())*z,neutral.greenF()+(accent.greenF()-neutral.greenF())*z,neutral.blueF()+(accent.blueF()-neutral.blueF())*z)
            for j in range(2):
                cy=20.1952 if j==0 else 43.8112; g=control_math.geometry(self.control_style,z,j)
                p.save();p.translate(32,cy);p.rotate(g['tilt']);p.translate(-32,-cy)
                ww,hh=g['width'],g['height'];p.setPen(QPen(blend,1.98));p.setBrush(col(accent,.16+.28*z));p.drawRoundedRect(QRectF(32-ww/2,cy-hh/2,ww,hh),hh/2,hh/2)
                if g['trace']>.001 and abs(g['head']-g['start'])>.001:line([(g['start'],cy),(g['head'],cy)],col(accent,g['trace']),2.3)
                dot(g['x'],g['y'],control_math.K*g['scale'],blend)
                if g['tick']>.001:dot(g['head'] if self.control_style=='signal' else 32+g['dir']*control_math.D,cy,1.15,col(accent if self.custom_color else '#d0ad72',g['tick']))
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
            p.setPen(QColor(self.custom_color or self.default_color or '#e0e7eb'));f=QFont('Google Sans',17);f.setPixelSize(19);p.setFont(f)
            p.drawText(QRectF(0,10,38,44),Qt.AlignmentFlag.AlignCenter,'21:')
            old=str(self.previous_minute).zfill(2);new=str(self.minute).zfill(2)
            for i,ch in enumerate(new):
                slot=QRectF(36+i*12,19,12,26)
                p.save();p.setClipRect(slot)
                if self.clock_rolling and old[i]!=ch:
                    p.setPen(col(self.custom_color or self.default_color or '#e0e7eb',1-z));p.drawText(slot.translated(0,-26*z),Qt.AlignmentFlag.AlignCenter,old[i]);p.setPen(col(self.custom_color or self.default_color or '#e0e7eb',z));p.drawText(slot.translated(0,26*(1-z)),Qt.AlignmentFlag.AlignCenter,ch)
                else:p.drawText(slot,Qt.AlignmentFlag.AlignCenter,ch)
                p.restore()
        p.restore();p.end()

    def paint_launcher(self,p):
        # The two static sprites are supersampled once per style/color/size.
        # Per-frame preview work is only opacity, rotation and scale, as in QML.
        size=min(self.width(),self.height())*.76
        pixels=max(2,math.ceil(size*max(2.,self.devicePixelRatioF())))
        key=(self.launcher_style,self.custom_color,self.default_color,pixels,self.custom_artwork.cacheKey() if self.custom_artwork is not None else 0)
        if self._launcher_cache_key!=key:
            pixmaps=[]
            for renderer in (self.paint_launcher_original,self.paint_launcher_glyph):
                pix=QPixmap(pixels,pixels);pix.fill(Qt.GlobalColor.transparent)
                qp=QPainter(pix);qp.setRenderHint(QPainter.RenderHint.Antialiasing)
                qp.translate(pixels/2,pixels/2);qp.scale(pixels/100,pixels/100)
                renderer(qp);qp.end();pixmaps.append(pix)
            self._launcher_cache_key=key;self._launcher_pixmaps=tuple(pixmaps)
        pose=launcher_math.launcher_pose(self.launcher_style,self.phase)
        p.save();p.translate(self.width()/2,self.height()/2);p.scale(size/100,size/100)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        for pix,prefix in zip(self._launcher_pixmaps,('original','glyph')):
            opacity=pose[prefix+'Opacity']
            if opacity<=0.:continue
            p.save();p.setOpacity(opacity);p.rotate(pose[prefix+'Rotation']);scale=pose[prefix+'Scale'];p.scale(scale,scale)
            p.drawPixmap(QRectF(-48,-48,96,96),pix,QRectF(pix.rect()));p.restore()
        p.restore()

    def paint_launcher_original(self,p):
        cream=QColor('#eee3c5')
        # A small neutral cat-head silhouette stands in for the live theme icon.
        p.save();head=QPainterPath(QPointF(-29,-12));head.lineTo(-33,-39);head.lineTo(-10,-27);head.quadTo(0,-31,10,-27);head.lineTo(33,-39);head.lineTo(29,-12);head.cubicTo(40,20,18,37,0,37);head.cubicTo(-18,37,-40,20,-29,-12);head.closeSubpath();p.setPen(Qt.PenStyle.NoPen);p.setBrush(cream);p.drawPath(head)
        p.setPen(QPen(QColor('#303943'),3,Qt.PenStyle.SolidLine,Qt.PenCapStyle.RoundCap));p.drawLine(QPointF(-16,0),QPointF(-7,0));p.drawLine(QPointF(7,0),QPointF(16,0));p.setPen(QPen(QColor('#303943'),2.5));p.drawLine(QPointF(-3,12),QPointF(0,15));p.drawLine(QPointF(0,15),QPointF(3,12));p.restore()
    def paint_launcher_glyph(self,p):
        if self.custom_artwork is not None:
            self.draw_custom_artwork(p,0,0,96);return
        gold=QColor('#d5b46b'); cream=QColor('#eee3c5'); sage=QColor('#6e9a8d'); teal=QColor(self.custom_color or self.default_color or '#62b8a9')
        p.save();p.setPen(Qt.PenStyle.NoPen);p.setBrush(cream)
        def poly(points,color,stroke=None,width=2):
            path=QPainterPath(QPointF(*points[0]))
            for point in points[1:]:path.lineTo(QPointF(*point))
            path.closeSubpath();p.setBrush(QColor(color));p.setPen(QPen(QColor(stroke),width) if stroke else Qt.PenStyle.NoPen);p.drawPath(path)
        def line(points,color,width=4):
            path=QPainterPath(QPointF(*points[0]))
            for point in points[1:]:path.lineTo(QPointF(*point))
            p.setBrush(Qt.BrushStyle.NoBrush);p.setPen(QPen(QColor(color),width,Qt.PenStyle.SolidLine,Qt.PenCapStyle.RoundCap,Qt.PenJoinStyle.RoundJoin));p.drawPath(path)
        def circle(x,y,r,color,stroke=None,width=2):
            p.setBrush(QColor(color) if color else Qt.BrushStyle.NoBrush);p.setPen(QPen(QColor(stroke),width) if stroke else Qt.PenStyle.NoPen);p.drawEllipse(QPointF(x,y),r,r)
        key=self.launcher_style
        if key=='pars-paw':
            for x,y,r in [(-23,-20,9),(-8,-30,9),(9,-30,9),(24,-20,8)]:circle(x,y,r,cream)
            poly([(-22,8),(-12,-5),(0,-8),(12,-5),(22,8),(18,27),(0,20),(-18,27)],self.custom_color or '#d5b46b')
        elif key in ('pars-iris','anadolu-rozeti'):
            for i in range(8):
                p.save();p.rotate(i*45);p.setBrush(gold if i%2==0 else cream);p.drawEllipse(QRectF(-6,-38,12,23));p.restore()
            circle(0,0,9,teal)
        elif key=='pars-pixel':
            for y in range(3):
                for x in range(3):p.setBrush(teal if (x,y)==(2,2) else (gold if (x+y)%2 else cream));p.drawRoundedRect(QRectF(-31+x*21,-31+y*21,17,17),4,4)
        elif key in ('pars-fold','pars-prism'):
            poly([(0,-39),(35,-14),(0,0)],gold.name());poly([(0,-39),(-35,-14),(0,0)],cream.name());poly([(-35,-14),(0,0),(0,39)],sage.name());poly([(35,-14),(0,0),(0,39)],teal.name())
        elif key=='pars-nova':
            poly([(0,-42),(9,-9),(42,0),(9,9),(0,42),(-9,9),(-42,0),(-9,-9)],gold.name());circle(0,0,6,teal.name())
        elif key in ('pars-cascade','pars-lift'):
            for i,col in enumerate((sage,gold,cream)):
                p.setBrush(col);p.setPen(Qt.PenStyle.NoPen);p.drawRoundedRect(QRectF(-31+i*4,-29+i*16,62-i*8,43),7,7)
        elif key=='pars-bloom':
            for i in range(4):p.save();p.rotate(i*90);p.setBrush(cream);p.drawEllipse(QRectF(-8,-38,16,31));p.restore()
            circle(0,0,8,gold.name())
        elif key=='pars-eclipse':
            circle(-2,0,34,gold.name());circle(13,-12,29,'#202b33');line([(28,-23),(34,-14),(37,-2)],teal.name(),3)
        elif key in ('pars-flux','pars-linkage'):
            path=QPainterPath(QPointF(-40,0));path.cubicTo(-22,-34,-5,-34,0,0);path.cubicTo(8,34,26,34,40,0);path.cubicTo(25,-34,8,-34,0,0);path.cubicTo(-8,34,-25,34,-40,0)
            p.setBrush(Qt.BrushStyle.NoBrush);p.setPen(QPen(teal if key=='pars-flux' else gold,7,Qt.PenStyle.SolidLine,Qt.PenCapStyle.RoundCap));p.drawPath(path)
        elif key=='pars-helix':
            path=QPainterPath(QPointF(-22,-40));path.cubicTo(-22,-10,22,-10,22,0);path.cubicTo(22,10,-22,10,-22,40);p.setBrush(Qt.BrushStyle.NoBrush);p.setPen(QPen(cream,5,Qt.PenStyle.SolidLine,Qt.PenCapStyle.RoundCap));p.drawPath(path)
            path2=QPainterPath(QPointF(22,-40));path2.cubicTo(22,-10,-22,-10,-22,0);path2.cubicTo(-22,10,22,10,22,40);p.setPen(QPen(teal,5,Qt.PenStyle.SolidLine,Qt.PenCapStyle.RoundCap));p.drawPath(path2)
            for y in (-27,-13,0,13,27):line([(-15,y),(15,y)],gold.name(),2)
        elif key=='pars-compass':
            circle(0,0,37,None,cream.name(),3);poly([(0,-34),(12,13),(0,5)],teal.name());poly([(0,34),(-12,-13),(0,-5)],gold.name())
        elif key=='pars-pulse':
            line([(-42,0),(-20,0),(-9,-22),(2,28),(15,-31),(25,0),(42,0)],teal.name(),5)
        elif key=='pars-portal':
            path=QPainterPath(QPointF(-25,36));path.lineTo(-25,-4);path.cubicTo(-25,-45,25,-45,25,-4);path.lineTo(25,36);p.setBrush(Qt.BrushStyle.NoBrush);p.setPen(QPen(cream,5));p.drawPath(path);line([(0,27),(0,-17),(-12,-5)],teal.name(),5);line([(0,-17),(12,-5)],teal.name(),5)
        elif key=='pars-signature':
            path=QPainterPath(QPointF(-25,38));path.lineTo(-25,-37);path.lineTo(8,-37);path.cubicTo(45,-37,45,7,8,7);path.lineTo(-22,7);p.setBrush(Qt.BrushStyle.NoBrush);p.setPen(QPen(cream,8,Qt.PenStyle.SolidLine,Qt.PenCapStyle.RoundCap));p.drawPath(path);line([(0,32),(34,20)],teal.name(),6)
        elif key=='bilge-feneri':
            circle(0,-2,20,None,gold.name(),4);p.drawRoundedRect(QRectF(-10,15,20,17),4,4);line([(-10,39),(10,39)],cream.name(),3)
            for i in range(8):p.save();p.rotate(i*45);line([(0,-31),(0,-40)],teal.name(),3);p.restore()
        elif key=='ozgur-kanat':
            poly([(-2,0),(-24,-29),(-42,-33),(-32,-8),(-43,2),(-18,23),(-2,10)],gold.name());poly([(2,0),(24,-29),(42,-33),(32,-8),(43,2),(18,23),(2,10)],cream.name());line([(-23,-23),(-5,1)],sage.name(),2);line([(23,-23),(5,1)],teal.name(),2)
        elif key=='acik-kaynak-agi':
            pts=[(0,0),(-31,-29),(31,-29),(-35,29),(35,29),(0,-42),(0,42)]
            for point in pts[1:]:line([(0,0),point],gold.name(),2)
            for i,point in enumerate(pts):circle(point[0],point[1],6,teal.name() if i==0 else cream.name())
        elif key=='bilge-sayfalari':
            poly([(0,-22),(-38,-34),(-38,27),(0,38)],cream.name());poly([(0,-22),(38,-34),(38,27),(0,38)],gold.name());line([(-29,-17),(-8,-10)],sage.name(),2);line([(8,-10),(29,-17)],teal.name(),2);line([(0,-22),(0,38)],'#303943',2)
        elif key=='pardus-kalkani':
            poly([(0,-42),(34,-28),(31,6),(0,42),(-31,6),(-34,-28)],cream.name());line([(-17,0),(-3,14),(20,-15)],teal.name(),5)
        elif key=='anadolu-ufku':
            circle(0,-16,18,gold.name());poly([(-43,21),(-19,-11),(-3,12),(15,-21),(43,21)],cream.name());poly([(-43,31),(-15,10),(3,27),(23,2),(43,31)],sage.name());line([(-42,39),(42,39)],teal.name(),3)
        elif key in launcher_math.EMBLEMS:
            emblem=launcher_math.emblem_geometry(key)
            color='#FFFFFF' if emblem['flag'] else self.custom_color or '#F5F7FA'
            if emblem['flag']:
                x,y,w,h=emblem['flag'];p.fillRect(QRectF(x-50,y-50,w,h),QColor('#E30A17'))
            poly([(x-50,y-50) for x,y in emblem['crescent']],color)
            if emblem['star']:poly([(x-50,y-50) for x,y in emblem['star']],color)
        else:
            circle(0,0,30,None,cream.name(),4);circle(0,0,7,teal.name())
        p.restore()

    def set_custom_color(self,color):
        if self.custom_color!=color:self.custom_color=color; self.update()

    def set_default_color(self,color):
        if self.default_color!=color:self.default_color=color; self.update()

    def palette_accent(self):
        c=QColor(self.custom_color or self.default_color) if (self.custom_color or self.default_color) else self.palette_color()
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
