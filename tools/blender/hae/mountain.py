"""Mountain / lake kit: snow rocks, snow pines, waterfall + pool, reeds, lake-shore rocks.
Z up, ground at z=0, footprint centred on the origin. Every builder ends in c.finish_static."""
import math
import random

import bmesh
import bpy

from hae import common as c
from hae import nature as n

B = [(0, "x")]
SNOW = ("#DCE7F2", "#FAFCFF")
SNOW_PINE = ("#2E5A36", "#4A8048", "#F2F7FC")
WATER_UV_SCALE = 1.0


def _smooth(x, e0, e1):
    t = max(0.0, min(1.0, (x - e0) / max(e1 - e0, 1e-6)))
    return t * t * (3 - 2 * t)


def _hash(v, seed):
    s = math.sin(v.co.x * 12.9898 + v.co.y * 78.233 + v.co.z * 37.719 + seed) * 43758.5453
    return s - math.floor(s)


def _shift(mb, dy, dz):
    bmesh.ops.translate(mb.bm, vec=(0, dy, dz), verts=list(mb.bm.verts))


def snow_mask(mb, start, thr=0.62, soft=0.2, seed=0.0, cool=True):
    """Blend vertices created since `start` towards snow where the vertex normal faces up (plus per-vertex noise);
    the remaining rock is cooled slightly."""
    mb.bm.normal_update()
    mb.bm.verts.ensure_lookup_table()
    for v in mb.bm.verts[start:]:
        nz = v.normal.z + (_hash(v, seed) - 0.5) * 0.34
        m = _smooth(nz, thr, thr + soft)
        base = mb.colors[v]
        if cool:
            base = (base[0] * 0.9, base[1] * 0.97, base[2] * 1.08, 1.0)
        mb.colors[v] = n._mix(base, n._mix(SNOW[0], SNOW[1], max(0.0, v.normal.z)), m)


def snow_rock(mb, rng, centre, radii, sub=2, thr=0.5, **kw):
    start = len(mb.bm.verts)
    n.rock_shape(mb, rng, centre, radii, 0.0, sub=sub, **kw)
    snow_mask(mb, start, thr, seed=rng.random() * 10)


def rock_snow(kind, seed, name):
    """small: ~1.1 x 0.8 m, 0.5 m high, no collision. large: ~4 x 3 m, 2.3 m high, collision circle r 1.5 (centre -0.1, 0.0)."""
    c.reset_scene()
    rng = random.Random(seed)
    mb = c.MeshBuilder()
    if kind == "large":
        snow_rock(mb, rng, (0, 0, 0), (1.5, 1.4, 1.5), 3, 0.58, taper=.2, jit=.14)
        snow_rock(mb, rng, (.9, -.9, 0), (.65, .6, .6), 2, 0.6, taper=.1)
        snow_rock(mb, rng, (-.5, .3, .7), (.9, .8, .75), 3, 0.55, taper=.35, jit=.14)
        snow_rock(mb, rng, (-1.2, -.8, 0), (.45, .4, .35), 2, 0.6)
    else:
        snow_rock(mb, rng, (0, 0, 0), (.38, .34, .3), 2, 0.55, taper=.2)
        snow_rock(mb, rng, (.4, .1, 0), (.22, .2, .16), 1, 0.55)
        snow_rock(mb, rng, (-.2, -.35, 0), (.18, .2, .15), 1, 0.55)
    full = kind == "large"
    c.finish_static(mb, name, 1024 if full else 512, 6.0, wear=("wild", {"dirt": .12, "stain": .2, "moss": 0, "nometal": 1}),
                    pbr="full" if full else "lite")


def _snow_cone(mb, rng, z, height, radius, n_sides=12):
    start = len(mb.bm.verts)
    mb.tag = (1.0, rng.random())
    mb.tube((0, 0, z), (0, 0, z + height), [(0, radius, radius), (0.42, radius * 0.66, radius * 0.66), (1, 0, 0)],
            n_sides, B, [(0.22, SNOW_PINE[0]), (0.45, SNOW_PINE[1]), (1.0, SNOW_PINE[2])], 2)
    mb.tag = (0.0, 0.0)
    n._jit(mb, start, rng, 0.06 * radius)
    mb.bm.verts.ensure_lookup_table()
    for v in mb.bm.verts[start:]:
        mb.proxy[v] = ("c", (0.0, 0.0), 0.5)
    n._speckle(mb, start, rng, SNOW_PINE, .3)


