"""Capital kit builders (hill houses, stairs, ramp, retaining walls, gates, quay, bollard, mill, fields, fence, haystack).
Blender axes: X along the piece, front/outside = -Y (glTF +Z), Z up. Pivot = base centre unless a docstring says otherwise."""
import math
import random

from mathutils import Vector

from hae import architecture as a
from hae import common as c
from hae import settlement_defence as D
from hae import settlement_kit as K

ST = K.STONE
DARK = "#625D54"
WOOD = "#8B5A2B"
THATCH = ["#C9A85A", "#B8964A", "#D4B46A", "#A98A44"]


def wedge(mb, x0, x1, y0, y1, z0, z1_at_x0, z1_at_x1, color):
    """Wedge (prism over X) whose top goes linearly from z1_at_x0 to z1_at_x1; bottom at z0."""
    a.solid(mb, [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
                 (x0, y0, z1_at_x0), (x1, y0, z1_at_x1), (x1, y1, z1_at_x1), (x0, y1, z1_at_x0)],
            [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], color)


def masonry(mb, rng, p0, p1, z0, z1, thick, row_h=0.9, wmin=0.8, wmax=1.6, colors=ST):
    """Coursed stone face between two plan points (any direction), thick = depth across the wall."""
    p0, p1 = Vector(p0), Vector(p1)
    d = p1 - p0
    length = d.length
    d.normalize()
    rows = max(1, round((z1 - z0) / row_h))
    h = (z1 - z0) / rows
    for r in range(rows):
        s = -(rng.uniform(0, 0.6) if r % 2 else 0.0)
        while s < length - 0.01:
            w = rng.uniform(wmin, wmax)
            sa, sb = max(s, 0.0), min(s + w, length)
            if length - sb < wmin * 0.5:
                sb = length
            if sb - sa > 0.1:
                za = z0 + r * h
                t = thick - rng.uniform(0, 0.06)
                a.obox(mb, p0 + d * sa + Vector((0, 0, za + h / 2)), p0 + d * sb + Vector((0, 0, za + h / 2)),
                       h - 0.03, t, rng.choice(colors), side=(0, 0, 1), taper=0.0)
            s = sb if sb == length else s + w


def courses_z(mb, rng, x0, x1, y, z0, z1, thick, row_h=0.6, colors=ST):
    a.courses(mb, rng, x0, x1, z0, z1, thick, row_h, colors=colors, y=y)


def steps(mb, rng, x0, x1, y0, y1, n, rise, base=0.0, colors=ST):
    """Solid steps rising along +X: step i spans from its riser to x1."""
    dx, dz = (x1 - x0) / n, rise / n
    for i in range(n):
        xa = x0 + i * dx
        top = base + (i + 1) * dz
        a.block(mb, ((xa + x1) / 2, (y0 + y1) / 2, top / 2), (x1 - xa - 0.01, y1 - y0 - 0.02, top), rng.choice(colors), taper=0.015)


def cheek(mb, x0, x1, y, t, z_at_x0, z_at_x1, z_bottom, color=DARK):
    """Sloped side wall of thickness t centred at y."""
    wedge(mb, x0, x1, y - t / 2, y + t / 2, z_bottom, z_at_x0, z_at_x1, color)


def stairs(name, width, seed):
    """prop_stairs_stone_*: width x 4.0 m footprint (x -2..2, y +-width/2), 10 steps rising 0 -> 2.0 m toward +X (top step
    at x=+2 is z 2.0), pivot base centre. Collision: ramp or box; joins: bottom edge x=-2 at ground, top edge x=+2 at z 2.0."""
    mb, rng = a.new(seed)
    hw = width / 2
    steps(mb, rng, -2.0, 2.0, -hw + 0.15, hw - 0.15, 10, 2.0)
    dx, dz = 4.0 / 10, 2.0 / 10
    for i in range(10):
        a.block(mb, (-2.0 + dx * i - 0.015, 0, (i + 1) * dz + 0.01), (0.07, width - 0.5, 0.05), ST[2], taper=0.01)
    for sy in (-1, 1):
        cheek(mb, -2.0, 2.0, sy * (hw - 0.15), 0.3, 0.45, 2.45, 0.0)
        a.block(mb, (2.0 - 0.1, sy * (hw - 0.15), 2.5), (0.3, 0.34, 0.12), ST[0], taper=0.02)
        a.block(mb, (-1.9, sy * (hw - 0.15), 0.55), (0.34, 0.34, 0.12), ST[0], taper=0.02)
        for q in range(4):
            a.block(mb, (-1.5 + q * 1.0, sy * (hw - 0.15), 0.5 + q * 0.5 + 0.12), (0.5, 0.34, 0.12), ST[(q + 1) % 4], taper=0.02)
        K.moss_tufts(mb, rng, -2.0, -0.6, sy * (hw - 0.15), 0.0, 2, scale=0.8)
    c.finish_static(mb, name, 1024, 10.0, wear=("city", {"moss": 0.25}), pbr="full")


