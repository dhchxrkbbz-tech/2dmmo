"""Kingdom defences: city wall, round tower, city gate, upper/lower gatehouse, castle keep. Contracts (footprints, pivots, wall end caps,
tower spacing 7.6 m, passage sizes, join positions) are documented per builder and unchanged from the first art pass.
Blender axes: X along the piece, front/outside = -Y (glTF +Z), Z up, pivot base centre."""
import math

from mathutils import Vector

from hae import architecture as a
from hae import common as c
from hae import settlement_kit as K

ST = K.STONE
CAP = "#756F63"


def _ring(mb, rng, z0, z1, r0, r1, count_per_row, rows, colors=ST):
    """Curved masonry: `rows` staggered rings of blocks whose radius follows r0 (z0) -> r1 (z1)."""
    hrow = (z1 - z0) / rows
    for r in range(rows):
        zc = z0 + hrow * (r + 0.5)
        t = (zc - z0) / (z1 - z0)
        rad = r0 + (r1 - r0) * t - 0.12
        n = count_per_row
        for i in range(n):
            ang = 2 * math.pi * (i + (0.5 if r % 2 else 0.0)) / n + rng.uniform(-0.02, 0.02)
            w = 2 * math.pi * (rad + 0.1) / n
            a.block(mb, (rad * math.cos(ang), rad * math.sin(ang), zc + rng.uniform(-0.01, 0.01)),
                    (0.22 + rng.uniform(0, 0.06), w * 0.97, hrow * 0.94), rng.choice(colors), taper=0.01,
                    yaw=math.degrees(ang))


def city_wall():
    """prop_city_wall: crenellated stone city wall segment, 4.2 m tall to the merlon tops, 1.2 m thick (Y).
    Wall body 4.0 m along X (x = -2..2) plus 0.35 m end caps each side (total 4.7 m, x = -2.35..2.35) that sink into
    the towers: prop_tower_round has radius 1.95 at the base and 1.62 at the wall top (effective 1.8), so towers whose
    centres are 4.0 + 2 x 1.8 = 7.6 m apart leave no visible gap (caps overlap >= 0.1 m at the 1.2 m wide end).
    Detail: battered plinth, string course, outer arrow slit, corbelled parapet, coping, moss at the base."""
    mb, rng = a.new(42)
    a.courses(mb, rng, -2.35, 2.35, 0.0, 4.0, 1.2, 0.4, 0.5, 1.0, colors=ST)
    a.block(mb, (0, 0, 4.02), (4.7, 1.4, 0.2), CAP)
    a.block(mb, (0, -0.6, 2.35), (4.7, 0.1, 0.12), ST[1])
    a.crenellations(mb, rng, -2.35, 2.35, -0.55, 4.12, 0.3, 7, 0.6)
    a.crenellations(mb, rng, -2.35, 2.35, 0.55, 4.12, 0.3, 7, 0.6)
    K.corbels(mb, rng, -2.1, 2.1, -0.66, 3.82, 8, depth=0.18, w=0.28, h=0.32)
    K.arrow_slit(mb, 0.0, -0.58, 2.95, side=1, axis="x", h=0.85)
    K.arrow_slit(mb, -1.3, -0.58, 1.5, side=1, axis="x", h=0.7)
    a.block(mb, (0.9, -0.62, 0.15), (1.2, 0.12, 0.3), ST[3], taper=0.03)
    K.moss_tufts(mb, rng, -2.2, 2.2, -0.62, 0.0, 6)
    c.finish_static(mb, "prop_city_wall", 1024, 10.0, wear=("city", {"moss": 0.3}), pbr="full")


def _roof_profile(t):
    pts = [(0, 2.45), (0.1, 2.3), (0.4, 1.6), (0.8, 0.6), (1.0, 0.0)]
    for (t0, r0), (t1, r1) in zip(pts, pts[1:]):
        if t <= t1:
            return r0 + (r1 - r0) * (t - t0) / (t1 - t0)
    return 0.0


