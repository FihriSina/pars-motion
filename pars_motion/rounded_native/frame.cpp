// SPDX-License-Identifier: GPL-3.0-or-later
// Client-side popup frame adapter. No KWin effect, render callback or polling.
#include "shadow_geometry.h"
#include <KWindowShadow>
#include <QCoreApplication>
#include <QDebug>
#include <QGuiApplication>
#include <QImage>
#include <QPointer>
#include <QQuickItem>
#include <QQuickWindow>
#include <QQmlExtensionPlugin>
#include <QRegion>
#include <QTransform>
#include <qqml.h>
#include <QUrl>
#include <QVariant>
#include <array>

namespace {
using Tile = KWindowShadowTile::Ptr;
using Tiles = std::array<Tile,8>;
struct ShadowState {
    Tiles tiles;
    QMargins padding;
    bool created=false;
};
ShadowState readShadow(KWindowShadow *s) {
    return {{s->topLeftTile(),s->topTile(),s->topRightTile(),s->rightTile(),
             s->bottomRightTile(),s->bottomTile(),s->bottomLeftTile(),s->leftTile()},s->padding(),s->isCreated()};
}
bool sameShadow(const ShadowState &a,const ShadowState &b) { return a.tiles==b.tiles && a.padding==b.padding; }
bool writeShadow(KWindowShadow *s,const ShadowState &v) {
    s->destroy();
    s->setTopLeftTile(v.tiles[0]);s->setTopTile(v.tiles[1]);s->setTopRightTile(v.tiles[2]);s->setRightTile(v.tiles[3]);
    s->setBottomRightTile(v.tiles[4]);s->setBottomTile(v.tiles[5]);s->setBottomLeftTile(v.tiles[6]);s->setLeftTile(v.tiles[7]);
    s->setPadding(v.padding);
    return !v.created || s->create();
}
Tile tile(const QImage &image) { auto t=Tile::create();t->setImage(image);return t; }
ShadowState makeShadow() {
    using namespace parsframe;
    QImage c(corner,corner,QImage::Format_ARGB32_Premultiplied), e(1,edge,QImage::Format_ARGB32_Premultiplied);
    for(int y=0;y<corner;++y) for(int x=0;x<corner;++x) c.setPixel(x,y,qRgba(0,0,0,cornerAlpha(x,y)));
    for(int y=0;y<edge;++y) e.setPixel(0,y,qRgba(0,0,0,edgeAlpha(y)));
    return {{tile(c),tile(e),tile(c.mirrored(true,false)),tile(e.transformed(QTransform().rotate(90))),
             tile(c.mirrored(true,true)),tile(e.mirrored(false,true)),tile(c.mirrored(false,true)),tile(e.transformed(QTransform().rotate(-90)))},
             QMargins(padding,padding,padding,padding),true};
}
bool themePath(const QString &s) { return s==QStringLiteral("dialogs/background") || s==QStringLiteral("solid/dialogs/background"); }
bool namedType(QObject *o,const QByteArray &type) {
    if(!o)return false;
    for(auto m=o->metaObject();m;m=m->superClass()) {
        const QByteArray n=m->className();
        if(n==type || n.endsWith("::"+type))return true;
    }
    return false;
}
}

