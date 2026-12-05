// SPDX-License-Identifier: GPL-2.0-or-later
// KWin 6.3.6: independent, gesture-only, small scene overlay.
#include "effect/effect.h"
#include "effect/effecthandler.h"
#include "core/output.h"
#include "virtualdesktops.h"
#include "core/colorspace.h"
#include "core/rendertarget.h"
#include "core/renderviewport.h"
#include "opengl/glshader.h"
#include "opengl/glshadermanager.h"
#include "opengl/gltexture.h"
#include "wind_geometry.h"
#include <epoxy/gl.h>
#include <QColor>
#include <QImage>
#include <QPainter>
#include <QPainterPath>
#include <QLinearGradient>
#include <QMatrix4x4>
#include <QVector4D>
#include <QSettings>
#include <QStandardPaths>
#include <QVariantAnimation>
#include <QElapsedTimer>
#include <QTimer>
#include <memory>

namespace KWin {
class WindShiftEffect final : public Effect {
    Q_OBJECT
    Q_PROPERTY(int positionGeometryRevision READ positionGeometryRevision CONSTANT)
public:
    int positionGeometryRevision() const {return 1;}
    WindShiftEffect() {
        connect(effects,&EffectsHandler::desktopChanging,this,[this](VirtualDesktop *desktop,QPointF offset,EffectWindow *window){if(window){clear();return;}gesture(desktop,offset);});
        connect(effects,&EffectsHandler::desktopChanged,this,[this](VirtualDesktop*,VirtualDesktop*,EffectWindow *window){if(window)clear();else finish(false);});
        connect(effects,&EffectsHandler::desktopChangingCancelled,this,[this]{finish(true);});
        connect(effects,&EffectsHandler::screenLockingChanged,this,[this](bool locked){if(locked)clear();});
        m_tail.setStartValue(0.);m_tail.setEndValue(1.);m_tail.setEasingCurve(QEasingCurve::OutCubic);
        connect(&m_tail,&QVariantAnimation::valueChanged,this,[this](const QVariant &v){
            double t=v.toDouble();m_progress=m_from+(m_to-m_from)*t;m_alpha=m_fromAlpha*(1-t);damage();
        });
        connect(&m_tail,&QVariantAnimation::finished,this,[this]{m_active=false;m_alpha=0.;damage();});
        // Fail-safe only while a gesture is ongoing. No recurring idle work.
        m_guard.setSingleShot(true);m_guard.setInterval(1800);
        connect(&m_guard,&QTimer::timeout,this,[this]{finish(true);});
    }
    ~WindShiftEffect() override {
        m_guard.stop();m_tail.stop();if(m_active)damage();
        if(m_texture && effects->makeOpenGLContextCurrent())m_texture.reset();
    }
    static bool supported(){return effects && effects->waylandDisplay() && effects->isOpenGLCompositing();}
    bool isActive() const override {return m_active && !effects->isScreenLocked() && effects->animationsSupported() && effects->animationTimeFactor()>0;}
    // Run ahead of Slide so our post-paint overlay is composed after it.
    int requestedEffectChainPosition() const override {return 5;}
    void paintScreen(const RenderTarget &target,const RenderViewport &viewport,int mask,const QRegion &region,Output *screen) override {
        effects->paintScreen(target,viewport,mask,region,screen);
        if(!isActive() || !screen || m_alpha<=.001)return;
        if(m_dirty || !m_texture){
            auto texture=GLTexture::upload(sprite());
            if(!texture){clear();return;}
            texture->setFilter(GL_LINEAR);texture->setWrapMode(GL_CLAMP_TO_EDGE);m_texture=std::move(texture);m_dirty=false;
        }
        auto a=area(screen);QRectF bounds(a.x,a.y,a.w,a.h);
        if(bounds.isEmpty())return;
        QRegion clip=region==infiniteRegion()?QRegion(bounds.toAlignedRect()):region.intersected(bounds.toAlignedRect());
        if(clip.isEmpty())return;
        auto mapped=viewport.mapToRenderTarget(clip);
        glEnable(GL_SCISSOR_TEST);glEnable(GL_BLEND);glBlendFunc(GL_ONE,GL_ONE_MINUS_SRC_ALPHA);
        auto shader=ShaderManager::instance()->pushShader(ShaderTrait::MapTexture|ShaderTrait::Modulate|ShaderTrait::TransformColorspace);
        shader->setColorspaceUniforms(ColorDescription::sRGB,target.colorDescription(),RenderingIntent::Perceptual);
        for(auto s:ParsWind::strokes(m_progress,m_alpha,m_direction,m_style)){
            if(s.opacity<.004)continue;
            float alpha=float(s.opacity);shader->setUniform(GLShader::Vec4Uniform::ModulationConstant,QVector4D(alpha,alpha,alpha,alpha));
            QRectF g(a.x+s.x*a.w,a.y+s.y*a.h,s.w*a.w,s.h*a.h);
            QMatrix4x4 mvp=viewport.projectionMatrix();mvp.translate(g.x()*viewport.scale(),g.y()*viewport.scale());
            if(m_direction<0){mvp.translate(g.width()*viewport.scale(),0);mvp.scale(-1,1);}
            shader->setUniform(GLShader::Mat4Uniform::ModelViewProjectionMatrix,mvp);
            m_texture->render(mapped,g.size()*viewport.scale(),true);
        }
        ShaderManager::instance()->popShader();glDisable(GL_BLEND);glDisable(GL_SCISSOR_TEST);
    }
private:
    ParsWind::Area area(Output *o) const {auto g=o->geometry();return ParsWind::area(g.x(),g.y(),g.width(),g.height(),m_position,m_small);}
    void damage(){for(auto *o:effects->screens()){auto a=area(o);effects->addRepaint(QRectF(a.x,a.y,a.w,a.h).toAlignedRect());}}
    void settings(){
        QSettings cfg(QStandardPaths::writableLocation(QStandardPaths::ConfigLocation)+QStringLiteral("/pars-motion-wind.ini"),QSettings::IniFormat);
        QString style=cfg.value(QStringLiteral("style"),QStringLiteral("aero")).toString();int next=style==QStringLiteral("gale")?1:style==QStringLiteral("veil")?2:0;
        QColor color(cfg.value(QStringLiteral("color"),QStringLiteral("#E6F5FF")).toString());if(!color.isValid())color=QColor("#E6F5FF");
        m_strength=std::clamp(cfg.value(QStringLiteral("intensity"),65).toInt(),15,100)/100.;
        bool ok=false;int position=cfg.value(QStringLiteral("position"),8).toInt(&ok);
        if(!ok || position<1 || position>9)position=8;
        bool small=cfg.value(QStringLiteral("size"),QStringLiteral("medium")).toString()==QStringLiteral("small");
        if(position!=m_position || small!=m_small){damage();m_position=position;m_small=small;damage();}
        if(next!=m_style || color!=m_color){m_style=next;m_color=color;m_dirty=true;}
    }
    void clear(){
        bool wasActive=m_active;m_tracking=false;m_guard.stop();m_tail.stop();m_active=false;m_alpha=0.;if(wasActive)damage();
    }
    void gesture(VirtualDesktop *desktop,QPointF offset){
        if(!desktop || effects->isScreenLocked() || !effects->animationsSupported() || effects->animationTimeFactor()<=0){clear();return;}
        int direction=ParsWind::direction(offset.x(),offset.y());
        if(!direction){if(std::abs(offset.y())>std::abs(offset.x()) || !m_tracking)clear();else {m_progress=0.;m_alpha=0.;damage();}return;}
        auto target=offset.x()>0?effects->desktopToRight(desktop,effects->optionRollOverDesktops()):effects->desktopToLeft(desktop,effects->optionRollOverDesktops());
        if(!target || target==desktop){clear();return;}

        double p=std::clamp(std::abs(offset.x()),0.,1.);
        if(!m_tracking){if(m_active)damage();m_tail.stop();settings();m_tracking=true;m_active=true;m_clock.start();m_last=p;m_speed=0.;}
        double dt=std::max(1.,double(m_clock.restart()));m_speed=.75*m_speed+.25*std::min(1.,std::abs(p-m_last)*140./dt);m_last=p;
        m_direction=direction;
        m_progress=p;m_alpha=m_strength*(.60+.40*m_speed)*std::min(1.,p*8.);m_guard.start();damage();
    }
    void finish(bool cancel){
        if(!m_tracking)return;m_tracking=false;m_guard.stop();m_tail.stop();
        if(!m_active || m_alpha<=.001 || effects->isScreenLocked() || !effects->animationsSupported() || effects->animationTimeFactor()<=0){m_active=false;m_alpha=0;damage();return;}
        m_from=m_progress;m_to=cancel?0.:1.;m_fromAlpha=m_alpha;
        m_tail.setDuration(std::clamp(int(220*effects->animationTimeFactor()),1,500));m_tail.start();
    }
    QImage sprite() const {
        QImage image(192,64,QImage::Format_ARGB32_Premultiplied);image.fill(Qt::transparent);QPainter p(&image);p.setRenderHint(QPainter::Antialiasing);
        QLinearGradient fade(0,0,192,0);QColor transparent=m_color;transparent.setAlpha(0);QColor bright=m_color;bright.setAlpha(230);
        fade.setColorAt(0,transparent);fade.setColorAt(.28,bright);fade.setColorAt(.76,bright);fade.setColorAt(1,transparent);
        QPainterPath path;path.moveTo(5,38);path.cubicTo(52,11,99,40,150,25);path.cubicTo(174,18,181,9,188,13);
        if(m_style==1){QPen pen(QBrush(fade),13,Qt::SolidLine,Qt::RoundCap);p.setPen(pen);p.drawPath(path);p.setPen(QPen(QBrush(fade),3,Qt::SolidLine,Qt::RoundCap));path.translate(0,13);p.drawPath(path);}
        else if(m_style==2){QPainterPath veil=path;veil.cubicTo(135,54,65,50,5,38);QColor soft=m_color;soft.setAlpha(85);p.fillPath(veil,soft);p.setPen(QPen(QBrush(fade),2.5,Qt::SolidLine,Qt::RoundCap));p.drawPath(path);}
        else {p.setPen(QPen(QBrush(fade),3.8,Qt::SolidLine,Qt::RoundCap));p.drawPath(path);QPainterPath shortLine;shortLine.moveTo(47,49);shortLine.cubicTo(72,40,93,50,120,44);p.setPen(QPen(QBrush(fade),2,Qt::SolidLine,Qt::RoundCap));p.drawPath(shortLine);}
        return image;
    }
    std::unique_ptr<GLTexture> m_texture;QVariantAnimation m_tail;QTimer m_guard;QElapsedTimer m_clock;
    QColor m_color=QColor("#E6F5FF");int m_style=0,m_direction=1,m_position=8;bool m_small=false,m_active=false,m_tracking=false,m_dirty=true;
    double m_progress=0.,m_alpha=0.,m_strength=.65,m_last=0.,m_speed=0.,m_from=0.,m_to=0.,m_fromAlpha=0.;
};
}
KWIN_EFFECT_FACTORY_SUPPORTED(KWin::WindShiftEffect,"parswindshift.json",return KWin::WindShiftEffect::supported();)
#include "wind_shift.moc"