def tower_round():
    """prop_tower_round: round stone tower, radius 1.95 at the base tapering to 1.62 at z = 6.2 (effective 1.8 at wall height),
    9.5 m tall with a conical tiled roof; door on the -Y side. Pairs with prop_city_wall (see its docstring).
    Detail: coursed block rings, machicolation corbels, arrow slits, studded door, blue/gold pennant on the roof."""
    mb, rng = a.new(41)
    a.tube(mb, (0, 0, 0), (0, 0, 6.2), [(0, 1.8, 1.8), (.05, 1.7, 1.7), (.6, 1.55, 1.55), (1, 1.45, 1.45)], 18, "#625D54", 1)
    _ring(mb, rng, 0.0, 6.2, 1.95, 1.62, 11, 10)
    a.tube(mb, (0, 0, 0), (0, 0, 0.35), [(0, 2.0, 2.0), (1, 1.88, 1.88)], 18, "#6E675B", 1)
    a.tube(mb, (0, 0, 6.1), (0, 0, 6.5), [(0, 1.62, 1.62), (.5, 1.95, 1.95), (1, 2.0, 2.0)], 18, "#7C766A", 1)
    for i in range(18):
        ang = 2 * math.pi * i / 18
        a.block(mb, (1.8 * math.cos(ang), 1.8 * math.sin(ang), 6.0), (0.3, 0.3, 0.34), rng.choice(ST), taper=0.04, yaw=math.degrees(ang))
    a.tube(mb, (0, 0, 6.4), (0, 0, 6.5), [(0, 1.7, 1.7), (1, 1.7, 1.7)], 18, "#54331C")
    K.cone_roof(mb, rng, 0, 0, 6.5, 9.5, 2.6, 8, K.SLATE, 18, profile=_roof_profile)
    a.tube(mb, (0, 0, 9.4), (0, 0, 10.2), [(0, .08, .08), (1, .04, .04)], 6, "#D9A441")
    mb.ellipsoid((0, 0, 9.6), (0.16, 0.16, 0.16), 8, 4, K.B_, [(1.0, K.GOLD)])
    for ang, z in ((0, 4.8), (120, 3.2), (240, 5.0)):
        r = 1.58
        x, y = r * math.cos(math.radians(ang - 90)), r * math.sin(math.radians(ang - 90))
        a.block(mb, (x, y, z), (0.3, 0.3, 0.8), "#1F2730", taper=0.03, yaw=ang)
        a.block(mb, (x * 1.06, y * 1.06, z + 0.0), (0.2, 0.56, 1.0), ST[2], taper=0.02, yaw=ang)
    a.block(mb, (0, -1.7, 1.0), (1.0, 0.24, 1.9), "#7B4A2A", taper=0.02)
    for z in (0.5, 1.5):
        a.block(mb, (0, -1.84, z), (0.9, 0.04, 0.1), K.IRON)
    for sx in (-1, 1):
        a.block(mb, (sx * 0.56, -1.82, 1.0), (0.22, 0.34, 2.1), ST[0], taper=0.03)
    a.block(mb, (0, -1.82, 2.1), (1.5, 0.34, 0.24), ST[2], taper=0.03)
    K.shield_plaque(mb, 0, -1.58, 3.0, size=0.5)
    K.moss_tufts(mb, rng, -1.4, 1.4, -1.9, 0.0, 5)
    a.obox(mb, (0, 0.0, 10.15), (0.65, 0, 9.95), 0.38, 0.03, K.BLUE, side=(0, 0, 1), taper=0.0)
    a.obox(mb, (0.5, 0, 10.0), (0.7, 0, 9.95), 0.1, 0.035, K.GOLD, side=(0, 0, 1))
    c.finish_static(mb, "prop_tower_round", 1024, 10.0, wear=("city", {"moss": 0.3}), pbr="full")