def tree_pine_snow(variant, seed, name):
    """Snowy pine, wind-weighted. 01: ~4.2 m wide, 5.7 m high; 02: ~4.4 m wide, 4.2 m high. Collision: circle r 0.4 at the trunk."""
    c.reset_scene()
    rng = random.Random(seed)
    mb = c.MeshBuilder()
    h = rng.uniform(5.4, 6.2) if variant == 1 else rng.uniform(4.0, 4.7)
    tiers = 7 if variant == 1 else 6
    mb.tube((0, 0, -.05), (0, 0, h - .5), [(0, .45, .42), (.1, .36, .34), (1, .1, .1)], 10, B,
            [(0.1, n.BARK[0]), (1, n.BARK[1])], 2)
    n.roots(mb, rng, 0.45, 4, height=.3)
    for i in range(tiers):
        t = i / (tiers - 1)
        wide = 1.55 if variant == 1 else 1.75
        _snow_cone(mb, rng, 0.9 + t * (h - 2.1), 1.5 - t * .35, wide * (1 - t) + .45)
    mb.ellipsoid((0, 0, -.02), (2.1, 2.0, .2), 12, 4, B, [(1.0, SNOW[0])])
    c.finish_static(mb, name, 1024, 5.0, wear=("wild", {"dirt": .08, "nometal": 1}), pbr="lite", wind=(1.6, 0.4))


def _water_sheet(profile, widths, name, mat_name, seed, nu=8):
    """Ribbon following a (y, z) profile; UV.x = 0..1 across, UV.y = metres of arc length from the top.
    Faces point to -Y / up. One smooth object with its own transparent material."""
    rng = random.Random(seed)
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.verify()
    rows = []
    s = 0.0
    for i, ((y, z), w) in enumerate(zip(profile, widths)):
        if i:
            s += math.hypot(y - profile[i - 1][0], z - profile[i - 1][1])
        wob = rng.uniform(-.06, .06)
        rows.append(([bm.verts.new((-w + 2 * w * k / nu + (wob if k in (0, nu) else 0.0), y, z))
                      for k in range(nu + 1)], s))
    for i in range(len(rows) - 1):
        (ra, sa), (rb, sb) = rows[i], rows[i + 1]
        (y0, z0), (y1, z1) = profile[i], profile[i + 1]
        exp = (z1 - z0, -(y1 - y0))
        for k in range(nu):
            f = bm.faces.new((ra[k], ra[k + 1], rb[k + 1], rb[k]))
            f.normal_update()
            if f.normal.y * exp[0] + f.normal.z * exp[1] < 0:
                f.normal_flip()
            f.smooth = True
            for lp in f.loops:
                kk = [ra[k], ra[k + 1], rb[k + 1], rb[k]].index(lp.vert)
                lp[uvl].uv = ((k + (kk in (1, 2))) / nu, sa if kk < 2 else sb)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    mat = bpy.data.materials.new(mat_name)
    mat.use_nodes = True
    b = mat.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = c.rgba("#8FC3D8")
    b.inputs["Roughness"].default_value = 0.1
    b.inputs["Alpha"].default_value = 0.7
    mat.use_backface_culling = False
    try:
        mat.surface_render_method = "BLENDED"
    except (AttributeError, TypeError):
        mat.blend_method = "BLEND"
    obj.data.materials.append(mat)
    return obj


def _disc_water(radius, z, name, mat_name, seg=24):
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.verify()
    ring = [bm.verts.new((math.cos(6.2832 * i / seg) * radius, math.sin(6.2832 * i / seg) * radius, z)) for i in range(seg)]
    ctr = bm.verts.new((0, 0, z))
    for i in range(seg):
        f = bm.faces.new((ctr, ring[i], ring[(i + 1) % seg]))
        f.normal_update()
        if f.normal.z < 0:
            f.normal_flip()
        for lp in f.loops:
            lp[uvl].uv = (lp.vert.co.x / (2 * radius) + .5, lp.vert.co.y / (2 * radius) + .5)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    mat = bpy.data.materials.new(mat_name)
    mat.use_nodes = True
    mat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = c.rgba("#3C7C8C")
    obj.data.materials.append(mat)
    return obj


