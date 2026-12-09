"""World needs_assets props (shared/world/haelion/needs_assets.json). Blender axes: front -Y (glTF +Z), Z up, base-centre pivot
unless a docstring says otherwise."""
import math
import random

from mathutils import Vector

from hae import architecture as a
from hae import capital as k
from hae import common as c
from hae import weapon_models as wm
from hae import settlement_kit as K

ST = K.STONE


def castle_keep():
    """prop_castle_keep: 14 x 14 m footprint, 26 m tall landmark (collision box 14 x 14, server footprint 15). Central keep
    (x, y +-5.0) to z 17 with crenellations; four round corner turrets r 2.0 at (+-5, +-5) to z 20 with crenellated tops; a
    central round lantern tower with a conical roof to z 26. Gatehouse door (arched, 2.6 x 3.4) in the front (-Y, glTF +Z) face
    with steps. Pivot base centre. Joins: none (stand-alone)."""
    mb, rng = a.new(101)
    a.block(mb, (0, 0, 0.3), (13.9, 13.9, 0.6), "#7E7566", taper=0.15)
    a.block(mb, (0, 0, 8.6), (10.0, 10.0, 16.0), "#625D54")
    for (x0, y0, x1, y1) in ((-3.4, -5.0, 3.4, -5.0), (5.0, -3.4, 5.0, 3.4), (3.4, 5.0, -3.4, 5.0), (-5.0, 3.4, -5.0, -3.4)):
        k.masonry(mb, rng, (x0, y0, 0), (x1, y1, 0), 0.6, 16.6, 1.1, 1.35, 1.1, 2.0, colors=ST)
    a.block(mb, (0, 0, 16.75), (10.8, 10.8, 0.35), "#7E7566")
    a.block(mb, (0, 0, 12.3), (10.3, 10.3, 0.22), "#6E675B")
    a.block(mb, (0, 0, 7.3), (10.3, 10.3, 0.22), "#6E675B")
    for y in (-5.4, 5.4):
        a.crenellations(mb, rng, -5.2, 5.2, y, 16.9, 0.5, 8, 0.8)
    for sx in (-1, 1):
        for q in range(0, 8, 2):
            a.block(mb, (sx * 5.4, -5.2 + (q + 0.5) * 10.4 / 8, 17.3), (0.5, 10.4 / 8 * 0.95, 0.8), rng.choice(ST), taper=0.03)
    for sx in (-1, 1):
        for sy in (-1, 1):
            cx, cy = sx * 4.8, sy * 4.8
            for bz in range(6):
                z0, z1 = bz * 3.2, (bz + 1) * 3.2
                r0 = 2.05 - 0.25 * z0 / 19.2
                r1 = 2.05 - 0.25 * z1 / 19.2
                a.tube(mb, (cx, cy, z0), (cx, cy, z1 + 0.02), [(0, r0 + 0.05, r0 + 0.05), (.12, r0, r0), (1, r1, r1)], 14,
                       [(1.0, ST[(bz + sx + sy) % 4])], 1)
            for i in range(14):
                ang = 2 * math.pi * i / 14
                a.block(mb, (cx + 1.95 * math.cos(ang), cy + 1.95 * math.sin(ang), 18.7), (0.28, 0.4, 0.4), ST[i % 4], taper=0.03,
                        yaw=math.degrees(ang))
            for z in (5.0, 10.0, 15.0):
                a.tube(mb, (cx, cy, z), (cx, cy, z + 0.2), [(0, 2.0, 2.0), (1, 2.0, 2.0)], 16, "#7E7566")
            a.tube(mb, (cx, cy, 19.0), (cx, cy, 19.7), [(0, 1.8, 1.8), (.5, 2.15, 2.15), (1, 2.15, 2.15)], 16, "#7E7566")
            for q in range(8):
                ang = math.radians(q * 45 + 11)
                a.block(mb, (cx + 1.85 * math.cos(ang), cy + 1.85 * math.sin(ang), 20.1), (0.65, 0.5, 0.8), rng.choice(ST),
                        taper=0.03, yaw=math.degrees(ang) + 90)
            a.tube(mb, (cx, cy, 19.7), (cx, cy, 20.0), [(0, 1.9, 1.9), (1, 1.9, 1.9)], 16, "#54331C")
            for z in (6.5, 13.0):
                ang = math.atan2(cy, cx)
                a.block(mb, (cx + 1.95 * math.cos(ang), cy + 1.95 * math.sin(ang), z), (0.4, 0.3, 1.2), "#2B3A4A", taper=0.04,
                        yaw=math.degrees(ang) + 90)
    a.tube(mb, (0, 0, 17.0), (0, 0, 22.0), [(0, 3.1, 3.1), (.5, 2.85, 2.85), (1, 2.6, 2.6)], 16,
           [(0.5, ST[0]), (1.0, ST[2])], 1)
    a.tube(mb, (0, 0, 21.8), (0, 0, 22.3), [(0, 2.6, 2.6), (.5, 3.05, 3.05), (1, 3.0, 3.0)], 16, "#7E7566")
    pts = [(0, 3.2), (.08, 3.0), (.55, 1.7), (.9, .35), (1, 0.0)]

    def keep_roof(t):
        for (t0, r0), (t1, r1) in zip(pts, pts[1:]):
            if t <= t1:
                return r0 + (r1 - r0) * (t - t0) / (t1 - t0)
        return 0.0
    K.cone_roof(mb, rng, 0, 0, 22.2, 26.0, 3.3, 10, ["#2F5476", "#294A68", "#35597C", "#2B4F6F"], 16, lip=0.09, profile=keep_roof)
    a.tube(mb, (0, 0, 25.6), (0, 0, 26.0), [(0, .08, .08), (1, .03, .03)], 6, "#D9A441")
    for q in range(4):
        ang = math.radians(45 + 90 * q)
        a.block(mb, (2.85 * math.cos(ang), 2.85 * math.sin(ang), 19.8), (0.5, 0.35, 1.2), "#2B3A4A", taper=0.04, yaw=math.degrees(ang) + 90)
    fy = -5.55
    a.block(mb, (0, fy + 0.1, 2.2), (4.2, 0.5, 4.4), "#7E7566", taper=0.05)
    for i in range(7):
        am = math.pi * (i + 0.5) / 7
        dv = Vector((math.cos(am), 0, math.sin(am)))
        mid = Vector((0, fy - 0.25, 3.0)) + dv * 1.65
        a.obox(mb, mid - dv * 0.3, mid + dv * 0.3, 0.5, math.pi / 7 * 1.65 * 1.05, rng.choice(ST), side=(0, 1, 0))
    a.block(mb, (0, fy - 0.1, 1.5), (2.6, 0.3, 3.0), "#7B4A2A", taper=0.0)
    for q in range(6):
        a.block(mb, (-1.15 + q * 0.46, fy - 0.27, 1.5), (0.42, 0.1, 2.9), "#8B5A2B" if q % 2 else "#7B4A2A", taper=0.01)
    for z in (0.6, 1.5, 2.4):
        a.block(mb, (0, fy - 0.34, z), (2.5, 0.07, 0.14), a.IRON)
    for z, dp in ((0.0, 1.4), (0.2, 1.0), (0.4, 0.6)):
        a.block(mb, (0, fy - dp / 2, z + 0.1), (3.6, dp, 0.2), ST[0], taper=0.04)
    for sx in (-1, 1):
        K.banner(mb, sx * 2.05, fy - 0.2, 12.3, w=0.9, h=3.6, facing=-1)
        K.arrow_slit(mb, sx * 2.05, fy + 0.2, 6.6, side=-1, axis="x", h=1.3, w=0.2)
        K.window(mb, sx * 1.6, fy + 0.1, 14.4, w=0.8, h=1.2, side=-1, shutters=True)
    K.shield_plaque(mb, 0, fy - 0.3, 5.0, size=1.5)
    K.window(mb, 0, fy + 0.1, 10.0, w=1.2, h=1.8, side=-1, shutters=True)
    K.corbels(mb, rng, -5.0, 5.0, -5.62, 16.2, 10, depth=0.3, w=0.55, h=0.5)
    K.corbels(mb, rng, -5.0, 5.0, 5.62, 16.2, 10, depth=0.3, w=0.55, h=0.5)
    for q in range(6):
        for sx in (-1, 1):
            a.block(mb, (sx * 5.58, -4.2 + q * 1.7, 16.2), (0.3, 0.55, 0.5), rng.choice(ST), taper=0.04)
    K.moss_tufts(mb, rng, -6.2, 6.2, -6.4, 0.0, 10, scale=1.3)
    K.moss_tufts(mb, rng, -6.2, 6.2, 6.4, 0.0, 6, scale=1.3)
    c.finish_static(mb, "prop_castle_keep", 2048, 12.0, wear="city", pbr="full")


