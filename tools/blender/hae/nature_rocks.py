"""Nature kit v2 stone: faceted rocks (superellipsoid + low-frequency noise + planar cleavage cuts, decimated to budget),
boulders, ford stones, shore rocks, snow rocks, cliffs, waterfall + pool, basalt / lava / ash (Ember Wastes).
Surface detail comes from nature_v2.detail_material (cracks, strata, lichen, glow veins). Z up, ground at z=0."""
import math
import random

from mathutils import Vector, noise

import bmesh

from hae import common as c
from hae import mountain as mt
from hae import nature_v2 as v2

B = [(0, "x")]
GREY = ("#3E3A35", "#57514A", "#746C62")
WARM = ("#47403A", "#625950", "#81776A")
WET = ("#33302C", "#4A4640", "#625C53")
BASALT = ("#211D1E", "#302A2A", "#463E3C")
SNOW = ("#D4DEE9", "#F1F5FA")
MOSS = ("#3F5426", "#5E7034")


def _sstep(x, a, b):
    t = max(0.0, min(1.0, (x - a) / max(b - a, 1e-6)))
    return t * t * (3 - 2 * t)


def rock(mb, rng, centre, radii, pal=GREY, sub=3, p=2.7, cuts=7, depth=(0.6, 0.86), amp=0.09, taper=0.0, moss=0.0,
         planes=(), tone=None, yaw=None):
    """Faceted rock: unit superellipsoid (exponent p) with noise, `cuts` random cleavage planes plus explicit
    `planes` [(normal, d)] in unit space; unit z in [-0.55, 1] maps to [0, 1.55 rz] above centre z (flat base).
    Returns the first new vertex index."""
    start = len(mb.bm.verts)
    tmp = bmesh.new()
    bmesh.ops.create_icosphere(tmp, subdivisions=sub, radius=1.0)
    newv = {tv.index: mb.bm.verts.new(tv.co) for tv in tmp.verts}
    for f in tmp.faces:
        mb.bm.faces.new([newv[tv.index] for tv in f.verts])
    tmp.free()
    off = Vector((rng.uniform(-50, 50), rng.uniform(-50, 50), rng.uniform(-50, 50)))
    pls = []
    for _ in range(cuts):
        nv = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-0.35, 1.0))).normalized()
        pls.append((nv, rng.uniform(*depth)))
    pls += [(Vector(nv).normalized(), d) for nv, d in planes]
    tone = rng.uniform(0, 1) if tone is None else tone
    yaw = rng.uniform(0, 6.2832) if yaw is None else yaw
    cy, sy = math.cos(yaw), math.sin(yaw)
    for v in newv.values():
        co = v.co.normalized()
        k = (abs(co.x) ** p + abs(co.y) ** p + abs(co.z) ** p) ** (1 / p)
        co = co / k
        co *= 1.0 + amp * noise.noise(co * 1.6 + off) + amp * 0.4 * noise.noise(co * 4.0 + off)
        for nv, d in pls:
            e = co.dot(nv) - d
            if e > 0:
                co -= nv * e * 0.96
        z = max(co.z, -0.55)
        zt = (z + 0.55) / 1.55
        sc = 1 - taper * zt
        x, y = co.x * radii[0] * sc, co.y * radii[1] * sc
        v.co = Vector((centre[0] + x * cy - y * sy, centre[1] + x * sy + y * cy, centre[2] + (z + 0.55) * radii[2]))
        col = v2.mixc(v2.mixc(pal[0], pal[1], min(1, zt * 1.6)), pal[2], max(0, zt - 0.55) * 1.6)
        col = v2.mixc(col, "#5A5248" if tone > 0.5 else "#4A4C50", abs(tone - 0.5) * 0.35)
        mb.colors[v] = col
        mb.wtag[v] = (0.0, 0.0)
    if moss:
        mb.bm.normal_update()
        for v in newv.values():
            nz = v.normal.z + (noise.noise(v.co * 2.2 + off) * 0.5)
            m = _sstep(nz, 0.75 - moss * 0.5, 0.95 - moss * 0.5)
            if m > 0:
                mb.colors[v] = v2.mixc(mb.colors[v], v2.mixc(MOSS[0], MOSS[1], rng.random()), m * 0.9)
    return start