def ramp():
    """prop_ramp_stone: 4.0 w x 8.0 long (x -4..4, y +-2), rising 0 -> 2.0 m toward +X, cobbled surface with low curbs.
    Pivot base centre. Collision: sloped box. Joins: low end x=-4 at ground, high end x=+4 at z 2.0."""
    mb, rng = a.new(61)
    wedge(mb, -4.0, 4.0, -1.8, 1.8, 0.0, 0.05, 2.0, "#8A8070")
    n = 16
    for i in range(n):
        x0, x1 = -4.0 + 8.0 * i / n, -4.0 + 8.0 * (i + 1) / n
        for k in range(5):
            y = -1.44 + 0.72 * k + (0.18 if i % 2 else -0.18) * 0.5
            za, zb = 0.05 + 1.95 * i / n, 0.05 + 1.95 * (i + 1) / n
            a.obox(mb, (x0 + 0.02, y, za + 0.03), (x1 - 0.02, y, zb + 0.03), 0.68 + rng.uniform(-0.04, 0.04), 0.12,
                   rng.choice(ST), side=(0, 1, 0))
    for sy in (-1, 1):
        cheek(mb, -4.0, 4.0, sy * 1.85, 0.3, 0.35, 2.4, 0.0)
        a.obox(mb, (-4.0, sy * 1.85, 0.4), (4.0, sy * 1.85, 2.45), 0.38, 0.12, ST[0], side=(0, 1, 0))
    K.moss_tufts(mb, rng, -4.0, -2.5, 1.9, 0.0, 3)
    c.finish_static(mb, "prop_ramp_stone", 1024, 10.0, wear=("city", {"moss": 0.2}), pbr="full")


def retaining_straight():
    """prop_retaining_wall_straight: 4.0 x 1.0 m footprint, 3.0 m tall; earth side +Y (glTF -Z), face -Y (glTF +Z),
    slightly battered. Pivot base centre. Collision: box. Joins: x = +-2 (continues in a line)."""
    mb, rng = a.new(62)
    a.courses(mb, rng, -2.0, 2.0, 0.0, 2.85, 0.96, 0.45, 0.6, 1.1, y=0.02)
    a.block(mb, (0, 0, 2.95), (4.0, 1.0, 0.2), "#7E7566", taper=0.03)
    for x in (-1.2, 0.9):
        a.block(mb, (x, -0.5, 1.5), (0.25, 0.1, 0.5), ST[2], taper=0.02)
        a.block(mb, (x, -0.52, 0.9), (0.2, 0.06, 0.12), "#1F2730")
    for x in (-1.5, -0.5, 0.5, 1.5):
        a.block(mb, (x, 0.0, 3.1), (0.9, 1.04, 0.1), ST[x > 0], taper=0.04)
    K.moss_tufts(mb, rng, -1.7, 1.7, -0.42, 0.0, 6, scale=0.8)
    c.finish_static(mb, "prop_retaining_wall_straight", 1024, 10.0, wear=("ruin", {"moss": 0.3}), pbr="full")


def retaining_corner():
    """prop_retaining_wall_corner: outer 90 degree corner, 4 x 4 m footprint (x -2..2, y -2..2), legs 1.0 thick, 3.0 m tall.
    Faces -Y (glTF +Z) and +X; earth fills x<1, y>-1. Pivot footprint centre. Collision: two boxes.
    Joins: leg end x=-2 (face -Y) and leg end y=+2 (face +X)."""
    mb, rng = a.new(63)
    a.courses(mb, rng, -2.0, 2.0, 0.0, 2.85, 0.96, 0.45, 0.6, 1.1, y=-1.5)
    masonry(mb, rng, (1.5, -1.0, 0), (1.5, 2.0, 0), 0.0, 2.85, 0.96, 0.45, 0.6, 1.1)
    a.block(mb, (0, -1.5, 2.95), (4.0, 1.0, 0.2), "#7E7566", taper=0.03)
    a.block(mb, (1.5, 0.5, 2.95), (1.0, 3.0, 0.2), "#7E7566", taper=0.03)
    for z in (0.3, 0.9, 1.5, 2.1, 2.7):
        a.block(mb, (2.0 - 0.02, -2.0 + 0.02, z), (0.34, 0.34, 0.3), rng.choice(ST), taper=0.01, yaw=rng.uniform(-3, 3))
    c.finish_static(mb, "prop_retaining_wall_corner", 1024, 10.0, wear=("ruin", {"moss": 0.3}), pbr="full")