def dock_pier():
    """prop_dock_pier: wooden pier 3.0 w x 12.0 long, deck at +0.5 above water, piles to -0.8, post tops +0.7 (bounds 1.5 m).
    Pivot at WATER level, centre of the shore end; extends toward -Y (glTF +Z) over x +-1.5. Collision: none/deck box.
    Joins: shore end (y=0) rests on the bank."""
    mb, rng = a.new(102)
    L = 12.0
    for i in range(int(L / 0.3)):
        y0 = -i * 0.3
        a.block(mb, (rng.uniform(-0.03, 0.03), y0 - 0.15, 0.46), (2.9 + rng.uniform(-0.1, 0.0), 0.27, 0.07), rng.choice(["#8B5A2B", "#7B4A2A", "#9A6A38", "#6E4526"]), taper=0.01)
    for sx in (-1, 1):
        a.block(mb, (sx * 1.0, -L / 2, 0.36), (0.22, L, 0.16), "#54331C")
        a.block(mb, (sx * 0.0 + sx * 1.35, -L / 2, 0.52), (0.14, L, 0.1), "#6E4526")
    for j in range(7):
        y = -j * 2.0 - 0.3 if j < 6 else -L + 0.3
        a.block(mb, (0, y, 0.34), (2.7, 0.2, 0.12), "#54331C")
        for sx in (-1, 1):
            a.tube(mb, (sx * 1.2, y, -0.8), (sx * 1.2, y, 0.34 if j % 2 else 0.7), [(0, .12, .12), (.5, .14, .14), (1, .13, .13)], 8, "#6E4526")
    for sx in (-1, 1):
        a.block(mb, (sx * 1.35, -L + 0.25, 0.55), (0.16, 0.16, 0.3), "#54331C")
    a.tube(mb, (-1.1, -L + 0.5, 0.5), (-1.1, -L + 0.5, 0.58), [(0, .22, .22), (1, .22, .22)], 8, "#6E4526")
    a.tube(mb, (0.9, -3.0, 0.5), (0.9, -3.0, 0.62), [(0, .2, .2), (.5, .26, .26), (1, .2, .2)], 8, "#6E4526")
    for i in range(int(L / 0.3)):
        for sx in (-1, 1):
            if i % 2 == 0:
                a.block(mb, (sx * 1.0, -i * 0.3 - 0.15, 0.51), (0.04, 0.04, 0.02), a.IRON)
    for y in (-2.0, -6.0, -10.0):
        for sx in (-1, 1):
            a.block(mb, (sx * 1.35, y, 0.5), (0.16, 0.16, 0.16), "#4A2E19")
    a.block(mb, (1.35, -L + 0.25, 0.62), (0.2, 0.03, 0.2), K.BLUE)
    a.block(mb, (1.35, -L + 0.25, 0.68), (0.1, 0.035, 0.04), K.GOLD)
    for y in (-0.1, -4.0, -8.0):
        for sx in (-1, 1):
            K.moss_tufts(mb, rng, sx * 1.2, sx * 1.2 + 0.1, y, -0.7, 2, scale=0.7)
    c.finish_static(mb, "prop_dock_pier", 1024, 8.0, wear=("wild", {"nometal": 1, "moss": 0.15}), pbr="full")


