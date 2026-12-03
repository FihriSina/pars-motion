"""Reference geometry for the overflow Dock Wave and its Qt preview."""
import math

ZOOM = 1.7
RADIUS = 3


def weight(distance):
    d = abs(distance)
    return 0.0 if d >= RADIUS else (1 + math.cos(math.pi * d / RADIUS)) / 2


def push(distance):
    return 0.0 if abs(distance) >= RADIUS else math.sin(math.pi * distance / RADIUS) * weight(distance)


def positions(items, focus, strength, left, right):
    """Sorted native centres, widths and pitches -> scale and expanded centres.

    At zero strength, return the original geometry exactly. Only active
    magnification consumes additional space; use original gaps first.
    """
    if not items:
        return []
    n = len(items)
    amount = max(0, min(1, strength))
    for attempt in range(13):
        scales, centers, half = [], [], []
        for i, a in enumerate(items):
            sc = 1 + .7 * amount * weight((a['cx']-focus)/max(1, a['pitch']))
            scales.append(sc)
            half.append(a['w']*a['extra']*sc/2)
            if i == 0:
                centers.append(a['cx'])
            else:
                b = items[i-1]
                natural = a['cx']-b['cx']
                need = natural + max(0, half[i]+half[i-1]+2-max(natural, (a['w']*a['extra']+b['w']*b['extra'])/2+2))
                centers.append(centers[i-1]+need)
        if centers[-1]+half[-1]-centers[0]+half[0] <= right-left+.001:
            break
        amount = 0 if attempt == 11 else amount*.75
    if amount <= 0:
        return [{'scale': 1, 'cx': a['cx']} for a in items]
    k = 0
    while k+1 < n and items[k+1]['cx'] < focus:
        k += 1
    j = min(n-1, k+1)
    f = 0 if j == k else max(0,min(1,(focus-items[k]['cx'])/max(1,items[j]['cx']-items[k]['cx'])))
    shift = (items[k]['cx']+(items[j]['cx']-items[k]['cx'])*f)-(centers[k]+(centers[j]-centers[k])*f)
    shift = max(left+half[0]-centers[0], min(right-half[-1]-centers[-1],shift))
    return [{'scale': scales[i], 'cx': centers[i]+shift} for i in range(n)]
