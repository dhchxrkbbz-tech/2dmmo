"""Ember Wastes kit: dark basalt rocks / spires with glowing cracks, lava-crack slabs, burnt trees, ash pile.
Glow pixels use the glow_* palette keys and are exported as an emissive texture (finish_static emissive=True).
Z up, ground at z=0, footprint centred on the origin."""
import math
import random

from hae import common as c
from hae import nature as n

B = [(0, "x")]
BASALT = ("#2E292B", "#433B3C", "#5C5352", "#85766E")
CHAR = [(0.12, "#1E1917"), (0.5, "#362C28"), (1.0, "#54453D")]


def _sp(rng, centre, radii, p, taper, jit, d, lift):
    """Point on the (jitter-free) rounded-cube surface in direction d, lifted outwards."""
    ln = math.sqrt(d[0] ** 2 + d[1] ** 2 + d[2] ** 2)
    x, y, z = d[0] / ln, d[1] / ln, d[2] / ln
    k = (abs(x) ** p + abs(y) ** p + abs(z) ** p) ** (1 / p)
    x, y, z = x / k, y / k, max(z / k, -.55)
    zt = (z + .55) / 1.55
    sc = 1 - taper * zt
    return (centre[0] + x * radii[0] * sc * lift, centre[1] + y * radii[1] * sc * lift,
            centre[2] + (z + .55) * radii[2] + max(0.0, z) * radii[2] * (lift - 1) * 0.5)


def crack(mb, rng, centre, radii, p, taper, jit, width, segs=6):
    """Glowing vein: red outer tube + amber core following a random walk over the upper surface."""
    th = rng.uniform(0, 6.28)
    ph = rng.uniform(.25, .9)
    pts = []
    for _ in range(segs + 1):
        d = (math.cos(th) * math.sin(ph), math.sin(th) * math.sin(ph), math.cos(ph))
        pts.append(_sp(rng, centre, radii, p, taper, jit, d, 1.0 + jit * 0.9 + .03))
        th += rng.uniform(-.55, .55)
        ph = max(.15, min(1.5, ph + rng.uniform(-.1, .35)))
    for p0, p1 in zip(pts, pts[1:]):
        mb.tube(p0, p1, [(0, width, width), (1, width, width)], 5, B, "glow_red")
        mb.tube(p0, p1, [(0, width * .5, width * .5), (1, width * .5, width * .5)], 4, B, "glow_amber")


def basalt(mb, rng, centre, radii, p=3.6, sub=2, taper=.2, jit=.07, cracks=0, width=None):
    """Dark angular rock (like nature.rock_shape, basalt palette) with optional glowing cracks."""
    import bmesh
    tmp = bmesh.new()
    bmesh.ops.create_icosphere(tmp, subdivisions=sub, radius=1.0)
    newv = {tv.index: mb.bm.verts.new(tv.co) for tv in tmp.verts}
    for f in tmp.faces:
        mb.bm.faces.new([newv[tv.index] for tv in f.verts])
    tmp.free()
    tone = rng.uniform(0, .6)
    for v in newv.values():
        co = v.co.copy().normalized()
        k = (abs(co.x) ** p + abs(co.y) ** p + abs(co.z) ** p) ** (1 / p)
        co = co / k
        co.x += rng.uniform(-jit, jit)
        co.y += rng.uniform(-jit, jit)
        co.z += rng.uniform(-jit, jit)
        z = max(co.z, -.55)
        zt = (z + .55) / 1.55
        sc = 1 - taper * zt
        v.co.x = centre[0] + co.x * radii[0] * sc
        v.co.y = centre[1] + co.y * radii[1] * sc
        v.co.z = centre[2] + (z + .55) * radii[2]
        col = n._mix(n._mix(BASALT[0], BASALT[1], tone), n._mix(BASALT[2], BASALT[3], tone), min(1, zt * 1.2))
        mb.colors[v] = n._mix(col, "#0C0A0A", rng.uniform(0, .25)) if rng.random() < .5 else n._mix(col, "#6A605A", rng.uniform(0, .15))
    for _ in range(cracks):
        crack(mb, rng, centre, radii, p, taper, jit, width or .05 * min(radii) ** .5 * .6)


def _finish(mb, name, size, wear, pbr="full"):
    wear = (wear[0], {**wear[1], "moss": 0, "nometal": 1})
    c.finish_static(mb, name, size, 6.0, wear=wear, pbr=pbr, emissive=True)