def boat_rowing():
    """prop_boat_rowing: small rowing boat, hull 1.4 w x 5.0 long (y +-2.5, bow at -Y = glTF +Z), keel at z -0.4, gunwale
    +0.45, bow post to +0.8, oars extend to x +-1.0 (bounds 2.0 x 1.2 x 5.0). Pivot at WATER level, centre. Collision: none."""
    mb, rng = a.new(103)
    hull = c.rgba("#6E4526")
    inner = c.rgba("#8B5A2B")
    stations = []
    n = 14
    for i in range(n + 1):
        t = i / n
        y = -2.5 + 5.0 * t
        beam = 0.7 * (0.12 + 0.88 * (1 - abs(2 * t - 1) ** 2.2))
        depth = 0.4
        zg = 0.45 + (0.18 * (1 - 2 * t) ** 2 if t < 0.5 else 0.08 * (2 * t - 1) ** 2)
        zk = -depth * (1 - abs(2 * t - 1) ** 3) * 0.95 + (0.12 if t in (0.0, 1.0) else 0)
        if t == 0:
            zk = 0.15
        stations.append((t, y, beam, zg, zk))
    rings = []
    for t, y, beam, zg, zk in stations:
        pts = []
        m = 7
        for q in range(m + 1):
            u = q / m
            ang = math.pi * u
            x = -beam * math.cos(ang)
            z = zk + (zg - zk) * (1 - math.sin(ang))
            pts.append(((x, y, z), hull))
        inn = []
        for q in range(m, -1, -1):
            u = q / m
            ang = math.pi * u
            x = -(beam - 0.07) * math.cos(ang)
            z = zk + 0.07 + (zg - zk - 0.07) * (1 - math.sin(ang))
            inn.append(((x, y, z), inner))
        rings.append((t, pts + inn))
    mb.rings(rings, a.B)
    for y in (-0.9, 0.2, 1.2):
        beam = 0.7 * (0.12 + 0.88 * (1 - abs(2 * ((y + 2.5) / 5) - 1) ** 2.2))
        a.block(mb, (0, y, 0.2), (2 * beam - 0.1, 0.34, 0.07), "#9A6A38")
    a.block(mb, (0, 2.5, 0.42), (0.1, 0.1, 0.35), "#54331C", taper=0.02)
    a.block(mb, (0, -2.5, 0.55), (0.12, 0.2, 0.5), "#54331C", taper=0.02)
    a.block(mb, (0, -2.45, 0.85), (0.1, 0.1, 0.1), "#D9A441")
    for sx in (-1, 1):
        y = -0.15
        a.tube(mb, (sx * 0.58, y, 0.48), (sx * 0.58, y, 0.62), [(0, .05, .05), (1, .04, .04)], 6, "#4B4F5C")
        a.obox(mb, (sx * 0.15, y + 0.1, 0.5), (sx * 0.85, y + 0.15, 0.58), 0.08, 0.07, "#B79A62", side=(0, 1, 0))
        a.obox(mb, (sx * 0.85, y + 0.15, 0.58), (sx * 1.0, y + 0.25, 0.3), 0.17, 0.04, "#B79A62", side=(0, 1, 0))
    a.tube(mb, (0.3, 1.9, 0.14), (0.3, 1.9, 0.19), [(0, .18, .18), (1, .16, .16)], 8, "#B79A62")
    for y in (-1.6, -0.8, 0.8, 1.7):
        t = (y + 2.5) / 5
        beam = 0.7 * (0.12 + 0.88 * (1 - abs(2 * t - 1) ** 2.2))
        zg = 0.45 + (0.18 * (1 - 2 * t) ** 2 if t < 0.5 else 0.08 * (2 * t - 1) ** 2)
        for sx in (-1, 1):
            a.block(mb, (sx * (beam + 0.005), y, zg - 0.1), (0.04, 0.5, 0.1), K.BLUE)
            a.block(mb, (sx * (beam + 0.01), y, zg - 0.18), (0.03, 0.5, 0.03), K.GOLD)
    a.tube(mb, (0, -2.45, 0.4), (0, -2.45, 0.9), [(0, .04, .04), (1, .02, .02)], 6, K.GOLD)
    c.finish_static(mb, "prop_boat_rowing", 1024, 8.0, wear=("wild", {"nometal": 1, "moss": 0}), pbr="full")


