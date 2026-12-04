"""Parametric nature kit (Greenvale): trees, bushes, ferns, rocks, fences, bridges, portals, small decor.
Z up, ground at z=0, footprint centred on the origin. Every builder ends in c.finish_static."""
import math
import random

import bmesh

from hae import architecture as a
from hae import common as c

B = [(0, "x")]
BARK = ("#5E3F26", "#7A5230")
FOLIAGE = {
    "green": ("#2F5A2A", "#4E7A3A", "#9DB848"),
    "autumn": ("#8A3A1A", "#D2701E", "#F0B03A"),
    "blossom": ("#B24A78", "#E58AB0", "#FFC9DC"),
    "birch": ("#4F7A33", "#7FA838", "#C2D060"),
    "willow": ("#3F6E2A", "#6F9F38", "#B5CC52"),
    "pine": ("#1B4230", "#2F6B3F", "#68A056"),
}


def _mix(x, y, t):
    p, q = (k if isinstance(k, tuple) else c.rgba(k) for k in (x, y))
    return tuple(p[i] + (q[i] - p[i]) * t for i in range(3)) + (1.0,)


def _jit(mb, start, rng, amt):
    mb.bm.verts.ensure_lookup_table()
    for v in mb.bm.verts[start:]:
        v.co.x += rng.uniform(-amt, amt)
        v.co.y += rng.uniform(-amt, amt)
        v.co.z += rng.uniform(-amt, amt) * 0.6


def _speckle(mb, start, rng, pal, amt=0.4):
    """Painted leaf-cluster detail: per-vertex light/dark dabs on top of the height gradient."""
    mb.bm.verts.ensure_lookup_table()
    for v in mb.bm.verts[start:]:
        r = rng.random()
        if r < 0.3:
            mb.colors[v] = _mix(mb.colors[v], pal[2], rng.uniform(0.15, amt))
        elif r < 0.55:
            mb.colors[v] = _mix(mb.colors[v], pal[0], rng.uniform(0.15, amt))


def blob(mb, rng, centre, radii, pal, n=10, rings=6, jit=0.1, smooth=True):
    start = len(mb.bm.verts)
    mb.tag = (1.0, rng.random())
    mb.ellipsoid(centre, radii, n, rings, B, [(0.3, pal[0]), (0.65, pal[1]), (1.0, pal[2])])
    mb.tag = (0.0, 0.0)
    _jit(mb, start, rng, jit * min(radii))
    if smooth:
        mb.bm.verts.ensure_lookup_table()
        for v in mb.bm.verts[start:]:
            mb.proxy[v] = ("e", centre, radii)
        _speckle(mb, start, rng, pal)


def shell(mb, rng, centre, radii, pal, count, size=(0.55, 0.85), lift=0.8):
    """Small leaf clumps scattered over the upper shell of a canopy ellipsoid."""
    for _ in range(count):
        th = rng.uniform(0, 6.2832)
        ph = rng.uniform(0.1, 1.45 if lift else 1.2)
        r = rng.uniform(*size)
        d = (math.cos(th) * math.sin(ph), math.sin(th) * math.sin(ph), math.cos(ph) * lift)
        pos = (centre[0] + d[0] * radii[0] * .92, centre[1] + d[1] * radii[1] * .92, centre[2] + d[2] * radii[2] * .92)
        blob(mb, rng, pos, (r, r, r * .75), pal, 9, 6, .06)


def cone(mb, rng, z, height, radius, pal, n=12, jit=0.06):
    start = len(mb.bm.verts)
    mb.tag = (1.0, rng.random())
    mb.tube((0, 0, z), (0, 0, z + height),
            [(0, radius, radius), (0.42, radius * 0.66, radius * 0.66), (1, 0, 0)], n, B,
            [(0.35, pal[0]), (0.7, pal[1]), (1.0, pal[2])])
    mb.tag = (0.0, 0.0)
    _jit(mb, start, rng, jit * radius)
    mb.bm.verts.ensure_lookup_table()
    for v in mb.bm.verts[start:]:
        mb.proxy[v] = ("c", (0.0, 0.0), 0.5)
    _speckle(mb, start, rng, pal, .35)


def tuft(mb, rng, x, y, s=1.0, blades=4, pal=("#4E7A3A", "#A7B54A")):
    mb.tag = (1.0, rng.random())
    for _ in range(blades):
        ang = rng.uniform(0, 6.28)
        lean = rng.uniform(0.12, 0.3) * s
        h = rng.uniform(0.3, 0.5) * s
        bx, by = x + rng.uniform(-.06, .06), y + rng.uniform(-.06, .06)
        mb.tube((bx, by, -0.02), (bx + math.cos(ang) * lean, by + math.sin(ang) * lean, h),
                [(0, .05 * s, .025 * s), (1, 0, 0)], 3, B, [(0.5, pal[0]), (1.0, pal[1])])
    mb.tag = (0.0, 0.0)


