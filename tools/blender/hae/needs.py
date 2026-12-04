"""World needs_assets props (shared/world/haelion/needs_assets.json). Blender axes: front -Y (glTF +Z), Z up, base-centre pivot
unless a docstring says otherwise."""
import math
import random

from mathutils import Vector

from hae import architecture as a
from hae import capital as k
from hae import common as c

ST = a.STONE


def castle_keep():
    """prop_castle_keep: 14 x 14 m footprint, 26 m tall landmark (collision box 14 x 14, server footprint 15). Central keep
    (x, y +-5.0) to z 17 with crenellations; four round corner turrets r 2.0 at (+-5, +-5) to z 20 with crenellated tops; a
    central round lantern tower with a conical roof to z 26. Gatehouse door (arched, 2.6 x 3.4) in the front (-Y, glTF +Z) face
    with steps. Pivot base centre. Joins: none (stand-alone)."""
    mb, rng = a.new(101)
    a.block(mb, (0, 0, 0.3), (13.9, 13.9, 0.6), "#7E7566", taper=0.15)
    for (x0, y0, x1, y1) in ((-5.0, -5.0, 5.0, -5.0), (5.0, -5.0, 5.0, 5.0), (5.0, 5.0, -5.0, 5.0), (-5.0, 5.0, -5.0, -5.0)):
        k.masonry(mb, rng, (x0, y0, 0), (x1, y1, 0), 0.6, 16.6, 1.1, 1.1, 1.0, 2.0)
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
            a.tube(mb, (cx, cy, 0), (cx, cy, 19.2), [(0, 2.05, 2.05), (.03, 2.0, 2.0), (.5, 1.9, 1.9), (1, 1.8, 1.8)], 16,
                   [(0.2, "#8A8070"), (0.6, "#9C9182"), (1.0, "#A89E8E")], 3)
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
           [(0.5, "#9C9182"), (1.0, "#A89E8E")], 3)
    a.tube(mb, (0, 0, 21.8), (0, 0, 22.3), [(0, 2.6, 2.6), (.5, 3.05, 3.05), (1, 3.0, 3.0)], 16, "#7E7566")
    a.tube(mb, (0, 0, 22.2), (0, 0, 26.0), [(0, 3.35, 3.35), (.08, 3.1, 3.1), (.55, 1.7, 1.7), (.9, .35, .35), (1, 0, 0)], 16,
           [(0.3, "#94362A"), (0.7, "#A6402F"), (1.0, "#B24A36")], 3)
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
        a.block(mb, (sx * 2.7, fy - 0.2, 4.5), (0.5, 0.2, 1.4), "#2B3A4A", taper=0.04)
        a.obox(mb, (sx * 3.4, fy - 0.3, 6.0), (sx * 3.4, fy - 0.3, 9.5), 1.0, 0.04, "#A6402F" if sx < 0 else "#2F5D8A", side=(1, 0, 0))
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
    c.finish_static(mb, "prop_boat_rowing", 1024, 8.0, wear=("wild", {"nometal": 1, "moss": 0}), pbr="full")


