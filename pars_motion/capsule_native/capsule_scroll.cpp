// SPDX-License-Identifier: GPL-2.0-or-later
// Capsule Scroll - KWin 6.3.6 Wayland effect

#include "effect/effect.h"
#include "effect/effecthandler.h"
#include "core/colorspace.h"
#include "core/rendertarget.h"
#include "core/renderviewport.h"
#include "cursor.h"
#include "input.h"
#include "input_event.h"
#include "input_event_spy.h"
#include "opengl/glshader.h"
#include "opengl/glshadermanager.h"
#include "opengl/gltexture.h"

#include <epoxy/gl.h>

#include <QColor>
#include <QDebug>
#include <QImage>
#include <QLinearGradient>
#include <QMatrix4x4>
#include <QPainter>
#include <QPainterPath>
#include <QPointF>
#include <QRectF>
#include <QTimer>
#include <QVariantAnimation>
#include <QVariant>

#include <algorithm>
#include <array>
#include <cmath>
#include <memory>
#include "capsule_geometry.h"

namespace KWin
{

class CapsuleScrollEffect final : public Effect, public InputEventSpy
{
    Q_OBJECT
    Q_PROPERTY(int magnifiedScrollRevision READ magnifiedScrollRevision CONSTANT)

public:
    int magnifiedScrollRevision() const { return 2; }
    CapsuleScrollEffect();
    ~CapsuleScrollEffect() override;

    static bool supported();

    void pointerAxis(PointerAxisEvent *event) override;
    void pointerMotion(PointerMotionEvent *event) override;
    void pointerButton(PointerButtonEvent *event) override;

    bool isActive() const override;
    void paintScreen(const RenderTarget &renderTarget,
                     const RenderViewport &viewport,
                     int mask,
                     const QRegion &region,
                     Output *screen) override;

private:
    enum class Phase {
        Idle,
        Entering,
        Scrolling,
        Leaving,
    };

    static constexpr int CanvasSize = 64;
    static constexpr int MorphDurationMs = 220;
    static constexpr int ScrollDurationMs = 420;
    static constexpr int IdleDelayMs = 250;

    QImage makeCapsuleFrame(qreal direction, qreal phase) const;
    QImage captureOriginalCursor() const;
    QImage makeFallbackCursor() const;
    QImage blendImages(const QImage &from, const QImage &to, qreal progress) const;

    void setCurrentImage(const QImage &image);
    void beginScroll(const QPointF &position, bool down);
    void beginLeave();
    void finishLeave();
    void cancelWithoutCursor();
    QRectF cursorGeometry() const;
    void refreshOriginalCursor();

    Cursor *m_cursor = nullptr;
    QTimer m_idleTimer;
    QVariantAnimation m_transitionAnimation;
    QVariantAnimation m_scrollAnimation;

    QVariantAnimation m_directionAnimation;
    qreal m_indicatorDirection = 0.0;
    qreal m_motionPhase = 0.0;
    QImage m_entryImage;

    QImage m_originalImage;
    QImage m_exitImage;
    QImage m_currentImage;
    std::unique_ptr<GLTexture> m_texture;

