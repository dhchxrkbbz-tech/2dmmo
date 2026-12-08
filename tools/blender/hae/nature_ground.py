"""Nature kit v2 ground cover: bushes (leaf-card domes on stems), fern fronds, wildflower card clumps, instanced grass
blades, reeds, mushrooms. Z up, ground at z=0, footprint centred on the origin."""
import math
import random

from mathutils import Vector

from hae import common as c
from hae import nature_v2 as v2

B = [(0, "x")]


def bush(kind, seed, name):
    """Leafy bush ~1.9 x 1.9 m, ~1.2 m high (worldgen: non-solid, slow r 0.8). berry: red berry clusters, flowering:
    yellow / cream / pink blossoms. Wind: (1.2, 0.0), B = 1 on the leaf cards."""
    c.reset_scene()
    rng = random.Random(seed)
    mb = c.MeshBuilder()
    lobes = [((0, 0, .7), (.62, .62, .5))]
    for i in range(4):
        ang = 6.2832 * i / 4 + rng.uniform(-.4, .4)
        d = rng.uniform(.35, .55)
        r = rng.uniform(.4, .5)
        lobes.append(((math.cos(ang) * d * .8, math.sin(ang) * d * .8, r * .9), (r, r, r * .7)))
    for (cx, cy, cz), _ in lobes:
        v2.sweep(mb, v2.curve((cx * .15, cy * .15, -.05), (cx * .8, cy * .8, cz * .9), (0, 0, .05), 3),
                 [.05, .04, .03, .015], 5, "#4A3A2A")
    cards = v2.Cards()
    nf = v2.ellipsoid_normal((0, 0, .45), (1.0, 1.0, .75))
    for (lc, lr) in lobes:
        v2.scatter_lobe(cards, rng, lc, lr, 24, 0.66, nf, rng.random(), 1.25, 0.0, shaded_bias=-0.22, droop=0.08)
    v2._finish_tree(mb, cards, name, kind, seed, bark_size=256, pbr="lite", wind=(1.2, 0.0), leaf_size=1024,
                    wear=("wild", {"dirt": .1, "moss": .05, "nometal": 1}))


def fern(seed, name):
    """Fern clump ~2 x 2 m, ~0.6 m high, arching frond cards, no collision. Wind (1.0, 0.0)."""
    c.reset_scene()
    rng = random.Random(seed)
    cards = v2.Cards()
    nf = v2.ellipsoid_normal((0, 0, 0.1), (1.0, 1.0, 0.6))
    n = 13
    for i in range(n):
        ang = 6.2832 * i / n + rng.uniform(-.2, .2)
        outv = Vector((math.cos(ang), math.sin(ang), 0))
        side = Vector((-math.sin(ang), math.cos(ang), 0))
        up = rng.uniform(1.2, 1.9)
        d = (outv * 0.75 + Vector((0, 0, up))).normalized()
        L = rng.uniform(1.0, 1.3)
        cell = rng.choice((0, 1)) if i % 3 else rng.choice((2, 3))
        cards.card(outv * 0.06 + Vector((0, 0, 0.02)), d, side, L, L * 0.42, cell, rng.random(), 0.6, nf, rows=5,
                   cup=0.3)
    v2._finish_tree(None, cards, name, "fern", seed, wind=(1.0, 0.0), leaf_size=1024)


def flowers(kind, seed, name):
    """Wildflower clump ~1 x 1 m, ~0.5 m high: star of crossed alpha cards, no collision, no wind attribute."""
    c.reset_scene()
    rng = random.Random(seed)
    cards = v2.Cards()
    nf = v2.ellipsoid_normal((0, 0, 0.0), (0.6, 0.6, 0.6))
    for i in range(5):
        ang = 3.1416 * i / 5 + rng.uniform(-.15, .15)
        off = Vector((rng.uniform(-.15, .15), rng.uniform(-.15, .15), -0.02))
        side = Vector((math.cos(ang), math.sin(ang), 0))
        tilt = Vector((rng.uniform(-.15, .15), rng.uniform(-.15, .15), 1)).normalized()
        L = rng.uniform(0.45, 0.6)
        cards.card(off - side * 0.0, tilt, side, L, L * 1.25, rng.choice((0, 1)) if i % 2 else rng.choice((0, 1, 2)),
                   rng.random(), 0.0, nf, rows=2)
    v2._finish_tree(None, cards, name, {"purple": "fl_purple", "white": "fl_white", "yellow": "fl_yellow"}[kind], seed,
                    wind=None, leaf_size=512)