def snow_cover(mb, start, thr=0.45, soft=0.25, seed=0.0):
    """Snow on up-facing vertices (noisy edge); exposed rock cooled slightly."""
    mb.bm.normal_update()
    mb.bm.verts.ensure_lookup_table()
    off = Vector((seed, seed * 1.7, 3.1))
    for v in mb.bm.verts[start:]:
        nz = v.normal.z + noise.noise(v.co * 1.8 + off) * 0.35
        m = _sstep(nz, thr, thr + soft)
        b = mb.colors[v]
        b = (b[0] * 0.9, b[1] * 0.96, b[2] * 1.06, 1.0)
        mb.colors[v] = v2.mixc(b, v2.mixc(SNOW[0], SNOW[1], max(0.0, v.normal.z)), m)


def tufts(mb, rng, pts, s=1.0):
    """Grass tufts at (x, y, z) points: bent tapered blades."""
    for x, y, z in pts:
        mb.tag = (1.0, rng.random())
        for _ in range(5):
            a = rng.uniform(0, 6.28)
            h = rng.uniform(0.22, 0.4) * s
            lean = rng.uniform(0.1, 0.22) * s
            bx, by = x + rng.uniform(-.05, .05), y + rng.uniform(-.05, .05)
            mb.tube((bx, by, z - .02), (bx + math.cos(a) * lean, by + math.sin(a) * lean, z + h),
                    [(0, .035 * s, .018 * s), (1, 0, 0)], 3, B, [(0.5, "#3E5A2A"), (1.0, "#7E8C44")])
        mb.tag = (0.0, 0.0)


def _finish(mb, name, size, wear, budget, pbr="full", kind="rock", emissive=False, extra=None, k=1.0):
    v2.bake_static(mb, name, size, kind, wear, pbr, emissive=emissive, decimate=budget, proxy=False, k=k)
    if extra:
        extra()
    v2.export(True, False)


WILD = ("wild", {"dirt": .2, "moss": .12, "stain": .2, "nometal": 1})


def rock_prop(kind, seed, name):
    """Rocks (sizes as before, ART-004): large ~3 x 3 m, 2.4 m high, collision r 1.4; medium ~1.9 x 1.7 m, 1.3 m high,
    r 0.8; small ~1 x 0.9 m, 0.5 m high, r 0.4; spire ~1.9 m wide, 4.8 m high, r 0.8 (collision circles at the origin)."""
    c.reset_scene()
    rng = random.Random(seed)
    mb = c.MeshBuilder()
    if kind == "large":
        rock(mb, rng, (0, 0, 0), (1.5, 1.4, 1.5), sub=3, taper=.2, cuts=8)
        rock(mb, rng, (.85, -.95, 0), (.62, .58, .55), sub=2, taper=.1, cuts=5)
        rock(mb, rng, (-.5, .3, .75), (.9, .8, .72), sub=2, taper=.3, cuts=6, moss=.5)
        rock(mb, rng, (-1.15, -.75, 0), (.32, .3, .22), sub=1, cuts=3)
        tufts(mb, rng, [(1.2, .7, 0), (-1.3, .4, 0), (.2, -1.35, 0)])
        _finish(mb, name, 1024, WILD, 1000)
    elif kind == "medium":
        rock(mb, rng, (0, 0, 0), (.85, .8, .8), sub=3, taper=.25, cuts=7, moss=.3)
        rock(mb, rng, (.72, -.42, 0), (.4, .38, .34), sub=2, cuts=4)
        tufts(mb, rng, [(-.7, .5, 0), (.3, .75, 0)], .8)
        _finish(mb, name, 1024, WILD, 700)
    elif kind == "small":
        rock(mb, rng, (0, 0, 0), (.38, .34, .3), sub=2, taper=.2, cuts=5, moss=.2)
        rock(mb, rng, (.42, .1, 0), (.21, .19, .15), sub=2, cuts=3)
        rock(mb, rng, (-.2, -.37, 0), (.17, .19, .13), sub=2, cuts=3)
        _finish(mb, name, 512, WILD, 300)
    elif kind == "spire":
        for x, y, r, h, tp in ((0, 0, .55, 3.7, .7), (.6, .4, .38, 2.0, .65), (-.55, .35, .36, 1.5, .6),
                               (.2, -.6, .42, 1.2, .55), (-.7, -.5, .28, .8, .45)):
            rock(mb, rng, (x, y, 0), (r, r * .9, h), sub=2 if h > 1.4 else 1, p=2.6, taper=tp, cuts=6, amp=.06,
                 planes=[((0, 0, 1), .72), ((.6, 0, 1), .7)])
        tufts(mb, rng, [(.9, -.2, 0), (-.9, .2, 0)], .8)
        _finish(mb, name, 1024, WILD, 1000)