def statue_fountain():
    """prop_statue_fountain: plaza fountain, basin r 2.5 (ashlar wall + moulded coping to z ~0.95, water disc at z 0.65),
    a fluted column carrying a spouting bowl, a moulded plinth and a ~1.5 m weathered-bronze knight statue (sword raised,
    shield, cloak; top ~4.4 m). Pivot base centre. Collision: circle r 2.6. Water spray is client FX."""
    mb, rng = a.new(104)
    n = 18
    for i in range(n):
        a0, a1 = 6.2832 * i / n, 6.2832 * (i + 1) / n
        for r, z0, z1 in ((2.58, 0.0, 0.1), (2.42, 0.1, 0.48), (2.42, 0.48, 0.84)):
            off = 0.5 * (z0 > 0.4)
            p0 = Vector((r * math.cos(a0 + off * (a1 - a0)), r * math.sin(a0 + off * (a1 - a0)), 0))
            p1 = Vector((r * math.cos(a1 + off * (a1 - a0)), r * math.sin(a1 + off * (a1 - a0)), 0))
            a.obox(mb, p0 + Vector((0, 0, (z0 + z1) / 2)), p1 + Vector((0, 0, (z0 + z1) / 2)), z1 - z0 - 0.02,
                   0.22 if z0 else 0.3, rng.choice(ST), side=(0, 0, 1))
        p0 = Vector((2.45 * math.cos(a0), 2.45 * math.sin(a0), 0.9))
        p1 = Vector((2.45 * math.cos(a1), 2.45 * math.sin(a1), 0.9))
        a.obox(mb, p0, p1, 0.12, 0.42, "#A89E8E" if i % 2 else "#B0A696", side=(0, 0, 1), taper=0.02)
    a.tube(mb, (0, 0, 0.05), (0, 0, 0.6), [(0, 2.35, 2.35), (1, 2.33, 2.33)], 24, "#6A6458")
    a.tube(mb, (0, 0, 0.6), (0, 0, 0.65), [(0, 2.34, 2.34), (1, 2.33, 2.33)], 28, [(0.5, "#3E6670"), (1.0, "#5A8C94")])
    a.tube(mb, (0, 0, 0.64), (0, 0, 0.66), [(0, 2.33, 2.33), (1, 0.6, 0.6)], 28, [(0.6, "#4F7C86"), (1.0, "#6E9EA4")], 1)
    # column with flutes and the spouting bowl
    a.tube(mb, (0, 0, 0.6), (0, 0, 0.85), [(0, .62, .62), (.5, .55, .55), (1, .5, .5)], 16, "#9C9182")
    for k in range(12):
        ang = 6.2832 * k / 12
        a.obox(mb, (0.36 * math.cos(ang), 0.36 * math.sin(ang), 0.85), (0.33 * math.cos(ang), 0.33 * math.sin(ang), 1.55),
               0.13, 0.12, "#A89E8E", side=(-math.sin(ang), math.cos(ang), 0))
    a.tube(mb, (0, 0, 0.85), (0, 0, 1.6), [(0, .36, .36), (1, .33, .33)], 16, "#958A7A")
    a.tube(mb, (0, 0, 1.55), (0, 0, 1.92), [(0, .3, .3), (.25, .55, .55), (.7, 1.0, 1.0), (1, 1.12, 1.12)], 20,
           [(0.6, "#9C9182"), (1.0, "#B0A696")])
    a.tube(mb, (0, 0, 1.92), (0, 0, 1.97), [(0, 1.12, 1.12), (1, 1.05, 1.05)], 20, "#A89E8E")
    a.tube(mb, (0, 0, 1.86), (0, 0, 1.9), [(0, 1.04, 1.04), (1, 1.0, 1.0)], 20, "#5A8C94")
    for q in range(4):
        ang = math.radians(45 + 90 * q)
        ca, sa = math.cos(ang), math.sin(ang)
        mb.ellipsoid((1.1 * ca, 1.1 * sa, 1.86), (0.09, 0.09, 0.08), 8, 4, a.B, [(1.0, "#7A6A44")])
        pts = [(1.12 * ca, 1.12 * sa, 1.86), (1.38 * ca, 1.38 * sa, 1.78), (1.58 * ca, 1.58 * sa, 1.35),
               (1.68 * ca, 1.68 * sa, 0.66)]
        wm.sweep(mb, pts, [(.035, .035), (.04, .04), (.05, .05), (.08, .02)], 6, "#9ECFD6")
    # plinth
    a.block(mb, (0, 0, 2.06), (0.9, 0.9, 0.2), "#8A8070", taper=0.05)
    a.block(mb, (0, 0, 2.28), (0.7, 0.7, 0.26), "#9C9182", taper=0.02)
    a.block(mb, (0, 0, 2.46), (0.82, 0.82, 0.1), "#A89E8E", taper=0.04)
    for sx, sy in ((0, -1), (0, 1), (-1, 0), (1, 0)):
        a.block(mb, (sx * 0.355, sy * 0.355, 2.28), (0.42 if sy else 0.02, 0.02 if sy else 0.42, 0.16), "#A88A4A")
    # bronze knight (front -Y): verdigris armour, gilded trims, dark-bronze cloak
    ar, tr, cl, dk = "#5C8574", "#B0904E", "#4A6E62", "#3E5248"
    z = 2.51
    for sx in (-1, 1):
        a.tube(mb, (sx * 0.1, 0.02 if sx > 0 else -0.06, z), (sx * 0.09, 0, z + 0.7),
               [(0, .07, .09), (.12, .055, .06), (.45, .065, .065), (.7, .075, .075), (1, .08, .08)], 10, ar)
        mb.ellipsoid((sx * 0.1, -0.04 if sx > 0 else -0.12, z + 0.04), (0.06, 0.1, 0.05), 8, 4, a.B, [(1.0, dk)])
        mb.ellipsoid((sx * 0.095, -0.04, z + 0.42), (0.06, 0.05, 0.05), 8, 4, a.B, [(1.0, tr)])
    a.tube(mb, (0, 0, z + 0.55), (0, 0, z + 0.85), [(0, .24, .18), (.6, .2, .15), (1, .17, .13)], 14, ar, 2)
    a.tube(mb, (0, 0, z + 0.83), (0, 0, z + 0.9), [(0, .18, .14), (1, .18, .14)], 14, tr)
    a.tube(mb, (0, 0, z + 0.88), (0, 0, z + 1.2), [(0, .17, .13), (.55, .21, .15), (1, .17, .12)], 14, ar, 2)
    a.obox(mb, (0, -0.15, z + 0.9), (0, -0.16, z + 1.17), 0.04, 0.02, tr, side=(1, 0, 0))
    for sx in (-1, 1):
        mb.ellipsoid((sx * 0.22, 0, z + 1.15), (0.11, 0.11, 0.08), 10, 5, a.B, [(0.8, ar), (1.0, tr)])
    a.tube(mb, (0, 0, z + 1.18), (0, 0, z + 1.27), [(0, .07, .07), (1, .06, .06)], 8, ar)
    mb.ellipsoid((0, -0.01, z + 1.35), (0.1, 0.11, 0.12), 12, 7, a.B, [(1.0, ar)])
    a.obox(mb, (-0.07, -0.105, z + 1.36), (0.07, -0.105, z + 1.36), 0.015, 0.01, dk, side=(0, 0, 1))
    wm.sweep(mb, [(0, 0.0, z + 1.47), (0, 0.08, z + 1.5), (0, 0.17, z + 1.42), (0, 0.22, z + 1.28)],
             [(.025, .05), (.03, .05), (.025, .04), (0, 0)], 6, tr)
    # sword arm raised forward
    sh, el, fi = Vector((0.24, 0, z + 1.12)), Vector((0.33, -0.1, z + 1.25)), Vector((0.31, -0.24, z + 1.42))
    a.tube(mb, sh, el, [(0, .07, .07), (1, .06, .06)], 8, ar)
    a.tube(mb, el, fi, [(0, .06, .06), (1, .055, .055)], 8, ar)
    mb.ellipsoid(tuple(fi), (0.055, 0.055, 0.055), 8, 4, a.B, [(1.0, ar)])
    blade_d = Vector((0, -0.45, 1.0)).normalized()
    a.obox(mb, fi - blade_d * 0.1, fi + blade_d * 0.06, 0.03, 0.03, dk, side=(1, 0, 0))
    a.obox(mb, fi + blade_d * 0.06 + Vector((-0.12, 0, 0)), fi + blade_d * 0.06 + Vector((0.12, 0, 0)), 0.04, 0.03, tr,
           side=(0, 0, 1))
    a.obox(mb, fi + blade_d * 0.08, fi + blade_d * 0.85, 0.07, 0.02, "#6E9888", side=(1, 0, 0), taper=0.03)
    mb.ellipsoid(tuple(fi - blade_d * 0.12), (0.03, 0.03, 0.03), 6, 3, a.B, [(1.0, tr)])
    # shield arm
    el2, fi2 = Vector((-0.31, -0.03, z + 0.86)), Vector((-0.3, -0.18, z + 0.92))
    a.tube(mb, Vector((-0.24, 0, z + 1.12)), el2, [(0, .07, .07), (1, .06, .06)], 8, ar)
    a.tube(mb, el2, fi2, [(0, .06, .06), (1, .055, .055)], 8, ar)
    sc_ = Vector((-0.38, -0.2, z + 0.92))
    a.tube(mb, sc_ + Vector((0.03, 0, 0)), sc_ - Vector((0.03, 0, 0)), [(0, .3, .3), (.5, .3, .3), (1, .27, .27)], 18,
           [(0.5, tr), (1.0, ar)])
    a.tube(mb, sc_ - Vector((0.03, 0, 0)), sc_ - Vector((0.09, 0, 0)), [(0, .09, .09), (1, 0.0, 0.0)], 10, tr)
    # cloak behind
    wm.sweep(mb, [(0, 0.12, z + 1.17), (0, 0.18, z + 0.9), (0, 0.24, z + 0.5), (0, 0.28, z + 0.1), (0, 0.3, z - 0.02)],
             [(.22, .03), (.26, .035), (.3, .035), (.33, .03), (.33, .02)], 8, cl, side=(1, 0, 0))
    K.moss_tufts(mb, rng, -2.3, 2.3, -2.6, 0.1, 6)
    c.finish_static(mb, "prop_statue_fountain", 1024, 8.0, wear=("ruin", {"moss": 0.25}), pbr="full")


