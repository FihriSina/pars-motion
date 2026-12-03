// SPDX-License-Identifier: GPL-2.0-or-later
// Pure detector, shared by the KWin effect and the standalone regression test.
#pragma once
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <deque>

namespace ParsShake {
inline constexpr int DefaultTriggerMs = 120;
inline constexpr int MinTriggerMs = 50;
inline constexpr int MaxTriggerMs = 600;

class Detector {
    struct Sample { double x, y; std::int64_t us; };
    std::deque<Sample> points;
    int triggerMs = DefaultTriggerMs;
    double sensitivity = 2.5;
public:
    void clear() { points.clear(); }
    void configure(int ms, double threshold) {
        triggerMs = std::clamp(ms, MinTriggerMs, MaxTriggerMs);
        sensitivity = std::isfinite(threshold) ? std::clamp(threshold, 1.5, 8.0) : 2.5;
        clear();
    }
    bool update(double x, double y, std::int64_t us) {
        if (!std::isfinite(x) || !std::isfinite(y)) { clear(); return false; }
        // Never join separate gestures across a pause or a clock reset.
        if (!points.empty() && (us < points.back().us || us - points.back().us > 150000)) clear();
        while (!points.empty() && us - points.front().us > 1000000) points.pop_front();
        if (points.empty()) { points.push_back({x,y,us}); return false; }
        const double dx = x-points.back().x, dy = y-points.back().y;
        if (std::hypot(dx,dy) < 1.0) return false;
        if (points.size() >= 2) {
            const auto &a = points[points.size()-2];
            const auto &b = points.back();
            if ((b.x-a.x)*dx + (b.y-a.y)*dy >= 0.0) points.back() = {x,y,us};
            else points.push_back({x,y,us});
        } else points.push_back({x,y,us});
        if (points.size() > 128) points.pop_front();
        if (points.size() < 3) return false; // at least one reversal
        const auto elapsed = us - points.front().us;
        if (elapsed < std::int64_t(triggerMs)*1000) return false;
        double x0=points.front().x, x1=x0, y0=points.front().y, y1=y0, path=0;
        for (std::size_t i=1; i<points.size(); ++i) {
            const auto &p=points[i]; const auto &prev=points[i-1];
            x0=std::min(x0,p.x); x1=std::max(x1,p.x);
            y0=std::min(y0,p.y); y1=std::max(y1,p.y);
            path += std::hypot(p.x-prev.x,p.y-prev.y);
        }
        const double span=std::hypot(x1-x0,y1-y0);
        // A large, fast back-and-forth movement, not ordinary pointing or jitter.
        // Lower sensitivity threshold is easier, independently of the time gate.
        const double ratio=1.0+(sensitivity-1.0)*0.35;
        const double speed=400.0+80.0*sensitivity;
        if (span >= 100.0 && path/span >= ratio && path*1000000.0/elapsed >= speed) {
            clear(); return true;
        }
        return false;
    }
};
}