def rock_mossy(seed, name):
    """Mossy boulder cluster (Greenvale forest floor): ~3.4 x 3.2 m, ~1.4 m high, five weathered rounded stones with
    moss caps on the up-facing sides, small stones and grass tufts. Collision circle r 1.4 (scatter.py)."""
    c.reset_scene()
    rng = random.Random(seed)
    mb = c.MeshBuilder()
    for x, y, r, h, m in ((0, 0, 1.0, .82, .85), (1.0, .5, .7, .6, .7), (-.8, .8, .62, .5, .75), (.2, -1.0, .72, .55, .6),
                          (-1.0, -.6, .46, .38, .8)):
        rock(mb, rng, (x, y, -.06), (r, r * rng.uniform(.85, .98), h), WARM, sub=3 if r > .65 else 2, p=2.4, cuts=5,
             depth=(.68, .9), amp=.08, taper=.2, moss=m)
    for _ in range(7):
        ang, d = rng.uniform(0, 6.28), rng.uniform(1.15, 1.6)
        r = rng.uniform(.1, .2)
        rock(mb, rng, (math.cos(ang) * d, math.sin(ang) * d, -.03), (r, r * .9, r * .6), WARM, sub=1, cuts=2, amp=.05,
             moss=.3)
    tufts(mb, rng, [(1.45, -.2, 0), (-1.4, .1, 0), (.6, 1.1, 0), (-.3, -1.5, 0), (1.0, -1.0, 0), (-.2, 1.3, 0)])
    _finish(mb, name, 1024, ("wild", {"dirt": .15, "moss": .35, "stain": .15, "nometal": 1}), 1400)


def boulder(kind, seed, name):
    """River boulders (wet, dark, water-rounded, collision r 0.7) and ford stepping stones (4.53 m along X, tops
    <= 0.45 m; worldgen scales X by span / 4.53)."""
    c.reset_scene()
    rng = random.Random(seed)
    mb = c.MeshBuilder()
    wear = ("wild", {"dirt": .15, "moss": .12, "stain": .3, "nometal": 1})
    if kind == "stones":
        for i in range(6):
            x = -1.9 + i * .76 + rng.uniform(-.08, .08)
            r = rng.uniform(.34, .44)
            rock(mb, rng, (x, rng.uniform(-.2, .2), -.1), (r, r * rng.uniform(.85, 1.0), .34), WET, sub=2, p=2.3,
                 cuts=3, depth=(.75, .9), amp=.06, taper=.1, planes=[((0, 0, 1), .85)])
        _finish(mb, name, 1024, wear, 700)
    else:
        rock(mb, rng, (0, 0, 0), (1.1, 1.0, 1.0), WET, sub=3, p=2.2, cuts=4, depth=(.75, .92), amp=.07, taper=.15,
             moss=.1)
        rock(mb, rng, (.9, .5, 0), (.55, .5, .5), WET, sub=2, p=2.2, cuts=3, depth=(.78, .92), amp=.06)
        _finish(mb, name, 1024, wear, 800)