def signpost():
    """prop_signpost: crossroads post 2.4 m tall (0.14 sq), two plank arms (0.7 / 0.55 m, pointed) at ~1.9 / 1.6 m; bounds ~1.2 x 2.4
    x 0.8 (arms wider than the 0.5 listed in needs_assets). Pivot base centre. Collision: circle r 0.2."""
    mb, rng = a.new(105)
    a.block(mb, (0, 0, 1.2), (0.15, 0.15, 2.4), "#6E4526", taper=0.03)
    a.block(mb, (0, 0, 0.1), (0.3, 0.3, 0.2), "#9C9182", taper=0.05)
    for z, yaw, ln, col in ((1.95, 8, 0.7, "#2F5D8A"), (1.55, -140, 0.55, "#244A6E")):
        ang = math.radians(yaw)
        d = Vector((math.cos(ang), math.sin(ang), 0))
        a.obox(mb, d * 0.0 + Vector((0, 0, z)), d * ln + Vector((0, 0, z)), 0.2, 0.05, col, side=(0, 0, 1), taper=0.0)
        a.obox(mb, d * ln + Vector((0, 0, z)), d * (ln + 0.14) + Vector((0, 0, z)), 0.2, 0.05, col, side=(0, 0, 1), taper=0.09)
        a.obox(mb, d * (ln * 0.4) + Vector((0, 0, z + 0.015)), d * (ln * 0.8) + Vector((0, 0, z + 0.015)), 0.04, 0.056, "#D9A441", side=(0, 0, 1))
        a.block(mb, (0.0, 0.0, z), (0.2, 0.2, 0.05), "#4B4F5C")
    a.block(mb, (0, 0, 2.43), (0.22, 0.22, 0.08), "#54331C", taper=0.04)
    c.finish_static(mb, "prop_signpost", 512, 8.0, wear=("wild", {"nometal": 1, "moss": 0.1}), pbr="lite")


def watchtower_wood():
    """prop_watchtower_wood: wooden lookout, 3 x 3 m base (legs at +-1.4, battered inward to +-0.95 at the platform), 9 m tall:
    platform z 5.2 with railing, gable roof to z 9.0. Ladder on the front (-Y). Pivot base centre. Collision: box 3x3 up to z 6."""
    mb, rng = a.new(106)
    zp = 5.2
    for sx in (-1, 1):
        for sy in (-1, 1):
            a.obox(mb, (sx * 1.3, sy * 1.3, -0.05), (sx * 0.9, sy * 0.9, zp + 0.05), 0.26, 0.26, "#6E4526", side=(1, 0, 0), taper=0.02)
            a.block(mb, (sx * 1.3, sy * 1.3, 0.1), (0.44, 0.44, 0.2), "#9C9182", taper=0.06)
    for z, s in ((1.6, 1.18), (3.4, 1.04)):
        for sx in (-1, 1):
            a.obox(mb, (sx * s, -s, z), (sx * s, s, z), 0.16, 0.18, "#54331C", side=(1, 0, 0))
            a.obox(mb, (-s, sx * s, z), (s, sx * s, z), 0.16, 0.18, "#54331C", side=(0, 1, 0))
    for sx in (-1, 1):
        a.obox(mb, (sx * 1.25, -1.25, 0.5), (sx * 0.98, -0.98, 3.2), 0.12, 0.12, "#7B4A2A", side=(1, 0, 0))
        a.obox(mb, (sx * 1.2, 1.2, 0.5), (sx * 1.05, 1.05, 4.0), 0.12, 0.12, "#7B4A2A", side=(1, 0, 0))
    a.block(mb, (0, 0, zp + 0.1), (2.5, 2.5, 0.22), "#54331C")
    for i in range(9):
        a.block(mb, (-1.1 + i * 0.275, 0, zp + 0.23), (0.26, 2.4, 0.06), rng.choice(["#8B5A2B", "#7B4A2A", "#9A6A38"]))
    for sx in (-1, 1):
        a.block(mb, (sx * 1.1, 0, zp + 0.7), (0.1, 2.3, 0.1), "#6E4526")
        a.block(mb, (sx * 1.1, 0, zp + 1.0), (0.1, 2.3, 0.1), "#6E4526")
        a.block(mb, (0, sx * 1.1, zp + 0.9), (2.3, 0.1, 0.5), "#7B4A2A")
    for sx in (-1, 1):
        for sy in (-1, 1):
            a.block(mb, (sx * 1.1, sy * 1.1, zp + 1.5), (0.16, 0.16, 2.5), "#6E4526")
    a.block(mb, (0, 0, zp + 2.8), (2.7, 2.7, 0.18), "#54331C")
    for sx in (-1, 1):
        for q in range(5):
            xa, xb = 1.5 - 1.5 * q / 5, 1.5 - 1.5 * (q + 1) / 5
            a.obox(mb, (sx * xa, 0, zp + 2.72 + 1.18 * q / 5), (sx * xb, 0, zp + 2.72 + 1.18 * (q + 1) / 5 + 0.04), 3.15 - 0.05 * (q % 2), 0.1 + 0.05 * (q == 0),
                   rng.choice(K.OCHRE), side=(0, 1, 0))
    a.block(mb, (0, 0, zp + 3.95), (0.3, 3.2, 0.14), "#5E3B20")
    K.banner(mb, 0, -1.4, zp + 3.0, w=0.5, h=1.1, facing=-1)
    for sx in (-0.3, 0.3):
        a.obox(mb, (sx, -1.35, 0.0), (sx * 0.95, -1.0, zp + 0.3), 0.1, 0.1, "#8B5A2B", side=(1, 0, 0))
    for i in range(14):
        z = 0.35 + i * 0.36
        t = z / (zp + 0.3)
        y = -1.45 + 0.4 * t
        a.block(mb, (0, y - 0.0, z), (0.6 - 0.1 * t, 0.1, 0.08), "#8B5A2B")
    c.finish_static(mb, "prop_watchtower_wood", 1024, 8.0, wear=("wild", {"nometal": 1, "moss": 0.12}), pbr="full")