    QPointF m_position;
    Phase m_phase = Phase::Idle;
    bool m_down = true;
    bool m_active = false;
    bool m_mouseHidden = false;
    bool m_textureDirty = false;
    bool m_ready = false;
};

CapsuleScrollEffect::CapsuleScrollEffect()
    : m_cursor(Cursors::self()->mouse())
{
    if (!m_cursor || !effects || !input()) {
        return;
    }

    // PARS_CAPSULE_CLASSIC: interpolate the direction, not two separate icons.
    m_directionAnimation.setDuration(170);
    m_directionAnimation.setEasingCurve(QEasingCurve::InOutCubic);
    connect(&m_directionAnimation, &QVariantAnimation::valueChanged,
            this, [this](const QVariant &value) {
        m_indicatorDirection = value.toReal();
        if (m_phase == Phase::Scrolling) {
            setCurrentImage(makeCapsuleFrame(m_indicatorDirection, m_motionPhase));
        }
    });

    m_idleTimer.setSingleShot(true);
    m_idleTimer.setInterval(IdleDelayMs);
    connect(&m_idleTimer, &QTimer::timeout, this, &CapsuleScrollEffect::beginLeave);

    m_transitionAnimation.setStartValue(0.0);
    m_transitionAnimation.setEndValue(1.0);
    m_transitionAnimation.setDuration(MorphDurationMs);
    m_transitionAnimation.setEasingCurve(QEasingCurve::InOutSine);

    connect(&m_transitionAnimation, &QVariantAnimation::valueChanged, this, [this](const QVariant &value) {
        const qreal progress = value.toReal();
        if (m_phase == Phase::Entering) {
            const QImage target = makeCapsuleFrame(m_indicatorDirection, 0.0);
            setCurrentImage(blendImages(m_entryImage, target, progress));
        } else if (m_phase == Phase::Leaving) {
            setCurrentImage(blendImages(m_exitImage, m_originalImage, progress));
        }
    });

    connect(&m_transitionAnimation, &QVariantAnimation::finished, this, [this]() {
        if (m_phase == Phase::Entering) {
            m_phase = Phase::Scrolling;
            m_scrollAnimation.start();
        } else if (m_phase == Phase::Leaving) {
            finishLeave();
        }
    });

    m_scrollAnimation.setStartValue(0.0);
    m_scrollAnimation.setEndValue(1.0);
    m_scrollAnimation.setDuration(ScrollDurationMs);
    m_scrollAnimation.setLoopCount(-1);
    m_scrollAnimation.setEasingCurve(QEasingCurve::Linear);

    connect(&m_scrollAnimation, &QVariantAnimation::valueChanged, this, [this](const QVariant &value) {
        if (m_phase != Phase::Scrolling) {
            return;
        }
        m_motionPhase = value.toReal();
        setCurrentImage(makeCapsuleFrame(m_indicatorDirection, m_motionPhase));
    });

    connect(effects, &EffectsHandler::cursorShapeChanged, this, [this]() {
        if (m_active) {
            refreshOriginalCursor();
        }
    });

    input()->installInputEventSpy(this);
    m_ready = true;
    effects->setProperty(ParsCapsule::Capability, true);
    connect(effects, &EffectsHandler::screenAboutToLock, this, [this] { if (m_active) finishLeave(); });
    connect(effects, &EffectsHandler::screenLockingChanged, this, [this](bool locked) { if (locked && m_active) finishLeave(); });
    qInfo("Pars Capsule Scroll: KWin 6.3.6 effect initialized");
    qInfo("PARS_CAPSULE_SCROLL_GUARD_V1");
    qInfo("PARS_CAPSULE_MAGNIFIED_V1");
    qInfo("PARS_CAPSULE_MAGNIFIED_V2");
}

CapsuleScrollEffect::~CapsuleScrollEffect()
{
    if (m_ready && effects) effects->setProperty(ParsCapsule::Capability, false);
    if (m_active && effects) effects->addRepaint(cursorGeometry());
    m_directionAnimation.stop();
    m_idleTimer.stop();
    m_transitionAnimation.stop();
    m_scrollAnimation.stop();

    if (m_mouseHidden && effects) {
        effects->showCursor();
        m_mouseHidden = false;
    }

    m_texture.reset();
}

bool CapsuleScrollEffect::supported()
{
    return effects && effects->waylandDisplay() && effects->isOpenGLCompositing();
}

bool CapsuleScrollEffect::isActive() const
{
    return m_active;
}

QImage CapsuleScrollEffect::makeCapsuleFrame(qreal direction, qreal phase) const
{
    QImage image(CanvasSize, CanvasSize, QImage::Format_ARGB32_Premultiplied);
    image.fill(Qt::transparent);
    QPainter painter(&image);
    painter.setRenderHint(QPainter::Antialiasing, true);

    // Match the selected flat Capsule Scroll reference at the user's cursor size.
    const int configuredSize = m_cursor ? m_cursor->themeSize() : 24;
    const qreal scale = ParsCapsule::logicalScale(configuredSize);
    painter.translate(32, 32);
    painter.scale(scale, scale);
    painter.translate(-32, -32);

    painter.setBrush(QColor("#858688"));
    painter.setPen(QPen(QColor("#1B1B1D"), 3.4));
    painter.drawRoundedRect(QRectF(18, 4, 28, 56), 14, 14);

    // One horizontal bar. No inner track, arrow, gradient, or glow.
    const qreal y = ParsCapsule::barY(direction, phase);
    painter.setPen(Qt::NoPen);
    painter.setBrush(QColor("#00E9D4"));
    painter.drawRoundedRect(QRectF(23, y - 3.2, 18, 6.4), 3.2, 3.2);
    return image;
}

QImage CapsuleScrollEffect::captureOriginalCursor() const
{
    QImage canvas(CanvasSize, CanvasSize, QImage::Format_ARGB32_Premultiplied);
    canvas.fill(Qt::transparent);

    if (!effects) {
        return makeFallbackCursor();
    }

    const PlatformCursorImage platformCursor = effects->cursorImage();
    const QImage source = platformCursor.image();
    if (source.isNull()) {
        return makeFallbackCursor();
    }

    const qreal dpr = source.devicePixelRatio() > 0.0 ? source.devicePixelRatio() : 1.0;
    const QSizeF logicalSize(source.width() / dpr, source.height() / dpr);
    if (logicalSize.width() <= 0.0 || logicalSize.height() <= 0.0) {
        return makeFallbackCursor();
    }

    const qreal scale = std::min({
        1.0,
        48.0 / logicalSize.width(),
        56.0 / logicalSize.height(),
    });
    const QSizeF targetSize = logicalSize * scale;
    const QPointF topLeft = QPointF(CanvasSize / 2.0, CanvasSize / 2.0)
        - platformCursor.hotSpot() * scale;

    QPainter painter(&canvas);
    painter.setRenderHint(QPainter::SmoothPixmapTransform, true);
    painter.drawImage(QRectF(topLeft, targetSize), source);
    return canvas;
}

QImage CapsuleScrollEffect::makeFallbackCursor() const
{
    QImage image(CanvasSize, CanvasSize, QImage::Format_ARGB32_Premultiplied);
    image.fill(Qt::transparent);
    QPainter painter(&image);
    painter.setRenderHint(QPainter::Antialiasing, true);

    QPainterPath arrow;
    arrow.moveTo(22, 7);
    arrow.lineTo(22, 49);
    arrow.lineTo(32, 39);
    arrow.lineTo(41, 57);
    arrow.lineTo(48, 53);
    arrow.lineTo(39, 35);
    arrow.lineTo(54, 32);
    arrow.closeSubpath();

    painter.fillPath(arrow, QColor("#D5DEE4"));
    painter.setPen(QPen(QColor("#26343D"), 2.0, Qt::SolidLine, Qt::RoundCap, Qt::RoundJoin));
    painter.drawPath(arrow);
    return image;
}

QImage CapsuleScrollEffect::blendImages(const QImage &from, const QImage &to, qreal progress) const
{
    // PARS_CAPSULE_MORPH: move and reshape both silhouettes into the same
    // animated bounds, rather than simply replacing one bitmap with another.
    const qreal t = std::clamp(progress, qreal(0.0), qreal(1.0));
    if (t <= 0.0) {
        return from;
    }
    if (t >= 1.0) {
        return to;
    }

    QImage result(CanvasSize, CanvasSize, QImage::Format_ARGB32_Premultiplied);
    result.fill(Qt::transparent);

    const auto alphaBounds = [](const QImage &image) -> QRectF {
        int left = image.width();
        int top = image.height();
        int right = -1;
        int bottom = -1;
        for (int y = 0; y < image.height(); ++y) {
            for (int x = 0; x < image.width(); ++x) {
                if (qAlpha(image.pixel(x, y)) > 0) {
                    left = std::min(left, x);
                    top = std::min(top, y);
                    right = std::max(right, x);
                    bottom = std::max(bottom, y);
                }
            }
        }
        if (right < left || bottom < top) {
            return QRectF();
        }
        return QRectF(left, top, right - left + 1, bottom - top + 1);
    };
    const QRectF fromRect = alphaBounds(from);
    const QRectF toRect = alphaBounds(to);
    QPainter painter(&result);
    painter.setRenderHint(QPainter::SmoothPixmapTransform, true);
    painter.setRenderHint(QPainter::Antialiasing, true);
    // Complementary premultiplied alpha weights avoid an extra dim flash
    // where two opaque parts overlap during the transition.
    painter.setCompositionMode(QPainter::CompositionMode_Plus);
    if (fromRect.isEmpty() || toRect.isEmpty()) {
        painter.setOpacity(1.0 - t);
        painter.drawImage(0, 0, from);
        painter.setOpacity(t);
        painter.drawImage(0, 0, to);
        return result;
    }

    const auto mix = [t](qreal a, qreal b) { return a + (b - a) * t; };
    const QPointF center(mix(fromRect.center().x(), toRect.center().x()),
                         mix(fromRect.center().y(), toRect.center().y()));
    // A subtle, symmetrical squash-and-stretch peaks mid-transition.
    // The pointer/capsule ends are unchanged and the reverse is continuous.
    constexpr qreal Pi = 3.14159265358979323846;
    const qreal pulse = std::sin(Pi * t);
    const qreal width = mix(fromRect.width(), toRect.width()) * (1.0 - 0.24 * pulse);
    const qreal height = mix(fromRect.height(), toRect.height()) * (1.0 + 0.10 * pulse);
    const QRectF morphed(center.x() - width / 2.0,
                         center.y() - height / 2.0, width, height);

    painter.setOpacity(1.0 - t);
    painter.drawImage(morphed, from, fromRect);
    painter.setOpacity(t);
    painter.drawImage(morphed, to, toRect);
    return result;
}

QRectF CapsuleScrollEffect::cursorGeometry() const
{
    return QRectF(m_position.x() - CanvasSize / 2.0,
                  m_position.y() - CanvasSize / 2.0,
                  CanvasSize,
                  CanvasSize);
}

void CapsuleScrollEffect::setCurrentImage(const QImage &image)
{
    m_currentImage = image;
    m_textureDirty = true;
    if (effects && m_active) {
        effects->addRepaint(cursorGeometry());
    }
}

void CapsuleScrollEffect::refreshOriginalCursor()
{
    const QImage updated = captureOriginalCursor();
    if (!updated.isNull()) {
        m_originalImage = updated;
    }
}

void CapsuleScrollEffect::beginScroll(const QPointF &position, bool down)
{
    if (!m_ready || !effects) {
        return;
    }
    // Do not take a second hide reference or draw a capsule over an enlarged
    // cursor (or any other effect/client that has hidden the native cursor).
    // An already active capsule retains its own hide reference and can resume.
    if (!m_active && effects->isCursorHidden()) {
        return;
    }
    const QRectF oldGeometry = cursorGeometry();
    const bool changedDirection = (m_down != down);
    const bool resuming = (m_phase == Phase::Leaving);
    m_position = position;
    m_down = down;

    if (!m_active) {
        m_directionAnimation.stop();
        m_indicatorDirection = down ? 1.0 : 0.0;
        m_motionPhase = 0.0;
        m_active = true;
        m_phase = Phase::Entering;
        m_originalImage = captureOriginalCursor();
        m_entryImage = m_originalImage;
        m_exitImage = m_originalImage;
        setCurrentImage(m_originalImage);
        if (!m_mouseHidden) {
            effects->hideCursor();
            m_mouseHidden = true;
        }
        m_transitionAnimation.stop();
        m_transitionAnimation.setStartValue(0.0);
        m_transitionAnimation.setEndValue(1.0);
        m_transitionAnimation.start();
    } else {
        if (resuming) {
            m_transitionAnimation.stop();
            m_entryImage = m_currentImage;
            m_motionPhase = 0.0;
            m_phase = Phase::Entering;
        }
        if (changedDirection || resuming) {
            m_directionAnimation.stop();
            m_directionAnimation.setStartValue(m_indicatorDirection);
            m_directionAnimation.setEndValue(down ? 1.0 : 0.0);
            m_directionAnimation.start();
        }
        if (resuming) {
            m_transitionAnimation.start();
        }
        // Do not restart the animation on each wheel event.
    }
    m_idleTimer.start();
    effects->addRepaint(oldGeometry.united(cursorGeometry()));
}

void CapsuleScrollEffect::beginLeave()
{
    if (!m_active || m_phase == Phase::Leaving) {
        return;
    }

    m_idleTimer.stop();
    m_directionAnimation.stop();
    m_scrollAnimation.stop();
    refreshOriginalCursor();
    m_exitImage = m_currentImage;
    m_phase = Phase::Leaving;

    m_transitionAnimation.stop();
    m_transitionAnimation.setStartValue(0.0);
    m_transitionAnimation.setEndValue(1.0);
    m_transitionAnimation.start();
}

void CapsuleScrollEffect::finishLeave()
{
    m_directionAnimation.stop();
    const QRectF oldGeometry = cursorGeometry();
    m_idleTimer.stop();
    m_transitionAnimation.stop();
    m_scrollAnimation.stop();
    m_active = false;
    m_phase = Phase::Idle;

    if (m_mouseHidden && effects) {
        effects->showCursor();
        m_mouseHidden = false;
    }

    if (effects) {
        effects->addRepaint(oldGeometry);
    }
}

void CapsuleScrollEffect::cancelWithoutCursor()
{
    if (m_active && effects) effects->addRepaint(cursorGeometry());
    m_directionAnimation.stop();
    m_idleTimer.stop();
    m_transitionAnimation.stop();
    m_scrollAnimation.stop();
    m_active = false;
    m_phase = Phase::Idle;

    if (m_mouseHidden && effects) {
        effects->showCursor();
        m_mouseHidden = false;
    }
}

void CapsuleScrollEffect::pointerAxis(PointerAxisEvent *event)
{
    if (!event || event->orientation != Qt::Vertical || effects->isScreenLocked()) {
        return;
    }

    const double delta=qFuzzyIsNull(event->delta)?double(event->deltaV120):event->delta;
    if(!std::isfinite(delta)||qFuzzyIsNull(delta))return;
    if (event->buttons != Qt::NoButton) {
        beginLeave();
        return;
    }

    // In KWin's Wayland axis event, positive vertical delta is downward.
    // Natural-scrolling devices already report their effective direction in delta.
    beginScroll(event->position, delta > 0.0);
}

void CapsuleScrollEffect::pointerMotion(PointerMotionEvent *event)
{
    if (!m_active || !event) {
        return;
    }

    if (event->buttons != Qt::NoButton) {
        finishLeave();
        return;
    }

    const QRectF oldGeometry = cursorGeometry();
    m_position = event->position;
    if (effects) {
        effects->addRepaint(oldGeometry.united(cursorGeometry()));
    }
}

void CapsuleScrollEffect::pointerButton(PointerButtonEvent *event)
{
    if (m_active && event && event->state == PointerButtonState::Pressed) {
        finishLeave();
    }
}

void CapsuleScrollEffect::paintScreen(const RenderTarget &renderTarget,
                                      const RenderViewport &viewport,
                                      int mask,
                                      const QRegion &region,
                                      Output *screen)
{
    Q_UNUSED(screen);

    // Upload on the render thread, where KWin guarantees a current GL context.
    if (m_active && m_textureDirty) {
        auto nextTexture = GLTexture::upload(m_currentImage);
        if (nextTexture) {
            nextTexture->setFilter(GL_LINEAR);
            nextTexture->setWrapMode(GL_CLAMP_TO_EDGE);
            m_texture = std::move(nextTexture);
            m_textureDirty = false;
        } else if (!m_texture) {
            cancelWithoutCursor();
        } else {
            // Keep the last valid frame if a transient upload fails.
            m_textureDirty = false;
        }
    }

    effects->paintScreen(renderTarget, viewport, mask, region, screen);

    if (!m_active || !m_texture) {
        return;
    }

    const bool clipping = region != infiniteRegion();
    const QRegion clipRegion = clipping ? viewport.mapToRenderTarget(region) : infiniteRegion();

    if (clipping) {
        glEnable(GL_SCISSOR_TEST);
    }

    glEnable(GL_BLEND);
    glBlendFunc(GL_ONE, GL_ONE_MINUS_SRC_ALPHA);

    auto shader = ShaderManager::instance()->pushShader(
        ShaderTrait::MapTexture | ShaderTrait::TransformColorspace);
    shader->setColorspaceUniforms(ColorDescription::sRGB, renderTarget.colorDescription(), RenderingIntent::Perceptual);

    const QRectF geometry = cursorGeometry();
    QMatrix4x4 mvp = viewport.projectionMatrix();
    mvp.translate(geometry.x() * viewport.scale(),
                  geometry.y() * viewport.scale());
    shader->setUniform(GLShader::Mat4Uniform::ModelViewProjectionMatrix, mvp);

    m_texture->render(clipRegion, geometry.size() * viewport.scale(), clipping);

    ShaderManager::instance()->popShader();
    glDisable(GL_BLEND);

    if (clipping) {
        glDisable(GL_SCISSOR_TEST);
    }
}

} // namespace KWin

KWIN_EFFECT_FACTORY_SUPPORTED(KWin::CapsuleScrollEffect,
                              "capsulescroll.json",
                              return KWin::CapsuleScrollEffect::supported();)

#include "capsule_scroll.moc"