def tufts(mb, rng, radius, count=3, s=1.0):
    for i in range(count):
        ang = rng.uniform(0, 6.28)
        tuft(mb, rng, math.cos(ang) * radius, math.sin(ang) * radius, s)


def roots(mb, rng, r, count, bark=BARK[0], height=.4):
    for i in range(count):
        ang = 6.28 * i / count + rng.uniform(-.3, .3)
        ca, sa = math.cos(ang), math.sin(ang)
        mb.tube((ca * r * .5, sa * r * .5, height), (ca * r * 1.7, sa * r * 1.7, -0.03),
                [(0, r * .3, r * .22), (1, r * .1, r * .06)], 6, B, bark)


def trunk(mb, rng, h, r0, r1, bark, lean=0.25, bark_dark=None):
    ang = rng.uniform(0, 6.28)
    p1 = (math.cos(ang) * lean * .5, math.sin(ang) * lean * .5, h * .5)
    ang2 = ang + rng.uniform(-1.2, 1.2)
    p2 = (p1[0] + math.cos(ang2) * lean * .5, p1[1] + math.sin(ang2) * lean * .5, h)
    cols = [(0.12, bark_dark or bark), (1.0, bark)] if isinstance(bark, str) else bark
    mb.tube((0, 0, -.05), p1, [(0, r0, r0 * .93), (.15, r0 * .8, r0 * .76), (1, r0 * .52, r0 * .5)], 12, B, cols, 2)
    mb.tube(p1, p2, [(0, r0 * .52, r0 * .5), (1, r1, r1)], 10, B, cols, 1, cap_start=False)
    return p2


def branch(mb, p0, p1, r, color):
    mb.tube(p0, p1, [(0, r, r), (1, r * .5, r * .5)], 7, B, color)


