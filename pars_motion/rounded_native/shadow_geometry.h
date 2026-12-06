// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once
#include <algorithm>
#include <cmath>
namespace parsframe {
constexpr int radius = 34;
constexpr int padding = 22;
constexpr int corner = radius + padding;
constexpr int edge = padding + 4;
constexpr int payload = 4 * (4 * corner * corner + 4 * edge);
static_assert(payload <= 65536);
inline double cornerDistance(double x, double y) {
    // Position is relative to the window's top-left, not the shadow extent.
    return std::hypot(std::max(0.0, radius-x), std::max(0.0, radius-y)) - radius;
}
inline double alpha(double d) {
    // No dark rectangular backing: zero well inside the silhouette and at
    // the outer extent. Continuous soft transition; no runtime blur pass.
    const auto smooth=[](double t){t=std::clamp(t,0.0,1.0);return t*t*(3-2*t);};
    return 0.29 * smooth((d+3.0)/4.0) * std::exp(-std::max(0.0,d)*std::max(0.0,d)/128.0)
        * smooth((padding-d)/4.0);
}
inline int cornerAlpha(int x,int y) {
    return int(std::lround(255*alpha(cornerDistance(x+0.5-padding,y+0.5-padding))));
}
inline int edgeAlpha(int y) {
    return int(std::lround(255*alpha(padding-y-0.5)));
}
}