def city_gate():
    """prop_city_gate: 12 x 3 m gatehouse, 4 m wide arched passage (walkable); collision = two 4 x 3 m tower boxes.
    Detail: coursed towers with corbelled parapets, arrow slits, voussoir arch, raised portcullis, open iron-bound leaves, blue/gold
    banners and a royal shield."""
    mb, rng = a.new(43)
    for sx in (-1, 1):
        cx = sx * 4.0
        a.courses(mb, rng, cx - 2.0, cx + 2.0, 0.0, 8.0, 2.9, 0.55, 0.7, 1.2, colors=ST)
        a.block(mb, (cx, 0, 8.1), (4.4, 3.4, 0.3), CAP)
        a.block(mb, (cx, -1.47, 4.1), (4.04, 0.1, 0.14), ST[1])
        a.crenellations(mb, rng, cx - 2.2, cx + 2.2, -1.55, 8.25, 0.4, 6, 0.7)
        a.crenellations(mb, rng, cx - 2.2, cx + 2.2, 1.55, 8.25, 0.4, 6, 0.7)
        K.corbels(mb, rng, cx - 1.9, cx + 1.9, -1.62, 7.8, 6, depth=0.2, w=0.34, h=0.4)
        K.arrow_slit(mb, cx, -1.46, 5.2, side=1, axis="x", h=1.0)
        K.arrow_slit(mb, cx, -1.46, 2.4, side=1, axis="x", h=0.8)
        K.moss_tufts(mb, rng, cx - 1.9, cx + 1.9, -1.55, 0.0, 5)
        K.banner(mb, cx + sx * -0.2, -1.62, 7.1, w=0.9, h=2.2, facing=-1)
    a.arch(mb, rng, 3.2, 2.0, 0.8, 3.0, 11)
    a.block(mb, (0, 0, 6.8), (5.6, 3.0, 1.6), ST[0], taper=0.02)
    a.block(mb, (0, 0, 7.75), (4.6, 3.4, 0.3), CAP)
    a.crenellations(mb, rng, -2.2, 2.2, -1.55, 7.9, 0.4, 5, 0.55)
    a.crenellations(mb, rng, -2.2, 2.2, 1.55, 7.9, 0.4, 5, 0.55)
    K.corbels(mb, rng, -2.0, 2.0, -1.62, 7.5, 5, depth=0.2, w=0.3, h=0.34)
    K.shield_plaque(mb, 0, -1.52, 6.0, size=0.9)
    for sx in (-1, 1):
        a.block(mb, (sx * 1.6, -1.5, 6.3), (0.1, 0.06, 0.1), K.GOLD)
    for i in range(9):
        x = -1.6 + i * 0.4
        a.block(mb, (x, -0.9, 4.45), (0.07, 0.07, 1.5), K.IRON, taper=0.01)
    for z in (3.9, 4.4, 4.9):
        a.block(mb, (0, -0.9, z), (3.4, 0.08, 0.08), K.IRON)
    for sx in (-1, 1):
        a.block(mb, (sx * 1.95, 0.9, 1.4), (0.1, 0.9, 2.6), "#7B4A2A")
        a.block(mb, (sx * 1.97, 0.9, 0.5), (0.04, 0.9, 0.12), K.IRON)
        a.block(mb, (sx * 1.97, 0.9, 2.0), (0.04, 0.9, 0.12), K.IRON)
    a.block(mb, (0, 0, 0.04), (4.0, 3.0, 0.08), "#6A645A")
    c.finish_static(mb, "prop_city_gate", 2048, 10.0, wear=("city", {"moss": 0.25}), pbr="full")


