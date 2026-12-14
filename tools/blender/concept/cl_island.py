"""Island heightfield (about 1.5 x 1.5 km) for the birds-eye concept: cliff rim, hills, ravines, lake, streams."""
import math

from mathutils import Vector

from cl_core import fbm, smooth

R = 750.0
CAPITAL = (60.0, 120.0)
OUTPOSTS = {"Zone 1 (lv 1-4)": (-10.0, -70.0), "Zone 2 (lv 4-7)": (335.0, 95.0), "Zone 3 (lv 7-10)": (-310.0, 235.0)}
LAKE = (-215.0, -125.0, 105.0)
HILLS = [((265.0, -285.0), 36.0, 135.0), ((-285.0, 305.0), 28.0, 115.0), ((120.0, 420.0), 14.0, 120.0)]
STREAMS = {
    "s1": [(300, -255), (215, -215), (110, -190), (10, -165), (-85, -150), (-135, -135)],
    "s2": [(-70, 330), (-120, 210), (-175, 90), (-205, -10)],
    "out": [(-230, -215), (-275, -330), (-300, -455), (-325, -575), (-345, -715)],
}
RAVINES = [[(150, 240), (210, 175), (270, 120), (330, 40), (395, -10), (455, -60)],
           [(-420, -30), (-355, -90), (-380, -190), (-430, -250), (-480, -330)]]
ROADS = {
    "r1": [(60, 120), (45, 60), (15, -10), (-10, -70)],
    "r2": [(60, 120), (140, 150), (230, 140), (290, 80), (335, 95)],
    "r3": [(60, 120), (-30, 175), (-130, 215), (-220, 240), (-310, 235)],
    "r4": [(-10, -70), (60, -150), (150, -250), (255, -300)],
}


def _dseg(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy + 1e-9)))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def dist_poly(x, y, pts):
    return min(_dseg(x, y, pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1]) for i in range(len(pts) - 1))


def rim_radius(x, y):
    a = math.atan2(y, x)
    return R * (1 + 0.06 * fbm(math.cos(a) * 3, math.sin(a) * 3, 1.0, 2, 3.0) + 0.04 * fbm(math.cos(a) * 9, math.sin(a) * 9, 1.0, 2, 8.0))


def top_height(x, y):
    h = 66.0 + 12.0 * fbm(x, y, 0.0045, 4, 1.0) + 3.0 * fbm(x, y, 0.025, 3, 5.0)
    for (cx, cy), amp, s in HILLS:
        h += amp * math.exp(-((x - cx) ** 2 + (y - cy) ** 2) / (2 * s * s))
    return h


_CAP_H = None


def height(x, y):
    global _CAP_H
    if _CAP_H is None:
        _CAP_H = top_height(*CAPITAL)
    d = math.hypot(x, y) / rim_radius(x, y)
    h = top_height(x, y)
    fc = smooth(190, 90, math.hypot(x - CAPITAL[0], y - CAPITAL[1]))
    h = h * (1 - fc) + _CAP_H * fc
    for name, (ox, oy) in OUTPOSTS.items():
        fo = smooth(70, 35, math.hypot(x - ox, y - oy))
        if fo > 0:
            h = h * (1 - fo) + top_height(ox, oy) * fo
    for rv in RAVINES:
        dd = dist_poly(x, y, rv)
        if dd < 60:
            h -= 24.0 * math.exp(-(dd / 17.0) ** 2) * smooth(1.0, 0.8, d)
    lx, ly, lr = LAKE
    dl = math.hypot(x - lx, y - ly)
    if dl < lr + 60:
        h -= 12.0 * smooth(lr + 55, lr - 20, dl)
    for k, st in STREAMS.items():
        dd = dist_poly(x, y, st)
        if dd < 14:
            h -= 2.6 * smooth(14, 2, dd)
    wall = smooth(1.0, 0.955, d) ** 0.85
    lip = 1.0 + 0.06 * smooth(0.955, 0.93, d) * smooth(0.9, 0.955, d)
    h = h * wall * lip
    if d > 1.0:
        h = -6.0 * smooth(1.0, 1.25, d) - 1.0 * smooth(1.0, 1.02, d) + 0.0
    return h


def lake_level():
    lx, ly, lr = LAKE
    return top_height(lx + lr * 1.6, ly) - 7.0