def shore_rocks(seed, name):
    """Low, rounded wet stones, footprint 4.5 x 2.5 m, 0.7 m high; collision circle r 1.0 (scatter)."""
    c.reset_scene()
    rng = random.Random(seed)
    mb = c.MeshBuilder()
    for x, y, r, h in ((-1.3, .2, .75, .5), (.1, -.1, .95, .7), (1.35, .3, .6, .42), (-.4, -.85, .5, .35),
                       (.9, -.8, .45, .3), (-1.9, -.5, .35, .26)):
        rock(mb, rng, (x, y, -.08), (r, r * rng.uniform(.8, 1.0), h), WET, sub=2, p=2.3, cuts=4, depth=(.72, .9),
             amp=.06, taper=.12, moss=.08)
    for _ in range(9):
        x, y = rng.uniform(-1.9, 1.9), rng.uniform(-1.1, 1.0)
        r = rng.uniform(.1, .2)
        rock(mb, rng, (x, y, -.03), (r, r * .9, r * .6), WET, sub=1, p=2.2, cuts=2, amp=.05)
    tufts(mb, rng, [(-.6, .8, 0), (1.0, .9, 0), (-1.6, .6, 0)], .8)
    _finish(mb, name, 1024, ("wild", {"dirt": .15, "moss": .1, "stain": .3, "nometal": 1}), 1000)


def rock_snow(kind, seed, name):
    """small: ~1.1 x 0.8 m, 0.5 m high, collision r 0.5. large: ~3.2 x 3 m, 2.4 m high, collision r 1.4."""
    c.reset_scene()
    rng = random.Random(seed)
    mb = c.MeshBuilder()
    if kind == "large":
        s = rock(mb, rng, (0, 0, 0), (1.5, 1.4, 1.5), GREY, sub=3, taper=.2, cuts=8)
        rock(mb, rng, (.9, -.9, 0), (.65, .6, .6), GREY, sub=2, taper=.1, cuts=5)
        rock(mb, rng, (-.5, .3, .7), (.9, .8, .75), GREY, sub=2, taper=.35, cuts=6)
        rock(mb, rng, (-1.2, -.8, 0), (.45, .4, .35), GREY, sub=1, cuts=4)
        snow_cover(mb, s, 0.42, seed=seed)
        _finish(mb, name, 1024, ("wild", {"dirt": .08, "stain": .2, "moss": 0, "nometal": 1}), 1000, kind="snow")
    else:
        s = rock(mb, rng, (0, 0, 0), (.38, .34, .3), GREY, sub=2, taper=.2, cuts=5)
        rock(mb, rng, (.4, .1, 0), (.22, .2, .16), GREY, sub=2, cuts=3)
        rock(mb, rng, (-.2, -.35, 0), (.18, .2, .15), GREY, sub=2, cuts=3)
        snow_cover(mb, s, 0.62, 0.2, seed=seed)
        _finish(mb, name, 512, ("wild", {"dirt": .08, "stain": .2, "moss": 0, "nometal": 1}), 300, kind="snow")


