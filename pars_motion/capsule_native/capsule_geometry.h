// SPDX-License-Identifier: GPL-2.0-or-later
#pragma once
#include <algorithm>
#include <cmath>
namespace ParsCapsule {
inline constexpr char Capability[] = "parsMotionMagnifiedCapsuleV1";
inline constexpr double Canvas = 64., Center = 32., BodyX = 18., BodyY = 4., BodyW = 28., BodyH = 56.;
inline constexpr double BarX = 23., BarW = 18., BarH = 6.4;
inline constexpr int MorphMs = 220, DirectionMs = 170, PulseMs = 420, IdleMs = 250;
// Only magnified cursor hand-off: normal capsule retains its original timing.
inline constexpr int MagnifiedEnterMs=90, MagnifiedIdleMs=360, MagnifiedLeaveMs=180;
inline double logicalScale(int configured) { return std::clamp(configured > 0 ? configured : 24,18,56)/59.4; }
inline double barY(double direction, double phase) {
    const double pulse=.5-.5*std::cos(6.28318530717958647692*phase);
    const double top=16.+4.*pulse, bottom=48.-4.*pulse;
    return top+(bottom-top)*std::clamp(direction,0.,1.);
}
inline double smooth(double x) { x=std::clamp(x,0.,1.);return x*x*(3.-2.*x); }
// Independent from the magnification scale. A single active animation drives
// the blend, direction and pulse; repeated axis events only renew the deadline.
struct ScrollMotion {
    double blend=0., direction=0., target=0., origin=0., directionTime=DirectionMs, pulse=0., remaining=0.;
    bool running=false;
    void axis(bool down) {
        const double next=down?1.:0.;
        if(!running){running=true;blend=.32;direction=target=origin=next;directionTime=DirectionMs;pulse=0.;}
        else if(next!=target){origin=direction;target=next;directionTime=0.;}
        remaining=MagnifiedIdleMs;
    }
    void leave(){remaining=0.;}
    void reset(){*this=ScrollMotion{};}
    void advance(double ms){
        if(!running || !std::isfinite(ms) || ms<=0.)return;
        const double entering=std::min(remaining,ms);
        remaining-=entering;
        blend=std::clamp(blend+entering/MagnifiedEnterMs,0.,1.);
        blend=std::clamp(blend-(ms-entering)/MagnifiedLeaveMs,0.,1.);
        directionTime=std::min(double(DirectionMs),directionTime+ms);
        direction=origin+(target-origin)*smooth(directionTime/DirectionMs);
        pulse=std::fmod(pulse+ms/PulseMs,1.);
        if(remaining<=0. && blend<=0.)reset();
    }
    double opacity()const{return smooth(blend);}
};
}