def statue_fountain():
    """prop_statue_fountain: plaza fountain, basin r 2.5 (wall to z 0.85, water disc at z 0.65), centre column and plinth, a
    4 m tall hero statue (sword raised). Pivot base centre. Collision: circle r 2.6. Water spray is client FX."""
    mb, rng = a.new(104)
    a.tube(mb, (0, 0, 0), (0, 0, 0.85), [(0, 2.5, 2.5), (.1, 2.5, 2.5), (.85, 2.35, 2.35), (1, 2.5, 2.5)], 24,
           [(0.3, "#8A8070"), (1.0, "#9C9182")], 2)
    a.tube(mb, (0, 0, 0.8), (0, 0, 0.98), [(0, 2.62, 2.62), (1, 2.62, 2.62)], 24, "#A89E8E")
    a.tube(mb, (0, 0, 0.98), (0, 0, 0.99), [(0, 2.62, 2.62), (1, 2.3, 2.3)], 24, "#A89E8E", 1)
    a.tube(mb, (0, 0, 0.6), (0, 0, 0.64), [(0, 2.3, 2.3), (1, 2.3, 2.3)], 24, "#4F7C86")
    for i in range(10):
        ang = 6.2832 * i / 10
        a.block(mb, (2.5 * math.cos(ang), 2.5 * math.sin(ang), 0.45), (0.5, 0.3, 0.1), ST[i % 4], taper=0.02, yaw=math.degrees(ang) + 90)
    a.tube(mb, (0, 0, 0.1), (0, 0, 2.0), [(0, .7, .7), (.2, .55, .55), (.8, .45, .45), (1, .65, .65)], 14, "#A89E8E", 2)
    a.tube(mb, (0, 0, 1.8), (0, 0, 2.1), [(0, 1.1, 1.1), (.4, 1.05, 1.05), (1, 0.7, 0.7)], 16, "#9C9182")
    a.block(mb, (0, 0, 2.25), (0.95, 0.95, 0.35), "#8A8070", taper=0.06)
    a.block(mb, (0, 0, 2.55), (0.75, 0.75, 0.3), "#9C9182", taper=0.04)
    sc = "#B0A898"
    a.block(mb, (0, 0, 2.78), (0.66, 0.44, 0.16), sc, taper=0.03)
    a.tube(mb, (0, 0, 2.9), (0, 0, 3.55), [(0, .26, .17), (.5, .26, .18), (.85, .28, .18), (1, .12, .1)], 12, sc, 2)
    mb.ellipsoid((0, 0, 3.85), (0.17, 0.18, 0.2), 10, 6, a.B, [(1.0, sc)])
    for sx in (-1, 1):
        a.tube(mb, (sx * 0.3, 0, 3.45), (sx * 0.34, 0, 2.95), [(0, .1, .1), (1, .08, .08)], 8, sc)
    a.tube(mb, (0.32, 0, 3.42), (0.55, -0.1, 3.95), [(0, .09, .09), (1, .08, .08)], 8, sc)
    a.obox(mb, (0.58, -0.1, 3.85), (0.68, -0.15, 4.0), 0.06, 0.03, "#C8C8C8", side=(0, 1, 0))
    a.obox(mb, (-0.18, 0.2, 3.5), (-0.1, 0.3, 2.85), 0.45, 0.06, "#9C9182", side=(1, 0, 0))
    c.finish_static(mb, "prop_statue_fountain", 1024, 8.0, wear="ruin", pbr="full")