def cliff(kind, seed, name):
    """Rocky-slope kit (V-006): stratified ledges. wall / wall_b: 4 m along X (blocks overhang to ~±2.7), ~2.4 m deep,
    ~5 m tall, front is -Y (worldgen collision box 4 x 1 m); wall leans back with height, wall_b is upright.
    corner: ~3.6 x 3.6 m column, ~4.9 m tall. Dark wet base, lighter lichen / moss / grass on the ledges."""
    c.reset_scene()
    rng = random.Random(seed)
    mb = c.MeshBuilder()
    if kind == "corner":
        for k, (r, h) in enumerate(((1.7, 1.5), (1.5, 1.45), (1.3, 1.35), (1.05, 1.05))):
            rock(mb, rng, (rng.uniform(-.15, .15), rng.uniform(-.15, .15), k * 1.05), (r, r * .95, h * .7), WARM, sub=2,
                 p=4.0, cuts=8, taper=.12, amp=.06, planes=[((0, 0, 1), .95), ((0, 0, -1), .5)], moss=.25 if k == 3 else .05)
        for ang in (0.6, 2.4, 4.2):
            rock(mb, rng, (math.cos(ang) * 1.35, math.sin(ang) * 1.35, 0), (.75, .7, 1.0), WARM, sub=2, p=2.8, cuts=6,
                 taper=.3)
        tufts(mb, rng, [(math.cos(a) * .45, math.sin(a) * .45, 4.15) for a in (0.3, 2.5, 4.4)], .8)
        tufts(mb, rng, [(math.cos(a) * 2.0, math.sin(a) * 2.0, 0) for a in (1.5, 3.4, 5.5)], .8)
        _finish(mb, name, 2048, ("wild", {"dirt": .3, "moss": .12, "stain": .35, "nometal": 1}), 2400)
        return
    rows = ((0.0, 1.4, 5), (1.3, 1.3, 4), (2.5, 1.2, 4), (3.6, 1.05, 3))
    ledges = []
    for z, h, cnt in rows:
        span = 4.6 / cnt
        back = 0.3 * z / 3.6 if kind == "wall" else 0.0
        for i in range(cnt):
            x = -2.3 + span * (i + .5) + rng.uniform(-.15, .15)
            y = rng.uniform(-.05, .3) + back
            hh = h * rng.uniform(0.85, 1.05)
            rock(mb, rng, (x, y, z), (span * .62, rng.uniform(1.05, 1.25), hh * .72), WARM, sub=2, p=4.2, cuts=8,
                 depth=(.65, .9), amp=.07, taper=.1,
                 planes=[((0, 0, 1), .95 + rng.uniform(-.05, .05)), ((0, -1, rng.uniform(-.1, .15)), .78),
                         ((0, 0, -1), .5)], moss=.25 if z > 1 else .0)
            ledges.append((x + rng.uniform(-.3, .3), y, z + hh * 1.0))
    for _ in range(4):
        rock(mb, rng, (rng.uniform(-1.9, 1.9), -1.15 + rng.uniform(-.2, .15), 0), (.42, .38, .3), WET, sub=1, p=2.5, cuts=3)
    tufts(mb, rng, rng.sample(ledges, 5), .8)
    _finish(mb, name, 2048, ("wild", {"dirt": .3, "moss": .12, "stain": .35, "nometal": 1}), 2450)


def waterfall(seed, name):
    """Pivot = water level at the foot of the fall (pool surface at y=0 in Godot, fall rises along +Y, lip toward -Z,
    open front +Z). Footprint ~5.5 (x) x 6.5 (z) m incl. 3 m splash zone, 4.4 m high (lip at 4.4). Collision hint: box
    5 x 2.8 m on the cliff (x +-2.5, z -4.7..-1.9 from the pivot); the splash zone is walkable water. Water mesh:
    material mat_waterfall_water (UV.y = metres of fall, up-facing faces = splash)."""
    c.reset_scene()
    rng = random.Random(seed)
    mb = c.MeshBuilder()
    for sx in (-1, 1):
        rock(mb, rng, (sx * 1.75, .5, 0), (1.05, 1.25, 1.9), WARM, sub=2, p=3.2, cuts=5, depth=(.78, .92), amp=.06)
        rock(mb, rng, (sx * 1.6, .75, 1.9), (.9, 1.0, 1.4), WARM, sub=2, p=3.2, cuts=5, depth=(.78, .92), amp=.06)
        rock(mb, rng, (sx * 1.5, .9, 3.2), (.85, .9, 1.1), WARM, sub=2, p=3.2, cuts=5, depth=(.78, .92), amp=.06, moss=.5)
        rock(mb, rng, (sx * 1.05, -.2, 0), (.6, .55, .7), WET, sub=1, cuts=3, taper=.2)
    flat = dict(sub=2, p=3.0, cuts=0, amp=.03, taper=.2, yaw=0.0)
    rock(mb, rng, (0, 1.5, 0), (1.5, 1.1, 2.8), WARM, sub=2, p=3.3, cuts=4, depth=(.8, .95), amp=.05, taper=.15, yaw=0.0)
    rock(mb, rng, (0, .55, 3.85), (.95, .55, .38), WET, **flat)
    rock(mb, rng, (0, -.35, 1.95), (1.15, .55, .5), WET, **flat)
    rock(mb, rng, (0, -.85, .85), (1.3, .55, .47), WET, **flat)
    rock(mb, rng, (0, .1, 0), (1.1, .6, 1.9), WET, sub=1, p=3.2, cuts=0, amp=.03, taper=.1, yaw=0.0)
    for x, y, r in ((-1.0, -1.7, .35), (1.15, -1.5, .3), (-1.5, -1.0, .4), (.4, -2.6, .22)):
        rock(mb, rng, (x, y, -.1), (r, r * .9, r * .8), WET, sub=1, p=2.4, cuts=2, amp=.05)
    tufts(mb, rng, [(-2.3, -.4, 0), (2.2, -.2, 0), (-1.7, .9, 4.0), (1.8, .8, 4.0)], .8)
    prof = [(1.2, 4.50), (.6, 4.47), (.15, 4.42), (-.15, 4.30), (-.3, 3.8), (-.4, 3.1), (-.45, 2.82), (-.8, 2.8),
            (-.95, 2.5), (-1.02, 1.95), (-1.05, 1.66), (-1.4, 1.64), (-1.52, 1.3), (-1.6, .6), (-1.66, .2), (-2.1, .13),
            (-2.6, .12), (-3.0, .12)]
    widths = [.78, .78, .8, .82, .86, .9, .95, 1.0, 1.04, 1.1, 1.15, 1.25, 1.3, 1.4, 1.5, 1.7, 1.9, 1.9]
    prof = [(y + 1.66, z - .12) for y, z in prof]
    mt._shift(mb, 1.66, -.12)
    _finish(mb, name, 1024, ("wild", {"dirt": .25, "moss": .15, "stain": .4, "nometal": 1}), 2000,
            extra=lambda: mt._water_sheet(prof, widths, f"{name}_water", "mat_waterfall_water", seed))


