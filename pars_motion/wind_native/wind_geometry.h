// SPDX-License-Identifier: GPL-2.0-or-later
#pragma once
#include <algorithm>
#include <array>
#include <cmath>
namespace ParsWind {
struct Area { double x,y,w,h; };
struct Stroke { double x,y,w,h,opacity; };
inline Area center(double x,double y,double w,double h) {
    // A compact cluster, never larger than the middle cell of a 3 x 3 grid.
    double cw=std::max(0.,std::min(300.,w/3.*.84)), ch=std::max(0.,std::min(145.,h/3.*.84));
    return {x+(w-cw)/2,y+(h-ch)/2,cw,ch};
}
inline std::array<Stroke,5> strokes(double p,double strength,int direction,int style) {
    p=std::clamp(p,0.,1.);strength=std::clamp(strength,0.,1.);
    std::array<Stroke,5> result{};
    constexpr std::array<double,5> ys{.21,.39,.56,.72,.84};
    constexpr std::array<double,5> widths{.33,.53,.41,.28,.19};
    for(int i=0;i<5;++i) {
        double w=widths[i]*(style==1?1.12:1.), h=style==2?.11:style==1?.16:.10;
        double q=std::clamp((p-i*.075)/.70,0.,1.);
        double x=.08+(.84-w)*q;
        if(direction<0)x=1-x-w;
        double fade=std::sin(3.141592653589793*q);
        result[i]={x,ys[i]-h/2,w,h, strength*std::max(0.,fade)*(i==4?.48:.9)};
    }
    return result;
}
}
