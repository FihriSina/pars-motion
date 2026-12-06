// SPDX-License-Identifier: GPL-2.0-or-later
#pragma once
#include <algorithm>
#include <cmath>
#include <cstdint>
namespace ParsGlass {
constexpr int Radius=52;
constexpr int Rim=12;
constexpr int MaxSide=512;
constexpr int MaxTexels=MaxSide*MaxSide;
constexpr int MaxLogicalSide=1024;
struct Size {int w=0,h=0;};
inline Size textureSize(int w,int h) {
    if(w<144||h<144||w>MaxLogicalSide||h>MaxLogicalSide)return {};
    // Half logical resolution or smaller; never more than 1 MiB RGBA8.
    return {std::min(MaxSide,(w+1)/2),std::min(MaxSide,(h+1)/2)};
}
inline double distance(double x,double y,double w,double h) {
    double qx=std::abs(x-w/2)-w/2+Radius;
    double qy=std::abs(y-h/2)-h/2+Radius;
    return std::hypot(std::max(qx,0.),std::max(qy,0.))+std::min(std::max(qx,qy),0.)-Radius;
}
// Outer bound of the shader's 1.5px inward contour, rounded outward
// conservatively to whole logical pixels. Called only on size changes.
inline int guardInset(int y,int h) {
    const int dy=std::max({0,Radius-(y+1),y-(h-Radius)});
    return std::max(1,int(std::floor(Radius-std::sqrt(std::max(0.,double((Radius-1)*(Radius-1)-dy*dy))))));
}
// Axis-aligned damage bands include curved corners, never the full centre.
constexpr int Band=Radius+Rim;
}
