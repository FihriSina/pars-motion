// Read-only bridge for the Aurorae decoration's owning KWin Wayland window.
// No KWin private ABI calls; inspect only QObject properties and notify signals.
#include <QObject>
#include <QPointer>
#include <QVariant>
#include <QRectF>
#include <QMetaProperty>
#include <QTimer>
#include <QQmlExtensionPlugin>
#include <qqml.h>
#include "edge_geometry.h"

class EdgeProbe : public QObject {
    Q_OBJECT
    Q_PROPERTY(QObject* sourceDecoration READ sourceDecoration WRITE setSourceDecoration NOTIFY sourceDecorationChanged)
    Q_PROPERTY(bool corner READ corner NOTIFY cornerChanged)
public:
    using QObject::QObject;
    QObject *sourceDecoration() const { return m_decoration.data(); }
    bool corner() const { return m_corner; }
    void setSourceDecoration(QObject *deco) {
        if (m_decoration==deco) return;
        if (m_window) disconnect(m_window.data(),nullptr,this,nullptr);
        if (m_output) disconnect(m_output.data(),nullptr,this,nullptr);
        if (m_decoration) disconnect(m_decoration.data(),nullptr,this,nullptr);
        m_decoration=deco; m_window=nullptr; m_output=nullptr;
        if (deco) {
            connect(deco,&QObject::destroyed,this,[this]{m_decoration=nullptr; m_window=nullptr; setCorner(false);});
            QObject *owner=deco->parent();
            // KWin 6.3.6 creates the decoration with its Window as QObject parent.
            // Only the Wayland toplevel path guarantees the fixed outer frame
            // when the decoration negotiates a new top border.
            if (owner && owner->inherits("KWin::XdgToplevelWindow")) {
                m_window=owner;
                watch(owner,"frameGeometry"); watch(owner,"output");
                watch(owner,"move"); watch(owner,"resize");
                connect(owner,&QObject::destroyed,this,[this]{m_window=nullptr;setCorner(false);});
            }
        }
        setCorner(false); queueRefresh(); emit sourceDecorationChanged();
    }
signals:
    void sourceDecorationChanged();
    void cornerChanged();
private slots:
    void queueRefresh() {
        if (m_queued) return;
        m_queued=true;
        QTimer::singleShot(0,this,[this]{m_queued=false; refresh();});
    }
private:
    void watch(QObject *o,const char *name) {
        const int p=o->metaObject()->indexOfProperty(name);
        if (p<0) return;
        const auto prop=o->metaObject()->property(p);
        if (prop.hasNotifySignal()) QObject::connect(o,prop.notifySignal(),this,metaObject()->method(metaObject()->indexOfSlot("queueRefresh()")),Qt::UniqueConnection);
    }
    void setCorner(bool value) { if (value!=m_corner) { m_corner=value; emit cornerChanged(); } }
    static ParsReveal::Rect rect(const QRectF &r) {return {r.x(),r.y(),r.width(),r.height()};}
    void refresh() {
        if (!m_window || !m_decoration) {setCorner(false);return;}
        // A move/resize is a user operation, never treat its transient geometry as a dock.
        if (m_window->property("move").toBool() || m_window->property("resize").toBool()) {setCorner(false);return;}
        QObject *out=m_window->property("output").value<QObject*>();
        if (out!=m_output) {
            if (m_output) disconnect(m_output.data(),nullptr,this,nullptr);
            m_output=out;
            if (out) {watch(out,"geometry"); connect(out,&QObject::destroyed,this,[this]{m_output=nullptr;setCorner(false);});}
        }
        if (!out) {setCorner(false);return;}
        const QVariant g=m_window->property("frameGeometry"), a=out->property("geometry");
        if (!g.canConvert<QRectF>() || !a.canConvert<QRectF>()) {setCorner(false);return;}
        setCorner(ParsReveal::cornerContact(rect(g.toRectF()),rect(a.toRectF())));
    }
    QPointer<QObject> m_decoration,m_window,m_output;
    bool m_corner=false,m_queued=false;
};
class GeometryPlugin : public QQmlExtensionPlugin {
    Q_OBJECT
    Q_PLUGIN_METADATA(IID QQmlExtensionInterface_iid)
public:
    void registerTypes(const char *uri) override { qmlRegisterType<EdgeProbe>(uri,1,0,"EdgeProbe"); }
};
#include "geometry.moc"