def gate(name, seed, w, d, h, pw, ph, join, lower):
    """Gatehouse: two piers around an arched passage pw x ph, battlements on top, wall joins at x=+-join.
    Detail: coursed piers, corbelled parapets, arrow slits, voussoir arch, raised portcullis, blue/gold banners and shield."""
    mb, rng = a.new(seed)
    hd = d / 2
    pier = (w - pw) / 2
    for sx in (-1, 1):
        cx = sx * (pw / 2 + pier / 2)
        a.courses(mb, rng, cx - pier / 2, cx + pier / 2, 0.0, h - 0.8, d - 0.1, 0.55, 0.7, 1.2, colors=ST)
        a.block(mb, (cx, 0, h - 0.7), (pier, d, 0.25), CAP)
        a.crenellations(mb, rng, cx - pier / 2, cx + pier / 2, -hd + 0.2, h - 0.575, 0.4, 5 if lower else 4, 0.55)
        a.crenellations(mb, rng, cx - pier / 2, cx + pier / 2, hd - 0.2, h - 0.575, 0.4, 5 if lower else 4, 0.55)
        K.corbels(mb, rng, cx - pier / 2 + 0.3, cx + pier / 2 - 0.3, -hd - 0.02, h - 1.0, 4, depth=0.18, w=0.3, h=0.34)
        K.arrow_slit(mb, cx, -hd + 0.02, h * 0.55, side=-1, axis="x", h=0.9)
        K.moss_tufts(mb, rng, cx - pier / 2, cx + pier / 2, -hd, 0.0, 3)
        K.banner(mb, cx, -hd - 0.1, h * 0.45 + 1.0, w=0.7 if not lower else 0.9, h=1.7 if not lower else 2.2, facing=-1)
    r = pw / 2
    spring = ph - r
    lint_top = h - 0.8
    a.courses(mb, rng, -pw / 2 - 0.05, pw / 2 + 0.05, ph + 0.3, lint_top, d - 0.1, 0.7, 0.8, 1.4, colors=ST)
    arc = [(r * math.cos(math.radians(90 * i / 8)), spring + r * math.sin(math.radians(90 * i / 8))) for i in range(9)]
    for sx in (-1, 1):
        poly = [(sx * x, z) for x, z in arc] + [(0, ph + 0.31), (sx * (r + 0.05), ph + 0.31)]
        n = len(poly)
        y0, y1 = -(d - 0.1) / 2, (d - 0.1) / 2
        pts = [(x, y0, z) for x, z in poly] + [(x, y1, z) for x, z in poly]
        faces = [tuple(range(n))[::-1], tuple(range(n, 2 * n))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
        a.solid(mb, pts, faces, ST[1])
    a.block(mb, (0, 0, lint_top + 0.1), (pw, d, 0.25), CAP)
    a.crenellations(mb, rng, -pw / 2, pw / 2, -hd + 0.2, lint_top + 0.225, 0.4, 5 if lower else 3, 0.55)
    a.crenellations(mb, rng, -pw / 2, pw / 2, hd - 0.2, lint_top + 0.225, 0.4, 5 if lower else 3, 0.55)
    for sy in (-1, 1):
        for i in range(9):
            am = math.pi * (i + 0.5) / 9
            dv = Vector((math.cos(am), 0, math.sin(am)))
            mid = Vector((0, sy * (hd - 0.2), spring)) + dv * (r + 0.2)
            a.obox(mb, mid - dv * 0.22, mid + dv * 0.22, 0.4, math.pi / 9 * (r + 0.2) * 1.05, rng.choice(ST), side=(0, 1, 0))
    K.shield_plaque(mb, 0, -hd - 0.02, ph + 1.3 if lower else ph + 1.0, size=0.8 if lower else 0.65)
    a.block(mb, (0, 0, 0.04), (pw, d, 0.08), "#6A645A")
    for sx in (-1, 1):
        a.block(mb, (sx * (pw / 2 - 0.03), 0, 0.08), (0.1, d, 0.1), K.IRON)
    nb = 7 if not lower else 9
    for i in range(nb):
        x = -r + 0.35 + i * (pw - 0.7) / (nb - 1)
        a.block(mb, (x, -hd + 0.55, ph - 0.55), (0.08, 0.08, 1.1), K.IRON, taper=0.02)
    for dz in (-1.05, -0.5, 0.0):
        a.block(mb, (0, -hd + 0.55, ph + dz - 0.0), (pw - 0.3, 0.1, 0.1), K.IRON)
    c.finish_static(mb, name, 2048, 10.0, wear=("city", {"moss": 0.25}), pbr="full")