def tree(kind, seed, name):
    c.reset_scene()
    rng = random.Random(seed)
    mb = c.MeshBuilder()
    pal = FOLIAGE.get(kind if kind in FOLIAGE else "green")
    wear = ("wild", {"dirt": 0.12, "moss": 0.3 if kind == "oak" else 0.08})
    if kind in ("oak", "autumn", "blossom"):
        s = rng.uniform(0.92, 1.08)
        top = trunk(mb, rng, 3.0 * s, 0.6, 0.24, BARK[1], 0.5, BARK[0])
        roots(mb, rng, 0.6, 5)
        n = 6 if seed % 2 else 7
        blob(mb, rng, (top[0], top[1], top[2] + 1.0), (1.7 * s, 1.6 * s, 1.15 * s), pal, 11, 7)
        for i in range(n - 2):
            ang = 6.28 * i / (n - 2) + rng.uniform(-.3, .3)
            d = rng.uniform(1.05, 1.5) * s
            cx, cy, cz = top[0] + math.cos(ang) * d, top[1] + math.sin(ang) * d, top[2] + rng.uniform(.1, .8)
            blob(mb, rng, (cx, cy, cz), (rng.uniform(1.0, 1.3) * s,) * 2 + (rng.uniform(.8, 1.0) * s,), pal)
            branch(mb, (top[0], top[1], top[2] - .4), (cx * .6 + top[0] * .4, cy * .6 + top[1] * .4, cz - .2), .15, BARK[1])
        blob(mb, rng, (top[0] + .2, top[1], top[2] + 1.9), (1.1 * s, 1.0 * s, .8 * s), pal)
        shell(mb, rng, (top[0], top[1], top[2] + 1.0), (2.1 * s, 2.0 * s, 1.5 * s), pal, 10)
        tufts(mb, rng, 1.0, 3)
    elif kind == "pine":
        h = rng.uniform(5.2, 6.0)
        mb.tube((0, 0, -.05), (0, 0, h - 1.0), [(0, .45, .42), (.1, .36, .34), (1, .15, .15)], 10, B,
                [(0.1, BARK[0]), (1, BARK[1])], 2)
        roots(mb, rng, 0.45, 4, height=.3)
        tiers = 7
        for i in range(tiers):
            t = i / (tiers - 1)
            cone(mb, rng, 0.9 + t * (h - 2.1), 1.35 - t * .3, 1.55 * (1 - t) + .45, pal, 12)
        tufts(mb, rng, 0.8, 3)
    elif kind == "birch":
        h = rng.uniform(3.8, 4.4)
        marks = []
        for k in range(8):
            marks.append((0.1 + 0.11 * k, "#E8E2D2"))
            marks.append((0.1 + 0.11 * k + 0.02, "#3A332C"))
        marks = [(0.08, "#8A7A66")] + marks
        marks[-1] = (1.0, marks[-1][1])
        top = trunk(mb, rng, h, .3, .12, marks, 0.7)
        roots(mb, rng, .3, 4, "#8A7A66", .25)
        for dx, dy, dz in ((.6, .2, -.9), (-.5, -.3, -.5), (.1, -.6, -1.4)):
            branch(mb, (top[0], top[1], top[2] + dz), (top[0] + dx * 1.4, top[1] + dy * 1.4, top[2] + dz + .8), .07, "#E8E2D2")
        for cx, cy, cz, r in ((0, 0, 1.2, 1.05), (.9, .3, .3, .85), (-.8, -.3, .5, .9), (.1, -.9, -.3, .8), (-.2, .8, -.5, .8)):
            blob(mb, rng, (top[0] + cx, top[1] + cy, top[2] + cz), (r, r, r * .8), pal, 9, 6)
        shell(mb, rng, (top[0], top[1], top[2] + .5), (1.5, 1.4, 1.3), pal, 7, (.35, .55))
        tufts(mb, rng, .6, 3)
    elif kind == "willow":
        top = trunk(mb, rng, 2.4, .5, .3, BARK[1], .5, BARK[0])
        roots(mb, rng, .5, 5)
        for cx, cy, cz, r in ((0, 0, 1.2, 1.7), (.9, .4, .8, 1.2), (-.9, -.3, .9, 1.2), (.1, -1.0, .7, 1.1)):
            blob(mb, rng, (top[0] + cx, top[1] + cy, top[2] + cz), (r, r, r * .65), pal, 9, 6)
        shell(mb, rng, (top[0], top[1], top[2] + 1.0), (1.9, 1.7, 1.1), pal, 8, (.4, .6))
        for i in range(15):
            ang = 6.28 * i / 15 + rng.uniform(-.15, .15)
            d = rng.uniform(1.5, 2.1)
            L = rng.uniform(1.2, 1.7)
            blob(mb, rng, (top[0] + math.cos(ang) * d, top[1] + math.sin(ang) * d, 2.3 + 1.0 - L * .35),
                 (.3, .3, L), pal, 6, 5, .06)
        tufts(mb, rng, .9, 3)
    elif kind == "dead":
        dark, light = "#5A4A3C", "#8A7A66"
        top = trunk(mb, rng, 3.4, .55, .2, [(0.15, "#4A3C30"), (1, light)], 0.9)
        roots(mb, rng, .55, 5, dark, .5)

        def grow(p, ang, tilt, length, r, depth):
            end = (p[0] + math.cos(ang) * math.cos(tilt) * length, p[1] + math.sin(ang) * math.cos(tilt) * length,
                   p[2] + math.sin(tilt) * length)
            branch(mb, p, end, r, light if depth < 2 else dark)
            if depth > 0:
                for _ in range(2 if depth > 1 else rng.choice((1, 2))):
                    grow(end, ang + rng.uniform(-1.0, 1.0), max(.1, tilt + rng.uniform(-.4, .3)), length * .72, r * .62, depth - 1)
        for k in range(4):
            ang = 1.57 * k + rng.uniform(-.4, .4)
            z = 2.0 + k * .35
            grow((top[0] * z / 3.4, top[1] * z / 3.4, z), ang, rng.uniform(.4, .9), rng.uniform(1.1, 1.5), .15, 2)
        grow(top, rng.uniform(0, 6.28), 1.3, 1.0, .17, 1)
        tufts(mb, rng, .9, 2, .8)
    c.finish_static(mb, name, 1024, 5.0, wear=wear, pbr="lite", wind=(1.6, 0.4))


