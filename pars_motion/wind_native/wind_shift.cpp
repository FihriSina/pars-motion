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
#include "wind_organic.h"
#include "wind_edges.h"
#include <epoxy/gl.h>
#include <QColor>
#include <QDebug>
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
    Q_PROPERTY(int windTimingRevision READ windTimingRevision CONSTANT)
    Q_PROPERTY(int windArtworkRevision READ windArtworkRevision CONSTANT)
    Q_PROPERTY(int windStyleCount READ windStyleCount CONSTANT)
    Q_PROPERTY(int windOrganicRevision READ windOrganicRevision CONSTANT)
    Q_PROPERTY(bool organicWindActive READ organicWindActive)
    Q_PROPERTY(qulonglong organicWindUploads READ organicWindUploads)
    Q_PROPERTY(int activeWindStyle READ activeWindStyle)
    Q_PROPERTY(qulonglong windGestureCount READ windGestureCount)
    Q_PROPERTY(qulonglong windVisibleFrames READ windVisibleFrames)
    Q_PROPERTY(qulonglong windPaintFrames READ windPaintFrames)
public:
    int positionGeometryRevision() const {return 1;}
    int windTimingRevision() const {return 1;}
    int windArtworkRevision() const {return 4;}
    int windStyleCount() const {return ParsWind::StyleCount;}
    int activeWindStyle() const {return m_style;}
    int windOrganicRevision() const {return 1;}
    bool organicWindActive() const {return m_organic;}
    qulonglong organicWindUploads() const {return m_organicUploads;}
    qulonglong windGestureCount() const {return m_gestureCount;}
    qulonglong windVisibleFrames() const {return m_visibleFrames;}
    qulonglong windPaintFrames() const {return m_paintFrames;}
    QString debug(const QString &parameter) const override {
        if(parameter!=QStringLiteral("preview-left") && parameter!=QStringLiteral("preview-right"))return QStringLiteral("Use preview-left or preview-right");
        auto *self=const_cast<WindShiftEffect*>(this);
        if(!self->allowed() || self->m_timing.tracking)return QStringLiteral("blocked");
        self->clear();self->settings();self->m_direction=parameter==QStringLiteral("preview-left")?-1:1;self->m_speed=1.;
        if(!self->m_timing.begin(effects->animationTimeFactor()))return QStringLiteral("blocked");
        self->m_timing.finish(false,effects->animationTimeFactor());self->startAnimation();
        return QStringLiteral("started");
    }
    WindShiftEffect() {
        qInfo("PARS_WIND_ARTWORK_V1");qInfo("PARS_WIND_ARTWORK_V2");qInfo("PARS_WIND_ARTWORK_V3");qInfo("PARS_WIND_ARTWORK_V4");qInfo("PARS_WIND_ORGANIC_V1");
        connect(effects,&EffectsHandler::desktopChanging,this,[this](VirtualDesktop *desktop,QPointF offset,EffectWindow *window){if(window){clear();return;}gesture(desktop,offset);});
        connect(effects,&EffectsHandler::desktopChanged,this,[this](VirtualDesktop*,VirtualDesktop*,EffectWindow *window){if(window)clear();else finish(false);});
        connect(effects,&EffectsHandler::desktopChangingCancelled,this,[this]{finish(true);});
        connect(effects,&EffectsHandler::screenLockingChanged,this,[this](bool locked){if(locked)clear();});
        m_animation.setStartValue(0.);m_animation.setEndValue(1.);m_animation.setEasingCurve(QEasingCurve::Linear);
        connect(&m_animation,&QVariantAnimation::valueChanged,this,[this](const QVariant &v){
            if(m_restarting || !m_timing.active)return;
            if(!allowed()){clear();return;}
            m_timing.tick(v.toDouble(),m_strength*(.75+.25*m_speed));updateStrokes();
        });
        connect(&m_animation,&QVariantAnimation::finished,this,[this]{m_timing.complete();updateStrokes();});
        // Fail-safe only while a gesture is ongoing. No recurring idle work.
        m_guard.setSingleShot(true);m_guard.setInterval(1800);
        connect(&m_guard,&QTimer::timeout,this,[this]{finish(true);});
    }
    ~WindShiftEffect() override {
        m_guard.stop();m_animation.stop();if(m_visible)damage();
        if(effects->makeOpenGLContextCurrent())resetTextures();
    }
    static bool supported(){return effects && effects->waylandDisplay() && effects->isOpenGLCompositing();}
    bool isActive() const override {return m_timing.active && allowed();}
    // Run ahead of Slide so our post-paint overlay is composed after it.
    int requestedEffectChainPosition() const override {return 5;}
    void paintScreen(const RenderTarget &target,const RenderViewport &viewport,int mask,const QRegion &region,Output *screen) override {
        effects->paintScreen(target,viewport,mask,region,screen);
        if(!isActive() || !screen || !m_visible)return;
        auto a=area(screen);QRectF bounds(a.x,a.y,a.w,a.h);
        if(bounds.isEmpty())return;
        QRegion clip=region==infiniteRegion()?QRegion(bounds.toAlignedRect()):region.intersected(bounds.toAlignedRect());
        if(clip.isEmpty())return;
        // A non-intersecting output never needs a texture upload or GL work.
        // Only one texture per visited deformation phase, shared by all
        // visible strokes and monitors. No frame generation in lightweight mode.
        if(m_dirty){resetTextures();m_dirty=false;}
        const int frame=m_organic?ParsWind::organicFrame(m_timing.phase):-1;
        auto &cached=frame<0?m_texture:m_organicTextures[frame];
        if(!cached){
            auto texture=GLTexture::upload(sprite(frame));
            if(!texture){clear();return;}
            texture->setFilter(GL_LINEAR);texture->setWrapMode(GL_CLAMP_TO_EDGE);cached=std::move(texture);
            if(frame>=0)++m_organicUploads;
        }
        auto mapped=viewport.mapToRenderTarget(clip);
        ++m_paintFrames;
        glEnable(GL_SCISSOR_TEST);glEnable(GL_BLEND);glBlendFunc(GL_ONE,GL_ONE_MINUS_SRC_ALPHA);
        auto shader=ShaderManager::instance()->pushShader(ShaderTrait::MapTexture|ShaderTrait::Modulate|ShaderTrait::TransformColorspace);
        shader->setColorspaceUniforms(ColorDescription::sRGB,target.colorDescription(),RenderingIntent::Perceptual);
        for(const auto &s:m_strokes){
            if(s.opacity<.004)continue;
            float alpha=float(s.opacity);shader->setUniform(GLShader::Vec4Uniform::ModulationConstant,QVector4D(alpha,alpha,alpha,alpha));
            QRectF g(a.x+s.x*a.w,a.y+s.y*a.h,s.w*a.w,s.h*a.h);
            QMatrix4x4 mvp=viewport.projectionMatrix();mvp.translate(g.x()*viewport.scale(),g.y()*viewport.scale());
            if(m_direction<0){mvp.translate(g.width()*viewport.scale(),0);mvp.scale(-1,1);}
            shader->setUniform(GLShader::Mat4Uniform::ModelViewProjectionMatrix,mvp);
            cached->render(mapped,g.size()*viewport.scale(),true);
        }
        ShaderManager::instance()->popShader();glDisable(GL_BLEND);glDisable(GL_SCISSOR_TEST);
    }