def waterfall_pool(seed, name):
    """Pivot = water surface (y=0 in Godot; bed 0.3 m below, rim rocks up to ~0.5 m above). Footprint ~5.2 x 5.2 m,
    circular water r 2.2 (material mat_pool_water). Collision hint: ring of rim rocks r 2.2-2.6 only; inside wadeable."""
    c.reset_scene()
    rng = random.Random(seed)
    mb = c.MeshBuilder()
    mb.tube((0, 0, -.05), (0, 0, .06), [(0, 2.35, 2.35), (1, 2.35, 2.35)], 20, B, "#5E5444")
    for i in range(11):
        ang = 6.2832 * i / 11 + rng.uniform(-.15, .15)
        r = rng.uniform(2.25, 2.5)
        s = rng.uniform(.5, .85)
        rock(mb, rng, (math.cos(ang) * r, math.sin(ang) * r, 0), (s, s * .9, rng.uniform(.4, .8)), WET, sub=2, p=2.5,
             cuts=4, depth=(.7, .9), amp=.07, taper=.2, moss=.15)
    for _ in range(7):
        ang = rng.uniform(0, 6.28)
        d = rng.uniform(.4, 1.6)
        rock(mb, rng, (math.cos(ang) * d, math.sin(ang) * d, .0), (.22, .2, .14), WET, sub=1, p=2.3, cuts=2, amp=.05)
    tufts(mb, rng, [(math.cos(a) * 2.7, math.sin(a) * 2.7, .3) for a in (0.4, 1.9, 3.3, 4.6)], .8)
    mt._shift(mb, 0, -.32)
    _finish(mb, name, 1024, ("wild", {"dirt": .2, "moss": .12, "stain": .25, "nometal": 1}), 2000,
            extra=lambda: mt._disc_water(2.2, 0.0, f"{name}_water", "mat_pool_water"))


EMBER = ("wild", {"dirt": .08, "chips": .12, "moss": 0, "nometal": 1})


