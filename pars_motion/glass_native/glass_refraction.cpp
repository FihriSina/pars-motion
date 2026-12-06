// SPDX-License-Identifier: GPL-2.0-or-later
// Experimental KWin 6.3.6 effect. Never replaces KWin Blur or changes a window's input.
#include "effect/effect.h"
#include "effect/effecthandler.h"
#include "core/rendertarget.h"
#include "core/renderviewport.h"
#include "opengl/glframebuffer.h"
#include "opengl/gltexture.h"
#include "opengl/glshader.h"
#include "opengl/glshadermanager.h"
#include "opengl/openglcontext.h"
#include "wayland/surface.h"
#include "wayland/blur.h"
#include "glass_budget.h"
#include <epoxy/gl.h>
#include <QDebug>
#include <QMatrix4x4>
#include <QRegion>
#include <QStringList>
#include <QVector2D>
#include <memory>

namespace KWin {
namespace {
constexpr auto captionMarker="Pars Motion Control Station Glass V10";
// Source framebuffer is already blurred by stock effect chain position 20.
// One displaced sample per rim fragment, no extra blur, no readback or noise.
constexpr auto fragment=R"GLSL(#version 140
uniform sampler2D sampler;
uniform vec2 logicalSize;
uniform vec2 texel;
in vec2 texcoord0;
out vec4 fragColor;
void main() {
    vec2 size=logicalSize;
    vec2 p=texcoord0*size-size*0.5;
    float r=52.0;
    vec2 q=abs(p)-size*0.5+vec2(r);
    float d=length(max(q,vec2(0.0)))+min(max(q.x,q.y),0.0)-r;
    // Stay strictly inside the native rounded mask. Centre is untouched.
    if(d>=-1.5 || d<=-12.0) discard;
    float depth=-d;
    vec2 n=(q.x>0.0 || q.y>0.0) ? normalize(max(q,vec2(0.0))+vec2(0.0001))*sign(p)
        : (q.x>q.y ? vec2(sign(p.x),0.0) : vec2(0.0,sign(p.y)));
    float t=1.0-smoothstep(2.0,12.0,depth);
    float a=smoothstep(1.5,3.5,depth)*t*0.82;
    vec2 uv=clamp(texcoord0-n*(6.0*t)/size,texel*0.5,vec2(1.0)-texel*0.5);
    vec3 c=texture(sampler,uv).rgb;
    fragColor=vec4(c*a,a);
}
)GLSL";
}
class ParsGlassRefraction final: public Effect {
    Q_OBJECT
    Q_PROPERTY(qulonglong renderedRims READ renderedRims)
    Q_PROPERTY(qulonglong copiedTexels READ copiedTexels)
public:
    ~ParsGlassRefraction() override {
        if(effects->makeOpenGLContextCurrent()){m_fbo.reset();m_texture.reset();m_shader.reset();}
    }
    static bool supported(){return effects && effects->waylandDisplay() && effects->isOpenGLCompositing() && effects->openglContext() && !effects->openglContext()->isSoftwareRenderer();}
    int requestedEffectChainPosition() const override {return 21;}
    bool blocksDirectScanout() const override {return false;}
    bool isActive() const override {
        if(!supported()||m_failed||effects->isScreenLocked()||effects->activeFullScreenEffect()||!effects->isEffectLoaded(QStringLiteral("blur")))return false;
        for(auto *w:effects->stackingOrder())if(matches(w))return true;
        return false;
    }
    qulonglong renderedRims() const{return m_draws;}
    qulonglong copiedTexels() const{return m_texels;}
    QString debug(const QString &) const override {
        return QStringLiteral("V10 experimental; draws=%1 copiedTexels=%2 failed=%3").arg(m_draws).arg(m_texels).arg(m_failed);
    }
    void drawWindow(const RenderTarget &target,const RenderViewport &viewport,EffectWindow *w,int mask,const QRegion &region,WindowPaintData &data) override {
        // Never suppress the native window, even when any check fails.
        if(matches(w) && !(mask & PAINT_WINDOW_TRANSFORMED) && data.xScale()==1.0 && data.yScale()==1.0 && data.xTranslation()==0.0 && data.yTranslation()==0.0 && w->opacity()*data.opacity()>=0.999)
            refract(target,viewport,w,region);
        effects->drawWindow(target,viewport,w,mask,region,data);
    }
private:
    static bool matches(const EffectWindow *w) {
        if(!w||!w->isWaylandClient()||!w->isAppletPopup()||!w->isVisible()||w->isDeleted()||w->isLockScreen()||w->caption()!=QString::fromLatin1(captionMarker))return false;
        const auto cls=w->windowClass().toLower().split(QLatin1Char(' '),Qt::SkipEmptyParts);
        return cls.contains(QStringLiteral("plasmashell"))||cls.contains(QStringLiteral("org.kde.plasmashell"));
    }
    bool prepare(QSize size) {
        if(!m_shader) {
            if(!epoxy_is_desktop_gl()||epoxy_gl_version()<31){m_failed=true;return false;}
            m_shader=ShaderManager::instance()->generateCustomShader(ShaderTrait::MapTexture,QByteArray(),QByteArray(fragment));
            if(!m_shader||!m_shader->isValid()){m_failed=true;return false;}
        }
        if(m_texture && m_fbo && m_texture->size()==size)return true;
        m_fbo.reset();m_texture.reset();
        m_texture=GLTexture::allocate(GL_RGBA8,size);
        if(!m_texture){m_failed=true;return false;}
        m_texture->setFilter(GL_LINEAR);m_texture->setWrapMode(GL_CLAMP_TO_EDGE);
        m_fbo=std::make_unique<GLFramebuffer>(m_texture.get());
        if(!m_fbo->valid()){m_fbo.reset();m_texture.reset();m_failed=true;return false;}
        return true;
    }
    void refract(const RenderTarget &target,const RenderViewport &viewport,EffectWindow *w,const QRegion &region) {
        const auto rect=w->frameGeometry().toAlignedRect();
        const auto sz=ParsGlass::textureSize(rect.width(),rect.height());
        // Conservative prototype: no multi-output crossing, rotation, HDR,
        // fractional output scaling, or sampling of partially painted frames.
        if(!sz.w||!sz.h||!target.texture()||target.texture()->internalFormat()!=GL_RGBA8||target.transform()!=OutputTransform::Normal||!viewport.renderRect().contains(QRectF(rect)))return;
        const double scale=viewport.scale();
        if(scale!=1.0&&scale!=2.0)return;
        if(!QRegion(rect).subtracted(region).isEmpty())return;
        // Require the actual rounded Wayland blur region, not only a title.
        auto *surface=w->surface();
        if(!surface || !surface->blur())return;
        QRegion nativeMask=surface->blur()->region();
        QRect local(QPoint(0,0),rect.size());
        if(nativeMask.isEmpty()||nativeMask.boundingRect()!=local||!nativeMask.contains(local.center())||nativeMask.contains(local.topLeft())||nativeMask.contains(local.topRight())||nativeMask.contains(local.bottomLeft())||nativeMask.contains(local.bottomRight()))return;
        // Cache a conservative superset of the shader's inward pixels. If
        // the actual compositor mask does not contain it, skip rather than
        // issuing a long list of per-scanline scissor draws.
        if(m_guardSize!=local.size()) {
            m_guardSize=local.size();m_guard=QRegion();
            for(int y=1;y<local.height()-1;++y) {
                const int x=ParsGlass::guardInset(y,local.height());
                m_guard+=QRect(x,y,local.width()-2*x,1);
            }
        }
        if(!m_guard.subtracted(nativeMask).isEmpty())return;
        if(!OpenGlContext::currentContext()||!OpenGlContext::currentContext()->supportsBlits())return;
        const int b=ParsGlass::Band;
        QRegion bands(QRect(rect.x(),rect.y(),rect.width(),b));
        bands+=QRect(rect.x(),rect.y()+rect.height()-b,rect.width(),b);
        bands+=QRect(rect.x(),rect.y()+b,b,rect.height()-2*b);
        bands+=QRect(rect.x()+rect.width()-b,rect.y()+b,b,rect.height()-2*b);
        auto clip=viewport.mapToRenderTarget(bands);
        if(clip.isEmpty()||clip.rectCount()>4)return;
        if(!prepare(QSize(sz.w,sz.h)))return;
        // At most one small GPU copy on naturally damaged full-popup frames.
        if(!m_fbo->blitFromRenderTarget(target,viewport,rect,QRect(0,0,sz.w,sz.h)))return;
        m_texels+=qulonglong(sz.w)*sz.h;
        // Match stock Blur's logical-to-device projection. Preserve GL blend
        // and scissor state for the next effect, never touch depth or input.
        GLboolean wasBlend=glIsEnabled(GL_BLEND),wasScissor=glIsEnabled(GL_SCISSOR_TEST);
        GLint srcRgb,dstRgb,srcAlpha,dstAlpha,eqRgb,eqAlpha,box[4],activeTexture,boundTexture;
        glGetIntegerv(GL_BLEND_SRC_RGB,&srcRgb);glGetIntegerv(GL_BLEND_DST_RGB,&dstRgb);
        glGetIntegerv(GL_BLEND_SRC_ALPHA,&srcAlpha);glGetIntegerv(GL_BLEND_DST_ALPHA,&dstAlpha);
        glGetIntegerv(GL_BLEND_EQUATION_RGB,&eqRgb);glGetIntegerv(GL_BLEND_EQUATION_ALPHA,&eqAlpha);
        glGetIntegerv(GL_SCISSOR_BOX,box);glGetIntegerv(GL_ACTIVE_TEXTURE,&activeTexture);
        glActiveTexture(GL_TEXTURE0);glGetIntegerv(GL_TEXTURE_BINDING_2D,&boundTexture);
        glEnable(GL_BLEND);glBlendEquation(GL_FUNC_ADD);glBlendFunc(GL_ONE,GL_ONE_MINUS_SRC_ALPHA);glEnable(GL_SCISSOR_TEST);
        {
            ShaderBinder binder(m_shader.get());
            QMatrix4x4 mvp=viewport.projectionMatrix();mvp.translate(rect.x()*scale,rect.y()*scale);
            m_shader->setUniform(GLShader::Mat4Uniform::ModelViewProjectionMatrix,mvp);
            m_shader->setUniform("sampler",0);
            m_shader->setUniform("logicalSize",QVector2D(rect.width(),rect.height()));
            m_shader->setUniform("texel",QVector2D(1.f/sz.w,1.f/sz.h));
            m_texture->render(clip,QSizeF(rect.size())*scale,true);
        }
        glBindTexture(GL_TEXTURE_2D,boundTexture);glActiveTexture(activeTexture);
        glBlendFuncSeparate(srcRgb,dstRgb,srcAlpha,dstAlpha);glBlendEquationSeparate(eqRgb,eqAlpha);
        if(!wasBlend)glDisable(GL_BLEND);glScissor(box[0],box[1],box[2],box[3]);if(!wasScissor)glDisable(GL_SCISSOR_TEST);
        ++m_draws;
        if(m_draws==1)qInfo("PARS_GLASS_REFRACTION_V10 first rim drawn (experimental)");
    }
    std::unique_ptr<GLTexture> m_texture;
    std::unique_ptr<GLFramebuffer> m_fbo;
    std::unique_ptr<GLShader> m_shader;
    QSize m_guardSize;
    QRegion m_guard;
    qulonglong m_draws=0,m_texels=0;
    bool m_failed=false;
};
}
KWIN_EFFECT_FACTORY_SUPPORTED(KWin::ParsGlassRefraction,"parsglassrefraction.json",return KWin::ParsGlassRefraction::supported();)
#include "glass_refraction.moc"