def retaining_stairs():
    """prop_retaining_wall_stairs: 4.0 long x 3.0 deep (x -2..2, y -1.5..1.5); 1.0 thick 3.0 m wall at the back (y +0.5..1.5,
    earth +Y) and a 2.0 m wide stair (y -1.5..0.5) on the -Y (glTF +Z) face rising 0 -> 3.0 toward +X. Pivot footprint centre.
    Joins: wall line x=+-2; stair foot (x=-2, ground), stair top (x=+2, z 3.0)."""
    mb, rng = a.new(64)
    a.courses(mb, rng, -2.0, 2.0, 0.0, 2.85, 0.96, 0.45, 0.6, 1.1, y=1.0)
    a.block(mb, (0, 1.0, 2.95), (4.0, 1.0, 0.2), "#7E7566", taper=0.03)
    steps(mb, rng, -2.0, 2.0, -1.4, 0.5, 15, 3.0)
    cheek(mb, -2.0, 2.0, -1.45, 0.2, 0.3, 3.3, 0.0)
    a.block(mb, (1.9, -1.45, 3.35), (0.24, 0.24, 0.1), ST[0], taper=0.02)
    c.finish_static(mb, "prop_retaining_wall_stairs", 1024, 10.0, wear=("ruin", {"moss": 0.3}), pbr="full")


def _quay_top(mb, rng, x0, x1, y0, y1, ztop):
    a.block(mb, ((x0 + x1) / 2, (y0 + y1) / 2, ztop - 0.07), (x1 - x0, y1 - y0, 0.14), "#8A8070")
    x = x0
    while x < x1 - 0.05:
        w = min(rng.uniform(0.7, 1.1), x1 - x)
        a.block(mb, (x + w / 2, (y0 + y1) / 2, ztop - 0.01), (w - 0.04, y1 - y0 - 0.04, 0.05), rng.choice(ST), taper=0.01)
        x += w


def quay_straight():
    """prop_quay_straight: 4.0 long (x -2..2) x 3.0 deep (y 0..3), top at +1.0 m, stone to -1.5 below the water line.
    Pivot at WATER level on the water-side edge centre; water = -Y (glTF +Z), land = +Y (-Z). Collision: box.
    Joins: x=+-2 in a line. Coping stones and iron rings on the water face."""
    mb, rng = a.new(65)
    a.courses(mb, rng, -2.0, 2.0, -1.5, 1.0, 0.5, 0.62, 0.8, 1.4, y=0.25)
    a.block(mb, (0, 1.75, -0.25), (4.0, 2.5, 2.5), DARK)
    _quay_top(mb, rng, -2.0, 2.0, 0.0, 3.0, 1.0)
    a.block(mb, (0, 0.05, 0.96), (4.0, 0.34, 0.1), "#7E7566", taper=0.02)
    for x in (-1.0, 1.0):
        a.obox(mb, (x, -0.04, 0.35), (x, -0.04, 0.5), 0.08, 0.05, a.IRON)
        mb.tube((x, -0.08, 0.42), (x, -0.1, 0.42), [(0, .09, .09), (1, .09, .09)], 8, a.B, [(1.0, a.IRON)])
    K.moss_tufts(mb, rng, -2.0, 2.0, -0.05, -0.05, 5, scale=1.0)
    for x in (-1.5, -0.5, 0.5, 1.5):
        a.block(mb, (x, 0.05, 0.99), (0.9, 0.38, 0.05), ST[int(x > 0) + 1], taper=0.02)
    c.finish_static(mb, "prop_quay_straight", 1024, 10.0, wear=("ruin", {"moss": 0.3}), pbr="full")


def quay_corner():
    """prop_quay_corner: outer 90 degree quay corner, 4 x 4 m (x -2..2, y -2..2), top +1.0, stone to -1.5.
    Water on -Y (glTF +Z) and +X sides, land towards -X/+Y. Pivot footprint centre at water level.
    Joins: edge x=-2 continues a straight quay along X (water -Y); edge y=+2 continues along Y (water +X)."""
    mb, rng = a.new(66)
    a.courses(mb, rng, -2.0, 2.0, -1.5, 1.0, 0.5, 0.62, 0.8, 1.4, y=-1.75)
    masonry(mb, rng, (1.75, -2.0, 0), (1.75, 2.0, 0), -1.5, 1.0, 0.5, 0.62, 0.8, 1.4)
    a.block(mb, (0, 0, -0.25), (3.6, 3.6, 2.5), DARK)
    _quay_top(mb, rng, -2.0, 2.0, -2.0, 2.0, 1.0)
    a.block(mb, (0, -1.95, 0.96), (4.0, 0.34, 0.1), "#7E7566", taper=0.02)
    a.block(mb, (1.95, 0.17, 0.96), (0.34, 3.66, 0.1), "#7E7566", taper=0.02)
    c.finish_static(mb, "prop_quay_corner", 1024, 10.0, wear=("ruin", {"moss": 0.3}), pbr="full")