def campfire():
    """prop_campfire: stone ring r 0.5 with crossed logs (leaning to z 0.7) and glowing embers (emissive glow_amber/glow_red).
    Bounds 1.0 x 0.8 x 1.0. Flame/smoke are client FX (spawn at 0, 0.35, 0). Pivot base centre. Collision: none."""
    mb, rng = a.new(107)
    for i in range(9):
        ang = 6.2832 * i / 9 + rng.uniform(-0.05, 0.05)
        a.block(mb, (0.42 * math.cos(ang), 0.42 * math.sin(ang), 0.1), (0.2, 0.17, 0.2), rng.choice(["#7E7566", "#8A8070", "#9C9182", "#6E675B"]),
                taper=0.04, yaw=math.degrees(ang) + 90)
    a.tube(mb, (0, 0, 0.0), (0, 0, 0.12), [(0, .34, .34), (1, .3, .3)], 12, "#2B2420")
    mb.ellipsoid((0, 0, 0.12), (0.22, 0.22, 0.1), 10, 5, a.B, [(1.0, "glow_red")])
    mb.ellipsoid((0.03, 0.02, 0.18), (0.12, 0.12, 0.06), 8, 4, a.B, [(1.0, "glow_amber")])
    for i in range(5):
        ang = 6.2832 * i / 5 + 0.3
        p0 = (0.45 * math.cos(ang), 0.45 * math.sin(ang), 0.1)
        p1 = (0.06 * math.cos(ang), 0.06 * math.sin(ang), 0.68 - 0.08 * (i % 2))
        mb.tube(p0, p1, [(0, .06, .06), (.7, .07, .07), (1, .05, .05)], 7, a.B, [(0.5, "#3A2A1E"), (0.8, "#5A3A22"), (1.0, "#2B2420")])
    for i in range(3):
        ang = 6.2832 * i / 3 + 1.0
        a.obox(mb, (0.5 * math.cos(ang), 0.5 * math.sin(ang), 0.07), (-0.2 * math.cos(ang), -0.2 * math.sin(ang), 0.1), 0.12, 0.12, "#6E4526",
               side=(0, 0, 1))
    for i in range(6):
        ang = 6.2832 * i / 6 + 0.6
        mb.ellipsoid((0.2 * math.cos(ang), 0.2 * math.sin(ang), 0.13), (0.045, 0.04, 0.03), 5, 3, a.B, [(1.0, "glow_amber" if i % 2 else "glow_red")])
    for i in range(4):
        ang = 6.2832 * i / 4 + 0.2
        a.block(mb, (0.5 * math.cos(ang), 0.5 * math.sin(ang), 0.02), (0.3, 0.2, 0.03), "#2B2420", yaw=math.degrees(ang))
    c.finish_static(mb, "prop_campfire", 512, 8.0, wear=("wild", {"nometal": 1, "moss": 0, "dirt": 0.1}), pbr="lite", emissive=True)


