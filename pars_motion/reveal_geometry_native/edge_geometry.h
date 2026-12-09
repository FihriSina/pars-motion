#pragma once
#include <cmath>
#include <initializer_list>
namespace ParsReveal {
struct Rect { double x,y,w,h; };
// Match a corner, not an arbitrary one-edge contact. Logical-pixel tolerance
// accommodates the 539/541 split and fractional-scale rounding.
inline bool cornerContact(Rect g, Rect a) {
    for (double v : {g.x,g.y,g.w,g.h,a.x,a.y,a.w,a.h}) if (!std::isfinite(v)) return false;
    constexpr double t=2.0;
    if (g.w<240 || g.h<120 || a.w<=0 || a.h<=0 ||
        g.x<a.x-t || g.y<a.y-t || g.x+g.w>a.x+a.w+t || g.y+g.h>a.y+a.h+t) return false;
    const bool horizontal=std::abs(g.x-a.x)<=t || std::abs(g.x+g.w-a.x-a.w)<=t;
    const bool vertical=std::abs(g.y-a.y)<=t || std::abs(g.y+g.h-a.y-a.h)<=t;
    return horizontal && vertical;
}
}
