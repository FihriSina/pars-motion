// SPDX-License-Identifier: GPL-2.0-or-later
#pragma once
#include <algorithm>
#include <cmath>

namespace ParsWind {
// The desktop progress is an input trigger, never the artwork's clock.
inline constexpr int BurstMs=1350, CancelMs=220;
inline double smoothstep(double t) {
    t=std::clamp(t,0.,1.);return t*t*(3.-2.*t);
}
inline double strokeOpacity(double q) {
    // Soft entry, sustained visibility, and a longer dissolving edge.
    return smoothstep(q/.22)*smoothstep((1.-q)/.32);
}
inline int duration(int ms,double factor) {
    if(!std::isfinite(factor)||factor<=0.)return 0;
    return int(std::lround(std::clamp(ms*factor,1.,2.*ms)));
}

// Production state machine, driven by one finite linear Qt animation.
// No desktop offset or input event can advance the artwork's phase.
struct Timeline {
    bool active=false,tracking=false,cancelling=false;
    int durationMs=0;
    double phase=0.,alpha=0.,fromPhase=0.,toPhase=1.,fromAlpha=0.;

    // Return true if a new clock is needed. A close same-direction swipe
    // can share the early part of the running burst instead of flashing.
    bool begin(double factor,bool sameDirection=false) {
        if(!duration(BurstMs,factor)){clear();return false;}
        if(active&&!cancelling&&sameDirection&&phase<.45){tracking=true;return false;}
        clear();active=tracking=true;durationMs=duration(BurstMs,factor);return true;
    }
    void tick(double t,double strength) {
        if(!active)return;
        t=std::clamp(t,0.,1.);
        phase=fromPhase+(toPhase-fromPhase)*t;
        alpha=cancelling?fromAlpha*(1.-smoothstep(t)):std::clamp(strength,0.,1.);
        if(t>=1.)complete();
    }
    // A successful commit does not reset, jump or truncate the clock.
    // Cancellation uses the same clock for a short continuous fade.
    bool finish(bool cancel,double factor) {
        if(!tracking)return false;
        tracking=false;
        if(!active)return false;
        if(!duration(BurstMs,factor)){clear();return false;}
        if(!cancel)return false;
        if(alpha<=.001||phase<=0.||phase>=1.){complete();return false;}
        const int base=duration(BurstMs,factor);
        durationMs=std::min(duration(CancelMs,factor),std::max(1,int(std::ceil((1.-phase)*base))));
        cancelling=true;fromPhase=phase;toPhase=std::min(1.,phase+double(durationMs)/base);fromAlpha=alpha;
        return true;
    }
    void complete(){active=false;cancelling=false;alpha=0.;phase=1.;}
    void clear(){*this=Timeline{};}
};
}