def quay_stairs():
    """prop_quay_stairs: 4.0 long (x -2..2) x 3.0 deep (y 0..3) quay with a 2 m wide landing stair (x -1..1) descending from
    +1.0 at the land side to -0.3 at the water side (6 steps). Pivot at WATER level on the water-side edge centre (water -Y).
    Joins: x=+-2 in a line with prop_quay_straight."""
    mb, rng = a.new(67)
    for sx in (-1, 1):
        x0, x1 = (-2.0, -1.0) if sx < 0 else (1.0, 2.0)
        a.courses(mb, rng, x0, x1, -1.5, 1.0, 0.5, 0.62, 0.6, 1.0, y=0.25)
        a.block(mb, ((x0 + x1) / 2, 1.75, -0.25), (1.0, 2.5, 2.5), DARK)
        _quay_top(mb, rng, x0, x1, 0.0, 3.0, 1.0)
        a.block(mb, ((x0 + x1) / 2, 0.05, 0.96), (1.0, 0.34, 0.1), "#7E7566", taper=0.02)
    n = 6
    dy = 2.4 / n
    for i in range(n):
        y0 = 0.6 + i * dy
        top = -0.3 + (i + 1) * (1.3 / n)
        ya = y0 if i else 0.0
        a.block(mb, (0, (ya + 3.0) / 2, (top - 1.5) / 2), (2.0, 3.0 - ya, top + 1.5), rng.choice(ST), taper=0.01)
    a.block(mb, (0, 0.3, -0.4), (2.0, 0.6, 0.2), "#4F6B63")
    c.finish_static(mb, "prop_quay_stairs", 1024, 10.0, wear=("ruin", {"moss": 0.3}), pbr="full")


def bollard():
    """prop_bollard: small mooring bollard 0.4 m dia x 0.8 m tall, pivot base centre. Collision: none/tiny cylinder r 0.2."""
    mb, rng = a.new(68)
    a.tube(mb, (0, 0, 0), (0, 0, 0.74), [(0, .22, .22), (.1, .19, .19), (.65, .17, .17), (.9, .24, .24), (1, .2, .2)], 12, "#4B4F5C")
    a.tube(mb, (0, 0, 0.7), (0, 0, 0.8), [(0, .24, .24), (1, .15, .15)], 12, "#5F6270")
    a.tube(mb, (0, 0, 0.3), (0, 0, 0.5), [(0, .2, .2), (.5, .2, .2), (1, .2, .2)], 10, "#B79A62")
    c.finish_static(mb, "prop_bollard", 256, 10.0, wear="t2", pbr="lite")


def gate(name, seed, w, d, h, pw, ph, join, lower):
    """Gatehouse builder lives in hae/settlement_defence.py."""
    D.gate(name, seed, w, d, h, pw, ph, join, lower)


def gate_upper():
    """prop_gate_upper: 6.0 w x 3.0 d x 7.0 h gatehouse; arched passage 3.2 x 4.0; wall joins at x=+-3.0 (wall thickness 1.2).
    Pivot base centre, front -Y (glTF +Z). Collision: two 1.4 x 3.0 pier boxes + lintel box above z 4.0."""
    gate("prop_gate_upper", 71, 6.0, 3.0, 7.0, 3.2, 4.0, 3.0, False)


def gate_lower():
    """prop_gate_lower: 8.0 w x 4.0 d x 9.0 h gatehouse; arched passage 4.0 x 5.0; wall joins at x=+-4.0.
    Pivot base centre, front -Y. Collision: two 2.0 x 4.0 pier boxes + lintel box above z 5.0. """
    gate("prop_gate_lower", 72, 8.0, 4.0, 9.0, 4.0, 5.0, 4.0, True)