private:
    void resetTextures(){m_texture.reset();for(auto &texture:m_organicTextures)texture.reset();}
    ParsWind::Area area(Output *o) const {auto g=o->geometry();return ParsWind::area(g.x(),g.y(),g.width(),g.height(),m_position,m_small);}
    void damage(){for(auto *o:effects->screens()){auto a=area(o);effects->addRepaint(QRectF(a.x,a.y,a.w,a.h).toAlignedRect());}}
    bool allowed() const {return !effects->isScreenLocked() && effects->animationsSupported() && effects->animationTimeFactor()>0;}
    void updateStrokes(){
        const bool wasVisible=m_visible;
        m_strokes=ParsWind::strokes(m_timing.phase,m_timing.alpha,m_direction,m_style);
        m_visible=std::any_of(m_strokes.begin(),m_strokes.end(),[](const auto &s){return s.opacity>=.004;});
        // Calculate once per frame, reuse on every output, and clean the last frame once.
        if(m_visible)++m_visibleFrames;
        if(wasVisible || m_visible)damage();
    }
    void startAnimation(){
        m_animation.stop();m_restarting=true;
        m_animation.setDuration(m_timing.durationMs);m_animation.setCurrentTime(0);
        m_restarting=false;m_animation.start();
    }
    bool settings(){
        QSettings cfg(QStandardPaths::writableLocation(QStandardPaths::ConfigLocation)+QStringLiteral("/pars-motion-wind.ini"),QSettings::IniFormat);
        QString style=cfg.value(QStringLiteral("style"),QStringLiteral("aero")).toString();int next=style==QStringLiteral("gale")?1:style==QStringLiteral("veil")?2:style==QStringLiteral("anime-wind")?3:style==QStringLiteral("anime-waves")?4:style==QStringLiteral("wave")?5:style==QStringLiteral("anime-gust")?6:style==QStringLiteral("tidal-crest")?7:style==QStringLiteral("silk-current")?8:style==QStringLiteral("blue-breaker")?9:style==QStringLiteral("foam-twins")?10:style==QStringLiteral("kanagawa-crest")?11:0;
        QColor color(cfg.value(QStringLiteral("color"),QStringLiteral("#E6F5FF")).toString());if(!color.isValid())color=QColor("#E6F5FF");
        const double strength=std::clamp(cfg.value(QStringLiteral("intensity"),65).toInt(),15,100)/100.;
        bool ok=false;int position=cfg.value(QStringLiteral("position"),8).toInt(&ok);
        if(!ok || position<1 || position>9)position=8;
        bool small=cfg.value(QStringLiteral("size"),QStringLiteral("medium")).toString()==QStringLiteral("small");
        const bool organic=cfg.value(QStringLiteral("organic"),QStringLiteral("false")).toString().trimmed().toLower()==QStringLiteral("true");
        const bool changed=organic!=m_organic || position!=m_position || small!=m_small || next!=m_style || color!=m_color || strength!=m_strength;
        if(position!=m_position || small!=m_small){if(m_visible)damage();m_position=position;m_small=small;}
        if(next!=m_style || color!=m_color){m_style=next;m_color=color;m_dirty=true;}
        if(m_organic && !organic)m_dirty=true; // release advanced cache on next active paint
        m_organic=organic;m_strength=strength;return changed;
    }
    void clear(){
        if(!m_timing.active && !m_timing.tracking && !m_visible)return;
        m_guard.stop();m_animation.stop();m_timing.clear();updateStrokes();
    }
    void gesture(VirtualDesktop *desktop,QPointF offset){
        if(!desktop || !allowed()){clear();return;}
        int direction=ParsWind::direction(offset.x(),offset.y());
        if(!direction){
            if(!std::isfinite(offset.x()) || !std::isfinite(offset.y()) || std::abs(offset.y())>std::abs(offset.x()))clear();
            else if(m_timing.tracking)m_guard.start();
            return;
        }
        auto target=offset.x()>0?effects->desktopToRight(desktop,effects->optionRollOverDesktops()):effects->desktopToLeft(desktop,effects->optionRollOverDesktops());
        if(!target || target==desktop){clear();return;}
        const double p=std::clamp(std::abs(offset.x()),0.,1.);
        const bool sameDirection=direction==m_direction;
        if(!m_timing.tracking || !sameDirection){
            ++m_gestureCount;
            const bool changed=!m_timing.tracking && settings();
            m_clock.start();m_last=p;m_direction=direction;
            const bool restart=m_timing.begin(effects->animationTimeFactor(),sameDirection&&!changed);
            // Same-direction rapid swipes may retain an early running burst.
            // A real reversal starts one fresh burst, never a second animation.
            if(restart){m_speed=0.;updateStrokes();startAnimation();}
        } else {
            const double dt=std::max(1.,double(m_clock.restart()));
            m_speed=.75*m_speed+.25*std::min(1.,std::abs(p-m_last)*140./dt);m_last=p;
        }
        // Input events only update velocity/guard, not phase or repaint frequency.
        m_guard.start();
    }
    void finish(bool cancel){
        if(!m_timing.tracking)return;
        m_guard.stop();
        if(!allowed()){clear();return;}
        if(m_timing.finish(cancel,effects->animationTimeFactor()))startAnimation();
        else if(!m_timing.active){m_animation.stop();updateStrokes();}
        // A successful desktop change leaves the independently timed burst running.
    }
    static const QImage &waveEdgeMask() {
        // One CPU mask, no per-frame pixel loop and no extra GPU texture.
        static const QImage mask=[] {
            QImage result(384,128,QImage::Format_ARGB32_Premultiplied);
            for(int y=0;y<result.height();++y){
                auto *row=reinterpret_cast<QRgb *>(result.scanLine(y));
                for(int x=0;x<result.width();++x){
                    const int a=int(ParsWind::waveEdgeAlpha((x+.5)/2.,(y+.5)/2.)*255.+.5);
                    row[x]=qRgba(a,a,a,a);
                }
            }
            return result;
        }();
        return mask;
    }
    QImage sprite(int frame) const {
        const int resolution=m_style>=ParsWind::WaveFirst?2:1;
        QImage image(192*resolution,64*resolution,QImage::Format_ARGB32_Premultiplied);image.fill(Qt::transparent);QPainter p(&image);p.setRenderHint(QPainter::Antialiasing);p.scale(resolution,resolution);
        auto tone=[this](int index){const auto c=ParsWind::waveTone(m_style,index,{m_color.red(),m_color.green(),m_color.blue()});return QColor(c.r,c.g,c.b);};
        QLinearGradient fade(0,0,192,0);QColor transparent=m_color;transparent.setAlpha(0);QColor bright=m_color;bright.setAlpha(230);
        fade.setColorAt(0,transparent);fade.setColorAt(.28,bright);fade.setColorAt(.76,bright);fade.setColorAt(1,transparent);
        QPainterPath path;path.moveTo(5,38);path.cubicTo(52,11,99,40,150,25);path.cubicTo(174,18,181,9,188,13);
        auto deform=[this,frame](QPainterPath shape){
            if(frame<0)return shape;
            for(int i=0;i<shape.elementCount();++i){const auto e=shape.elementAt(i);const auto v=ParsWind::organicPoint(m_style,frame,e.x,e.y);shape.setElementPositionAt(i,v.x,v.y);}
            return shape;
        };
        if(m_style>=3 && m_style<ParsWind::StyleCount){
            QPainterPath art;
            // The exact same vector commands are read by the Python preview.
            switch(m_style){
#define PARS_STYLE(n) case n: {
#define PARS_MOVE(x,y) art=QPainterPath(QPointF(x,y));
#define PARS_CUBIC(a,b,c,d,e,f) art.cubicTo(a,b,c,d,e,f);
#define PARS_CLOSE() art.closeSubpath();
#define PARS_FILL(a) p.fillPath(deform(art),QBrush(fade));
#define PARS_STROKE(w) p.setPen(QPen(QBrush(fade),w,Qt::SolidLine,Qt::RoundCap));p.setBrush(Qt::NoBrush);p.drawPath(deform(art));
#define PARS_TONE(n) p.fillPath(deform(art),tone(n));
#define PARS_LINE(n,w) p.setPen(QPen(QBrush(tone(n)),w,Qt::SolidLine,Qt::RoundCap));p.setBrush(Qt::NoBrush);p.drawPath(deform(art));
#define PARS_END() break; }
#include "wind_art.inc"
#undef PARS_STYLE
#undef PARS_MOVE
#undef PARS_CUBIC
#undef PARS_CLOSE
#undef PARS_FILL
#undef PARS_STROKE
#undef PARS_TONE
#undef PARS_LINE
#undef PARS_END
            }
        }
        else if(m_style==1){QPen pen(QBrush(fade),13,Qt::SolidLine,Qt::RoundCap);p.setPen(pen);p.drawPath(deform(path));p.setPen(QPen(QBrush(fade),3,Qt::SolidLine,Qt::RoundCap));path.translate(0,13);p.drawPath(deform(path));}
        else if(m_style==2){QPainterPath veil=path;veil.cubicTo(135,54,65,50,5,38);QColor soft=m_color;soft.setAlpha(85);p.fillPath(deform(veil),soft);p.setPen(QPen(QBrush(fade),2.5,Qt::SolidLine,Qt::RoundCap));p.drawPath(deform(path));}
        else {p.setPen(QPen(QBrush(fade),3.8,Qt::SolidLine,Qt::RoundCap));p.drawPath(deform(path));QPainterPath shortLine;shortLine.moveTo(47,49);shortLine.cubicTo(72,40,93,50,120,44);p.setPen(QPen(QBrush(fade),2,Qt::SolidLine,Qt::RoundCap));p.drawPath(deform(shortLine));}
        if(m_style>=ParsWind::WaveFirst){
            p.resetTransform();p.setCompositionMode(QPainter::CompositionMode_DestinationIn);
            p.drawImage(0,0,waveEdgeMask());
        }
        p.end();return image;
    }
    std::unique_ptr<GLTexture> m_texture;std::array<std::unique_ptr<GLTexture>,ParsWind::OrganicSteps+1> m_organicTextures;QVariantAnimation m_animation;QTimer m_guard;QElapsedTimer m_clock;
    ParsWind::Timeline m_timing;std::array<ParsWind::Stroke,5> m_strokes{};
    QColor m_color=QColor("#E6F5FF");int m_style=0,m_direction=1,m_position=8;bool m_small=false,m_organic=false,m_dirty=true,m_visible=false,m_restarting=false;
    double m_strength=.65,m_last=0.,m_speed=0.;
    qulonglong m_gestureCount=0,m_visibleFrames=0,m_paintFrames=0,m_organicUploads=0;
};
}
KWIN_EFFECT_FACTORY_SUPPORTED(KWin::WindShiftEffect,"parswindshift.json",return KWin::WindShiftEffect::supported();)
#include "wind_shift.moc"