def bush(kind, seed, name):
    c.reset_scene()
    rng = random.Random(seed)
    mb = c.MeshBuilder()
    pal = FOLIAGE["green"] if kind != "berry" else ("#2A5326", "#477236", "#8DB444")
    wear = ("wild", {"dirt": .1, "moss": 0.05})
    if kind == "fern":
        fp = ("#2E6A2C", "#4E9A3A", "#A5D060")
        for i in range(11):
            ang = 6.28 * i / 11 + rng.uniform(-.2, .2)
            L, H = rng.uniform(.8, 1.1), rng.uniform(.5, .9)
            ca, sa = math.cos(ang), math.sin(ang)
            sx, sy = -sa, ca
            rings = []
            m = 7
            for k in range(m + 1):
                t = k / m
                d = L * t
                z = .08 + H * math.sin(t * 1.5) * (1 - .25 * t) - .45 * t * t * H
                px, py = ca * (.1 + d), sa * (.1 + d)
                w = .17 * math.sin(math.pi * (.08 + .92 * t)) ** .8 * (1 - .15 * t)
                col = _mix(fp[0], fp[2], t)
                if k == m:
                    rings.append((t, [((px, py, z), col)]))
                else:
                    rings.append((t, [((px + sx * w, py + sy * w, z - .03), col),
                                      ((px, py, z + .045), _mix(fp[1], fp[2], t)),
                                      ((px - sx * w, py - sy * w, z - .03), col), ((px, py, z - .04), col)]))
            mb.tag = (1.0, rng.random())
            mb.rings(rings, B)
            mb.tag = (0.0, 0.0)
        c.finish_static(mb, name, 512, 6.0, wear=wear, pbr="lite", wind=(1.0, 0.0))
        return
    n = rng.randint(4, 6)
    pts = []
    for i in range(n):
        ang = 6.28 * i / n + rng.uniform(-.4, .4)
        d = rng.uniform(.25, .6) if i else 0
        r = rng.uniform(.5, .75) if i else .8
        pts.append((math.cos(ang) * d, math.sin(ang) * d, r * .62, r))
        blob(mb, rng, pts[-1][:3], (r, r, r * .8), pal, 9, 6)
    if kind in ("flowering", "berry"):
        fc = ("#F2C94C", "#E8588A", "#FFF4E0") if kind == "flowering" else ("#C0283A",)
        for i in range(18 if kind == "flowering" else 14):
            x, y, z, r = pts[rng.randrange(n)]
            th, ph = rng.uniform(0, 6.28), rng.uniform(.15, 1.15)
            fr = .09 if kind == "flowering" else .075
            q = (x + r * math.cos(th) * math.sin(ph), y + r * math.sin(th) * math.sin(ph), z + r * .8 * math.cos(ph))
            col = rng.choice(fc)
            blob(mb, rng, q, (fr, fr, fr), (col, col, col), 5, 3, 0)
    tufts(mb, rng, 0.9, 3, .8)
    c.finish_static(mb, name, 512, 6.0, wear=wear, pbr="lite", wind=(1.2, 0.0))


def rock_shape(mb, rng, centre, radii, mossy=0.0, p=3.5, sub=1, taper=0.0, jit=0.16):
    """Blocky rounded-cube rock; vertices dark at the bottom, light on top, moss on up-facing patches."""
    tmp = bmesh.new()
    bmesh.ops.create_icosphere(tmp, subdivisions=sub, radius=1.0)
    newv = {tv.index: mb.bm.verts.new(tv.co) for tv in tmp.verts}
    for f in tmp.faces:
        mb.bm.faces.new([newv[tv.index] for tv in f.verts])
    tmp.free()
    tone = rng.uniform(0, .5)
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
        col = _mix(_mix("#4F4A44", "#5E574E", tone), _mix("#766F66", "#6A6359", tone), min(1, zt * 1.3))
        if zt > .75:
            col = _mix("#766F66", "#9A9284", (zt - .75) * 3)
        if mossy and co.z > .35 and zt > .55 and rng.random() < mossy + (co.z - .35):
            col = _mix("#4E7A2E", "#8DB444", rng.random())
        mb.colors[v] = _mix(col, "#2E2A26", rng.uniform(0, .22)) if rng.random() < .5 else _mix(col, "#B8AE9C", rng.uniform(0, .18))


def rock(kind, seed, name):
    c.reset_scene()
    rng = random.Random(seed)
    mb = c.MeshBuilder()
    if kind == "large":
        rock_shape(mb, rng, (0, 0, 0), (1.5, 1.4, 1.5), .0, sub=2, taper=.2, jit=.14)
        rock_shape(mb, rng, (.8, -.9, 0), (.65, .6, .6), .0, sub=2, taper=.1)
        rock_shape(mb, rng, (-.5, .3, .7), (.9, .8, .75), .5, sub=2, taper=.35, jit=.14)
    elif kind == "medium":
        rock_shape(mb, rng, (0, 0, 0), (.85, .8, .8), .0, sub=2, taper=.25)
        rock_shape(mb, rng, (.7, -.4, 0), (.4, .4, .38), .3, sub=2)
    elif kind == "small":
        rock_shape(mb, rng, (0, 0, 0), (.38, .34, .3), .0, sub=1, taper=.2)
        rock_shape(mb, rng, (.4, .1, 0), (.22, .2, .16), .2, sub=1)
        rock_shape(mb, rng, (-.2, -.35, 0), (.18, .2, .15), .0, sub=1)
    elif kind == "mossy":
        for x, y, r, h in ((0, 0, 1.0, .9), (1.0, .5, .7, .65), (-.8, .8, .6, .55), (.2, -1.0, .75, .6), (-1.0, -.6, .45, .4)):
            rock_shape(mb, rng, (x, y, 0), (r, r * .95, h), .5, sub=2, taper=.25)
        tufts(mb, rng, 1.5, 4, .9)
    elif kind == "spire":
        for x, y, r, h, tp in ((0, 0, .55, 3.0, .75), (.6, .4, .4, 2.0, .7), (-.55, .35, .38, 1.5, .65),
                               (.2, -.6, .45, 1.2, .6), (-.7, -.5, .3, .8, .5)):
            rock_shape(mb, rng, (x, y, 0), (r, r * .9, h), .0, p=3.0, sub=1, taper=tp, jit=.05)
    c.finish_static(mb, name, 1024, 6.0, wear=("wild", {"dirt": .25, "moss": .25}), pbr="full")


