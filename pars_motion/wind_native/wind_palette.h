// SPDX-License-Identifier: GPL-2.0-or-later
#pragma once
#include <algorithm>
#include <array>
namespace ParsWind {
struct RGB { int r,g,b; };
inline constexpr int WaveFirst=9, WaveCount=3;
inline constexpr int WavePalettes[WaveCount][6][3]={
#define PARS_PALETTE(id, a,b,c, d,e,f, g,h,i, j,k,l, m,n,o, p,q,r) {{a,b,c},{d,e,f},{g,h,i},{j,k,l},{m,n,o},{p,q,r}},
#include "wind_palette.inc"
#undef PARS_PALETTE
};
inline int tintChannel(int base,int selected,int reference) {
    const int den=100*reference;
    return std::clamp((base*(35*reference+65*std::clamp(selected,0,255))+den/2)/den,0,255);
}
inline RGB waveTone(int style,int index,RGB tint) {
    const auto &c=WavePalettes[std::clamp(style-WaveFirst,0,WaveCount-1)][std::clamp(index,0,5)];
    return {tintChannel(c[0],tint.r,230),tintChannel(c[1],tint.g,245),tintChannel(c[2],tint.b,255)};
}
}
