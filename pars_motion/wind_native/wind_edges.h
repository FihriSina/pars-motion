// SPDX-License-Identifier: GPL-2.0-or-later
#pragma once
#include <algorithm>
#include <cmath>
namespace ParsWind {
// One static alpha mask for the layered wave sprites. A curved, feathered
// shoreline and tapered ends avoid an opaque straight image boundary.
inline double edgeSmooth(double t) {
    t=std::clamp(t,0.,1.);return t*t*(3.-2.*t);
}
inline double waveEdgeAlpha(double x,double y) {
    const double u=std::clamp(x/192.,0.,1.);
    // Asymmetric curved lower contour, narrower at both tips.
    const double shore=51.+10.*std::sin(3.141592653589793*u)+2.*std::sin(12.566370614359172*u+.45);
    return edgeSmooth((x-2.)/22.)*edgeSmooth((190.-x)/24.)
        *edgeSmooth((y-1.)/4.)*edgeSmooth((shore-y)/12.);
}
}