def waterfall(seed, name):
    """Pivot = water level at the foot of the fall (pool surface at y=0 in Godot, fall rises along +Y, lip toward -Z, open
    front +Z). Footprint ~5.5 (x) x 6.5 (z) m incl. 3 m splash zone, 4.4 m high (lip at 4.4). Collision hint: box 5 x 2.8 m
    on the cliff (x +-2.5, z -4.7..-1.9 from the pivot); the splash zone is walkable water. Water mesh: material
    mat_waterfall_water (UV.y = metres of fall, up-facing faces = splash)."""
    c.reset_scene()
    rng = random.Random(seed)
    mb = c.MeshBuilder()
    rs = n.rock_shape
    for sx in (-1, 1):
        rs(mb, rng, (sx * 1.75, .5, 0), (1.05, 1.25, 1.9), .0, p=3.3, sub=2, taper=.2, jit=.1)
        rs(mb, rng, (sx * 1.6, .75, 1.9), (.9, 1.0, 1.4), .0, p=3.3, sub=2, taper=.25, jit=.1)
        rs(mb, rng, (sx * 1.5, .9, 3.2), (.85, .9, 1.1), .1, p=3.3, sub=2, taper=.3, jit=.1)
        rs(mb, rng, (sx * 1.05, -.2, 0), (.6, .55, .7), .0, sub=1, taper=.2)
    rs(mb, rng, (0, 1.5, 0), (1.5, 1.1, 2.8), .0, p=3.3, sub=2, taper=.15, jit=.08)
    rs(mb, rng, (0, .55, 3.85), (.95, .55, .38), .0, p=3.0, sub=2, taper=.2, jit=.05)
    rs(mb, rng, (0, -.35, 1.95), (1.15, .55, .5), .0, p=3.0, sub=2, taper=.2, jit=.05)
    rs(mb, rng, (0, -.85, .85), (1.3, .55, .47), .0, p=3.0, sub=2, taper=.2, jit=.05)
    rs(mb, rng, (0, .1, 0), (1.1, .6, 1.9), .0, p=3.2, sub=1, taper=.1, jit=.06)
    for x, y, r in ((-1.0, -1.7, .35), (1.15, -1.5, .3), (-1.5, -1.0, .4), (.4, -2.6, .22)):
        rs(mb, rng, (x, y, -.1), (r, r * .9, r * .8), .0, sub=1, taper=.2)
    n.tufts(mb, rng, 1.9, 4, .8)
    prof = [(1.2, 4.50), (.6, 4.47), (.15, 4.42), (-.15, 4.30), (-.3, 3.8), (-.4, 3.1), (-.45, 2.82), (-.8, 2.8),
            (-.95, 2.5), (-1.02, 1.95), (-1.05, 1.66), (-1.4, 1.64), (-1.52, 1.3), (-1.6, .6), (-1.66, .2), (-2.1, .13),
            (-2.6, .12), (-3.0, .12)]
    widths = [.78, .78, .8, .82, .86, .9, .95, 1.0, 1.04, 1.1, 1.15, 1.25, 1.3, 1.4, 1.5, 1.7, 1.9, 1.9]
    prof = [(y + 1.66, z - .12) for y, z in prof]
    _shift(mb, 1.66, -.12)
    c.finish_static(mb, name, 1024, 6.0, wear=("wild", {"dirt": .25, "moss": .3, "stain": .35, "nometal": 1}), pbr="full",
                    extra=lambda: _water_sheet(prof, widths, f"{name}_water", "mat_waterfall_water", seed))


def waterfall_pool(seed, name):
    """Pivot = water surface (y=0 in Godot; bed 0.3 m below, rim rocks up to ~0.5 m above). Footprint ~5.2 x 5.2 m, circular
    water r 2.2 (material mat_pool_water). Collision hint: ring of rim rocks r 2.2-2.6 only; the inside is wadeable."""
    c.reset_scene()
    rng = random.Random(seed)
    mb = c.MeshBuilder()
    mb.tube((0, 0, -.05), (0, 0, .06), [(0, 2.35, 2.35), (1, 2.35, 2.35)], 20, B, "#7A6D55")
    for i in range(11):
        ang = 6.2832 * i / 11 + rng.uniform(-.15, .15)
        r = rng.uniform(2.25, 2.5)
        s = rng.uniform(.5, .85)
        n.rock_shape(mb, rng, (math.cos(ang) * r, math.sin(ang) * r, 0), (s, s * .9, rng.uniform(.4, .8)), .2, p=2.8, sub=2,
                     taper=.2, jit=.1)
    for _ in range(7):
        ang = rng.uniform(0, 6.28)
        d = rng.uniform(.4, 1.6)
        n.rock_shape(mb, rng, (math.cos(ang) * d, math.sin(ang) * d, .0), (.22, .2, .14), .0, p=2.6, sub=1)
    n.tufts(mb, rng, 2.6, 4, .8)
    _shift(mb, 0, -.32)
    c.finish_static(mb, name, 1024, 6.0, wear=("wild", {"dirt": .2, "moss": .3, "stain": .2, "nometal": 1}), pbr="full",
                    extra=lambda: _disc_water(2.2, 0.0, f"{name}_water", "mat_pool_water"))


