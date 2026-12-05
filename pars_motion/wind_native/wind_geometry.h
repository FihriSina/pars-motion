// SPDX-License-Identifier: GPL-2.0-or-later
#pragma once
#include <algorithm>
#include <array>
#include <cmath>
#include "wind_timing.h"
namespace ParsWind {
inline constexpr int StyleCount=6;
struct Area { double x,y,w,h; };
struct Stroke { double x,y,w,h,opacity; };
inline Area area(double x,double y,double w,double h,int position=8,bool small=false) {
    if(position<1 || position>9)position=8;
    w=std::max(0.,w);h=std::max(0.,h);
    const double cw=std::min(small?210.:300.,w/3.*.84),ch=std::min(small?100.:145.,h/3.*.84);
    const int col=(position-1)%3,row=(position-1)/3;
    return {x+(col+.5)*w/3.-cw/2.,y+(row+.5)*h/3.-ch/2.,cw,ch};
}
inline Area center(double x,double y,double w,double h) {return area(x,y,w,h,5);}
inline int direction(double x,double y) {
    if(!std::isfinite(x) || !std::isfinite(y) || std::abs(x)<.015 || std::abs(y)>std::abs(x))return 0;
    return x>0?-1:1; // visual screen motion is opposite the desktop-grid offset
}
inline std::array<Stroke,5> strokes(double p,double strength,int direction,int style) {
    p=std::clamp(p,0.,1.);strength=std::clamp(strength,0.,1.);
    std::array<Stroke,5> result{};
    constexpr std::array<double,5> ys{.21,.39,.56,.72,.84};
    constexpr std::array<double,5> widths{.33,.53,.41,.28,.19};
    for(int i=0;i<5;++i) {
        const double widthScale=style==1?1.12:style==3?1.15:style==4?1.18:style==5?1.25:1.;
        const double h=style==2?.11:style==1?.16:style==3?.14:style==4?.19:style==5?.17:.10;
        double w=widths[i]*widthScale;
        double q=std::clamp((p-i*.075)/.70,0.,1.);
        double x=.08+(.84-w)*q;
        if(direction<0)x=1-x-w;
        double fade=strokeOpacity(q);
        result[i]={x,ys[i]-h/2,w,h, strength*std::max(0.,fade)*(i==4?.48:.9)};
    }
    return result;
}
}
