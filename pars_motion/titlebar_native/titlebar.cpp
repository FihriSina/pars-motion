// SPDX-License-Identifier: GPL-3.0-or-later
// Plasma 6.3.x KDecoration3. No custom GL, input grabs, or window rules.
#include <KDecoration3/Decoration>
#include <KDecoration3/DecoratedWindow>
#include <KDecoration3/DecorationSettings>
#include <KDecoration3/DecorationButton>
#include <KDecoration3/DecorationButtonGroup>
#include <KPluginFactory>
#include <QFontMetricsF>
#include <QGuiApplication>
#include <QHoverEvent>
#include <QPainter>
#include <QRegularExpression>
#include <QSettings>
#include <QSignalBlocker>
#include <QStandardPaths>
#include <QTimer>
#include <QVariantAnimation>
#include <algorithm>
#include <cmath>
using namespace KDecoration3;
namespace ParsTitlebar {
class Button final : public DecorationButton {
public:
    Button(DecorationButtonType type, Decoration *d, QObject *parent) : DecorationButton(type,d,parent) {
        setGeometry(QRectF(0,0,24,24));
    }
    void paint(QPainter *p,const QRectF &) override {
        if (!isVisible() || type()==DecorationButtonType::Spacer) return;
        p->save();p->setRenderHint(QPainter::Antialiasing);
        const auto c=geometry().center();
        const auto w=decoration()->window();
        QColor fg=w->color(w->isActive()?ColorGroup::Active:ColorGroup::Inactive,ColorRole::Foreground);
        if(!fg.isValid())fg=w->palette().color(QPalette::WindowText);
        QColor bg=fg;bg.setAlpha(isPressed()?65:isHovered()?40:0);
        if(type()==DecorationButtonType::Close)bg=QColor("#ff6059");
        else if(type()==DecorationButtonType::Minimize)bg=QColor("#ffbd2e");
        else if(type()==DecorationButtonType::Maximize)bg=QColor("#28c840");
        if(!isEnabled())p->setOpacity(p->opacity()*.4);
        if(bg.alpha()) {p->setPen(Qt::NoPen);p->setBrush(bg);p->drawEllipse(c,6.5,6.5);}
        if(type()==DecorationButtonType::Menu){w->icon().paint(p,QRectF(c-QPointF(8,8),QSizeF(16,16)).toRect());p->restore();return;}
        if(type()==DecorationButtonType::Close || type()==DecorationButtonType::Minimize || type()==DecorationButtonType::Maximize){
            fg=QColor("#222222"); if(!isHovered() && !isPressed()){p->restore();return;}
        }
        p->setPen(QPen(fg,1.35,Qt::SolidLine,Qt::RoundCap,Qt::RoundJoin));p->setBrush(Qt::NoBrush);
        const auto line=[&](qreal x,qreal y,qreal a,qreal b){p->drawLine(c+QPointF(x,y),c+QPointF(a,b));};
        switch(type()){
        case DecorationButtonType::Close:line(-3,-3,3,3);line(-3,3,3,-3);break;
        case DecorationButtonType::Minimize:line(-3,0,3,0);break;
        case DecorationButtonType::Maximize:p->drawRect(QRectF(c-QPointF(3,3),QSizeF(6,6)));if(isChecked())line(-2,1,2,1);break;
        case DecorationButtonType::ApplicationMenu:line(-4,-3,4,-3);line(-4,0,4,0);line(-4,3,4,3);break;
        case DecorationButtonType::KeepAbove:case DecorationButtonType::KeepBelow:{int s=type()==DecorationButtonType::KeepAbove?-1:1;line(-4,-s,0,3*s);line(0,3*s,4,-s);break;}
        case DecorationButtonType::Shade:line(-4,-2,4,-2);line(-3,2,3,2);break;
        case DecorationButtonType::OnAllDesktops:p->drawEllipse(c,4,4);if(isChecked())p->drawEllipse(c,1.5,1.5);break;
        case DecorationButtonType::ContextHelp:p->drawText(QRectF(c-QPointF(6,6),QSizeF(12,12)),Qt::AlignCenter,QStringLiteral("?"));break;
        default:break;
        }
        p->restore();
    }
};
class Reveal final : public Decoration {
    Q_OBJECT
public:
    Reveal(QObject *parent,const QVariantList &args):Decoration(parent,args) {}
    bool init() override {
        auto create=[](DecorationButtonType t,Decoration *d,QObject *parent)->DecorationButton * {
            if(t==DecorationButtonType::Custom)return nullptr;
            return new Button(t,d,parent);
        };
        left=new DecorationButtonGroup(DecorationButtonGroup::Position::Left,this,create);
        right=new DecorationButtonGroup(DecorationButtonGroup::Position::Right,this,create);
        left->setSpacing(1);right->setSpacing(1);
        timer.setSingleShot(true);
        connect(&timer,&QTimer::timeout,this,[this]{if(!over && canHide() && !held())animate(false);});
        anim.setEasingCurve(QEasingCurve::InOutCubic);
        connect(&anim,&QVariantAnimation::valueChanged,this,[this](const QVariant &v){phase=v.toReal();layout();update();});
        connect(&anim,&QVariantAnimation::finished,this,[this]{if(phase<.001 && !over && canHide() && !held()){collapsed=true;geometry();}else if(phase<.999){animate(true);schedule();}layout();update();});
        const auto changed=[this]{geometry();layout();update();};
        connect(window(),&DecoratedWindow::widthChanged,this,[this]{geometry();layout();reevaluate();update();});
        connect(window(),&DecoratedWindow::maximizedChanged,this,[this]{reevaluate();});
        connect(window(),&DecoratedWindow::adjacentScreenEdgesChanged,this,changed);
        connect(window(),&DecoratedWindow::nextScaleChanged,this,changed);
        connect(this,&Decoration::bordersChanged,this,[this]{layout();update();});
        connect(window(),&DecoratedWindow::captionChanged,this,[this]{update();});
        connect(window(),&DecoratedWindow::paletteChanged,this,[this]{update();});
        connect(window(),&DecoratedWindow::activeChanged,this,[this](bool active){if(active){animate(true);schedule();}else schedule();update();});
        connect(window(),&DecoratedWindow::shadedChanged,this,[this]{reevaluate();});
        connect(window(),&DecoratedWindow::resizeableChanged,this,[this]{reevaluate();});
        connect(window(),&DecoratedWindow::applicationMenuActiveChanged,this,[this](bool active){if(active)animate(true);else schedule();});
        connect(settings().get(),&DecorationSettings::reconfigured,this,[this]{readSettings();geometry();reevaluate();});
        connect(settings().get(),&DecorationSettings::fontChanged,this,changed);
        connect(settings().get(),&DecorationSettings::borderSizeChanged,this,changed);
        connect(left,&DecorationButtonGroup::geometryChanged,this,[this]{if(!placing)layout();});
        connect(right,&DecorationButtonGroup::geometryChanged,this,[this]{if(!placing)layout();});
        readSettings();geometry();layout();schedule();
        return true;
    }
    void paint(QPainter *p,const QRectF &area) override {
        p->save();p->setClipRect(area,Qt::IntersectClip);p->setRenderHint(QPainter::Antialiasing,false);
        const auto g=window()->isActive()?ColorGroup::Active:ColorGroup::Inactive;
        QColor bg=window()->color(g,ColorRole::TitleBar), fg=window()->color(g,ColorRole::Foreground);
        if(!bg.isValid())bg=window()->palette().color(QPalette::Window);
        if(!fg.isValid())fg=window()->palette().color(QPalette::WindowText);
        // Paint the complete damaged decoration, never the application's content.
        p->setCompositionMode(QPainter::CompositionMode_Source);
        p->fillRect(QRectF(0,0,size().width(),borderTop()),Qt::transparent);
        // The old pixels are cleared on each frame; draw only the moving strip.
        if(phase>.001 && borderTop()>10){
            QColor moving=bg;moving.setAlphaF(bg.alphaF()*phase);
            p->save();p->setClipRect(QRectF(0,0,size().width(),borderTop()),Qt::IntersectClip);
            p->fillRect(QRectF(0,offset(),size().width(),fullHeight()),moving);p->restore();
        } else if(borderTop()<=10){
            p->fillRect(QRectF(0,0,size().width(),borderTop()),bg);
        }
        p->fillRect(QRectF(0,borderTop(),borderLeft(),std::max(0.,size().height()-borderTop())),bg);
        p->fillRect(QRectF(size().width()-borderRight(),borderTop(),borderRight(),std::max(0.,size().height()-borderTop())),bg);
        p->fillRect(QRectF(0,size().height()-borderBottom(),size().width(),borderBottom()),bg);
        p->setCompositionMode(QPainter::CompositionMode_SourceOver);
        p->setClipRect(QRectF(0,0,size().width(),borderTop()),Qt::IntersectClip);
        if(phase>.001 && borderTop()>10){
            p->setOpacity(phase);p->setPen(fg);p->setFont(settings()->font());
            qreal x=std::max(8.,left->geometry().right()+8),end=std::min(size().width()-8.,right->geometry().left()-8);
            if(right->geometry().width()==0)end=size().width()-8;
            if(end>x){QRectF text(x,offset(),end-x,fullHeight());p->drawText(text,Qt::AlignCenter,QFontMetricsF(p->font()).elidedText(window()->caption(),Qt::ElideMiddle,text.width()));}
            left->paint(p,area);right->paint(p,area);
        }else if(borderTop()>0){
            QColor hint=fg;hint.setAlpha(95);p->setPen(Qt::NoPen);p->setBrush(hint);p->drawRoundedRect(QRectF(size().width()/2-13,borderTop()/2-1,26,2),1,1);
        }
        p->restore();
    }
protected:
    void hoverEnterEvent(QHoverEvent *e) override {pointer(e->position());Decoration::hoverEnterEvent(e);}
    void hoverMoveEvent(QHoverEvent *e) override {pointer(e->position());Decoration::hoverMoveEvent(e);}
    void hoverLeaveEvent(QHoverEvent *e) override {over=false;schedule();Decoration::hoverLeaveEvent(e);}
    void mousePressEvent(QMouseEvent *e) override {pressed=true;timer.stop();Decoration::mousePressEvent(e);}
    void mouseReleaseEvent(QMouseEvent *e) override {pressed=false;Decoration::mouseReleaseEvent(e);schedule();}
private:
    DecorationButtonGroup *left=nullptr,*right=nullptr;
    QTimer timer;QVariantAnimation anim;QStringList excluded;
    qreal phase=1;bool over=false,pressed=false,collapsed=false,placing=false,enabled=true,onlyMaximized=true;
    int duration=240,delay=750;
    qreal snap(qreal v) const {const qreal s=std::max(1.,window()->nextScale());return std::round(v*s)/s;}
    qreal fullHeight() const {return snap(std::max(32.,std::ceil(QFontMetricsF(settings()->font()).height()+12)));}
    qreal offset() const {return -(1-phase)*fullHeight();}
    void readSettings(){
        QSettings s(QStandardPaths::writableLocation(QStandardPaths::ConfigLocation)+QStringLiteral("/pars-motion-titlebar.ini"),QSettings::IniFormat);
        s.beginGroup(QStringLiteral("Reveal"));enabled=s.value(QStringLiteral("enabled"),true).toBool();
        duration=std::clamp(s.value(QStringLiteral("duration"),240).toInt(),100,600);
        delay=std::clamp(s.value(QStringLiteral("delay"),750).toInt(),250,4000);
        onlyMaximized=s.value(QStringLiteral("only_maximized"),true).toBool();
        excluded=s.value(QStringLiteral("exceptions")).toString().split(';',Qt::SkipEmptyParts);
    }
    bool canHide() const {
        if(!enabled || window()->isModal() || window()->isShaded() || !window()->isResizeable() || window()->width()<320 || (onlyMaximized&&!window()->isMaximized()))return false;
        for(const QString &pattern:excluded){
            const auto re=QRegularExpression(QRegularExpression::wildcardToRegularExpression(pattern.trimmed()),QRegularExpression::CaseInsensitiveOption);
            if(re.match(window()->windowClass()).hasMatch())return false;
        }return true;
    }
    bool held() const {return pressed || QGuiApplication::mouseButtons()!=Qt::NoButton || window()->isApplicationMenuActive();}
    void pointer(const QPointF &p){const bool now=p.y()>=0 && p.y()<borderTop();if(now==over)return;over=now;if(over){timer.stop();animate(true);}else schedule();}
    void schedule(){timer.stop();if(!over&&canHide()&&phase>0)timer.start(delay);}
    void reevaluate(){if(!canHide()){timer.stop();animate(true);}else schedule();}
    void animate(bool show){
        if(show){timer.stop();if(collapsed){collapsed=false;geometry();}}else if(!canHide()||held()||over)return;
        const qreal target=show?1.:0.;if(anim.state()==QAbstractAnimation::Running && anim.endValue().toReal()==target)return;
        anim.stop();if(std::abs(target-phase)<.001){phase=target;layout();update();return;}
        {QSignalBlocker block(&anim);anim.setStartValue(phase);anim.setEndValue(target);anim.setDuration(std::max(1,int(duration*std::abs(target-phase))));anim.setCurrentTime(0);}
        anim.start();
    }
    void geometry(){
        if(!left||!right)return;
        const auto edges=window()->adjacentScreenEdges();
        qreal b=4;
        switch(settings()->borderSize()){
        case BorderSize::None:b=0;break;case BorderSize::NoSides:case BorderSize::Tiny:b=2;break;
        case BorderSize::Large:b=6;break;case BorderSize::VeryLarge:b=8;break;
        case BorderSize::Huge:b=12;break;case BorderSize::VeryHuge:b=16;break;case BorderSize::Oversized:b=20;break;default:break;}
        const qreal l=(edges.testFlag(Qt::LeftEdge)||settings()->borderSize()==BorderSize::NoSides)?0:snap(b);
        const qreal r=(edges.testFlag(Qt::RightEdge)||settings()->borderSize()==BorderSize::NoSides)?0:snap(b);
        const qreal bottom=edges.testFlag(Qt::BottomEdge)?0:snap(b);
        const QMarginsF wanted(l,collapsed?snap(6):fullHeight(),r,bottom);
        if(nextState()->borders()!=wanted)setBorders(wanted);
        setResizeOnlyBorders(QMarginsF((l||edges.testFlag(Qt::LeftEdge))?0:5,0,(r||edges.testFlag(Qt::RightEdge))?0:5,(bottom||edges.testFlag(Qt::BottomEdge))?0:5));
    }
    void layout(){
        if(!left||!right||placing)return;placing=true;
        const qreal y=phase<.001?-fullHeight()-24:offset()+(fullHeight()-24)/2;
        left->setPos(QPointF(borderLeft()+4,y));
        right->setPos(QPointF(std::max(0.,size().width()-borderRight()-4-right->geometry().width()),y));
        setTitleBar(QRectF(borderLeft(),0,std::max(0.,size().width()-borderLeft()-borderRight()),borderTop()));
        placing=false;
    }
};
}
K_PLUGIN_FACTORY_WITH_JSON(ParsTitlebarFactory,"titlebar.json",registerPlugin<ParsTitlebar::Reveal>();)
#include "titlebar.moc"