def _house(name, seed, variant):
    mb, rng = a.new(seed)
    W, D = 8.4, 6.0
    hx, hy = W / 2, D / 2
    floor = 0.4
    a.block(mb, (0, 0, -0.35), (W, D, 1.5), DARK)
    levels = [(-hy, -hy / 3, -1.5), (-hy / 3, hy / 3, -0.75), (hy / 3, hy, 0.0)]
    for y0, y1, zb in levels:
        a.block(mb, (0, (y0 + y1) / 2, (zb + floor) / 2), (W, y1 - y0 + 0.02, floor - zb), rng.choice(ST))
        a.courses(mb, rng, -hx, hx, zb, floor, 0.12, 0.5, 0.8, 1.4, colors=K.STONE, y=y0 - 0.0)
        K.moss_tufts(mb, rng, -hx, hx, y0 - 0.08, zb, 6, scale=1.2)
    a.block(mb, (0, -hy + 0.4, 0.0), (W - 0.2, 0.8, 0.08), "#7C766A")
    wh = 3.0
    wx, wy = hx - 0.2, hy - 0.2
    zb, zt = floor, floor + wh
    plaster = {"a": "#DCCBA2", "b": "#D0BC92", "c": "#E2D2AD"}[variant]
    a.block(mb, (0, 0, (zb + zt) / 2), (2 * wx, 2 * wy, wh), plaster)
    a.block(mb, (0, 0, zb + 0.3), (2 * wx + 0.1, 2 * wy + 0.1, 0.6), "#8C8576")
    for sx in (-1, 1):
        for sy in (-1, 1):
            a.block(mb, (sx * wx, sy * wy, (zb + zt) / 2), (0.3, 0.3, wh), K.WOOD[0])
    for sy in (-1, 1):
        a.block(mb, (0, sy * (wy + 0.03), zt - 0.12), (2 * wx, 0.18, 0.24), K.WOOD[2])
        a.block(mb, (0, sy * (wy + 0.03), zb + 0.62), (2 * wx, 0.16, 0.14), K.WOOD[0])
        a.block(mb, (0, sy * (wy + 0.03), (zb + zt) / 2 + 0.3), (2 * wx, 0.15, 0.12), K.WOOD[0])
        for x in (-2.6, -1.0, 1.0, 2.6):
            a.block(mb, (x, sy * (wy + 0.03), (zb + zt) / 2 + 0.3), (0.16, 0.16, wh - 0.9), K.WOOD[0])
        for x0, x1 in ((-3.6, -2.6), (-1.0, 1.0), (2.6, 3.6)):
            if sy > 0 or rng.random() < 0.5:
                a.obox(mb, (x0 + 0.1, sy * (wy + 0.04), zb + 0.7), (x1 - 0.1, sy * (wy + 0.04), zt - 0.3), 0.12, 0.1, K.WOOD[0])
    for sx in (-1, 1):
        a.block(mb, (sx * (wx + 0.03), 0, zt - 0.12), (0.18, 2 * wy, 0.24), K.WOOD[2])
        a.block(mb, (sx * (wx + 0.03), 0, zb + 0.62), (0.16, 2 * wy, 0.14), K.WOOD[0])
        a.block(mb, (sx * (wx + 0.03), 0, (zb + zt) / 2 + 0.3), (0.16, 0.16, wh - 0.9), K.WOOD[0])
        for yy in (-1.9, 1.9):
            a.block(mb, (sx * (wx + 0.03), yy, (zb + zt) / 2 + 0.3), (0.14, 0.14, wh - 0.9), K.WOOD[0])
    fy = -wy - 0.06
    dx = 1.8 if variant != "b" else -1.9
    K.door(mb, dx, fy, floor, w=1.2, h=2.2, side=-1)
    if variant == "a":
        K.shield_plaque(mb, dx + 1.3, fy - 0.1, floor + 2.0, size=0.45)
    for xx in ((-2.5, 0.2) if variant != "b" else (1.0, 3.0)):
        K.window(mb, xx, fy, floor + 1.7, w=0.9, h=1.0, side=-1, flowers=(variant == "c" and xx == 0.2))
    sx0 = wx + 0.06
    for yy in (-1.2, 1.2):
        K.window(mb, sx0, yy, floor + 1.7, w=0.8, h=0.9, side=1, yaw_axis="y", shutters=False)
    pal = {"a": K.TERRACOTTA, "b": K.SLATE, "c": K.OCHRE}[variant]
    run = hy + 0.35
    K.gable_roof(mb, rng, run=run, rise=2.4, base=zt - 0.1, length=W + 0.1, colors=pal, rows=6, tile_w=0.95)
    for sx in (-1, 1):
        a.solid(mb, [(sx * (wx - 0.06), -wy + 0.02, zt - 0.02), (sx * (wx - 0.06), wy - 0.02, zt - 0.02), (sx * (wx - 0.06), 0, zt + 2.15),
                     (sx * (wx + 0.04), -wy + 0.02, zt - 0.02), (sx * (wx + 0.04), wy - 0.02, zt - 0.02), (sx * (wx + 0.04), 0, zt + 2.15)],
                [(0, 1, 2), (5, 4, 3), (0, 2, 5, 3), (1, 4, 5, 2), (0, 3, 4, 1)], plaster)
        a.obox(mb, (sx * (wx + 0.05), -wy + 0.1, zt), (sx * (wx + 0.05), 0, zt + 2.2), 0.14, 0.12, K.WOOD[0], side=(1, 0, 0))
        a.obox(mb, (sx * (wx + 0.05), wy - 0.1, zt), (sx * (wx + 0.05), 0, zt + 2.2), 0.14, 0.12, K.WOOD[0], side=(1, 0, 0))
        a.block(mb, (sx * (wx + 0.05), 0, zt + 0.5), (0.12, 2 * wy - 0.3, 0.12), K.WOOD[0])
        a.block(mb, (sx * (wx + 0.05), 0, zt + 0.9), (0.12, 0.12, 1.2), K.WOOD[0])
        K.window(mb, sx * (wx + 0.05), 0, zt + 1.0, w=0.45, h=0.6, side=sx, yaw_axis="y", shutters=False)
    if variant in ("a", "c"):
        K.chimney(mb, rng, -2.6, 1.2, zt + 0.9, 1.9)
    if variant == "b":
        K.chimney(mb, rng, 2.6, 1.0, zt + 0.9, 1.7)
        for sx in (-1, 1):
            a.block(mb, (sx * 3.0, -wy - 0.6, floor + 1.2), (0.18, 0.18, 2.4), K.WOOD[0])
            a.block(mb, (sx * 3.0, -wy - 0.6, floor + 0.05), (0.4, 0.4, 0.1), K.STONE[1], taper=0.04)
            a.obox(mb, (sx * 3.0, -wy - 0.6, floor + 1.9), (sx * 2.2, -wy - 0.1, floor + 2.3), 0.1, 0.1, K.WOOD[0])
        a.block(mb, (0, -wy - 0.7, floor + 2.35), (6.4, 1.2, 0.14), K.WOOD[2])
        K.shield_plaque(mb, -1.9 + 1.25, -wy - 0.08, floor + 1.7, size=0.4)
    if variant == "c":
        a.block(mb, (0, -wy - 0.1, zt - 0.6), (3.0, 0.5, 1.0), plaster)
        for x in (-1.5, 0.0, 1.5):
            a.block(mb, (x, -wy - 0.15, zt - 0.55), (0.14, 0.52, 1.0), K.WOOD[0])
        K.window(mb, 0, -wy - 0.4, zt - 0.6, w=1.0, h=0.6, side=-1, shutters=False)
        a.block(mb, (-2.4, -wy - 0.6, zb + 0.5), (0.9, 0.5, 0.9), "#8B5A2B", taper=0.02)
        for i in range(4):
            a.block(mb, (-2.4 - 0.3 + i * 0.2, -wy - 0.6, zb + 0.5), (0.02, 0.52, 0.9), K.WOOD[2])
        a.block(mb, (-2.4, -wy - 0.6, zb + 1.0), (0.8, 0.4, 0.14), "#4E7A3A", taper=0.1)
    K.moss_tufts(mb, rng, -wx, wx, -wy - 0.3, zb, 5)
    c.finish_static(mb, name, 2048, 10.0, wear=("city", {"moss": 0.12}), pbr="full")