def rock_volcanic(kind, seed, name):
    """small: ~1.1 x 0.8 m, 0.5 m high, no collision. large: ~4 x 3 m, 2.3 m high, collision circle r 1.5 (centre -0.1, 0.0)."""
    c.reset_scene()
    rng = random.Random(seed)
    mb = c.MeshBuilder()
    if kind == "small":
        basalt(mb, rng, (0, 0, 0), (.38, .34, .3), sub=1, taper=.25, cracks=1, width=.014)
        basalt(mb, rng, (.4, .1, 0), (.22, .2, .16), sub=1, taper=.2)
        basalt(mb, rng, (-.2, -.35, 0), (.18, .2, .15), sub=1)
        _finish(mb, name, 512, ("wild", {"dirt": .1}), "lite")
        return
    basalt(mb, rng, (0, 0, 0), (1.5, 1.4, 1.5), sub=3, taper=.3, jit=.1, cracks=3, width=.04)
    basalt(mb, rng, (.9, -.9, 0), (.65, .6, .6), sub=2, taper=.2, cracks=1, width=.03)
    basalt(mb, rng, (-.5, .3, .7), (.9, .8, .75), sub=2, taper=.4, jit=.09, cracks=2, width=.035)
    basalt(mb, rng, (-1.2, -.8, 0), (.45, .4, .35), sub=1)
    _finish(mb, name, 1024, ("wild", {"dirt": .12, "chips": .15}))


def rock_spire(seed, name):
    """Basalt spire cluster ~2.4 x 2 m, 5 m high; collision circle r 0.9 at the centre."""
    c.reset_scene()
    rng = random.Random(seed)
    mb = c.MeshBuilder()
    for x, y, r, h, tp, cr in ((0, 0, .6, 3.2, .78, 3), (.7, .45, .42, 2.1, .72, 2), (-.62, .4, .4, 1.6, .68, 1),
                               (.25, -.65, .48, 1.3, .62, 1), (-.8, -.55, .3, .85, .5, 0)):
        basalt(mb, rng, (x, y, 0), (r, r * .9, h), p=3.0, sub=2, taper=tp, jit=.05, cracks=cr, width=.032)
    _finish(mb, name, 1024, ("wild", {"dirt": .1, "chips": .12}))


def lava_crack(variant, seed, name):
    """3.9 x 3.9 m low slab (<= 0.25 m high, walkable, no collision): glowing base with dark basalt plates leaving fissures."""
    c.reset_scene()
    rng = random.Random(seed)
    mb = c.MeshBuilder()
    mb.bevel_boxes = False
    mb.box((0, 0, .03), (3.9, 3.9, .06), "glow_red")
    if variant == 1:
        cells = [(-1.33 + 1.33 * i, -1.33 + 1.33 * j) for i in range(3) for j in range(3)]
        for cx, cy in cells:
            x, y = cx + rng.uniform(-.1, .1), cy + rng.uniform(-.1, .1)
            basalt(mb, rng, (x, y, .03), (.66 + rng.uniform(-.04, .1), .66 + rng.uniform(-.04, .1), .1 + rng.uniform(0, .05)),
                   p=4.2, sub=1, taper=.15, jit=.09)
    else:
        for sgn in (-1, 1):
            for k in range(3):
                x = sgn * (.55 + .45 * k) + rng.uniform(-.1, .1)
                y = -1.4 + k * 1.4 + sgn * rng.uniform(.0, .3)
                basalt(mb, rng, (x, y, .03), (.8, .72, .11 + rng.uniform(0, .05)), p=4.2, sub=1, taper=.15, jit=.09)
        for _ in range(5):
            basalt(mb, rng, (rng.uniform(-1.7, 1.7), rng.uniform(-1.7, 1.7), .03), (.22, .2, .07), p=3.4, sub=1, taper=.2)
    for _ in range(7):
        mb.box((rng.uniform(-1.8, 1.8), rng.uniform(-1.8, 1.8), .066), (rng.uniform(.25, .5), .06, .012), "glow_amber",
               yaw=rng.uniform(0, 180))
    _finish(mb, name, 1024, ("wild", {"dirt": .08}))


def _veins(mb, rng, p0, p1, r0, count, width=.045):
    for _ in range(count):
        ang = rng.uniform(0, 6.28)
        t0 = rng.uniform(.0, .25)
        t1 = t0 + rng.uniform(.25, .5)
        pts = []
        for t in (t0, (t0 + t1) / 2 + rng.uniform(-.02, .02), t1):
            rr = r0 * (1 - .45 * t) * 1.0
            a2 = ang + rng.uniform(-.25, .25)
            pts.append((p0[0] + (p1[0] - p0[0]) * t + math.cos(a2) * rr, p0[1] + (p1[1] - p0[1]) * t + math.sin(a2) * rr,
                        p0[2] + (p1[2] - p0[2]) * t))
        for q0, q1 in zip(pts, pts[1:]):
            mb.tube(q0, q1, [(0, width, width), (1, width, width)], 5, B, "glow_red")
            mb.tube(q0, q1, [(0, width * .5, width * .5), (1, width * .5, width * .5)], 4, B, "glow_amber")