def signpost():
    """prop_signpost: crossroads post 2.4 m tall (0.14 sq), two plank arms (0.7 / 0.55 m, pointed) at ~1.9 / 1.6 m; bounds ~1.2 x 2.4
    x 0.8 (arms wider than the 0.5 listed in needs_assets). Pivot base centre. Collision: circle r 0.2."""
    mb, rng = a.new(105)
    a.block(mb, (0, 0, 1.2), (0.15, 0.15, 2.4), "#6E4526", taper=0.03)
    a.block(mb, (0, 0, 0.1), (0.3, 0.3, 0.2), "#9C9182", taper=0.05)
    for z, yaw, ln, col in ((1.95, 8, 0.7, "#8B5A2B"), (1.55, -140, 0.55, "#9A6A38")):
        ang = math.radians(yaw)
        d = Vector((math.cos(ang), math.sin(ang), 0))
        a.obox(mb, d * 0.0 + Vector((0, 0, z)), d * ln + Vector((0, 0, z)), 0.2, 0.05, col, side=(0, 0, 1), taper=0.0)
        a.obox(mb, d * ln + Vector((0, 0, z)), d * (ln + 0.14) + Vector((0, 0, z)), 0.2, 0.05, col, side=(0, 0, 1), taper=0.09)
        a.obox(mb, d * (ln * 0.4) + Vector((0, 0, z + 0.015)), d * (ln * 0.8) + Vector((0, 0, z + 0.015)), 0.04, 0.056, "#E4D2A8", side=(0, 0, 1))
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
        a.obox(mb, (sx * 1.5, 0, zp + 2.75), (sx * 0.04, 0, zp + 3.9), 3.0, 0.14, "#A6402F", side=(0, 1, 0))
        a.obox(mb, (sx * 1.5, 0, zp + 2.72), (sx * 0.9, 0, zp + 3.3), 3.1, 0.2, "#94362A", side=(0, 1, 0))
    a.block(mb, (0, 0, zp + 3.85), (0.3, 3.1, 0.12), "#7E2D22")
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
    a.block(mb, (-0.5, fy - 0.02, 1.55), (1.3, 0.14, 2.3), "#7B4A2A")
    for q in range(3):
        a.block(mb, (-0.9 + q * 0.4, fy - 0.08, 1.55), (0.34, 0.06, 2.2), "#8B5A2B" if q % 2 else "#7B4A2A", taper=0.01)
    a.block(mb, (-0.5, fy - 0.1, 2.75), (1.7, 0.18, 0.16), a.TIMBER_DARK)
    a.block(mb, (-0.5, fy - 0.5, 0.45), (1.7, 0.8, 0.1), ST[0], taper=0.03)
    for x in (-3.0, 1.0):
        a.block(mb, (x, fy - 0.02, 1.75), (0.9, 0.14, 0.9), "#6C8FA6")
        a.block(mb, (x, fy - 0.08, 1.75), (0.08, 0.1, 0.94), a.TIMBER)
        a.block(mb, (x, fy - 0.08, 1.75), (0.94, 0.1, 0.08), a.TIMBER)
        a.block(mb, (x, fy - 0.2, 1.25), (1.1, 0.25, 0.1), a.TIMBER_DARK)
        for sx in (-1, 1):
            a.block(mb, (x + sx * 0.6, fy - 0.1, 1.75), (0.3, 0.08, 0.9), "#4E7A3A")
    zt = 0.4 + wh
    rise, run = 2.7, 2.8
    for sy in (-1, 1):
        n = 7
        for q in range(n):
            t0, t1 = q / n, (q + 1) / n
            a.obox(mb, (-1.1 + rng.uniform(-0.05, 0.05), sy * run * (1 - t0), zt + rise * t0 - 0.1),
                   (-1.1 + rng.uniform(-0.05, 0.05), sy * run * (1 - t1), zt + rise * t1 - 0.1),
                   6.5 - 0.3 * t0 + 0.1 * (q % 2), 0.32 + 0.14 * (1 - t0), rng.choice(k.THATCH), side=(1, 0, 0))
            for j in range(8):
                xx = -4.3 + 0.88 * j + rng.uniform(-0.05, 0.05)
                a.obox(mb, (xx, sy * run * (1 - t0 - 0.02), zt + rise * t0 - 0.2), (xx + rng.uniform(-0.03, 0.03), sy * run * (1 - t0 + 0.01) * 1.0 + sy * 0.02, zt + rise * t0 - 0.38 - rng.uniform(0, 0.1)),
                       0.18, 0.04, rng.choice(k.THATCH), side=(1, 0, 0))
        a.obox(mb, (-4.4, sy * (run + 0.0), zt - 0.2), (2.2, sy * (run + 0.0), zt - 0.2), 0.3, 0.3, "#A98A44", side=(0, 1, 0))
    a.block(mb, (-1.1, 0, zt + rise + 0.05), (6.7, 0.6, 0.35), "#B8964A")
    for sx, xc in ((-1, x0 + 0.06), (1, x1 - 0.06)):
        a.solid(mb, [(xc - 0.02, -2.4, zt - 0.05), (xc - 0.02, 2.4, zt - 0.05), (xc - 0.02, 0, zt + rise - 0.25),
                     (xc + 0.04, -2.4, zt - 0.05), (xc + 0.04, 2.4, zt - 0.05), (xc + 0.04, 0, zt + rise - 0.25)],
                [(0, 1, 2), (5, 4, 3), (0, 2, 5, 3), (1, 4, 5, 2), (0, 3, 4, 1)], "#E4D2A8")
    a.block(mb, (-3.4, 1.3, zt + rise - 0.3), (0.8, 0.8, 1.9), "#8A8070", taper=0.05)
    a.block(mb, (-3.4, 1.3, zt + rise + 0.7), (1.0, 1.0, 0.14), "#7E7566")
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
    c.finish_static(mb, "prop_ruin_pillar", 1024, 8.0, wear="ruin", pbr="full")