def house(variant):
    """prop_house_hill_<a|b|c>: 8.4 x 6.0 m footprint (x +-4.2, y +-3.0), walls to z 3.4, ridge ~5.9 (X-aligned gable), pivot
    at the UPPER (back) ground level centre; stepped stone foundation drops 1.5 m toward the front (-Y, glTF +Z) in 3 terraces
    (to z -1.5). Door on the front (-Y). Collision: 8.4 x 6.0 box. a = brick-red roof + chimney, b = slate roof + porch + door left,
    c = ochre roof + dormer + flower box."""
    _house(f"prop_house_hill_{variant}", {"a": 81, "b": 82, "c": 83}[variant], variant)


def mill():
    """prop_mill: stone windmill, tapered tower radius 4.0 at the base (z 0), conical cap, body height 11 m. Door on -Y (glTF +Z).
    Separate node `Sails`: origin at the hub (0, -4.0, 6.5), 4 lattice sails radius 6.0 in the XZ plane, spin about local Z
    (Blender Y axis) in Godot. Pivot base centre. Collision: circle r 4.0."""
    mb, rng = a.new(84)
    a.tube(mb, (0, 0, 0), (0, 0, 7.4), [(0, 3.85, 3.85), (.04, 3.75, 3.75), (.6, 3.15, 3.15), (1, 2.7, 2.7)], 20, "#625D54", 1)
    D._ring(mb, rng, 0.0, 7.4, 4.0, 2.85, 17, 9, colors=ST)
    for z, r in ((3.0, 3.45), (5.2, 3.1)):
        a.tube(mb, (0, 0, z), (0, 0, z + 0.14), [(0, r + .12, r + .12), (1, r + .12, r + .12)], 20, "#756F63", 1)
    a.tube(mb, (0, 0, 7.3), (0, 0, 7.7), [(0, 2.85, 2.85), (.5, 3.35, 3.35), (1, 3.4, 3.4)], 20, "#54331C")
    for i in range(20):
        ang = 2 * math.pi * i / 20
        a.block(mb, (3.2 * math.cos(ang), 3.2 * math.sin(ang), 7.5), (0.14, 0.14, 0.22), "#54331C", yaw=math.degrees(ang))
    K.cone_roof(mb, rng, 0, 0, 7.6, 11.0, 3.5, 9, ["#7A5A30", "#6E4F2A", "#8A6838", "#654826"], 20, lip=0.1,
                profile=lambda t: 3.45 * (1 - t) ** 1.25 if t < 0.5 else (3.45 * 0.5 ** 1.25) * (1 - t) * 2)
    a.tube(mb, (0, 0, 10.9), (0, 0, 11.4), [(0, .08, .08), (1, .04, .04)], 6, K.GOLD)
    a.block(mb, (0, -3.55, 0.95), (1.4, 0.4, 1.9), "#7B4A2A", taper=0.04)
    for z in (0.5, 1.4):
        a.block(mb, (0, -3.78, z), (1.2, 0.04, 0.12), K.IRON)
    K.shield_plaque(mb, 0, -3.5, 2.6, size=0.5)
    K.moss_tufts(mb, rng, -3.0, 3.0, -3.7, 0.0, 6, scale=1.4)
    a.block(mb, (0, -3.62, 1.0), (1.8, 0.3, 2.2), "#7E7566", taper=0.06)
    a.block(mb, (0, -3.9, 0.06), (2.2, 1.0, 0.12), ST[0], taper=0.04)
    for ang, z, wz in ((40, 4.6, 0.9), (-40, 4.6, 0.9), (150, 3.2, 0.8), (-150, 3.2, 0.8)):
        rr = 3.45 - z * 0.075
        x, y = rr * math.sin(math.radians(ang)), -rr * math.cos(math.radians(ang))
        a.block(mb, (x, y, z), (0.5, 0.3, wz), "#2B3A4A", taper=0.04, yaw=-ang)
    a.block(mb, (0, -3.0, 6.5), (0.8, 1.6, 0.8), a.TIMBER_DARK)
    a.tube(mb, (0, -3.2, 6.5), (0, -4.0, 6.5), [(0, .22, .22), (1, .3, .3)], 8, "#54331C")

    def sails():
        import bpy
        sm = c.MeshBuilder()
        sm.bevel_boxes = False
        srng = random.Random(85)
        hub = Vector((0, -4.0, 6.5))
        for k in range(4):
            ang = math.radians(45 + 90 * k)
            d = Vector((math.cos(ang), 0, math.sin(ang)))
            n = Vector((-d.z, 0, d.x))
            tip = d * 6.0
            a.obox(sm, d * 0.25 + Vector((0, -0.12, 0)), tip + Vector((0, -0.12, 0)), 0.28, 0.2, "#54331C", side=(0, 1, 0))
            for off in (0.35, 1.05):
                a.obox(sm, d * 1.4 + n * off + Vector((0, -0.2, 0)), tip + n * off + Vector((0, -0.2, 0)), 0.1, 0.1, "#6E4526", side=(0, 1, 0))
            for s in (1.4, 2.4, 3.4, 4.4, 5.4, 6.0):
                a.obox(sm, d * s + n * 0.2 + Vector((0, -0.22, 0)), d * s + n * 1.08 + Vector((0, -0.22, 0)), 0.1, 0.1, "#6E4526", side=(0, 1, 0))
            for s0, s1 in ((1.4, 2.4), (2.4, 3.4), (3.4, 4.4), (4.4, 5.4), (5.4, 6.0)):
                a.obox(sm, d * ((s0 + s1) / 2) + n * 0.7 + Vector((0, -0.22, 0)), d * ((s0 + s1) / 2) + n * 0.71 + Vector((0, -0.22, 0)),
                       s1 - s0 - 0.08, 0.78, "#E4D2A8" if srng.random() < 0.7 else "#D8C490", side=(d.x, 0, d.z), taper=0.0)
        a.tube(sm, (0, -0.02, 0), (0, -0.55, 0), [(0, .38, .38), (.6, .34, .34), (1, 0, 0)], 10, "#6E675B")
        obj = sm.to_object("Sails", skinned=False)
        obj.location = hub
        obj.data.materials.append(c.painted_vertex_material("mat_sails", noise_scale=10.0))
        c.finalize(obj)
        c.smart_uv(obj)
        c.bake_albedo(obj, 1024, wear="city", edge_wear=0.5, pbr="full")
        obj.data.color_attributes.remove(obj.data.color_attributes["Col"])

    c.finish_static(mb, "prop_mill", 2048, 10.0, wear="city", pbr="full", extra=sails)


