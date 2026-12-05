// SPDX-License-Identifier: GPL-2.0-or-later
// Separate KWin 6.3.6 effect using the compositor's live CursorItem.
#include "effect/effect.h"
#include "effect/effecthandler.h"
#include "core/output.h"
#include "core/renderloop.h"
#include "cursor.h"
#include "cursorsource.h"
#include "input.h"
#include "input_event.h"
#include "input_event_spy.h"
#include "pointer_input.h"
#include "scene/cursoritem.h"
#include "scene/imageitem.h"
#include "scene/itemrenderer.h"
#if __has_include("wayland/surface.h") && __has_include("core/graphicsbufferview.h")
#include "wayland/surface.h"
#include "core/graphicsbufferview.h"
#define PARS_SHM_CURSOR 1
#else
#define PARS_SHM_CURSOR 0
#endif
#include "scene/workspacescene.h"
#include <KConfigGroup>
#include <QDebug>
#include "shake_detector.h"
#include "../capsule_native/capsule_geometry.h"
#include <QElapsedTimer>
#include <QPainter>
#include <QColor>
#include <QVariant>
#include <QDir>
#include <QPointer>
#include <QSignalBlocker>
#include <QTimer>
#include <QVariantAnimation>
#include <QEasingCurve>
#include <algorithm>
#include <array>
#include <vector>
#include <chrono>
#include <cmath>
#include <deque>
#include <memory>
#include <optional>