def reeds(variant, seed, name):
    """Reed / cattail clump ~1.4 x 1.4 m, 1.0-1.8 m tall, no collision, wind-weighted along each blade (R sway, G phase, B = 1)."""
    c.reset_scene()
    rng = random.Random(seed)
    mb = c.MeshBuilder()
    pal = ("#3F6B2C", "#9DB848") if variant == 1 else ("#5E7A34", "#CDBE62")
    count = 16 if variant == 1 else 20
    for i in range(count):
        ang = rng.uniform(0, 6.28)
        d = rng.uniform(0, .5)
        ox, oy = math.cos(ang) * d, math.sin(ang) * d
        h = rng.uniform(1.1, 1.7) if variant == 1 else rng.uniform(.8, 1.5)
        w = rng.uniform(.04, .06)
        la = rng.uniform(0, 6.28)
        lean = rng.uniform(.1, .3 if variant == 1 else .5) * h
        ca, sa = math.cos(la), math.sin(la)
        sx, sy = -sa, ca
        mb.tag = (1.0, rng.random())
        rings = []
        m = 4
        for k in range(m + 1):
            t = k / m
            px, py, z = ox + ca * lean * t * t, oy + sa * lean * t * t, h * t * (1 - .12 * t)
            col = n._mix(pal[0], pal[1], t)
            if k == m:
                rings.append((t, [((px, py, z), col)]))
            else:
                ww = w * (1 - .8 * t)
                rings.append((t, [((px + sx * ww, py + sy * ww, z), col), ((px + ca * .015, py + sa * .015, z + .005), col),
                                  ((px - sx * ww, py - sy * ww, z), col)]))
        mb.rings(rings, B)
        if variant == 1 and i < 5:
            top = (ox + ca * lean * .8, oy + sa * lean * .8, h * .88)
            mb.tube(top, (top[0], top[1], top[2] + .3), [(0, .035, .035), (.5, .045, .045), (1, .015, .015)], 7, B,
                    [(.15, "#5A4A2A"), (1.0, "#4B2E1C")])
    mb.tag = (0.0, 0.0)
    n.tufts(mb, rng, .5, 3, .6)
    c.finish_static(mb, name, 512, 6.0, wear="none", pbr="lite", wind=(1.4, 0.0))


def shore_rocks(seed, name):
    """Low, rounded wet stones, footprint 4.5 x 2.5 m, 0.7 m high; collision hint: box 3.6 x 1.6 m at the centre (or none)."""
    c.reset_scene()
    rng = random.Random(seed)
    mb = c.MeshBuilder()
    for x, y, r, h in ((-1.3, .2, .75, .5), (.1, -.1, .95, .7), (1.35, .3, .6, .42), (-.4, -.85, .5, .35), (.9, -.8, .45, .3),
                       (-1.9, -.5, .35, .26)):
        n.rock_shape(mb, rng, (x, y, -.08), (r, r * rng.uniform(.8, 1.0), h), .0, p=2.5, sub=2, taper=.12, jit=.08)
    for _ in range(9):
        x, y = rng.uniform(-1.9, 1.9), rng.uniform(-1.1, 1.0)
        r = rng.uniform(.1, .2)
        n.rock_shape(mb, rng, (x, y, -.03), (r, r * .9, r * .6), .0, p=2.4, sub=1)
    n.tufts(mb, rng, 1.2, 3, .7)
    c.finish_static(mb, name, 1024, 6.0, wear=("wild", {"dirt": .15, "moss": .3, "stain": .25, "nometal": 1}), pbr="full")