class FrameController : public QObject {
    Q_OBJECT
    Q_PROPERTY(bool applied READ applied NOTIFY appliedChanged)
    Q_PROPERTY(QString revision READ revision CONSTANT)
public:
    using QObject::QObject;
    ~FrameController() override { clear(); }
    bool applied() const { return applied_; }
    QString revision() const { return QStringLiteral("PARS_MOTION_ROUNDED_V17"); }
    Q_INVOKABLE void configure(QQuickItem *representation,QQuickItem *owner,QQuickItem *frame,const QUrl &asset) {
        const QString path=asset.isLocalFile()?asset.toLocalFile():QString();
        if(rep_==representation && owner_==owner && frame_==frame && asset_==path)return;
        clear();
        rep_=representation;owner_=owner;frame_=frame;asset_=path;
        win_=rep_?rep_->window():nullptr;
        if(!validOwner()) { fail("ownership-or-platform");return; }
        connect(win_.data(),&QQuickWindow::visibleChanged,this,&FrameController::schedule);
        connect(win_.data(),&QQuickWindow::widthChanged,this,&FrameController::schedule);
        connect(win_.data(),&QQuickWindow::heightChanged,this,&FrameController::schedule);
        connect(win_.data(),SIGNAL(bordersChanged()),this,SLOT(schedule()));
        connect(frame_.data(),SIGNAL(imagePathChanged()),this,SLOT(schedule()));
        connect(frame_.data(),SIGNAL(maskChanged()),this,SLOT(schedule()));
        connect(frame_.data(),SIGNAL(enabledBordersChanged()),this,SLOT(schedule()));
        schedule();
    }
    Q_INVOKABLE void clear() {
        busy_=true;
        revert();
        if(win_)disconnect(win_.data(),nullptr,this,nullptr);
        if(frame_)disconnect(frame_.data(),nullptr,this,nullptr);
        if(manager_)disconnect(manager_.data(),nullptr,this,nullptr);
        rep_=nullptr;owner_=nullptr;frame_=nullptr;win_=nullptr;manager_=nullptr;shadow_=nullptr;
        asset_.clear();originalPath_.clear();native_=ShadowState{};custom_=ShadowState{};
        failed_=false;busy_=false;
    }
Q_SIGNALS:
    void appliedChanged();
private Q_SLOTS:
    void schedule() {
        if(failed_||queued_)return;
        queued_=true;
        QMetaObject::invokeMethod(this,"refresh",Qt::QueuedConnection);
    }
    void refresh() {
        queued_=false;
        if(busy_||failed_||!rep_)return;
        busy_=true;
        updateFrame();
        busy_=false;
    }
private:
    bool validOwner() const {
        if(!rep_||!owner_||!frame_||!win_||QCoreApplication::closingDown() ||
            QCoreApplication::applicationName()!=QStringLiteral("plasmashell") ||
            !QGuiApplication::platformName().startsWith(QStringLiteral("wayland")) ||
            !namedType(win_,"AppletPopup") || rep_->window()!=win_.data() || frame_->window()!=win_.data() ||
            !asset_.endsWith(QStringLiteral("/lib/ParsRoundedFrameV17.svg")))return false;
        auto *owner=win_->property("appletInterface").value<QQuickItem*>();
        auto *main=win_->property("mainItem").value<QQuickItem*>();
        if(owner!=owner_||!main||main->parentItem()!=win_->contentItem())return false;
        QQuickItem *p=rep_;
        for(int depth=0;p&&p!=main&&depth<16;++depth)p=p->parentItem();
        if(p!=main||!namedType(frame_,"FrameSvgItem"))return false;
        auto *parent=frame_->parentItem();
        return parent==win_->contentItem() || (parent&&parent!=main&&parent->parentItem()==win_->contentItem()&&
                                               namedType(parent,"DialogBackground"));
    }
    bool validGeometry() const {
        return win_&&frame_&&win_->isVisible()&&frame_->property("enabledBorders").toInt()==15&&
            win_->width()>=160&&win_->height()>=160&&win_->width()<=8192&&win_->height()<=8192&&
            std::abs(frame_->width()-win_->width())<=1.0&&std::abs(frame_->height()-win_->height())<=1.0;
    }
    bool validMask() const {
        const QRegion mask=frame_->property("mask").value<QRegion>();
        const QRect b=mask.boundingRect();
        const int w=qRound(frame_->width()),h=qRound(frame_->height()),r=parsframe::radius;
        if(mask.isEmpty()||std::abs(b.width()-w)>1||std::abs(b.height()-h)>1||b.x()!=0||b.y()!=0)return false;
        for(const QPoint &p : {QPoint(0,0),QPoint(w-1,0),QPoint(0,h-1),QPoint(w-1,h-1)})
            if(mask.contains(p))return false;
        for(const QPoint &p : {QPoint(w/2,h/2),QPoint(r,1),QPoint(w-r-1,1),QPoint(1,h/2),QPoint(w-2,h/2),QPoint(w/2,h-2),QPoint(r/2,r/2),QPoint(w-r/2-1,h-r/2-1)})
            if(!mask.contains(p))return false;
        return true;
    }
    void setApplied(bool value) { if(applied_!=value){applied_=value;emit appliedChanged();} }
    void revert() {
        setApplied(false);
        // Never undo a third-party/theme change. Only restore our exact state.
        if(QCoreApplication::closingDown())return;
        if(win_&&frame_&&!originalPath_.isEmpty()&&frame_->property("imagePath").toString()==asset_)
            frame_->setProperty("imagePath",originalPath_);
        if(shadow_&&win_&&shadow_->window()==win_&&sameShadow(readShadow(shadow_),custom_)&&native_.created) {
            if(!writeShadow(shadow_,native_))qWarning()<<"PARS_MOTION_ROUNDED_V17 native shadow restore failed; Plasma will refresh it";
        }
    }
    void fail(const char *why) {
        failed_=true;revert();
        qWarning().noquote()<<"PARS_MOTION_ROUNDED_V17 fallback:"<<why;
    }
    void updateFrame() {
        if(!validOwner()){fail("owner-lost");return;}
        if(!validGeometry()){if(applied_)revert();return;}
        const QString path=frame_->property("imagePath").toString();
        if(!themePath(path)&&path!=asset_){fail("unknown-theme-frame");return;}
        if(!shadow_) {
            KWindowShadow *found=nullptr;
            // Plasma 6.3.6 owns exactly one KWindowShadow for each popup.
            for(auto *s:QCoreApplication::instance()->findChildren<KWindowShadow*>()) {
                if(s->window()!=win_||!namedType(s->parent(),"DialogShadows"))continue;
                if(found){fail("ambiguous-shadow");return;}found=s;
            }
            if(!found){fail("native-shadow-not-found");return;}
            shadow_=found;manager_=found->parent();
            connect(manager_.data(),SIGNAL(repaintNeeded()),this,SLOT(schedule()),Qt::QueuedConnection);
        }
        const auto state=readShadow(shadow_);
        const bool ours=sameShadow(state,custom_);
        if(ours&&state.created&&path==asset_&&validMask()){setApplied(true);return;}
        if(!ours){
            // Native geometry/theme updates can legitimately replace our tiles.
            // Save that new native state before reapplying our matching tiles.
            if(!state.created){fail("native-shadow-not-created");return;}
            native_=state;
        }
        if(themePath(path))originalPath_=path;
        if(originalPath_.isEmpty()){fail("native-frame-path-unavailable");return;}
        if(!custom_.created){
            custom_=makeShadow();
            for(const auto &t:custom_.tiles)if(!t->create()){fail("shadow-tile-create");return;}
        }
        if(path!=asset_&&!frame_->setProperty("imagePath",asset_)){fail("frame-path-write");return;}
        if(frame_->property("imagePath").toString()!=asset_||!validMask()){fail("rounded-mask-readback");return;}
        // A margin change may synchronously rebuild the theme shadow. Read it
        // again after setting the frame, before replacing its tiles.
        if(!shadow_||shadow_->window()!=win_){fail("native-shadow-lost");return;}
        const auto latest=readShadow(shadow_);
        if(!sameShadow(latest,custom_)) {
            if(!latest.created){fail("native-shadow-not-created");return;}
            native_=latest;
        }
        if(!sameShadow(latest,custom_)||!latest.created) {
            if(!writeShadow(shadow_,custom_)){fail("shadow-create");return;}
        }
        if(!sameShadow(readShadow(shadow_),custom_)||!shadow_->isCreated()){fail("shadow-readback");return;}
        const bool first=!applied_;
        setApplied(true);
        if(first)qInfo().noquote()<<"PARS_MOTION_ROUNDED_V17 applied radius=34 mask=verified shadow=created payload="<<parsframe::payload;
    }
    QPointer<QQuickItem> rep_,owner_,frame_;
    QPointer<QQuickWindow> win_;
    QPointer<QObject> manager_;
    QPointer<KWindowShadow> shadow_;
    QString asset_,originalPath_;
    ShadowState native_,custom_;
    bool applied_=false,busy_=false,queued_=false,failed_=false;
};

class RoundedPlugin : public QQmlExtensionPlugin {
    Q_OBJECT
    Q_PLUGIN_METADATA(IID QQmlExtensionInterface_iid)
public:
    void registerTypes(const char *uri) override { qmlRegisterType<FrameController>(uri,1,0,"FrameController"); }
};
#include "frame.moc"