def grass(kind, seed, name):
    """Instanced-grass source mesh (V-003): one clump of curved, tapered V-section blades, single material.
    short: ~0.4 m wide, 0.2-0.38 m high (<= 150 tris); tall: ~0.65 m wide, 0.45-0.8 m high incl. seed stalks.
    Wind: R = (z/height) sway, G = per-blade phase, B = 1 (all leaf). grass.gdshader colours it; only shape + R matter."""
    c.reset_scene()
    rng = random.Random(seed)
    mb = c.MeshBuilder()
    tall = kind == "tall"
    pal = ("#3A5A28", "#6E8A3A") if not tall else ("#4F6A2C", "#A8A452")
    nb = 9 if tall else 10
    for b in range(nb):
        ang = 6.2832 * b / nb + rng.uniform(-.4, .4)
        h = rng.uniform(.45, .8) if tall else rng.uniform(.2, .38)
        w = rng.uniform(.03, .045) if not tall else rng.uniform(.035, .05)
        rr = rng.uniform(0, .1)
        ox, oy = math.cos(ang) * rr, math.sin(ang) * rr
        lean = rng.uniform(.25, .6) * h
        ca, sa = math.cos(ang), math.sin(ang)
        tw = rng.uniform(-.5, .5)
        mb.tag = (1.0, rng.random())
        rings = []
        m = 3
        for k in range(m + 1):
            t = k / m
            px, py, z = ox + ca * lean * t ** 1.8, oy + sa * lean * t ** 1.8, h * (t - .22 * t * t) / .78
            col = v2.mixc(pal[0], pal[1], t)
            if k == m:
                rings.append((t, [((px, py, z), col)]))
            else:
                ww = w * (1 - .55 * t) * (1 - t ** 3)
                a2 = ang + 1.5708 + tw * t
                sx, sy = math.cos(a2), math.sin(a2)
                rings.append((t, [((px + sx * ww, py + sy * ww, z), col), ((px + ca * .01, py + sa * .01, z + .006), col),
                                  ((px - sx * ww, py - sy * ww, z), col)]))
        mb.rings(rings, B)
        if tall and b % 3 == 0:
            top = (ox + ca * lean * .5, oy + sa * lean * .5, h * 1.05)
            mb.tube((ox, oy, 0), top, [(0, .008, .008), (1, .006, .006)], 3, B, pal[0])
            mb.tube(top, (top[0] + ca * .03, top[1] + sa * .03, top[2] + .12), [(0, .012, .012), (.5, .02, .02), (1, 0, 0)],
                    4, B, "#B8A660")
    mb.tag = (0.0, 0.0)
    c.finish_static(mb, name, 256, 6.0, wear="none", pbr="lite", wind=(1.0, 0.0))


def reeds(variant, seed, name):
    """Reed / cattail clump ~1.4 x 1.4 m, 1.0-1.8 m tall, no collision, wind-weighted along each blade (R sway, G phase,
    B = 1). 01: green with cattails, 02: drier, straw-tipped."""
    c.reset_scene()
    rng = random.Random(seed)
    mb = c.MeshBuilder()
    pal = ("#3A5A2A", "#7E9244") if variant == 1 else ("#4E6630", "#B8A85A")
    count = 18 if variant == 1 else 22
    for i in range(count):
        ang = rng.uniform(0, 6.28)
        d = rng.uniform(0, .5) ** 0.8
        ox, oy = math.cos(ang) * d, math.sin(ang) * d
        h = rng.uniform(1.1, 1.75) if variant == 1 else rng.uniform(.8, 1.45)
        w = rng.uniform(.035, .05)
        la = math.atan2(oy, ox) + rng.uniform(-.6, .6)
        lean = rng.uniform(.08, .28 if variant == 1 else .45) * h
        ca, sa = math.cos(la), math.sin(la)
        mb.tag = (1.0, rng.random())
        rings = []
        m = 4
        for k in range(m + 1):
            t = k / m
            px, py, z = ox + ca * lean * t ** 2, oy + sa * lean * t ** 2, h * t * (1 - .1 * t)
            col = v2.mixc(pal[0], pal[1], t ** 1.3)
            if k == m:
                rings.append((t, [((px, py, z), col)]))
            else:
                ww = w * (1 - .7 * t)
                sx, sy = -sa, ca
                rings.append((t, [((px + sx * ww, py + sy * ww, z), col), ((px + ca * .014, py + sa * .014, z + .004), col),
                                  ((px - sx * ww, py - sy * ww, z), col)]))
        mb.rings(rings, B)
        if variant == 1 and i < 6:
            sx_, sy_ = ox + ca * lean * .25, oy + sa * lean * .25
            top = (sx_, sy_, h * .82)
            mb.tube((ox, oy, 0), top, [(0, .012, .012), (1, .009, .009)], 4, B, pal[0])
            v2.sweep(mb, [top, (top[0], top[1], top[2] + .14), (top[0], top[1], top[2] + .3), (top[0], top[1], top[2] + .4)],
                     [.03, .042, .036, .006], 7, ["#4A3420", "#5A3E24", "#4E3420", "#6A5A3A"], tag=(1.0, rng.random()))
    mb.tag = (0.0, 0.0)
    v2.bake_static(mb, name, 512, "plain", "none", "lite", wind=(1.4, 0.0), proxy=False)
    v2.export(True, True)