def field(kind):
    """prop_field_wheat / prop_field_cabbage: 4 x 4 m tile (x, y +-2), pivot centre at ground, rows along X, ~0.08 soil slab.
    Wheat is 0.95 m tall with COLOR_0 wind weights (R sway from z 0.12, G phase per clump, B leaf mask); cabbage is static.
    Collision: none (walkable decor)."""
    mb, rng = a.new(86 if kind == "wheat" else 87)
    soil = ["#6B4A2E", "#5E4028", "#745234"]
    a.block(mb, (0, 0, 0.04), (4.0, 4.0, 0.08), soil[0], taper=0.02)
    rows = 8 if kind == "wheat" else 5
    step = 4.0 / rows
    for r in range(rows):
        y = -2.0 + step * (r + 0.5)
        a.block(mb, (0, y + step * 0.32, 0.1), (3.9, step * 0.22, 0.06), soil[1], taper=0.04)
        n = 11 if kind == "wheat" else 5
        for k in range(n):
            x = -1.9 + 3.8 * (k + rng.uniform(0.2, 0.8)) / n
            yy = y + rng.uniform(-0.06, 0.06)
            if kind == "wheat":
                mb.tag = (1.0, rng.random())
                for s in range(2):
                    h = rng.uniform(0.82, 1.0)
                    bx, by = x + rng.uniform(-0.1, 0.1), yy + rng.uniform(-0.08, 0.08)
                    lean = rng.uniform(-0.12, 0.12)
                    mb.tube((bx, by, 0.05), (bx + lean, by, h), [(0, .028, .028), (.85, .016, .016), (1, .012, .012)], 4, a.B,
                            [(0.7, "#C9A850"), (1.0, "#D8B65A")], 1)
                    mb.tube((bx + lean, by, h - 0.05), (bx + lean * 1.2, by, h + 0.2), [(0, .03, .03), (.5, .045, .045), (1, 0, 0)], 4, a.B,
                            "#E6C468", 1)
                    a.obox(mb, (bx, by, 0.3), (bx + lean * 0.4 + 0.1, by, 0.72), 0.04, 0.012, "#B9964A", side=(0, 1, 0))
                if rng.random() < 0.08:
                    mb.ellipsoid((x + 0.05, yy, 0.8), (0.035, 0.035, 0.025), 5, 3, a.B, [(1.0, "#B8402E")])
            else:
                mb.tag = (0.0, 0.0)
                s = rng.uniform(0.9, 1.1)
                mb.ellipsoid((x, yy, 0.2 * s), (0.27 * s, 0.27 * s, 0.22 * s), 9, 5, a.B, [(1.0, rng.choice(["#6F9A3A", "#7DA33B", "#8AAE48"]))])
                mb.ellipsoid((x, yy, 0.28 * s), (0.33 * s, 0.33 * s, 0.1 * s), 9, 3, a.B, [(1.0, "#4E7A3A")])

    if kind == "wheat":
        c.finish_static(mb, "prop_field_wheat", 1024, 6.0, wear=("wild", {"dirt": .12, "moss": 0, "nometal": 1}), pbr="lite", wind=(1.0, 0.12))
    else:
        c.finish_static(mb, "prop_field_cabbage", 1024, 6.0, wear=("wild", {"dirt": .12, "moss": 0, "nometal": 1}), pbr="lite")