WOOD = ["#8B5A2B", "#7A4E26", "#9A6633"]
WOOD_D = "#54331C"


def _post(mb, rng, x, y, h=1.15, w=.2):
    a.block(mb, (x, y, h / 2), (w, w, h), rng.choice(WOOD), taper=.02, yaw=rng.uniform(-8, 8))
    a.block(mb, (x, y, h + .03), (w * 1.12, w * 1.12, .07), WOOD_D, taper=.03)


def fence(kind, seed, name):
    c.reset_scene()
    rng = random.Random(seed)
    mb = c.MeshBuilder()
    mb.bevel_boxes = True
    if kind == "post":
        _post(mb, rng, 0, 0, 1.2, .24)
        a.block(mb, (0, 0, .05), (.4, .4, .12), "#7E7566")
        tufts(mb, rng, .3, 3, .6)
    elif kind == "wood":
        for x in (-1.9, 0, 1.9):
            _post(mb, rng, x, 0)
        for z0 in (.4, .8):
            for i in range(4):
                a.block(mb, (-2 + i + .5, rng.uniform(-.01, .01), z0 + rng.uniform(-.02, .02)), (1.02, .09, .16),
                        rng.choice(WOOD))
        tufts(mb, rng, .15, 4, .8)
    elif kind == "rope":
        for x in (-1.9, 1.9):
            a.block(mb, (x, 0, .6), (.2, .2, 1.2), rng.choice(WOOD), taper=.02)
            mb.ellipsoid((x, 0, 1.3), (.14, .14, .14), 8, 5, B, "#7A4E26")
        for z0 in (1.0, .62):
            pts = [(-1.9 + 3.8 * k / 8, 0, z0 - .16 * math.sin(math.pi * k / 8)) for k in range(9)]
            for p0, p1 in zip(pts, pts[1:]):
                mb.tube(p0, p1, [(0, .035, .035), (1, .035, .035)], 5, B, "#C9B27C")
        tufts(mb, rng, .15, 2, .7)
    c.finish_static(mb, name, 512, 8.0, wear=("wild", {"dirt": .2, "moss": .1}), pbr="full")


def _surf(x, half, flat_half, h):
    """Deck-top height at x: flat `h` over |x| <= flat_half, linear ramp to 0 at |x| = half."""
    ax = abs(x)
    if ax <= flat_half:
        return h
    return h * max(0.0, (half - ax) / (half - flat_half))


def _along(mb, x0, x1, half, flat_half, h, y, w, t, dz, color):
    """Beam of cross-section w (y) x t following the deck profile from x0 to x1, offset by dz."""
    xs = sorted({x0, x1, *[v for v in (-flat_half, flat_half) if x0 < v < x1]})
    for a0, a1 in zip(xs, xs[1:]):
        a.obox(mb, (a0, y, _surf(a0, half, flat_half, h) + dz), (a1, y, _surf(a1, half, flat_half, h) + dz),
               w, t, color, side=(0, 1, 0))


def _prism_xz(mb, pts, y0, y1, color):
    """Quad (x, z) x4 extruded across y0..y1."""
    verts = []
    for y in (y0, y1):
        for x, z in pts:
            v = mb.bm.verts.new((x, y, z))
            mb.colors[v] = c.rgba(color)
            verts.append(v)
    f = mb.bm.faces.new
    f(verts[0:4])
    f(verts[4:8][::-1])
    for k in range(4):
        m = (k + 1) % 4
        f((verts[k], verts[m], verts[4 + m], verts[4 + k]))