def mushroom(kind, seed, name):
    """Mushroom cluster ~0.7 x 0.7 m, <= 0.5 m high, no collision. red: fly agaric (white warts), brown: porcini-like."""
    c.reset_scene()
    rng = random.Random(seed)
    mb = c.MeshBuilder()
    cap = ("#6A1A1C", "#9E2A24", "#B8402E") if kind == "red" else ("#4A2E1A", "#6E4626", "#8E6236")
    stem = ("#BFB49C", "#DCD2BC")
    for i in range(4):
        ang = 6.28 * i / 4 + rng.uniform(-.4, .4)
        d = rng.uniform(.12, .28) if i else 0
        s = rng.uniform(.55, 1.0) if i else 1.35
        x, y = math.cos(ang) * d, math.sin(ang) * d
        h = .22 * s
        tilt = Vector((rng.uniform(-.04, .04), rng.uniform(-.04, .04), 0))
        top = Vector((x, y, h)) + tilt
        sr = (.045 if kind == "red" else .06) * s
        v2.sweep(mb, [(x, y, -.02), (x, y, h * .3), top], [sr * 1.25, sr, sr * .85], 6,
                 [v2.mixc(stem[0], "#6E5E48", .4), stem[0], stem[1]], cap=False)
        R = .16 * s
        prof = [(0.3, -.02, "#E2D6BE"), (0.85, -.03, "#D2C4A6"), (1.0, .0, cap[0]), (0.85, .07, cap[1]),
                (0.45, .11, cap[2]), (0.0, .125, cap[2])]
        rings = []
        for k, (rf, zf, colh) in enumerate(prof):
            z = top.z + zf * s * (1.3 if kind == "red" else 1.15)
            col = v2.lin(colh)
            if rf == 0:
                rings.append((k / 5, [((top.x, top.y, z), col)]))
            else:
                rings.append((k / 5, [((top.x + math.cos(6.2832 * j / 9) * R * rf, top.y + math.sin(6.2832 * j / 9) * R * rf,
                                        z), col) for j in range(9)]))
        mb.rings(rings, B)
        if kind == "red":
            for _ in range(3 + int(s * 2)):
                th = rng.uniform(0, 6.28)
                rr = rng.uniform(.15, .75) * R
                zt = top.z + .125 * s * 1.3 * (1 - (rr / R) ** 2 * .7)
                mb.ellipsoid((top.x + math.cos(th) * rr, top.y + math.sin(th) * rr, zt), (.018 * s, .018 * s, .008 * s), 5,
                             2, B, "#EDE4D2")
    for _ in range(3):
        ang, d = rng.uniform(0, 6.28), rng.uniform(.15, .4)
        mb.ellipsoid((math.cos(ang) * d, math.sin(ang) * d, 0), (.06, .045, .015), 5, 2, B, "#4A3A26")
    v2.bake_static(mb, name, 256, "plain", ("wild", {"dirt": .12, "moss": 0, "nometal": 1}), "lite", proxy=False)
    v2.export(True, False)