def fence_field():
    """prop_fence_field: 3.0 m field fence segment (x +-1.5), 1.1 m tall, centre pivot, posts at x=+-1.5 (neighbours share
    posts), two rails along X. Collision: thin box 3.0 x 0.15 x 1.1."""
    mb, rng = a.new(88)
    for sx in (-1, 1):
        a.block(mb, (sx * 1.45, 0, 0.55), (0.18, 0.18, 1.1), rng.choice(K.WOOD), taper=0.04, yaw=rng.uniform(-6, 6))
        a.block(mb, (sx * 1.45, 0, 1.12), (0.12, 0.12, 0.08), K.WOOD[3], taper=0.04)
        a.block(mb, (sx * 1.45, 0, 0.03), (0.3, 0.3, 0.06), ST[1], taper=0.04)
    for z in (0.4, 0.82):
        for k in range(3):
            a.obox(mb, (-1.5 + k, rng.uniform(-0.02, 0.02), z + rng.uniform(-0.02, 0.02)), (-0.52 + k, rng.uniform(-0.02, 0.02), z + rng.uniform(-0.03, 0.03)), 0.12, 0.08,
                   rng.choice(K.WOOD), side=(0, 1, 0))
    a.obox(mb, (-1.4, 0.07, 0.1), (1.4, 0.07, 0.9), 0.08, 0.05, K.WOOD[3], side=(0, 1, 0))
    K.moss_tufts(mb, rng, -1.4, 1.4, 0.0, 0.0, 3, scale=0.6)
    c.finish_static(mb, "prop_fence_field", 512, 8.0, wear=("wild", {"nometal": 1}), pbr="lite")


def haystack():
    """prop_haystack: round hay stack r 1.3 m, 2.2 m tall, pivot base centre, rope bands, straw tufts. Collision: circle r 1.3."""
    mb, rng = a.new(89)
    pts = [(0, 1.3), (.06, 1.34), (.4, 1.4), (.7, 1.1), (.9, .55), (1, 0.0)]

    def hay(t):
        for (t0, r0), (t1, r1) in zip(pts, pts[1:]):
            if t <= t1:
                return r0 + (r1 - r0) * (t - t0) / (t1 - t0)
        return 0.0
    K.cone_roof(mb, rng, 0, 0, 0.0, 2.2, 1.3, 11, ["#B8964A", "#D4B46A", "#C4A860", "#E0BC62"], 16, lip=0.09, profile=hay)
    for z, r in ((0.8, 1.42), (1.4, 1.2)):
        a.tube(mb, (0, 0, z), (0, 0, z + 0.07), [(0, r, r), (1, r, r)], 16, "#7B5B2E")
    for i in range(34):
        ang = rng.uniform(0, 6.28)
        z = rng.uniform(0.2, 1.8)
        r = 1.35 - max(0, z - 1.0) * 0.9
        a.obox(mb, (r * math.cos(ang), r * math.sin(ang), z), (r * 1.12 * math.cos(ang) + rng.uniform(-.1, .1), r * 1.12 * math.sin(ang), z - 0.1),
               0.05, 0.04, rng.choice(["#E6C468", "#C4A860", "#D4B46A"]), side=(0, 0, 1))
    c.finish_static(mb, "prop_haystack", 1024, 8.0, wear=("wild", {"nometal": 1, "moss": 0}), pbr="lite")