def _stone_bridge(mb, rng, length, width, flat, h, clear, arches):
    stone = a.STONE
    half, fh, hw = length / 2, flat / 2, width / 2
    top_u = h - 0.4
    for sx in (-1, 1):
        xe, xf = sx * half, sx * fh
        _prism_xz(mb, [(xe, -0.3), (xf, -0.3), (xf, h - 0.06), (xe, -0.06)], -hw, hw, "#6E675B")
    a.block(mb, (0, 0, h - 0.23), (flat, width, 0.34), stone[2])
    span = flat / arches
    pw = max(0.5, span * 0.2)
    rx = (span - pw) / 2
    zs = clear * 0.45
    rz = clear - zs
    for k in range(1, arches):
        a.block(mb, (-fh + k * span, 0, (top_u - 0.3) / 2), (pw, width, top_u + 0.3), "#6E675B")
    for k in range(arches):
        xc = -fh + (k + .5) * span
        steps = 8
        for side in (-1, 1):
            for q in range(steps):
                t0, t1 = q * 1.5708 / steps, (q + 1) * 1.5708 / steps
                xa, xb = xc + side * rx * math.cos(t0), xc + side * rx * math.cos(t1)
                za, zb = zs + rz * math.sin(t0), zs + rz * math.sin(t1)
                _prism_xz(mb, [(xa, za), (xb, zb), (xb, clear + .08), (xa, clear + .08)], -hw, hw, "#6E675B")
        for q in range(12):
            t0, t1 = 3.14159 * q / 12, 3.14159 * (q + 1) / 12
            tm = (t0 + t1) / 2
            ca, sa = math.cos(tm), math.sin(tm)
            tl = math.hypot(-sa * rx, ca * rz)
            for sy in (-1, 1):
                a.obox(mb, (xc + ca * rx, sy * (hw + .01), zs + sa * rz),
                       (xc + ca * (rx + .3), sy * (hw + .01), zs + sa * (rz + .3)), (t1 - t0) * rx * 1.05, .1,
                       rng.choice(stone), side=(-sa * rx / tl, 0, ca * rz / tl))
    n_p = int(length)
    for q in range(n_p):
        x0, x1 = -half + length * q / n_p, -half + length * (q + 1) / n_p
        a.obox(mb, (x0, 0, _surf(x0, half, fh, h) - .06), (x1, 0, _surf(x1, half, fh, h) - .06), width - .7, .12,
               rng.choice(stone), side=(0, 1, 0))
    for sy in (-1, 1):
        _along(mb, -half, half, half, fh, h, sy * (hw - .2), .36, .6, .3, rng.choice(stone))
        for x in (-half + .2, -fh, 0.0, fh, half - .2):
            a.block(mb, (x, sy * (hw - .2), _surf(x, half, fh, h) + .65), (.5, .5, .2), stone[0], taper=.05)
    for _ in range(5):
        x = rng.uniform(-half + 1, half - 1)
        a.block(mb, (x, rng.choice((-1, 1)) * (hw - .2), _surf(x, half, fh, h) + .62), (.5, .32, .1), "#6F9A3A", taper=.05)


def _wood_bridge(mb, rng, length, width, flat, h):
    half, fh, hw = length / 2, flat / 2, width / 2
    n = int(length / .3)
    for i in range(n):
        x0, x1 = -half + i * length / n, -half + (i + 1) * length / n
        a.obox(mb, (x0 + .01, 0, _surf(x0, half, fh, h) - .05), (x1 - .01, 0, _surf(x1, half, fh, h) - .05),
               width - .3, .1, rng.choice(WOOD), side=(0, 1, 0))
    for sy in (-1, 1):
        y = sy * (hw - .25)
        _along(mb, -half, half, half, fh, h, y, .22, .2, -.2, WOOD_D)
        _along(mb, -half, half, half, fh, h, sy * (hw - .08), .1, .1, .95, rng.choice(WOOD))
        _along(mb, -half, half, half, fh, h, sy * (hw - .08), .1, .1, .55, rng.choice(WOOD))
        for x in (-half + .15, -fh, 0.0, fh, half - .15):
            top = _surf(x, half, fh, h)
            a.block(mb, (x, sy * (hw - .08), (top + 1.05 - .4) / 2), (.2, .2, top + 1.45), rng.choice(WOOD), taper=.02)
    for x in (-fh, fh):
        for sy in (-1, 1):
            a.block(mb, (x, sy * (hw - .25), (h - .6) / 2 - .2), (.3, .3, h + .4), WOOD_D)
    a.block(mb, (-half + .1, 0, -.02), (.4, width - .3, .14), WOOD_D)
    a.block(mb, (half - .1, 0, -.02), (.4, width - .3, .14), WOOD_D)


def bridge(kind, seed, name):
    """Bridges run along X, pivot at the centre, ground (y = 0 in Godot) at both ends, flat deck in the middle,
    ramps down to the ground at both ends. Numbers (length x width, deck top over the flat middle / ramp length):
      wood         8.0 x 2.4, deck top +0.8, flat 4.0 m, 2.0 m ramps; posts and rails 1.05 m above the deck
      stone        12.0 x 3.0, deck top +1.2, flat 6.0 m, 3.0 m ramps; 2 arches, crown clearance 0.8 m
      stone_large  24.0 x 6.0, deck top +2.0, flat 16.0 m, 4.0 m ramps; 4 arches, crown clearance 1.6 m
    Deck top at the ends is 0.0; parapets rise 0.3-0.9 m above the deck. Safe X scale 0.75-1.5."""
    c.reset_scene()
    rng = random.Random(seed)
    mb = c.MeshBuilder()
    mb.bevel_boxes = True
    if kind == "wood":
        _wood_bridge(mb, rng, 8.0, 2.4, 4.0, 0.8)
    elif kind == "stone_large":
        _stone_bridge(mb, rng, 24.0, 6.0, 16.0, 2.0, 1.6, 4)
    else:
        _stone_bridge(mb, rng, 12.0, 3.0, 6.0, 1.2, 0.8, 2)
    c.finish_static(mb, name, 2048, 8.0, wear=("wild", {"dirt": .2, "moss": .25}), pbr="full")


