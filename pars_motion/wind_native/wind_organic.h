// SPDX-License-Identifier: GPL-2.0-or-later
#pragma once
#include <algorithm>
#include <array>
#include <cmath>

namespace ParsWind {
// 80 intervals across 1350 ms: approximately 60 shape samples/s at normal
// speed. Only visited frames are rasterized, shared across strokes/outputs.
// At 384x128 RGBA the absolute cache ceiling is 81 * 192 KiB (15.2 MiB).
inline constexpr int OrganicSteps=80;
struct OrganicPoint { double x,y; };
struct OrganicProfile { double lateral,vertical,cycles,wavelength,twist; };
inline constexpr std::array<OrganicProfile,12> OrganicProfiles{{
    {10,10,1.65,1.30,.22}, // Aero Drift: fine traveling ripples
    {15,12,1.30,.95,.28}, // Gale Ribbon: broad ribbon undulations
    { 9,10,1.00,.75,.20}, // Air Veil: gentle breathing
    {18,11,1.85,1.50,.35}, // Anime Wind: quick elastic curves
    {19,12,1.35,1.05,.40}, // Anime Waves: rolling crests
    {12,13,1.55,1.25,.18}, // Wave Flow: traveling sinusoidal bends
    {22,11,1.20,.85,.46}, // Gust Arc: curl and release
    {25,13,1.10,.82,.53}, // Tidal Crest: crest folds over its base
    {14,12,1.25,1.08,.31}, // Silk Current: flowing ribbons
    {28,12,1.10,.72,.58}, // Blue Breaker: rolling crown and foam
    {25,13,1.25,1.18,.52}, // Foam Twins: staggered wave crests
    {29,12,1.00,.83,.62}, // Kanagawa: curling claw-like crest
}};
inline int organicFrame(double phase) {
    return int(std::floor(std::clamp(phase,0.,1.)*OrganicSteps+.5));
}
// Non-affine traveling deformation of ALL Bezier control points. The same
// map is used for water, foam, outlines and ribbons: shared edges stay joined.
// A fixed lower edge anchors the water; horizontal/vertical margins cannot
// leave the existing 192x64 artwork viewport. Mirroring happens AFTER warp.
inline OrganicPoint organicPoint(int style,int frame,double x,double y) {
    if(frame<0)return {x,y}; // exact original lightweight artwork
    constexpr double tau=6.283185307179586476925286766559;
    const auto &p=OrganicProfiles[std::clamp(style,0,11)];
    const double u=std::clamp(x/192.,0.,1.),v=std::clamp(y/64.,0.,1.);
    const double t=double(std::clamp(frame,0,OrganicSteps))/OrganicSteps;
    const double angle=tau*(p.cycles*t-p.wavelength*u+p.twist*v);
    const double top=1.-v;
    const double lateral=p.lateral*(.18+.82*top*top)*4.*u*(1.-u);
    const double vertical=p.vertical*4.*v*(1.-v)*(.42+.58*top);
    // Two harmonics create asymmetric crest curl and release, not just a
    // translated or uniformly scaled sprite. Layer-dependent phase gives the
    // foam and internal flow a different trajectory without separating them.
    return {std::clamp(x+lateral*(.78*std::sin(angle)+.22*std::sin(2.*angle+.5)),0.,192.),
            std::clamp(y+vertical*(.79*std::sin(angle+1.15)+.21*std::sin(2.*angle-.35)),0.,64.)};
}
}
