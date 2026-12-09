#include <QCoreApplication>
#include <QEventLoop>
#include <QTimer>
#include <QQmlEngine>
#include <QQmlContext>
#include <QQmlComponent>
#include <QRectF>
#include <QDebug>
#include <QUrl>
#include <memory>
// Mirror just the relevant meta-object properties of the KWin 6.3.6 API.
namespace KWin {
class Output : public QObject {
    Q_OBJECT
    Q_PROPERTY(QRect geometry MEMBER geometry NOTIFY geometryChanged)
public: QRect geometry{0,0,1920,1080};
signals: void geometryChanged();
};
class XdgToplevelWindow : public QObject {
    Q_OBJECT
    Q_PROPERTY(QRectF frameGeometry MEMBER frame NOTIFY frameGeometryChanged)
    Q_PROPERTY(KWin::Output* output MEMBER output NOTIFY outputChanged)
    Q_PROPERTY(bool move MEMBER move NOTIFY moveResizedChanged)
    Q_PROPERTY(bool resize MEMBER resize NOTIFY moveResizedChanged)
public:
    QRectF frame{960,539,960,541}; KWin::Output *output=nullptr; bool move=false,resize=false;
signals: void frameGeometryChanged(); void outputChanged(); void moveResizedChanged();
};
}
static void flush() {QEventLoop loop;QTimer::singleShot(10,&loop,&QEventLoop::quit);loop.exec();}
int main(int argc,char **argv) {
    QCoreApplication app(argc,argv);
    if (argc!=2) return 2;
    KWin::Output out;KWin::XdgToplevelWindow window;window.output=&out;QObject decoration(&window);
    QQmlEngine engine;engine.rootContext()->setContextProperty("mockDecoration",&decoration);
    QQmlComponent comp(&engine);
    comp.setData("import \"parsgeometry\" as PG\nPG.EdgeProbe { sourceDecoration: mockDecoration }", QUrl::fromLocalFile(QString::fromLocal8Bit(argv[1])+"/probe.qml"));
    std::unique_ptr<QObject> obj(comp.create());
    if (!obj) {qCritical()<<comp.errors();return 3;}
    auto corner=[&]{flush();return obj->property("corner").toBool();};
    if (!corner()) return 4;
    window.frame=QRectF(482,120,1120,811);emit window.frameGeometryChanged();if (corner()) return 5;
    window.frame=QRectF(960,0,960,541);emit window.frameGeometryChanged();if (!corner()) return 6;
    window.move=true;emit window.moveResizedChanged();if (corner()) return 7;
    window.move=false;emit window.moveResizedChanged();if (!corner()) return 8;
    window.output=nullptr;emit window.outputChanged();if (corner()) return 9;
    qInfo()<<"Local QML geometry module import and corner detection passed.";
    return 0;
}
#include "probe.moc"