def tree_burnt(variant, seed, name):
    """Charred tree with glowing embers. 01: ~2.6 m wide, 4.6 m high; 02: leaning trunk + fallen log ~4 x 3 m, 3.6 m high.
    Collision: circle r 0.5 at the trunk (02: also box 2.2 x 0.6 m at (1.7, -0.9))."""
    c.reset_scene()
    rng = random.Random(seed)
    mb = c.MeshBuilder()
    if variant == 1:
        h = 4.2
        top = n.trunk(mb, rng, h, .5, .22, CHAR, .55)
        n.roots(mb, rng, .5, 5, "#1A1514", .45)
        for k in range(3):
            ang = 2.1 * k + rng.uniform(-.4, .4)
            z = 2.0 + k * .6
            f = z / h
            b0 = (top[0] * f, top[1] * f, z)
            L = rng.uniform(.8, 1.2) * (1 - .2 * k)
            n.branch(mb, b0, (b0[0] + math.cos(ang) * L, b0[1] + math.sin(ang) * L, z + L * .55), .14, "#1E1816")
        for k in range(4):
            ang = rng.uniform(0, 6.28)
            L = rng.uniform(.45, .8)
            mb.tube(top, (top[0] + math.cos(ang) * .12, top[1] + math.sin(ang) * .12, top[2] + L),
                    [(0, .1, .07), (1, .01, .01)], 5, B, [(.4, "#1C1615"), (1.0, "#5A4A3C")])
        _veins(mb, rng, (0, 0, 0), (top[0] * .5, top[1] * .5, 2.0), .42, 3)
    else:
        h = 3.0
        top = n.trunk(mb, rng, h, .55, .3, CHAR, 1.0)
        n.roots(mb, rng, .55, 5, "#1A1514", .4)
        for k in range(3):
            ang = rng.uniform(0, 6.28)
            mb.tube((top[0], top[1], top[2] - .1), (top[0] + math.cos(ang) * .3, top[1] + math.sin(ang) * .3, top[2] + rng.uniform(.5, 1.0)),
                    [(0, .16, .1), (1, .015, .015)], 5, B, [(.4, "#1C1615"), (1.0, "#5A4A3C")])
        log_c = (1.7, -.9, .3)
        mb.tube((log_c[0] - 1.1, log_c[1] - .3, .28), (log_c[0] + 1.1, log_c[1] + .3, .3),
                [(0, .26, .24), (.5, .3, .28), (1, .22, .2)], 9, B, CHAR, 2)
        n.branch(mb, (log_c[0] + .2, log_c[1] + .05, .5), (log_c[0] + .5, log_c[1] + .4, 1.0), .08, "#1E1816")
        _veins(mb, rng, (0, 0, 0), (top[0] * .5, top[1] * .5, 1.6), .5, 2)
        mb.tube((log_c[0] - .2, log_c[1] - .1, .52), (log_c[0] + .4, log_c[1] + .1, .53), [(0, .03, .03), (1, .03, .03)], 5, B,
                "glow_red")
        mb.tube((log_c[0] - .2, log_c[1] - .1, .54), (log_c[0] + .4, log_c[1] + .1, .55), [(0, .015, .015), (1, .015, .015)], 4, B,
                "glow_amber")
    for _ in range(4):
        basalt(mb, rng, (rng.uniform(-1, 1), rng.uniform(-1, 1), -.02), (.1, .09, .05), sub=1, p=2.8)
    _finish(mb, name, 1024, ("wild", {"dirt": .1, "chips": .1}))


def ash_pile(seed, name):
    """Low ash mound ~2.3 x 2.0 m, 0.5 m high, walkable, no collision."""
    c.reset_scene()
    rng = random.Random(seed)
    mb = c.MeshBuilder()
    cols = [(.3, "#3A3634"), (.7, "#5E5955"), (1.0, "#7E7873")]
    mb.ellipsoid((0, 0, .02), (1.15, 1.0, .5), 12, 6, B, cols)
    for _ in range(4):
        ang = rng.uniform(0, 6.28)
        d = rng.uniform(.4, .9)
        r = rng.uniform(.3, .5)
        mb.ellipsoid((math.cos(ang) * d, math.sin(ang) * d, .0), (r, r * .9, r * .3), 8, 5, B, cols)
    for _ in range(5):
        ang = rng.uniform(0, 6.28)
        d = rng.uniform(.2, 1.0)
        basalt(mb, rng, (math.cos(ang) * d, math.sin(ang) * d, .12), (.09, .07, .05), sub=1, p=2.8)
    for _ in range(4):
        ang = rng.uniform(0, 6.28)
        d = rng.uniform(.2, .8)
        mb.ellipsoid((math.cos(ang) * d, math.sin(ang) * d, .22), (.1, .09, .05), 6, 4, B, "glow_amber")
    _finish(mb, name, 512, ("wild", {"dirt": .05}), "lite")