def portal(accent, seed, name):
    c.reset_scene()
    rng = random.Random(seed)
    mb = c.MeshBuilder()
    mb.bevel_boxes = True
    st = a.STONE
    a.block(mb, (0, 0, .12), (3.2, 1.8, .24), "#6E675B", taper=.1)
    for sx in (-1, 1):
        a.block(mb, (sx * 1.1, 0, 1.5), (.6, .7, 2.6), rng.choice(st), taper=.04)
        a.block(mb, (sx * 1.1, 0, 2.95), (.8, .9, .3), st[2], taper=.05)
        for z in (.7, 1.5, 2.3):
            a.block(mb, (sx * 1.1, 0, z), (.68, .78, .08), st[3])
    a.block(mb, (0, 0, 3.3), (3.0, .75, .45), st[0], taper=.05)
    a.block(mb, (0, 0, 3.7), (1.2, .6, .4), st[2], taper=.1)
    mb.tube((0, -.04, 1.4), (0, .04, 1.4), [(0, .95, 1.15), (1, .95, 1.15)], 20, B, accent)
    tufts(mb, rng, 1.4, 4, .8)
    c.finish_static(mb, name, 1024, 8.0, wear=("wild", {"dirt": .2, "moss": .2}), pbr="full")


def mushroom(kind, seed, name):
    c.reset_scene()
    rng = random.Random(seed)
    mb = c.MeshBuilder()
    cap = ("#7A1E22", "#C0392B", "#E2563F") if kind == "red" else ("#5A3A20", "#8B5A2B", "#B98450")
    for i in range(5):
        ang = 6.28 * i / 5 + rng.uniform(-.4, .4)
        d = rng.uniform(.1, .3) if i else 0
        s = rng.uniform(.6, 1.2) if i else 1.4
        x, y = math.cos(ang) * d, math.sin(ang) * d
        h = .22 * s
        mb.tube((x, y, -.02), (x + rng.uniform(-.02, .02), y, h), [(0, .05 * s, .05 * s), (1, .035 * s, .035 * s)], 7, B,
                "#E8DCC0")
        mb.ellipsoid((x, y, h + .02), (.16 * s, .16 * s, .1 * s), 9, 5, B, [(.4, cap[0]), (.7, cap[1]), (1, cap[2])])
        if kind == "red":
            for _ in range(4):
                th = rng.uniform(0, 6.28)
                rr = rng.uniform(.03, .1) * s
                blob(mb, rng, (x + math.cos(th) * rr, y + math.sin(th) * rr, h + .02 + .09 * s * (1 - rr * 2)),
                     (.025 * s,) * 3, ("#F4EAD5",) * 3, 5, 3, 0)
    tufts(mb, rng, .3, 3, .5)
    c.finish_static(mb, name, 256, 8.0, wear=("wild", {"dirt": .1}), pbr="lite")


def flowers(kind, seed, name):
    c.reset_scene()
    rng = random.Random(seed)
    mb = c.MeshBuilder()
    cols = {"yellow": ("#E0A81C", "#FFD84A"), "purple": ("#7A4CB0", "#B58CFF"), "white": ("#E8D8C8", "#FFFFFF")}[kind]
    for _ in range(9):
        ang = rng.uniform(0, 6.28)
        d = rng.uniform(0, .45)
        x, y = math.cos(ang) * d, math.sin(ang) * d
        h = rng.uniform(.25, .5)
        tx, ty = x + rng.uniform(-.08, .08), y + rng.uniform(-.08, .08)
        mb.tube((x, y, -.02), (tx, ty, h), [(0, .018, .018), (1, .012, .012)], 4, B, "#4E7A3A")
        blob(mb, rng, (tx, ty, h + .03), (.07, .07, .045), (cols[0], cols[0], cols[1]), 6, 4, 0)
    tufts(mb, rng, .15, 3, .7)
    tufts(mb, rng, .35, 3, .6)
    c.finish_static(mb, name, 256, 8.0, wear=("wild", {"dirt": .08}), pbr="lite")