namespace KWin {
// High-DPI cursor overlay. Keep the live compositor cursor as the fallback.
class SharpCursorItem final : public Item
{
public:
    SharpCursorItem(Item *parent, CursorTheme &highTheme)
        : Item(parent), m_highTheme(highTheme)
    {
        // Keep the original live scene cursor alive for the entire animation.
        // It follows client surfaces even when a high-resolution copy is unavailable.
        m_liveGroup = std::make_unique<Item>(this);
        m_live = std::make_unique<CursorItem>(m_liveGroup.get());
        refresh();
        connect(Cursors::self(), &Cursors::currentCursorChanged, this,
                [this](Cursor *) {
                    refresh();
                    if (!m_pendingRefresh) {
                        m_pendingRefresh = true;
                        QTimer::singleShot(0, this, [this] {
                            m_pendingRefresh = false;
                            refresh();
                        });
                    }
                });
    }
    // Draw the same flat capsule at the parent's *current* magnification.
    // Body and indicator are high-resolution cached images; scrolling changes
    // only opacity and indicator position, never rasterizes/uploads each frame.
    void setScroll(double alpha, double direction, double phase, int configuredSize)
    {
        alpha=std::clamp(alpha,0.,1.);
        if(alpha<=0.) {
            if(m_scrollGroup) m_scrollGroup->setVisible(false);
            m_liveGroup->setOpacity(1.);m_liveGroup->setVisible(true);
            return;
        }
        if(!m_scrollGroup) {
            m_scrollGroup=std::make_unique<Item>(this);
            m_scrollBody=scene()->renderer()->createImageItem(m_scrollGroup.get());
            m_scrollBar=scene()->renderer()->createImageItem(m_scrollGroup.get());
            // 8 samples per logical artwork unit, independent of theme size.
            QImage body(512,512,QImage::Format_ARGB32_Premultiplied);body.fill(Qt::transparent);
            { QPainter p(&body);p.setRenderHint(QPainter::Antialiasing);p.scale(8.,8.);
              p.setPen(QPen(QColor("#1B1B1D"),3.4));p.setBrush(QColor("#858688"));
              p.drawRoundedRect(QRectF(ParsCapsule::BodyX,ParsCapsule::BodyY,ParsCapsule::BodyW,ParsCapsule::BodyH),14.,14.); }
            QImage bar(144,52,QImage::Format_ARGB32_Premultiplied);bar.fill(Qt::transparent);
            { QPainter p(&bar);p.setRenderHint(QPainter::Antialiasing);p.setPen(Qt::NoPen);p.setBrush(QColor("#00E9D4"));
              p.drawRoundedRect(QRectF(0,0,144,52),26.,26.); }
            m_scrollBody->setImage(body);m_scrollBar->setImage(bar);
        }
        const double f=ParsCapsule::logicalScale(configuredSize);
        if(f!=m_scrollLogicalScale){
            m_scrollLogicalScale=f;
            m_scrollBody->setPosition(QPointF(-32.*f,-32.*f));m_scrollBody->setSize(QSizeF(64.*f,64.*f));
            m_scrollBar->setSize(QSizeF(ParsCapsule::BarW*f,ParsCapsule::BarH*f));
        }
        m_scrollBar->setPosition(QPointF((ParsCapsule::BarX-32.)*f,(ParsCapsule::barY(direction,phase)-ParsCapsule::BarH/2.-32.)*f));
        m_scrollGroup->setVisible(true);m_scrollGroup->setOpacity(alpha);
        m_liveGroup->setOpacity(1.-alpha);m_liveGroup->setVisible(alpha<1.);
    }
private:
    static QList<CursorSprite> sprites(const CursorTheme &theme, const QByteArray &name)
    {
        auto list = theme.shape(name);
        if (!list.isEmpty()) return list;
        for (const auto &alias : CursorShape::alternatives(name)) {
            list = theme.shape(alias);
            if (!list.isEmpty()) return list;
        }
        return {};
    }
    static bool samePixels(const QImage &a, const QImage &b)
    {
        if (a.size() != b.size()) return false;
        if (a.cacheKey() == b.cacheKey()) return true;
        auto aa = a.convertToFormat(QImage::Format_ARGB32_Premultiplied);
        auto bb = b.convertToFormat(QImage::Format_ARGB32_Premultiplied);
        aa.setDevicePixelRatio(1.0);
        bb.setDevicePixelRatio(1.0);
        return aa == bb;
    }
    static qreal distance(const QPointF &a, const QPointF &b)
    {
        return std::hypot(a.x() - b.x(), a.y() - b.y());
    }
    // Select the high-resolution counterpart of the actual current animation frame.
    bool highResolution(const CursorTheme &theme, const QByteArray &name,
                        const QImage &original, const QPointF &hot,
                        const QSizeF &logicalSize, qreal wantedDpr,
                        QImage &image, QPointF &hotspot, QSizeF &size)
    {
        const auto low = sprites(theme, name);
        for (qsizetype i = 0; i < low.size(); ++i) {
            if (distance(low[i].hotspot(), hot) > 1.01 ||
                !samePixels(low[i].data(), original)) continue;
            if (m_highTheme.name() != theme.name() || m_highTheme.size() != theme.size()
                || m_highTheme.devicePixelRatio() != wantedDpr) {
                m_highTheme = CursorTheme(theme.name(), theme.size(), wantedDpr);
            }
            // Prefer true SVG-derived 256px images, stored outside the active theme.
            // The standard Material theme only ships 24/32/48/64px raster sizes.
            if (theme.name() == QStringLiteral("material_cursors")) {
                const auto privateRoot = QDir::homePath() + QStringLiteral("/.local/share/pars-fast-shake/vector-0.1.2");
                if (m_vectorTheme.name() != theme.name() || m_vectorTheme.size() != theme.size()) {
                    m_vectorTheme = CursorTheme(theme.name(), theme.size(),
                                                256.0 / std::max(1, theme.size()),
                                                QStringList{privateRoot});
                }
            }
            auto use = [&](const QList<CursorSprite> &high, bool vectorAsset) {
                if (high.size() != low.size()) return false;
                const auto &frame = high[i];
                const QImage candidate = frame.data();
                if (candidate.isNull() || candidate.devicePixelRatio() <= 0.0 ||
                    candidate.width() <= original.width() || candidate.height() <= original.height()) return false;
                const QSizeF candidateSize = candidate.deviceIndependentSize();
                if (std::abs(candidateSize.width() - logicalSize.width()) > 2.0 ||
                    std::abs(candidateSize.height() - logicalSize.height()) > 2.0 ||
                    distance(frame.hotspot(), hot) > 2.0) return false;
                if (vectorAsset) {
                    // Avoid substituting art from a different theme revision/alias.
                    const auto a = original.convertToFormat(QImage::Format_ARGB32_Premultiplied);
                    const auto b = candidate.scaled(a.size(), Qt::IgnoreAspectRatio, Qt::SmoothTransformation)
                                             .convertToFormat(QImage::Format_ARGB32_Premultiplied);
                    qreal error = 0, coverage = 0;
                    for (int y = 0; y < a.height(); ++y) {
                        const auto *pa = reinterpret_cast<const QRgb *>(a.constScanLine(y));
                        const auto *pb = reinterpret_cast<const QRgb *>(b.constScanLine(y));
                        for (int x = 0; x < a.width(); ++x) {
                            error += std::abs(qRed(pa[x])-qRed(pb[x])) + std::abs(qGreen(pa[x])-qGreen(pb[x])) +
                                     std::abs(qBlue(pa[x])-qBlue(pb[x])) + std::abs(qAlpha(pa[x])-qAlpha(pb[x]));
                            coverage += 4.0 * std::max(qAlpha(pa[x]), qAlpha(pb[x]));
                        }
                    }
                    if (coverage <= 0 || error / coverage > 0.30) return false;
                }
                // Keep the actual live cursor's logical geometry and click point.
                image = candidate;
                hotspot = hot;
                size = logicalSize;
                return true;
            };
            if (theme.name() == QStringLiteral("material_cursors") &&
                use(sprites(m_vectorTheme, name), true)) return true;
            return use(sprites(m_highTheme, name), false);
        }
        return false;
    }
    // Six-tap Lanczos reconstruction on premultiplied alpha. Bounded memory.
    // True SVG/native frames bypass enlargement when already sufficiently large.
    static QImage smoothImage(const QImage &source, const QSizeF &logicalSize, qreal dpr)
    {
        if (source.isNull() || logicalSize.isEmpty()) return source;
        const QImage src = source.convertToFormat(QImage::Format_ARGB32_Premultiplied);
        const int w = std::clamp(qRound(logicalSize.width() * dpr), 1, 512);
        const int h = std::clamp(qRound(logicalSize.height() * dpr), 1, 512);
        if (w <= src.width() && h <= src.height()) return source;
        if (src.width() > 512 || src.height() > 512) return source;
        auto kernel = [](double x) {
            constexpr double pi = 3.14159265358979323846;
            x = std::abs(x);
            if (x < 1e-8) return 1.0;
            if (x >= 3.0) return 0.0;
            return std::sin(pi*x)*std::sin(pi*x/3.0)/(pi*pi*x*x/3.0);
        };
        struct Tap { std::array<int, 6> index; std::array<double, 6> weight; };
        auto taps = [&](int n, int old) {
            std::vector<Tap> table(n);
            for (int i = 0; i < n; ++i) {
                double pos = (i + 0.5) * old / n - 0.5;
                int base = int(std::floor(pos));
                double total = 0;
                for (int k = 0; k < 6; ++k) {
                    int idx = base + k - 2;
                    table[i].index[k] = std::clamp(idx, 0, old-1);
                    table[i].weight[k] = kernel(pos - idx);
                    total += table[i].weight[k];
                }
                if (std::abs(total) > 1e-8)
                    for (double &v : table[i].weight) v /= total;
            }
            return table;
        };
        auto tx = taps(w, src.width());
        auto ty = taps(h, src.height());
        using Pixel = std::array<double, 4>;
        std::vector<Pixel> horizontal(size_t(w)*src.height());
        for (int y = 0; y < src.height(); ++y) {
            const QRgb *row = reinterpret_cast<const QRgb *>(src.constScanLine(y));
            for (int x = 0; x < w; ++x) {
                auto &out = horizontal[size_t(y)*w+x];
                out.fill(0);
                for (int k = 0; k < 6; ++k) {
                    const QRgb p = row[tx[x].index[k]];
                    const double f = tx[x].weight[k];
                    out[0] += qRed(p)*f; out[1] += qGreen(p)*f;
                    out[2] += qBlue(p)*f; out[3] += qAlpha(p)*f;
                }
            }
        }
        QImage result(w, h, QImage::Format_ARGB32_Premultiplied);
        if (result.isNull()) return source;
        for (int y = 0; y < h; ++y) {
            QRgb *row = reinterpret_cast<QRgb *>(result.scanLine(y));
            for (int x = 0; x < w; ++x) {
                Pixel out{};
                for (int k = 0; k < 6; ++k) {
                    const auto &p = horizontal[size_t(ty[y].index[k])*w+x];
                    const double f = ty[y].weight[k];
                    for (int c = 0; c < 4; ++c) out[c] += p[c]*f;
                }
                const int a = std::clamp(qRound(out[3]), 0, 255);
                row[x] = qRgba(std::clamp(qRound(out[0]), 0, a),
                               std::clamp(qRound(out[1]), 0, a),
                               std::clamp(qRound(out[2]), 0, a), a);
            }
        }
        // The scene uses an explicit logical size and hotspot, not this DPR.
        result.setDevicePixelRatio(dpr);
        return result;
    }
    static QImage surfaceImage(SurfaceCursorSource *source)
    {
#if PARS_SHM_CURSOR
        auto *surface = source->surface();
        if (!surface || !surface->below().isEmpty() || !surface->above().isEmpty()
            || surface->bufferTransform().kind() != OutputTransform::Normal) return {};
        auto *buffer = surface->buffer();
        if (!buffer || !buffer->shmAttributes() || buffer->size().isEmpty() ||
            buffer->size().width() > 512 || buffer->size().height() > 512 ||
            surface->bufferSourceBox() != QRectF(QPointF(), QSizeF(buffer->size()))) return {};
        // Never map a GPU DMA-BUF or retain a client's mapped memory.
        GraphicsBufferView view(buffer);
        if (view.isNull()) return {};
        return view.image()->copy();
#else
        Q_UNUSED(source);
        return {};
#endif
    }
    void fallback()
    {
        m_image.reset();
        m_live->setVisible(true);
    }
    void refresh()
    {
        auto *cursor = Cursors::self()->currentCursor();
        auto *source = cursor ? cursor->source() : nullptr;
        if (!source || source->isBlank()) {
            m_live->setVisible(false); m_image.reset(); return;
        }
        // The hidden hardware cursor no longer drives client frame callbacks.
        // Schedule a scene frame on commits, including when pixels are unchanged.
        if (qobject_cast<SurfaceCursorSource *>(source)) {
            scheduleFrame();
            if (!boundingRect().isEmpty()) scheduleRepaint(boundingRect());
        }
        QImage original;
        const QSizeF logicalSize = source->size();
        const QPointF hot = source->hotspot();
        CursorTheme normalTheme = input()->pointer()->cursorTheme();
        QByteArray shape;
        if (auto *named = qobject_cast<ShapeCursorSource *>(source)) {
            original = named->image();
            normalTheme = named->theme();
            shape = named->shape();
        } else if (auto *surface = qobject_cast<SurfaceCursorSource *>(source)) {
            original = surfaceImage(surface);
        }
        if (original.isNull() || logicalSize.isEmpty()) { fallback(); return; }
        // Cache the processed image across repeated identical commits.
        if (m_image && m_lastShape == shape && m_lastTheme == normalTheme.name() &&
            m_lastThemeSize == normalTheme.size() && m_lastLogical == logicalSize &&
            m_lastHot == hot && samePixels(m_lastImage, original)) return;
        const qreal wantedDpr = std::clamp(8.0 * std::max(1.0, normalTheme.devicePixelRatio()), 8.0, 12.0);
        QImage image;
        QPointF imageHot = hot;
        QSizeF imageSize = logicalSize;
        if (!shape.isEmpty()) {
            highResolution(normalTheme, shape, original, hot, logicalSize, wantedDpr,
                           image, imageHot, imageSize);
        } else if (!normalTheme.isEmpty()) {
            // Only substitute a client cursor when its actual raster and hotspot
            // match the theme exactly. Never guess from mouse position or window type.
            static const QList<QByteArray> names = {
                "default", "left_ptr", "arrow", "pointer", "hand2", "text", "xterm",
                "vertical-text", "crosshair", "cross", "wait", "watch", "progress",
                "left_ptr_watch", "move", "fleur", "all-scroll", "grab", "grabbing",
                "openhand", "closedhand", "help", "not-allowed", "forbidden", "no-drop",
                "copy", "alias", "context-menu", "cell", "ew-resize", "ns-resize",
                "nesw-resize", "nwse-resize", "col-resize", "row-resize", "size_hor",
                "size_ver", "size_bdiag", "size_fdiag", "n-resize", "s-resize",
                "e-resize", "w-resize", "ne-resize", "nw-resize", "se-resize", "sw-resize",
                "zoom-in", "zoom-out"
            };
            auto matchTheme = [&](const CursorTheme &theme) {
                for (const auto &name : names) {
                    if (highResolution(theme, name, original, hot, logicalSize, wantedDpr,
                                       image, imageHot, imageSize)) return true;
                }
                return false;
            };
            if (!matchTheme(normalTheme) && normalTheme.size() > 0) {
                const qreal actualDpr = qreal(std::max(original.width(), original.height())) / normalTheme.size();
                if (actualDpr > 0 && actualDpr <= 4 && std::abs(actualDpr - normalTheme.devicePixelRatio()) > 0.05) {
                    const CursorTheme alternate(normalTheme.name(), normalTheme.size(), actualDpr);
                    matchTheme(alternate);
                }
            }
        }
        if (image.isNull()) image = original;
        image = smoothImage(image, imageSize, wantedDpr);
        m_live->setVisible(false);
        if (!m_image) m_image = scene()->renderer()->createImageItem(m_liveGroup.get());
        m_image->setImage(image);
        m_image->setPosition(-imageHot);
        m_image->setSize(imageSize);
        m_image->scheduleRepaint(m_image->rect());
        m_lastImage = original;
        m_lastShape = shape;
        m_lastTheme = normalTheme.name();
        m_lastThemeSize = normalTheme.size();
        m_lastLogical = logicalSize;
        m_lastHot = hot;
    }
    CursorTheme &m_highTheme;
    CursorTheme m_vectorTheme;
    bool m_pendingRefresh = false;
    std::unique_ptr<Item> m_liveGroup;
    std::unique_ptr<CursorItem> m_live;
    std::unique_ptr<ImageItem> m_image;
    std::unique_ptr<Item> m_scrollGroup;
    std::unique_ptr<ImageItem> m_scrollBody, m_scrollBar;
    double m_scrollLogicalScale=0.;
    QImage m_lastImage;
    QByteArray m_lastShape;
    QString m_lastTheme;
    int m_lastThemeSize = 0;
    QSizeF m_lastLogical;
    QPointF m_lastHot;
};

class ParsFastShake final : public Effect, public InputEventSpy
{
    Q_OBJECT
    Q_PROPERTY(int magnifiedScrollRevision READ magnifiedScrollRevision CONSTANT)
    Q_PROPERTY(qulonglong magnifiedAxisEvents READ magnifiedAxisEvents)
    Q_PROPERTY(qulonglong magnifiedCapsuleFrames READ magnifiedCapsuleFrames)
    Q_PROPERTY(bool magnifiedCapsuleActive READ magnifiedCapsuleActive)
    Q_PROPERTY(bool capsuleEffectLoaded READ capsuleEnabled)
public:
    int magnifiedScrollRevision() const { return 2; }
    qulonglong magnifiedAxisEvents() const { return m_axisEvents; }
    qulonglong magnifiedCapsuleFrames() const { return m_capsuleFrames; }
    bool magnifiedCapsuleActive() const { return m_scroll.running; }
    ParsFastShake() : m_mouse(Cursors::self()->mouse())
    {
        qInfo("PARS_FAST_SHAKE_TRIGGER_V1");
        qInfo("PARS_FAST_SHAKE_SCROLL_HOLD_V1");
        qInfo("PARS_FAST_SHAKE_MAGNIFIED_SCROLL_V1");
        qInfo("PARS_FAST_SHAKE_MAGNIFIED_SCROLL_V2");
        reconfigure(ReconfigureAll);
        m_hold.setSingleShot(true);
        connect(&m_hold, &QTimer::timeout, this, [this] {
            if(m_scroll.running){m_hold.start(100);return;}
            animateTo(1.0);
        });
        m_scrollAnim.setStartValue(0.);m_scrollAnim.setEndValue(1.);
        m_scrollAnim.setDuration(ParsCapsule::PulseMs);m_scrollAnim.setLoopCount(-1);
        connect(&m_scrollAnim,&QVariantAnimation::valueChanged,this,[this](const QVariant &){
            if(!m_item || !m_scroll.running)return;
            if(!validCursor() || effects->isScreenLocked() || input()->pointer()->isConstrained()){stop();return;}
            if(!capsuleEnabled())m_scroll.leave();
            m_scroll.advance(double(m_scrollClock.restart()));
            m_item->setScroll(m_scroll.opacity(),m_scroll.direction,m_scroll.pulse,m_mouse->themeSize());
            if(m_scroll.opacity()>0.)++m_capsuleFrames;
            if(!m_scroll.running)m_scrollAnim.stop();
        });
        connect(&m_anim, &QVariantAnimation::valueChanged, this,
                [this](const QVariant &v) { applyScale(v.toReal()); });
        connect(effects, &EffectsHandler::screenAboutToLock, this, [this] { stop(); });
        connect(effects, &EffectsHandler::screenLockingChanged, this,
                [this](bool locked) { if (locked) stop(); });
        if (m_mouse) {
            connect(m_mouse.data(), &Cursor::posChanged, this, [this](const QPointF &p) {
                if (m_item) m_item->setPosition(p);
            });
        }
        connect(Cursors::self(), &Cursors::currentCursorChanged, this, [this](Cursor *c) {
            if (m_item && (!c || c != m_mouse.data() || !c->source() || c->source()->isBlank())) stop();
        });
        input()->installInputEventSpy(this);
    }
    ~ParsFastShake() override { stop(); }
    static bool supported()
    {
        return effects && input() && effects->waylandDisplay() && effects->isOpenGLCompositing();
    }
    bool isActive() const override { return bool(m_item); }
    void paintScreen(const RenderTarget &renderTarget, const RenderViewport &viewport,
                     int mask, const QRegion &region, Output *output) override
    {
        effects->paintScreen(renderTarget, viewport, mask, region, output);
        // WorkspaceScene draws its overlay after the paintScreen chain.
        // Acknowledge the cursor surface from postPaintScreen, not before it is drawn.
        if (m_item && m_ownsHide && validCursor() && output &&
            m_mouse->geometry().intersects(output->geometry())) {
            if (auto *source = qobject_cast<SurfaceCursorSource *>(m_mouse->source())) {
                m_frameSource = source;
                m_frameTime = std::chrono::duration_cast<std::chrono::milliseconds>(
                    output->renderLoop()->lastPresentationTimestamp());
            }
        }
    }
    void postPaintScreen() override
    {
        effects->postPaintScreen();
        if (m_frameTime && m_frameSource && m_item && m_ownsHide && validCursor() &&
            m_mouse->source() == m_frameSource.data()) {
            m_frameSource->frame(*m_frameTime);
        }
        m_frameSource.clear();
        m_frameTime.reset();
    }
    void reconfigure(ReconfigureFlags) override
    {
        const KConfigGroup g(effects->config(), QStringLiteral("Effect-parsfastshake"));
        m_detector.configure(g.readEntry("TriggerDuration", ParsShake::DefaultTriggerMs),
                             g.readEntry("Sensitivity", 2.5));
        m_grow = std::clamp(g.readEntry("GrowDuration", 110), 50, 500);
        m_shrink = std::clamp(g.readEntry("ShrinkDuration", 200), 50, 500);
        m_holdMs = std::clamp(g.readEntry("HoldDuration", 2000), 250, 5000);
        m_initial = std::clamp(g.readEntry("Magnification", 3.0), 1.2, 6.0);
        m_detector.clear();
    }
    void pointerMotion(PointerMotionEvent *e) override
    {
        if (!e || !m_mouse) return;
        if (effects->isScreenLocked() || input()->pointer()->isConstrained()) {
            stop(); return;
        }
        if (m_scroll.running || e->warp || e->buttons != Qt::NoButton || e->timestamp < m_ignoreUntil) {
            m_detector.clear(); return;
        }
        if (!m_item && (effects->isCursorHidden() || !validCursor())) {
            m_detector.clear(); return;
        }
        if (!detectShake(e)) return;
        if (!m_item && !validCursor()) return;
        const qreal target = m_target <= 1.0 ? m_initial : std::min(6.0, m_target + 1.0);
        animateTo(target);
        m_hold.start(m_holdMs);
    }
    void pointerAxis(PointerAxisEvent *e) override
    {
        if (!e) return;
        const double delta = qFuzzyIsNull(e->delta) ? double(e->deltaV120) : e->delta;
        if (!std::isfinite(delta) || qFuzzyIsNull(delta)) return;
        if (effects->isScreenLocked() || input()->pointer()->isConstrained()) {
            stop(); return;
        }
        // Keep the current magnification and the one existing cursor-hide owner.
        // Only vertical scrolling requests the capsule, and only if its effect is loaded.
        if (m_item && m_ownsHide && validCursor()) {
            m_detector.clear();
            m_ignoreUntil = e->timestamp + std::chrono::milliseconds(550);
            m_anim.stop();
            m_target = m_scale;
            m_hold.start(std::max(m_holdMs, 550));
            if(e->orientation==Qt::Vertical && e->buttons==Qt::NoButton) {
                ++m_axisEvents;
                if(capsuleEnabled()) beginMagnifiedScroll(delta>0.);
            }
            return;
        }
        // At normal size, preserve the existing vertical Capsule Scroll behavior.
        // Cancel any pending magnification that has not acquired the cursor yet.
        if (m_item || e->orientation == Qt::Vertical) {
            m_ignoreUntil = e->timestamp + std::chrono::milliseconds(550);
            stop();
        }
    }
    void pointerButton(PointerButtonEvent *e) override
    {
        if(e && e->state==PointerButtonState::Pressed && m_scroll.running)endMagnifiedScroll();
    }
private:
    bool capsuleEnabled() const { return effects && effects->isEffectLoaded(QStringLiteral("capsulescroll")); }
    void beginMagnifiedScroll(bool down){
        const bool start=!m_scroll.running;
        // Account for time since the last frame before extending the deadline.
        if(!start)m_scroll.advance(double(m_scrollClock.restart()));
        m_scroll.axis(down);
        // Submit the first visible frame synchronously; even a single wheel notch is visible.
        m_item->setScroll(m_scroll.opacity(),m_scroll.direction,m_scroll.pulse,m_mouse->themeSize());
        ++m_capsuleFrames;
        if(start || m_scrollAnim.state()!=QAbstractAnimation::Running){m_scrollClock.start();m_scrollAnim.start();}
    }
    void endMagnifiedScroll(){
        m_scrollAnim.stop();m_scroll.reset();
        if(m_item)m_item->setScroll(0.,0.,0.,0);
    }
    using Micros = std::chrono::microseconds;
    bool validCursor() const
    {
        return m_mouse && Cursors::self()->currentCursor() == m_mouse.data()
            && m_mouse->source() && !m_mouse->source()->isBlank();
    }
    bool detectShake(PointerMotionEvent *e)
    {
        return m_detector.update(e->position.x(), e->position.y(), std::chrono::duration_cast<Micros>(e->timestamp).count());
    }
    void animateTo(qreal target)
    {
        if (target == m_target) return;
        if (target > 1.0 && !m_item && (!validCursor() || effects->isCursorHidden())) return;
        m_anim.stop();
        m_target = target;
        {
            const QSignalBlocker blocker(&m_anim);
            m_anim.setStartValue(m_scale);
            m_anim.setEndValue(target);
            m_anim.setDuration(target > m_scale ? m_grow : m_shrink);
            m_anim.setEasingCurve(target > m_scale ? QEasingCurve::OutCubic : QEasingCurve::InOutCubic);
        }
        m_anim.start();
    }
    void applyScale(qreal scale)
    {
        if (scale <= 1.00001) {
            releaseItem(); m_scale = 1.0; return;
        }
        if (!m_item) {
            if (!validCursor() || effects->isScreenLocked() || effects->isCursorHidden()) {
                stop(); return;
            }
            // CursorItem tracks currentCursorChanged, including application-provided surfaces.
            m_item = std::make_unique<SharpCursorItem>(effects->scene()->overlayItem(), m_highTheme);
            m_item->setPosition(m_mouse->pos());
            effects->hideCursor();
            m_ownsHide = true;
        }
        m_scale = scale;
        m_item->setTransform(QTransform::fromScale(scale, scale));
    }
    void releaseItem()
    {
        endMagnifiedScroll();
        m_frameSource.clear();
        m_frameTime.reset();
        m_item.reset();
        if (m_ownsHide) {
            m_ownsHide = false;
            if (effects) effects->showCursor();
        }
    }
    void stop()
    {
        m_anim.stop(); m_hold.stop(); m_detector.clear();
        m_target = m_scale = 1.0;
        releaseItem();
    }
    QPointer<Cursor> m_mouse;
    QPointer<SurfaceCursorSource> m_frameSource;
    std::optional<std::chrono::milliseconds> m_frameTime;
    CursorTheme m_highTheme;
    std::unique_ptr<SharpCursorItem> m_item;
    QTimer m_hold;
    QVariantAnimation m_anim, m_scrollAnim;
    QElapsedTimer m_scrollClock;
    ParsCapsule::ScrollMotion m_scroll;
    ParsShake::Detector m_detector;
    Micros m_ignoreUntil{0};
    qreal m_initial = 3.0;
    qreal m_scale = 1.0, m_target = 1.0;
    int m_grow = 110, m_shrink = 200, m_holdMs = 2000;
    bool m_ownsHide = false;
    qulonglong m_axisEvents=0,m_capsuleFrames=0;
};
}
KWIN_EFFECT_FACTORY_SUPPORTED_ENABLED(KWin::ParsFastShake, "parsfastshake.json",
    return KWin::ParsFastShake::supported();, return false;)
#include "parsfastshake.moc"