def rock_volcanic(kind, seed, name):
    """Basalt with glowing fissures (emissive texture). small: ~1.1 x 0.8 m, 0.5 m high, collision r 0.5.
    large: ~3.2 x 3 m, 2.4 m high, collision r 1.2."""
    c.reset_scene()
    rng = random.Random(seed)
    mb = c.MeshBuilder()
    if kind == "small":
        rock(mb, rng, (0, 0, 0), (.38, .34, .3), BASALT, sub=2, p=3.4, taper=.25, cuts=6)
        rock(mb, rng, (.4, .1, 0), (.22, .2, .16), BASALT, sub=1, p=3.4, cuts=4)
        rock(mb, rng, (-.2, -.35, 0), (.18, .2, .15), BASALT, sub=1, p=3.4, cuts=4)
        _finish(mb, name, 512, EMBER, 360, "lite", kind="basalt", emissive=True, k=2.0)
        return
    rock(mb, rng, (0, 0, 0), (1.5, 1.4, 1.5), BASALT, sub=3, p=3.4, taper=.3, cuts=9)
    rock(mb, rng, (.9, -.9, 0), (.65, .6, .6), BASALT, sub=2, p=3.4, taper=.2, cuts=6)
    rock(mb, rng, (-.5, .3, .7), (.9, .8, .75), BASALT, sub=2, p=3.4, taper=.4, cuts=7)
    rock(mb, rng, (-1.2, -.8, 0), (.45, .4, .35), BASALT, sub=1, p=3.4, cuts=4)
    _finish(mb, name, 1024, EMBER, 1000, kind="basalt", emissive=True)


def rock_spire(seed, name):
    """Basalt spire cluster ~2.2 x 2 m, ~5 m high; collision circle r 0.8 at the centre."""
    c.reset_scene()
    rng = random.Random(seed)
    mb = c.MeshBuilder()
    for x, y, r, h, tp in ((0, 0, .6, 3.2, .74), (.7, .45, .42, 2.1, .7), (-.62, .4, .4, 1.6, .66),
                           (.25, -.65, .48, 1.3, .6), (-.8, -.55, .3, .85, .5)):
        rock(mb, rng, (x, y, 0), (r, r * .9, h), BASALT, sub=2, p=3.6, taper=tp, cuts=6, amp=.05)
    _finish(mb, name, 1024, EMBER, 1000, kind="basalt", emissive=True)


def _disc(mb, rng, rad, z, ring_cols, n=28, wob=.18):
    """Flat irregular disc: rings at the given radius fractions with noisy outline; ring_cols [(frac, col)]."""
    ph = [rng.uniform(0, 6.28) for _ in range(3)]
    rings = [(0.0, [((0, 0, z + .005), c.rgba(ring_cols[0][1]))])]
    for k, (f, col) in enumerate(ring_cols[1:], 1):
        pts = []
        for i in range(n):
            a = 6.2832 * i / n
            r = rad * f * (1 + wob * (.6 * math.sin(3 * a + ph[0]) + .3 * math.sin(5 * a + ph[1]) + .2 * math.sin(8 * a + ph[2])))
            pts.append(((r * math.cos(a), r * math.sin(a), z - .02 * f * f), c.rgba(col)))
        rings.append((k / len(ring_cols), pts))
    mb.rings(rings, B)