def camp_tent():
    """prop_camp_tent: ragged bandit ridge tent, 3.6 (X, ridge) x 3.0 (Y) footprint, 2.4 m tall, patched hide/cloth, open dark front
    (open gable ends at +-X, dark interior). Pivot base centre. Collision: box 3.6 x 3.0 (server footprint)."""
    mb, rng = a.new(108)
    cols = ["#8A7556", "#7E6A4C", "#9A8560", "#6F5F44"]
    zr = 2.3
    n = 6
    for sy in (-1, 1):
        for q in range(n):
            x0, x1 = -1.65 + 3.3 * q / n, -1.65 + 3.3 * (q + 1) / n
            hem = rng.uniform(0.0, 0.2)
            a.obox(mb, ((x0 + x1) / 2, sy * 0.05, zr), ((x0 + x1) / 2, sy * (1.5), 0.0 + hem), x1 - x0 + 0.03, 0.05, rng.choice(cols),
                   side=(1, 0, 0))
    for sx in (-1, 1):
        a.solid(mb, [(sx * 1.65, -1.5, 0.05), (sx * 1.65, 1.5, 0.05), (sx * 1.65, 0, zr), (sx * 1.6, -1.5, 0.05), (sx * 1.6, 1.5, 0.05),
                     (sx * 1.6, 0, zr)], [(0, 2, 1), (3, 4, 5), (0, 1, 4, 3), (1, 2, 5, 4), (2, 0, 3, 5)], "#2B241E")
    for sx in (-1, 1):
        a.block(mb, (sx * 1.72, 0, 1.2), (0.12, 0.12, 2.4), "#5E3C20", taper=0.02)
    a.obox(mb, (-1.75, 0, zr + 0.08), (1.75, 0, zr + 0.08), 0.12, 0.12, "#5E3C20", side=(0, 1, 0))
    for (x, sy, w, h, col) in ((-0.6, -1, 0.7, 0.5, "#A6402F"), (0.9, 1, 0.6, 0.45, "#2F5D8A"), (0.2, -1, 0.5, 0.4, "#B79A62")):
        a.obox(mb, (x, sy * 0.6, zr - 0.8 * 0.55), (x, sy * 0.95, zr - 0.8 * 0.55 - 0.55), w, 0.06, col, side=(1, 0, 0))
    for sy in (-1, 1):
        for x in (-1.5, 0, 1.5):
            a.obox(mb, (x, sy * 1.5, 0.05), (x, sy * 1.55, 0.0), 0.04, 0.04, "#5E3C20", side=(1, 0, 0))
            a.obox(mb, (x, sy * 1.5, 0.2), (x, sy * 1.5, -0.0), 0.06, 0.06, "#4A3220", side=(1, 0, 0))
    for sx in (-1, 1):
        a.obox(mb, (sx * 1.72, 0, zr + 0.02), (sx * 1.74, -1.45, 0.05), 0.02, 0.02, "#B79A62", side=(1, 0, 0))
    for q in range(3):
        x = -1.1 + q * 1.1
        for sy in (-1, 1):
            a.block(mb, (x, sy * 0.78, zr - 1.0), (0.04, 0.03, 0.9), "#3A2A1E")
    for sy in (-1, 1):
        a.obox(mb, (0, sy * 0.12, zr + 0.01), (0, sy * 1.45, 0.1), 0.05, 0.04, "#C9B27C", side=(1, 0, 0))
    c.finish_static(mb, "prop_camp_tent", 1024, 8.0, wear=("wild", {"dirt": 0.3, "stain": 0.3, "moss": 0, "nometal": 1}), pbr="full")