def cliff(kind, seed, name):
    """Rocky-slope kit (V-006): stacked blocky strata slabs. wall/wall_b: 4 m along X, ~2.4 m deep, 4.5 m tall,
    front is -Y; corner: 3 x 3 m column. Dark wet base, lighter lichen-streaked top."""
    c.reset_scene()
    rng = random.Random(seed)
    mb = c.MeshBuilder()
    if kind == "corner":
        for k, (r, h) in enumerate(((1.7, 1.6), (1.55, 1.5), (1.35, 1.4), (1.1, 1.1))):
            rock_shape(mb, rng, (rng.uniform(-.15, .15), rng.uniform(-.15, .15), k * 1.05), (r, r * .95, h), .15, p=3.2,
                       sub=2, taper=.15, jit=.12)
        for ang in (0.6, 2.4, 4.2):
            rock_shape(mb, rng, (math.cos(ang) * 1.3, math.sin(ang) * 1.3, 0), (.8, .75, 1.5), .1, p=3.0, sub=2, taper=.3)
    else:
        rows = ((0.0, 1.8, 6), (1.2, 1.6, 5), (2.4, 1.4, 4), (3.3, 1.1, 3))
        for z, h, cnt in rows:
            span = 4.4 / cnt
            for i in range(cnt):
                x = -2.2 + span * (i + .5) + rng.uniform(-.2, .2)
                y = rng.uniform(.0, .35) + (0.25 * z / 3.3 if kind == "wall" else 0.0)
                rock_shape(mb, rng, (x, y, z), (span * .85, rng.uniform(1.0, 1.25), h), .12 if z > 2 else .0, p=3.3,
                           sub=2, taper=.18, jit=.1)
        for _ in range(3):
            rock_shape(mb, rng, (rng.uniform(-1.8, 1.8), -1.1, 0), (.5, .45, .45), .0, sub=1, taper=.2)
        tufts(mb, rng, 1.6, 2, .7)
    c.finish_static(mb, name, 2048, 6.0, wear=("wild", {"dirt": .3, "moss": .3, "stain": .3}), pbr="full")


def boulder(kind, seed, name):
    """River boulders (wet, dark, rounded) and ford stepping stones: stones is 4 m along X."""
    c.reset_scene()
    rng = random.Random(seed)
    mb = c.MeshBuilder()
    if kind == "stones":
        for i in range(6):
            x = -1.9 + i * .76 + rng.uniform(-.08, .08)
            r = rng.uniform(.34, .44)
            rock_shape(mb, rng, (x, rng.uniform(-.2, .2), -.1), (r, r * rng.uniform(.85, 1.0), .34), .0, p=2.6, sub=2, taper=.1, jit=.06)
    else:
        rock_shape(mb, rng, (0, 0, 0), (1.1, 1.0, 1.0), .1, p=2.4, sub=2, taper=.15, jit=.1)
        rock_shape(mb, rng, (.9, .5, 0), (.55, .5, .5), .0, p=2.4, sub=2)
    c.finish_static(mb, name, 1024, 6.0, wear=("wild", {"dirt": .2, "moss": .35, "stain": .2}), pbr="full")


def grass(kind, seed, name):
    """Instanced-grass source mesh (V-003): a clump of curved tapered blades, double-sided, 1 material.
    Wind: R = (z/height)^1 sway, G = per-blade phase, B = 1 (all leaf)."""
    c.reset_scene()
    rng = random.Random(seed)
    mb = c.MeshBuilder()
    tall = kind == "tall"
    pal = ("#3F6B2C", "#8DB444") if not tall else ("#5A7A30", "#C2C25A")
    for _ in range(11 if tall else 9):
        ang = rng.uniform(0, 6.28)
        h = rng.uniform(.5, .8) if tall else rng.uniform(.22, .38)
        w = rng.uniform(.035, .05)
        ox, oy = rng.uniform(-.12, .12), rng.uniform(-.12, .12)
        lean = rng.uniform(.08, .28) * h * 2.2
        ca, sa = math.cos(ang), math.sin(ang)
        sx, sy = -sa, ca
        mb.tag = (1.0, rng.random())
        rings = []
        m = 3
        for k in range(m + 1):
            t = k / m
            px, py, z = ox + ca * lean * t * t, oy + sa * lean * t * t, h * t * (1 - .15 * t)
            col = _mix(pal[0], pal[1], t)
            if k == m:
                rings.append((t, [((px, py, z), col)]))
            else:
                ww = w * (1 - .75 * t)
                rings.append((t, [((px + sx * ww, py + sy * ww, z), col), ((px + ca * .012, py + sa * .012, z + .005), col), ((px - sx * ww, py - sy * ww, z), col)]))
        mb.rings(rings, B)
    mb.tag = (0.0, 0.0)
    c.finish_static(mb, name, 256, 6.0, wear="none", pbr="lite", wind=(1.0, 0.0))
