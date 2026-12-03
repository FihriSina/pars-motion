"""Reference geometry for the bounded Dock Wave preview and regression tests.

The same equations run in ParsMotionState.qml in the actual Plasma panel.
No KDE access is required to exercise the geometry.
"""
import math

ZOOM = 1.7
RADIUS = 3
MIN_IDLE = 24


def weight(distance):
    d = abs(distance)
    return 0.0 if d >= RADIUS else (1 + math.cos(math.pi * d / RADIUS)) / 2


def push(distance):
    return 0.0 if abs(distance) >= RADIUS else math.sin(math.pi * distance / RADIUS) * weight(distance)


def geometry(cw, ch, aw, ah, cx, cy, extra, amount, displacement):
    if min(cw, ch, aw, ah) <= 0:
        return {'scale': 1, 'dx': 0, 'dy': 0}
    pad = min(3, min(cw, ch) * .10)
    ew, eh = aw * extra, ah * extra + (4 if extra > 1 else 0)
    cap = min((cw - 2 * pad) / ew, (ch - 2 * pad) / eh)
    rest = min(1, cap, max(min(1, MIN_IDLE / min(aw, ah)), cap / ZOOM))
    peak = min(cap, rest * ZOOM)
    scale = rest + (peak - rest) * max(0, min(1, amount))
    slack = max(0, cw - 2 * pad - ew * scale)
    center_x = cw / 2 + slack * .40 * max(-1, min(1, displacement))
    center_y = ch - pad - eh * scale / 2
    return {'scale': scale, 'dx': center_x - cx, 'dy': center_y - cy}