def farm_house():
    """prop_farm_house: 9.0 x 6.0 footprint (x -4.5..4.5), 6.0 m tall, thatched ridge roof (ridge along X), main house x -4.5..2.0, lean-to
    x 2.0..4.5 with a shed roof and log stack. Door front (-Y, glTF +Z). Pivot base centre. Collision: 9 x 6 box."""
    mb, rng = a.new(109)
    hy = 3.0
    a.block(mb, (-1.1, 0, 0.2), (6.2, 5.3, 0.4), "#8A8070")
    x0, x1 = -4.2, 2.0
    wh = 2.4
    a.block(mb, ((x0 + x1) / 2, 0, 0.4 + wh / 2), (x1 - x0, 4.9, wh), "#E4D2A8")
    a.block(mb, ((x0 + x1) / 2, 0, 0.7), (x1 - x0 + 0.08, 4.98, 0.6), "#9C9182")
    for sx in (x0, x1):
        for sy in (-1, 1):
            a.block(mb, (sx, sy * 2.45, 0.4 + wh / 2), (0.28, 0.28, wh), a.TIMBER)
    for sy in (-1, 1):
        a.block(mb, ((x0 + x1) / 2, sy * 2.47, 0.4 + wh - 0.1), (x1 - x0, 0.16, 0.22), a.TIMBER_DARK)
        for x in (-3.2, -1.6, 0.0, 1.0):
            a.block(mb, (x, sy * 2.47, 0.4 + wh / 2 + 0.3), (0.14, 0.14, wh - 0.8), a.TIMBER)
    fy = -2.53
    K.door(mb, -0.5, fy, 0.45, w=1.2, h=2.1, side=-1)
    for x in (-3.0, 1.0):
        K.window(mb, x, fy, 1.75, w=0.9, h=0.9, side=-1, flowers=(x > 0), shutter_col="#4E7A3A")
    for yy in (-0.8, 1.0):
        K.window(mb, x0 - 0.02, yy, 1.75, w=0.7, h=0.8, side=-1, yaw_axis="y", shutters=False)
    zt = 0.4 + wh
    rise, run = 2.7, 2.8
    K.thatch_roof(mb, rng, run, rise, zt - 0.1, 6.4, rows=7, cx=-1.25)
    for sx, xc in ((-1, x0 + 0.06), (1, x1 - 0.06)):
        a.solid(mb, [(xc - 0.02, -2.4, zt - 0.05), (xc - 0.02, 2.4, zt - 0.05), (xc - 0.02, 0, zt + rise - 0.25),
                     (xc + 0.04, -2.4, zt - 0.05), (xc + 0.04, 2.4, zt - 0.05), (xc + 0.04, 0, zt + rise - 0.25)],
                [(0, 1, 2), (5, 4, 3), (0, 2, 5, 3), (1, 4, 5, 2), (0, 3, 4, 1)], "#E4D2A8")
    K.chimney(mb, rng, -3.4, 1.3, zt + rise - 0.6, 0.9, size=0.85)
    xl0, xl1 = 2.0, 4.2
    a.block(mb, ((xl0 + xl1) / 2, 0, 0.4 + 1.0), (xl1 - xl0, 4.7, 2.0), "#D9C39A")
    a.block(mb, ((xl0 + xl1) / 2, 0, 0.7), (xl1 - xl0 + 0.08, 4.78, 0.6), "#9C9182")
    for sy in (-1, 1):
        a.block(mb, (4.1, sy * 2.3, 1.3), (0.24, 0.24, 2.0), a.TIMBER)
    a.obox(mb, (1.9, 0, 2.55), (4.4, 0, 1.9), 5.1, 0.12, "#B8964A", side=(0, 1, 0))
    a.obox(mb, (2.0, 0, 2.62), (4.45, 0, 2.0), 5.3, 0.2, "#C9A85A", side=(0, 1, 0))
    for q in range(6):
        xx, zz = 3.0 + (q % 3) * 0.5, 0.65 + (q // 3) * 0.42
        a.tube(mb, (xx, -2.2, zz), (xx, -2.0 + 0.0, zz), [(0, 0.2, 0.2), (1, 0.2, 0.2)], 8, "#8B5A2B")
    a.block(mb, (3.1, -2.6, 0.4), (1.6, 0.4, 0.1), "#7E7566")
    c.finish_static(mb, "prop_farm_house", 2048, 10.0, wear="city", pbr="full")



def scarecrow():
    """prop_scarecrow: pole 2.2 m tall with crossbar arms (span 0.8 m), straw head with hat, ragged shirt, straw tufts, crow on the
    shoulder. Pivot base centre. Collision: circle r 0.3."""
    mb, rng = a.new(110)
    a.tube(mb, (0, 0, -0.05), (0, 0, 2.0), [(0, .06, .06), (1, .05, .05)], 7, "#6E4526")
    a.obox(mb, (-0.34, 0, 1.55), (0.34, 0, 1.5), 0.07, 0.07, "#6E4526", side=(0, 1, 0))
    a.tube(mb, (0, 0, 1.0), (0, 0, 1.6), [(0, .17, .12), (.5, .2, .14), (1, .22, .15)], 10, "#7A8FA6", 2)
    for sx in (-1, 1):
        a.obox(mb, (sx * 0.18, 0, 1.55), (sx * 0.34, 0, 1.45), 0.15, 0.09, "#7A8FA6", side=(0, 1, 0))
        for j in range(4):
            a.obox(mb, (sx * 0.34, 0, 1.45), (sx * (0.37 + 0.015 * j), 0.03 * (j - 1.5), 1.38 - 0.03 * j), 0.025, 0.02, "#E6C468", side=(0, 1, 0))
    a.block(mb, (0, 0, 1.0), (0.4, 0.3, 0.14), "#8A5A3A", taper=0.05)
    for sx in (-1, 1):
        a.block(mb, (sx * 0.1, 0, 0.8), (0.1, 0.1, 0.4), "#7A5A3A", taper=0.0)
    mb.ellipsoid((0, 0, 1.78), (0.16, 0.15, 0.17), 10, 6, a.B, [(1.0, "#D4B46A")])
    for sx in (-1, 1):
        a.block(mb, (sx * 0.07, -0.145, 1.82), (0.04, 0.02, 0.04), "#2B241E")
    a.block(mb, (0, -0.15, 1.72), (0.12, 0.02, 0.03), "#6E3C2A")
    a.tube(mb, (0, 0, 1.9), (0, 0, 1.97), [(0, .3, .3), (1, .26, .26)], 12, "#5E3C20")
    a.tube(mb, (0, 0, 1.94), (0, 0, 2.2), [(0, .15, .15), (.4, .14, .14), (1, .08, .08)], 10, "#6E4526", 2)
    for j in range(7):
        ang = 6.2832 * j / 7
        a.obox(mb, (0.1 * math.cos(ang), 0.1 * math.sin(ang), 1.65), (0.2 * math.cos(ang), 0.2 * math.sin(ang), 1.6), 0.03, 0.02, "#E6C468", side=(0, 0, 1))
    mb.ellipsoid((0.3, 0.0, 1.62), (0.07, 0.04, 0.05), 6, 4, a.B, [(1.0, "#2B2A33")])
    a.block(mb, (0.3, -0.05, 1.67), (0.05, 0.03, 0.03), "#D9A441")
    c.finish_static(mb, "prop_scarecrow", 512, 8.0, wear=("wild", {"nometal": 1, "moss": 0}), pbr="lite")


def ruin_pillar():
    """prop_ruin_pillar: broken weathered stone pillar, base plinth 1.4 sq, fluted-looking drums to a jagged break at ~4.0 m, a
    fallen drum at the foot (inside r 0.7 footprint). Pivot base centre. Collision: circle r 0.7."""
    mb, rng = a.new(111)
    a.block(mb, (0, 0, 0.2), (1.4, 1.4, 0.4), "#7E7566", taper=0.06)
    a.block(mb, (0.02, 0, 0.5), (1.15, 1.15, 0.25), "#8A8070", taper=0.05)
    z = 0.55
    k0 = 0
    while z < 3.0:
        h = rng.uniform(0.55, 0.8)
        r = 0.46 - 0.01 * z
        off = (rng.uniform(-0.03, 0.03), rng.uniform(-0.03, 0.03))
        a.tube(mb, (off[0], off[1], z), (off[0], off[1], z + h - 0.03), [(0, r, r), (.08, r + .03, r + .03), (.92, r + .03, r + .03), (1, r, r)], 14,
               rng.choice(["#9C9182", "#A89E8E", "#8A8070"]), 1)
        z += h
    top = z
    for i in range(7):
        ang = 6.2832 * i / 7
        hh = rng.uniform(0.15, 0.55)
        a.obox(mb, (0.3 * math.cos(ang), 0.3 * math.sin(ang), top - 0.02), (0.36 * math.cos(ang), 0.36 * math.sin(ang), top + hh), 0.28, 0.2, "#9C9182",
               side=(-math.sin(ang), math.cos(ang), 0), taper=0.05)
    a.obox(mb, (0.25, -0.05, top + 0.1), (0.1, 0.05, top + 0.42), 0.4, 0.3, "#A89E8E", side=(0, 1, 0))
    a.tube(mb, (-0.1, -0.5, 0.2), (0.3, -0.5, 0.28), [(0, .24, .22), (.5, .27, .25), (1, .24, .22)], 10, "#8A8070")
    a.block(mb, (0.5, 0.35, 0.12), (0.3, 0.22, 0.2), "#7E7566", taper=0.04, yaw=20)
    a.block(mb, (-0.45, 0.4, 0.1), (0.2, 0.2, 0.16), "#6E675B", taper=0.03, yaw=-12)
    K.moss_tufts(mb, rng, -0.6, 0.6, 0.0, 0.1, 5, scale=1.2)
    for ang in (0.5, 2.4, 4.1):
        a.obox(mb, (0.47 * math.cos(ang), 0.47 * math.sin(ang), 0.5), (0.45 * math.cos(ang + 0.2), 0.45 * math.sin(ang + 0.2), 2.4), 0.05, 0.03, "#3F5A2C", side=(0, 0, 1))
    c.finish_static(mb, "prop_ruin_pillar", 1024, 8.0, wear=("ruin", {"moss": 0.35}), pbr="full")