def lava_crack(variant, seed, name):
    """~3.9 x 3.9 m irregular basalt crust (<= 0.25 m high, walkable, no collision): crusted plates packed tightly over
    a glowing bed that shows only in the fissures; the bed fades to cinder and ash at a ragged edge (no square
    outline)."""
    c.reset_scene()
    rng = random.Random(seed)
    mb = c.MeshBuilder()
    mb.bevel_boxes = False
    _disc(mb, rng, 1.75, .03, [(0, "glow_red"), (.75, "glow_red"), (.88, "#2A1E1A"), (1.0, "#3A3430")])
    _disc(mb, rng, 1.95, .012, [(0, "#2A2624"), (.85, "#2E2A27"), (1.0, "#4A4540")], wob=.22)
    plate = dict(sub=2, p=3.6, taper=.12, cuts=4, depth=(.86, .97), amp=.05, planes=[((0, 0, 1), .62)])
    pts = []
    if variant == 1:
        for i in range(-2, 3):
            for j in range(-2, 3):
                x, y = .62 * i + (.31 if j % 2 else 0) + rng.uniform(-.07, .07), .56 * j + rng.uniform(-.07, .07)
                if x * x + y * y < 1.62 ** 2:
                    pts.append((x, y, .4 + rng.uniform(-.02, .03)))
    else:
        for k in range(26):
            a, d = k * 2.399, 1.62 * math.sqrt((k + .5) / 26)
            pts.append((d * math.cos(a) + rng.uniform(-.05, .05), d * math.sin(a) + rng.uniform(-.05, .05),
                        .37 + rng.uniform(-.02, .04)))
    for x, y, r in pts:
        edge = math.hypot(x, y) / 1.62
        rock(mb, rng, (x, y, .0), (r, r * rng.uniform(.82, .96), .06 + .06 * (1 - edge) + rng.uniform(0, .03)), BASALT,
             **plate)
    for _ in range(14):
        a, d = rng.uniform(0, 6.28), rng.uniform(1.55, 1.95)
        s = rng.uniform(.06, .14)
        rock(mb, rng, (d * math.cos(a), d * math.sin(a), -.01), (s, s * .85, s * .55), BASALT, sub=1, p=2.6, cuts=2)
    _finish(mb, name, 1024, ("wild", {"dirt": .06, "moss": 0, "nometal": 1}), 1400, kind="basalt", emissive=True)


def ash_pile(seed, name):
    """Burnt-out campfire / pyre remains ~2.3 x 2.0 m, ~0.45 m high, walkable, no collision: low slumped mound of
    grey-black ash and charcoal lumps, half-burnt logs lying across it, scattered cinders, embers glowing in the
    hollows (emissive)."""
    c.reset_scene()
    rng = random.Random(seed)
    mb = c.MeshBuilder()
    ash = ("#24211F", "#3E3A37", "#6A655F")
    rock(mb, rng, (0, 0, -.04), (1.05, .9, .24), ash, sub=3, p=1.8, cuts=2, depth=(.85, .97), amp=.16, taper=.4)
    for _ in range(14):
        a, d = rng.uniform(0, 6.28), rng.uniform(.15, 1.0)
        r = rng.uniform(.14, .3)
        rock(mb, rng, (math.cos(a) * d, math.sin(a) * d * .85, .26 * max(0.0, 1 - d) - .03), (r, r * .9, r * .35),
             ash, sub=2, p=1.9, cuts=2, amp=.14, taper=.3)
    for k in range(6):
        a = k * 1.05 + rng.uniform(-.3, .3)
        c0 = Vector((rng.uniform(-.3, .3), rng.uniform(-.25, .25), .22))
        d = Vector((math.cos(a), math.sin(a), 0))
        p0, p1 = c0 - d * rng.uniform(.3, .55), c0 + d * rng.uniform(.4, .75) + Vector((0, 0, rng.uniform(-.12, .02)))
        r = rng.uniform(.06, .09)
        v2.sweep(mb, [p0, p0.lerp(p1, .5), p1], [r * .8, r, r * .9], 7, ["#3A2A20", "#1A1514", "#241C18"])
        v2.sweep(mb, [p1 - d * .01, p1 + d * .02], [r * .75, r * .4], 7, "glow_red")
    for _ in range(18):
        a, d = rng.uniform(0, 6.28), rng.uniform(.3, 1.25)
        rock(mb, rng, (math.cos(a) * d, math.sin(a) * d, .1 * max(0.0, 1.1 - d)), (.07, .055, .04), BASALT, sub=1, cuts=2)
    for _ in range(12):
        a, d = rng.uniform(0, 6.28), rng.uniform(.1, .7)
        z = .2 * max(0.0, 1 - d) + .04
        mb.ellipsoid((math.cos(a) * d, math.sin(a) * d * .85, z), (.06, .05, .025), 6, 3, B,
                     "glow_amber" if rng.random() < .5 else "glow_red")
    _finish(mb, name, 512, ("wild", {"dirt": .05, "moss": 0, "nometal": 1}), 1800, "lite", kind="ash", emissive=True)
