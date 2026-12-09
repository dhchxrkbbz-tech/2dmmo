"""Dungeon / raid / arena / zone kit (ART-011, upgraded): themed masonry walls, fluted pillars and set pieces.

Axes (Blender): X = Godot X, Y = Godot Z (depth), Z up. Footprints match the region collision at scale 1:
wall tile 4.0 x depth (crypt/bastion/sanctum 2.0, arena 1.0; the client repeats it along the collision box),
pillar footprint radius <= radius*0.98, brazier radius .4/.45 (night light at 1.1 m), bastion_gate circle r .3,
bastion_water / crypt_sarcophagus box 2 x 4, ember_gate pylons at x = +-2.7, ember_obelisk radius .8.
Masonry is built from irregular bevelled blocks (rb); glow_* palette colours become the emissive map (finish).
"""
import math
import random

import bmesh
from mathutils import Vector

from hae import common as c
from hae import weapon_models as wm

B = [(0, "x")]

THEMES = {
    "crypt": dict(stone=["#7C8478", "#6E776C", "#889084", "#5F685E"], cap="#6A7266", moss="#52683A", dark="#2E352F",
                  accent="#D8CDB0", wear="ruin", wear_o={"moss": .75}),
    "bastion": dict(stone=["#6C7A8C", "#5E6C7E", "#7A8898", "#505E70"], cap="#62707F", moss="#3E6A5A", dark="#1F2C3A",
                    accent="#B8B4A2", wear="ruin", wear_o={"moss": .55, "stain": .7}),
    "sanctum": dict(stone=["#4A4442", "#3C3836", "#58504C", "#2E2A2A"], cap="#48403C", moss="#6A5A50", dark="#141010",
                    accent="glow_red", wear="ruin", wear_o={"moss": 0.0, "stain": .6}),
    "arena": dict(stone=["#B8A47E", "#A8946E", "#C6B48E", "#9A8660"], cap="#A89468", moss="#8A9A50", dark="#5A4A30",
                  accent="#A6402F", wear="city", wear_o={}),
    "ember": dict(stone=["#26232C", "#1E1B24", "#302C38", "#18161E"], cap="#2E2A38", moss="#4A3A34", dark="#0C0A10",
                  accent="glow_amber", wear="ruin", wear_o={"moss": 0.0}),
}
IRON, IRON_D, RUST, GOLD, BRASS = "#454B57", "#2E333D", "#6B4A32", "#D9A441", "#BF9441"
RED_CLOTH, RED_D = "#A6402F", "#7E2F23"


def start(seed):
    c.reset_scene()
    mb = c.MeshBuilder()
    mb.bevel_boxes = False
    return mb, random.Random(seed)


def finish(mb, name, th, size=1024, noise=10.0, pbr="full", emissive=False):
    wear = (th["wear"], th["wear_o"]) if th["wear_o"] else th["wear"]
    c.finish_static(mb, name, size, noise, wear=wear, edge_wear=0.22, pbr=pbr, emissive=emissive)


def tube(mb, p0, p1, prof, n, color, subdiv=1):
    mb.tube(p0, p1, prof, n, B, color, subdiv)


def ell(mb, ctr, r, n, rings, col):
    mb.ellipsoid(ctr, r, n, rings, B, col)


def _shade(col, f):
    r, g, b, _ = c.rgba(col)
    return (min(r * f, 1.0), min(g * f, 1.0), min(b * f, 1.0), 1.0)


def rb(mb, rng, ctr, size, col, bw=.03, jit=.01, taper=0.0, yaw=0.0, roll=0.0, var=.12):
    """Irregular bevelled stone block. yaw turns about Z, roll about Y (arch voussoirs); colour varies per block."""
    cx, cy, cz = ctr
    sx, sy, sz = (a / 2 for a in size)
    rgba = _shade(col, 1 + rng.uniform(-var, var))
    cy_, sy_ = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    cr, sr = math.cos(math.radians(roll)), math.sin(math.radians(roll))
    verts = []
    for zk in (-1, 1):
        t = taper if zk > 0 else 0.0
        for xk, yk in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            x = xk * (sx - t) + rng.uniform(-jit, jit)
            y = yk * (sy - t) + rng.uniform(-jit, jit)
            z = zk * sz + rng.uniform(-jit, jit) * .5
            x, z = x * cr + z * sr, -x * sr + z * cr
            v = mb.bm.verts.new((cx + x * cy_ - y * sy_, cy + x * sy_ + y * cy_, cz + z))
            mb.colors[v] = rgba
            mb.wtag[v] = mb.tag
            verts.append(v)
    new = mb.bm.faces.new
    faces = [new(verts[0:4]), new(verts[4:8][::-1])]
    for i in range(4):
        j = (i + 1) % 4
        faces.append(new((verts[i], verts[j], verts[4 + j], verts[4 + i])))
    w = min(bw, min(size) * .3)
    if w > .004:
        res = bmesh.ops.bevel(mb.bm, geom=list({e for f in faces for e in f.edges}), offset=w, segments=1,
                              profile=.5, affect="EDGES")
        for v in res["verts"]:
            mb.colors[v] = rgba


def bar(mb, p0, p1, w, col):
    wm.bar(mb, p0, p1, w, col)


def glyph(mb, o, ex, ey, i, h, col, w=.012):
    wm.rune(mb, o, ex, ey, i, h, h * .55, w, col)


def flame(mb, x, y, z, s=1.0, hot=True):
    """Tapered glowing flame, outer red + inner amber tongues."""
    for k, (r, h, col) in enumerate(((.12, .6, "glow_red" if hot else "glow_amber"), (.08, .5, "glow_amber"),
                                      (.05, .7, "glow_amber"))):
        r, h = r * s, h * s
        off = (0, 0) if k == 0 else (.04 * s * (1 if k == 1 else -1), .02 * s)
        tube(mb, (x + off[0], y + off[1], z), (x + off[0] * 1.8, y + off[1], z + h),
             [(0, r * .75, r * .75), (.25, r, r), (.55, r * .72, r * .72), (.82, r * .3, r * .3), (1, 0, 0)], 7, col)


def fluted(mb, z0, z1, r0, r1, flutes, depth, cols, rings=6, pts=4):
    """Fluted column shaft between z0 and z1; cols = colour stops (upto_t, hex) along the height."""
    n = flutes * pts
    out = []
    for k in range(rings + 1):
        t = k / rings
        z = z0 + (z1 - z0) * t
        r = r0 + (r1 - r0) * t + .02 * math.sin(math.pi * t)
        col = c.rgba(mb._pick(cols, t))
        ring = []
        for i in range(n):
            a = 2 * math.pi * i / n
            rr = r * (1 - depth * (1 + math.cos(flutes * a)) / 2)
            ring.append(((rr * math.cos(a), rr * math.sin(a), z), col))
        out.append((t, ring))
    mb.rings(out, B)


def vine(mb, rng, th, x, y, z_top, length, side, leaves=6):
    """Hanging ivy: stem plus leaf patches on the face at y."""
    path = [(x + .05 * math.sin(i * 1.7), y + side * .03, z_top - length * i / 5) for i in range(6)]
    wm.sweep(mb, path, [(.011, .011)] * 6, 5, th["moss"], side=(1, 0, 0))
    for i in range(leaves):
        t = rng.uniform(.1, 1.0)
        ell(mb, (x + .05 * math.sin(t * 5 * 1.7) + rng.uniform(-.07, .07), y + side * .035, z_top - length * t),
            (.07, .02, .045), 6, 3, rng.choice((th["moss"], "#4A6A2E", "#6E8A44")))


def crack(mb, rng, x, y, z, side, n, col, w=.012, ln=.2):
    px, pz = x, z
    for _ in range(n):
        nx, nz = px + rng.uniform(-.12, .12), pz - ln * rng.uniform(.6, 1.2)
        bar(mb, (px, y + side * .004, pz), (nx, y + side * .004, nz), w, col)
        px, pz = nx, nz


def wall_row(mb, rng, th, L, depth, z0, h, cols=None, jit=.012):
    x = -L / 2
    while x < L / 2 - .02:
        w = rng.uniform(.9, 1.5)
        if L / 2 - (x + w) < .55:
            w = L / 2 - x
        rb(mb, rng, (x + w / 2, rng.uniform(-.015, .015), z0 + h / 2),
           (w - .025, depth - .07 + rng.uniform(0, .05), h - .025), rng.choice(cols or th["stone"]), bw=.03, jit=jit)
        x += w


def wall(theme, depth, length=4.0, height=3.2, crenel=False, seed=1):
    th = THEMES[theme]
    mb, rng = start(seed)
    L2 = length / 2
    face = depth / 2 + .035
    mb.box((0, 0, height / 2), (length - .03, depth - .2, height - .1), th["dark"])
    base_h = .32
    for x0, x1 in ((-L2, 0.0), (0.0, L2)):
        rb(mb, rng, ((x0 + x1) / 2, 0, base_h / 2), (L2 - .02, depth + .06, base_h), th["stone"][3], bw=.04, jit=.006)
    z, top = base_h, height - .3
    while z < top - .05:
        h = rng.uniform(.42, .56)
        if top - (z + h) < .4:
            h = top - z
        wall_row(mb, rng, th, length, depth, z, h)
        z += h
    x = -L2
    while x < L2 - .02:
        w = rng.uniform(.9, 1.3)
        if L2 - (x + w) < .6:
            w = L2 - x
        broken = theme in ("crypt", "sanctum") and rng.random() < .3 and x > -L2 + .01 and x + w < L2 - .01
        hh = .3 if not broken else rng.uniform(.12, .2)
        rb(mb, rng, (x + w / 2, 0, height - .3 + hh / 2), (w - .02, depth + .1, hh), th["cap"], bw=.035, jit=.008)
        if broken:
            for _ in range(2):
                rb(mb, rng, (x + rng.uniform(.2, w - .2), rng.choice((-1, 1)) * (depth / 2 + .18), .1),
                   (rng.uniform(.18, .32), .2, .18), th["stone"][1], bw=.03, jit=.02, yaw=rng.uniform(0, 90))
        x += w
    if crenel:
        for i in range(int(length)):
            if i % 2 == 0:
                rb(mb, rng, (-L2 + .5 + i, 0, height + .3), (.8, depth * .75, .6), rng.choice(th["stone"]), bw=.035)
                rb(mb, rng, (-L2 + .5 + i, 0, height + .62), (.9, depth * .85, .08), th["cap"], bw=.02)
    if theme == "crypt":
        for _ in range(9):
            side = rng.choice((-1, 1))
            ell(mb, (rng.uniform(-L2 + .3, L2 - .3), side * (depth / 2 + .02), rng.uniform(.35, 1.6)),
                (rng.uniform(.14, .3), .045, rng.uniform(.07, .16)), 8, 3, rng.choice((th["moss"], "#46602C", "#54703A")))
        for side in (-1, 1):
            vine(mb, rng, th, rng.uniform(-1.4, -.4), side * depth / 2, height - .1, rng.uniform(1.4, 2.2), side)
            vine(mb, rng, th, rng.uniform(.5, 1.4), side * depth / 2, height - .1, rng.uniform(.9, 1.6), side, 4)
            crack(mb, rng, rng.uniform(-1.5, 1.5), side * depth / 2, height - .9, side, 4, th["dark"])
        for _ in range(3):
            x = rng.uniform(-L2 + .3, L2 - .3)
            y = rng.choice((-1, 1)) * (depth / 2 + .12)
            tube(mb, (x - .14, y, .06), (x + .14, y + rng.uniform(-.05, .05), .09),
                 [(0, .03, .03), (.5, .022, .022), (1, .03, .03)], 6, th["accent"])
        ell(mb, (-L2 + .7, -(depth / 2 + .15), .15), (.1, .09, .1), 8, 4, th["accent"])
    elif theme == "bastion":
        for side in (-1, 1):
            x = -L2
            while x < L2 - .1:
                w = rng.uniform(.8, 1.4)
                w = min(w, L2 - x)
                rb(mb, rng, (x + w / 2, side * (depth / 2 + .02), .3 + rng.uniform(.25, .5) / 2 + .1),
                   (w, .03, rng.uniform(.5, 1.0)), "#2E5A58", bw=.012, jit=.02, var=.15)
                x += w
            for zb in (1.75, 2.45):
                mb.box((0, side * face, zb), (length - .06, .045, .13), IRON)
                for k in range(5):
                    ell(mb, (-L2 + .4 + k * .8, side * (face + .02), zb), (.028, .02, .028), 6, 3, IRON_D)
            for _ in range(5):
                x = rng.uniform(-L2 + .5, L2 - .5)
                wm.sweep(mb, [(x + .04 * math.sin(i * 2), side * (face + .01), height - .35 - .3 * i) for i in range(6)],
                         [(.035, .006)] * 6, 5, rng.choice(("#2E5A3A", "#3E6A44")), side=(1, 0, 0))
        for _ in range(8):
            side = rng.choice((-1, 1))
            ell(mb, (rng.uniform(-L2 + .1, L2 - .1), side * (face + .01), rng.uniform(.25, 1.3)),
                (rng.uniform(.05, .09), .04, .04), 6, 3, th["accent"])
        for _ in range(2):
            x = rng.uniform(-L2 + .5, L2 - .5)
            for k in range(3):
                tube(mb, (x + k * .07, -(depth / 2 + .1), .08), (x + k * .07 + rng.uniform(-.05, .05), -(depth / 2 + .1), .3 + k * .06),
                     [(0, .03, .03), (1, .012, .012)], 5, rng.choice(("#C86A5A", "#D88A74")))
    elif theme == "sanctum":
        for side in (-1, 1):
            mb.box((0, side * face, height - .42), (length - .04, .03, .06), GOLD)
            mb.box((0, side * face, .62), (length - .04, .03, .05), GOLD)
            for k in range(6):
                glyph(mb, (-L2 + .35 + k * .66, side * (face + .004), height * .55), (side * 1.0, 0, 0), (0, 0, 1), k, .22,
                      "glow_red")
            for i in range(4):
                crack(mb, rng, -L2 + .5 + i * 1.0 + rng.uniform(-.2, .2), side * depth / 2, rng.uniform(1.6, 2.4), side,
                      5, "glow_red", .014, .24)
    elif theme == "arena":
        for side in (-1, 1):
            mb.box((0, side * (depth / 2 + .035), height - .34), (length - .04, .04, .07), GOLD)
            mb.box((0, side * (depth / 2 + .035), .75), (length - .04, .04, .05), th["dark"])
            mb.box((0, side * (depth / 2 + .03), height - .62), (1.0, .02, .08), "#C9A24A")
            mb.box((0, side * (depth / 2 + .05), height - 1.45), (.78, .025, 1.5), RED_CLOTH)
            for k in range(7):
                mb.box((-.33 + k * .11, side * (depth / 2 + .052), height - 2.26), (.05, .02, .16), RED_D)
            tube(mb, (-.5, side * (depth / 2 + .06), height - .7), (.5, side * (depth / 2 + .06), height - .7),
                 [(0, .025, .025), (1, .025, .025)], 6, "#C9A24A")
            ell(mb, (0, side * (depth / 2 + .08), height - 1.35), (.15, .02, .15), 10, 4, "#C9A24A")
            ell(mb, (0, side * (depth / 2 + .1), height - 1.35), (.06, .015, .06), 8, 3, RED_CLOTH)
    return mb, th


def pillar(theme, radius, height, seed=2, banner=False):
    th = THEMES[theme]
    mb, rng = start(seed)
    r = radius * .98
    sh = r * .74
    tube(mb, (0, 0, 0), (0, 0, .28), [(0, r, r), (.7, r * .97, r * .97), (1, r * .88, r * .88)], 8, th["dark"])
    tube(mb, (0, 0, .28), (0, 0, .5), [(0, r * .86, r * .86), (.5, r * .88, r * .88), (1, r * .8, r * .8)], 12,
         th["stone"][3], 2)
    top = height - .62
    fluted(mb, .5, top, sh * 1.04, sh * .94, 10, .1,
           [(.35, th["stone"][0]), (.7, th["stone"][1]), (1, th["stone"][2])], 6)
    for z in (.5 + (top - .5) * .33, .5 + (top - .5) * .66):
        tube(mb, (0, 0, z), (0, 0, z + .09), [(0, sh * 1.08, sh * 1.08), (.5, sh * 1.15, sh * 1.15), (1, sh * 1.08, sh * 1.08)],
             20, th["stone"][3], 1)
    tube(mb, (0, 0, top), (0, 0, top + .1), [(0, sh * .98, sh * .98), (.5, sh * 1.1, sh * 1.1), (1, sh * 1.02, sh * 1.02)],
         16, th["cap"])
    tube(mb, (0, 0, top + .1), (0, 0, height - .16), [(0, sh * 1.0, sh * 1.0), (.5, r * .92, r * .92), (1, r * 1.04, r * 1.04)],
         16, th["cap"], 2)
    brk = theme == "crypt"
    rb(mb, rng, (0, 0, height - .08), (r * 2.0, r * 2.0, .16), th["stone"][3], bw=.04, jit=.008, yaw=rng.uniform(-6, 6))
    if brk:
        rb(mb, rng, (r * .7, r * .7, height - .08), (r * .75, r * .75, .17), th["moss"], bw=.04, jit=.02)
    if theme == "crypt":
        for a in (30, 140, 250):
            ell(mb, (r * .72 * math.cos(math.radians(a)), r * .72 * math.sin(math.radians(a)), rng.uniform(.5, 1.3)),
                (.22, .2, .3), 8, 4, th["moss"])
        for k in range(3):
            a = 2.4 * k + .6
            path = [(sh * 1.02 * math.cos(a + .08 * i), sh * 1.02 * math.sin(a + .08 * i), top - .1 - .35 * i)
                    for i in range(5)]
            wm.sweep(mb, path, [(.012, .012)] * 5, 5, th["moss"])
            for i in range(1, 5):
                p = path[i]
                ell(mb, (p[0] * 1.02, p[1] * 1.02, p[2]), (.06, .06, .04), 6, 3, rng.choice((th["moss"], "#4A6A2E")))
        for _ in range(4):
            a = rng.uniform(0, 6.28)
            rb(mb, rng, (r * 1.05 * math.cos(a), r * 1.05 * math.sin(a), .1), (.2, .18, .16), th["stone"][1], bw=.03,
               jit=.02, yaw=math.degrees(a))
        ell(mb, (0, -sh * 1.04, 1.7), (.1, .06, .12), 8, 4, th["accent"])
    elif theme == "bastion":
        for z in (.9, 1.6):
            tube(mb, (0, 0, z), (0, 0, z + .14), [(0, sh * 1.14, sh * 1.14), (1, sh * 1.14, sh * 1.14)], 20, IRON)
            for k in range(8):
                a = k * math.pi / 4
                ell(mb, (sh * 1.16 * math.cos(a), sh * 1.16 * math.sin(a), z + .07), (.03, .03, .03), 6, 3, IRON_D)
        tube(mb, (0, 0, .5), (0, 0, 1.0), [(0, sh * 1.13, sh * 1.045), (1, sh * 1.0, sh * 1.0)], 14, "#2E5A58")
        for _ in range(14):
            a = rng.uniform(0, 6.28)
            ell(mb, (sh * 1.0 * math.cos(a), sh * 1.0 * math.sin(a), rng.uniform(.5, 1.9)), (.07, .06, .05), 6, 3,
                th["accent"])
        for k in range(3):
            a = 2.1 * k + .3
            wm.sweep(mb, [(sh * 1.05 * math.cos(a), sh * 1.05 * math.sin(a), top - .2 - .4 * i) for i in range(5)],
                     [(.04, .007)] * 5, 5, "#2E5A3A", side=(-math.sin(a), math.cos(a), 0))
    elif theme == "sanctum":
        for z in (1.15, 2.3):
            tube(mb, (0, 0, z), (0, 0, z + .08), [(0, sh * 1.12, sh * 1.12), (1, sh * 1.12, sh * 1.12)], 20, "glow_red")
        tube(mb, (0, 0, top - .02), (0, 0, top + .12), [(0, sh * 1.14, sh * 1.14), (1, sh * 1.14, sh * 1.14)], 20, GOLD)
        for k in range(4):
            a = k * math.pi / 2 + math.pi / 8
            for j in range(4):
                z = 1.5 + j * .17 + (.5 if j > 1 else 0)
                glyph(mb, (sh * 1.0 * math.cos(a), sh * 1.0 * math.sin(a), z), (-math.sin(a), math.cos(a), 0), (0, 0, 1),
                      k + j, .2, "glow_red", .011)
    elif theme == "arena":
        for z in (height - .75, .8):
            tube(mb, (0, 0, z), (0, 0, z + .13), [(0, sh * 1.14, sh * 1.14), (1, sh * 1.14, sh * 1.14)], 20, "#C9A24A")
        tube(mb, (0, 0, .28), (0, 0, .36), [(0, r * .9, r * .9), (1, r * .9, r * .9)], 12, "#C9A24A")
    if banner:
        mb.box((0, -sh * 1.12, height - 1.5), (.7, .04, 1.9), RED_CLOTH)
        for k in range(6):
            mb.box((-.27 + k * .108, -sh * 1.12, height - 2.5), (.05, .035, .16), RED_D)
        tube(mb, (-.4, -sh * 1.12, height - .55), (.4, -sh * 1.12, height - .55), [(0, .03, .03), (1, .03, .03)], 6, "#C9A24A")
        ell(mb, (0, -sh * 1.15, height - 1.5), (.15, .02, .15), 10, 4, "#C9A24A")
    return mb, th


def _bowl_r(prof, t, r):
    for (a, ra), (b, rb_) in zip(prof, prof[1:]):
        if a <= t <= b:
            return ra + (rb_ - ra) * (t - a) / (b - a)
    return prof[-1][1]


def skull(mb, a, r, z, bone, s=1.0):
    """Small skull on a bowl wall at angle a (facing outward): cranium, cheekbones, dark eye sockets and nose,
    upper teeth row and a lower jaw."""
    o, d = Vector((math.cos(a), math.sin(a), 0)), Vector((-math.sin(a), math.cos(a), 0))
    p = Vector((r * math.cos(a), r * math.sin(a), z))
    ell(mb, p + o * .02 * s + Vector((0, 0, .012 * s)), (.058 * s, .058 * s, .056 * s), 10, 6, bone)
    ell(mb, p + o * .052 * s - Vector((0, 0, .02 * s)), (.04 * s, .04 * s, .03 * s), 8, 4, bone)
    for sd in (-1, 1):
        ell(mb, p + o * .07 * s + d * sd * .022 * s + Vector((0, 0, .008 * s)), (.017 * s, .017 * s, .016 * s), 6, 4,
            "#1A1612")
        ell(mb, p + o * .062 * s + d * sd * .04 * s - Vector((0, 0, .01 * s)), (.014 * s, .014 * s, .012 * s), 5, 3, bone)
    ell(mb, p + o * .084 * s - Vector((0, 0, .014 * s)), (.008 * s, .008 * s, .011 * s), 5, 3, "#1A1612")
    for t in range(4):
        q = p + o * .08 * s + d * (t - 1.5) * .011 * s - Vector((0, 0, .034 * s))
        mb.box(tuple(q), (.008 * s, .009 * s, .012 * s), "#E6DCC2")
    ell(mb, p + o * .05 * s - Vector((0, 0, .052 * s)), (.03 * s, .036 * s, .012 * s), 6, 3, bone)


def brazier(theme, radius, seed=3, tall=1.1):
    th = THEMES[theme]
    mb, rng = start(seed)
    r = radius
    ember = theme == "ember"
    rb(mb, rng, (0, 0, .07), (r * 1.8, r * 1.8, .14), th["dark"] if not ember else th["stone"][3], bw=.03, jit=.008)
    tube(mb, (0, 0, .14), (0, 0, .3), [(0, r * .7, r * .7), (.5, r * .78, r * .78), (1, r * .5, r * .5)], 8, th["stone"][1], 2)
    stem = [(0, r * .28), (.2, r * .22), (.4, r * .34), (.55, r * .2), (.8, r * .26), (1, r * .4)]
    tube(mb, (0, 0, .3), (0, 0, tall - .38), [(t, rr, rr) for t, rr in stem], 10, [(.5, th["stone"][1]), (1, th["stone"][0])], 2)
    bowl = [(0, r * .26), (.15, r * .55), (.45, r * .86), (.78, r * .98), (1, r * 1.0)]
    tube(mb, (0, 0, tall - .38), (0, 0, tall - .06), [(t, rr, rr) for t, rr in bowl], 14,
         [(.8, IRON_D if not ember else th["stone"][2]), (1, IRON)], 2)
    tube(mb, (0, 0, tall - .1), (0, 0, tall + .02), [(0, r * 1.0, r * 1.0), (.5, r * 1.06, r * 1.06), (1, r * .98, r * .98)],
         14, IRON if not ember else th["stone"][0])
    tube(mb, (0, 0, tall - .06), (0, 0, tall - .01), [(0, r * .92, r * .92), (1, r * .92, r * .92)], 14, "#2A1A12")
    for t0 in (.3, .62):
        zb = tall - .38 + .32 * t0
        rb_ = _bowl_r(bowl, t0, r) + .012
        tube(mb, (0, 0, zb), (0, 0, zb + .035), [(0, rb_, rb_), (1, rb_, rb_)], 14, IRON if not ember else th["stone"][2])
        for k in range(6):
            a = k * math.pi / 3 + t0
            ell(mb, (rb_ * math.cos(a), rb_ * math.sin(a), zb + .018), (.02, .02, .02), 6, 3, IRON_D)
    for k in range(7):
        a = k * 6.28 / 7 + rng.uniform(-.2, .2)
        ell(mb, (r * .5 * math.cos(a), r * .5 * math.sin(a), tall - .02), (.08, .08, .055), 6, 3,
            "glow_red" if k % 2 else "glow_amber")
    if ember:
        for k in range(5):
            a = k * 1.25 + .3
            pts = [(_bowl_r(bowl, t0, r) + .014, a + (.9 - t0) * .5, tall - .38 + .32 * t0) for t0 in (.95, .7, .45, .2)]
            for (r0, a0, z0), (r1, a1, z1) in zip(pts, pts[1:]):
                bar(mb, (r0 * math.cos(a0), r0 * math.sin(a0), z0), (r1 * math.cos(a1), r1 * math.sin(a1), z1), .014,
                    "glow_amber")
    else:
        for k in range(3):
            skull(mb, k * 2.094 + .4, r * 1.0, tall - .22, th["accent"])
        for sx in (-1, 1):
            ell(mb, (sx * r * 1.02, 0, tall - .24), (.03, .025, .035), 6, 3, IRON_D)
    flame(mb, 0, 0, tall - .02, 1.3 if tall < 1.2 else 1.5)
    flame(mb, r * .38, r * .1, tall - .02, .75)
    flame(mb, -r * .3, -r * .22, tall - .02, .6, False)
    return mb, th


def sarcophagus(theme, seed=4):
    th = THEMES[theme]
    mb, rng = start(seed)
    rb(mb, rng, (0, 0, .09), (1.92, 3.92, .18), th["dark"], bw=.05, jit=.006)
    rb(mb, rng, (0, 0, .3), (1.78, 3.74, .26), th["stone"][3], bw=.05, jit=.006)
    rb(mb, rng, (0, 0, .66), (1.64, 3.5, .5), th["stone"][1], bw=.05, jit=.006)
    for y in (-1.45, -.5, .5, 1.45):
        for s in (-1, 1):
            rb(mb, rng, (s * .835, y, .66), (.06, .55 if abs(y) < 1 else .6, .36), th["stone"][2], bw=.02, jit=.003)
            ell(mb, (s * .87, y, .66), (.02, .08, .08), 8, 4, th["accent"])
    for y in (-1.76, 1.76):
        rb(mb, rng, (0, y + (.02 if y < 0 else -.02), .66), (.8, .06, .36), th["stone"][2], bw=.02, jit=.003)
    rb(mb, rng, (.04, 0, 1.08), (1.74, 3.6, .22), th["stone"][2], bw=.06, jit=.008, yaw=3)
    rb(mb, rng, (.04, 0, 1.22), (1.5, 3.3, .1), th["cap"], bw=.05, jit=.005, yaw=3)
    zl = 1.31
    tube(mb, (.04, -1.05, zl), (.04, 1.45, zl),
         [(0, 0, 0), (.04, .1, .12), (.18, .11, .27), (.32, .1, .23), (.55, .1, .19), (.75, .09, .16), (.93, .075, .12),
          (1, 0, 0)], 12, th["accent"], 2)
    ell(mb, (.04, -1.2, zl + .04), (.19, .22, .17), 12, 6, th["accent"])
    tube(mb, (.04, -1.2, zl + .1), (.04, -1.2, zl + .15), [(0, .2, .23), (1, .19, .22)], 14, GOLD)
    for tt, rx, ry in ((.38, .1, .23), (.56, .1, .19), (.74, .09, .16)):
        yb = -1.05 + 2.5 * tt
        tube(mb, (.04, yb - .035, zl), (.04, yb + .035, zl), [(0, rx * 1.1, ry * 1.1), (1, rx * 1.1, ry * 1.1)], 12, "#BFB8A0")
    for s in (-1, 1):
        ell(mb, (.04 + s * .07, -1.34, zl + .13), (.045, .03, .04), 6, 3, th["dark"])
    mb.box((.04, -1.2, zl - .1), (.34, .1, .06), GOLD)
    for s in (-1, 1):
        ell(mb, (.04 + s * .1, -.18, zl + .2), (.065, .13, .06), 8, 4, th["accent"])
    tube(mb, (.0, -.35, zl + .22), (.08, -.0, zl + .22), [(0, .035, .035), (1, .035, .035)], 6, th["accent"])
    for s in (-1, 1):
        ell(mb, (.04 + s * .06, 1.4, zl + .1), (.05, .1, .05), 6, 3, th["accent"])
    rb(mb, rng, (.55, 1.25, 1.24), (.4, .6, .06), th["moss"], bw=.02, jit=.02)
    ell(mb, (.92, .2, 1.1), (.2, .3, .12), 8, 3, th["moss"])
    for k in range(5):
        a = k * 1.3
        wm.sweep(mb, [(.4 + .04 * k, 1.4 + .02 * i, 1.3 - .2 * i) for i in range(4)], [(.01, .01)] * 4, 5, "#BFB8A0")
    for sx in (-1, 1):
        crack(mb, rng, sx * .3, -1.0 + sx * .3, 1.3, 1, 3, th["dark"], .014, .2)
    for _ in range(3):
        x = rng.uniform(-.8, .8)
        y = rng.choice((-1, 1)) * 2.1
        tube(mb, (x - .14, y, .06), (x + .14, y + rng.uniform(-.05, .05), .09),
             [(0, .03, .03), (.5, .022, .022), (1, .03, .03)], 6, th["accent"])
    ell(mb, (-.5, -2.15, .12), (.1, .1, .1), 8, 4, th["accent"])
    for k, (x, y) in enumerate(((-1.0, -1.0), (-1.0, 1.0))):
        tube(mb, (x, y, .0), (x, y, .35), [(0, .06, .06), (.6, .045, .045), (1, .06, .06)], 6, "#E6DCBC")
        ell(mb, (x, y, .38), (.04, .04, .06), 6, 3, "glow_amber")
    return mb, th


def water():
    """bastion_water: flooded cistern pool on the 2 x 4 m collision box (x +-1, y +-2): raised kerb of bevelled blocks
    (0.3 m) with coping, water surface 0.1 m below the coping shading from teal at the edges to deep blue-black in the
    middle, algae on the inner walls, an iron drain grate, a floating plank and a few scattered stones."""
    th = dict(THEMES["bastion"], wear_o={"moss": .1, "stain": .5})
    mb, rng = start(5)
    tube(mb, (0, 0, 0), (0, 0, .02), [(0, .9, 1.9), (1, .9, 1.9)], 4, "#0E1A22")
    mb.box((0, 0, .168), (1.6, 3.6, .004), "#28546C")
    for k, (rx, ry, col) in enumerate(((.74, 1.68, "#24525E"), (.58, 1.4, "#1A4250"), (.4, 1.05, "#123040"),
                                       (.22, .65, "#0C2230"))):
        tube(mb, (0, 0, .17 + k * .001), (0, 0, .172 + k * .001), [(0, rx, ry), (1, rx, ry)], 24, col)
    for sx in (-1, 1):
        for j in range(4):
            y = -1.5 + j
            rb(mb, rng, (sx * .88, y, .13), (.24, .96, .26), th["stone"][j % 4], bw=.025, jit=.008)
            rb(mb, rng, (sx * .86, y + .02, .29), (.3, .94, .08), th["cap"], bw=.02, jit=.005)
    for sy in (-1, 1):
        for j in range(2):
            x = -.45 + .9 * j
            rb(mb, rng, (x, sy * 1.88, .13), (.88, .24, .26), th["stone"][(j + 1) % 4], bw=.025, jit=.008)
            rb(mb, rng, (x, sy * 1.86, .29), (.9, .3, .08), th["cap"], bw=.02, jit=.005)
    for sx in (-1, 1):
        for j in range(5):
            ell(mb, (sx * .75, -1.6 + .8 * j + rng.uniform(-.1, .1), .18), (.04, .2, .025), 6, 3, th["moss"])
    for k in range(5):
        tube(mb, (.42 + k * .05, 1.45, .29), (.42 + k * .05, 1.72, .29), [(0, .01, .01), (1, .01, .01)], 4, IRON_D)
    rb(mb, rng, (-.2, .3, .185), (.18, .7, .03), "#5A4632", bw=.01, jit=.004, yaw=18)
    for _ in range(4):
        x, y = rng.choice((-1, 1)) * rng.uniform(.9, 1.0), rng.uniform(-1.9, 1.9)
        rb(mb, rng, (x, y, .05), (.16, .14, .1), th["stone"][rng.randrange(4)], bw=.02, jit=.01, yaw=rng.uniform(0, 90))
    return mb, th


def portcullis_post(seed=6):
    th = THEMES["bastion"]
    mb, rng = start(seed)
    rb(mb, rng, (0, 0, .15), (.6, .5, .3), th["stone"][0], bw=.035, jit=.006)
    for x in (-.24, .24):
        rb(mb, rng, (x, 0, 1.42), (.12, .14, 2.25), th["stone"][1], bw=.02, jit=.004)
    rb(mb, rng, (0, 0, 2.62), (.62, .24, .22), th["stone"][2], bw=.03, jit=.005)
    for i in range(5):
        x = -.18 + i * .09
        h = 2.05 - (i % 2) * .35
        mb.box((x, 0, 1.12 + (2.05 - h) * -.0), (.03, .03, h), IRON, taper=.012)
        tube(mb, (x, 0, 1.12 + h / 2), (x, 0, 1.12 + h / 2 + .13), [(0, .02, .02), (1, 0, 0)], 4, IRON)
    for z in (.5, 1.2, 1.9):
        mb.box((0, 0, z), (.52, .035, .045), IRON_D)
        for x in (-.2, 0, .2):
            ell(mb, (x, -.02, z), (.016, .012, .016), 6, 3, RUST)
    barnacles(mb, rng, th, -.25, .25, .3, 1.0, 5)
    tube(mb, (.3, -.1, 2.25), (.3, -.1, 1.55), [(0, .018, .018), (1, .018, .018)], 6, "#6B6F76")
    for k in range(4):
        ell(mb, (.3, -.1, 2.15 - k * .17), (.03, .012, .045), 6, 3, "#6B6F76")
    wm.sweep(mb, [(.2, -.2 + .02 * i, 2.5 - .3 * i) for i in range(5)], [(.03, .005)] * 5, 5, "#2E5A3A", side=(1, 0, 0))
    return mb, th


def barnacles(mb, rng, th, x0, x1, depth, zmax, n):
    for _ in range(n):
        side = rng.choice((-1, 1))
        ell(mb, (rng.uniform(x0 + .05, x1 - .05), side * (depth / 2 + .01), rng.uniform(.15, zmax)),
            (rng.uniform(.03, .05), .03, .03), 6, 3, th["accent"])


def obelisk(radius=.8, height=4.6, seed=7):
    th = THEMES["ember"]
    mb, rng = start(seed)
    s = radius * 1.7
    rb(mb, rng, (0, 0, .13), (s * 1.0, s * 1.0, .26), th["stone"][2], bw=.04, jit=.01, taper=.04)
    rb(mb, rng, (0, 0, .46), (s * .86, s * .86, .4), th["stone"][0], bw=.035, jit=.008, taper=.03)
    ztop = height - .55
    prof = [(0, radius * .8), (.3, radius * .68), (1, radius * .4)]
    tube(mb, (0, 0, .66), (0, 0, ztop), [(t, rr, rr) for t, rr in prof], 4, th["stone"][1], 4)
    tube(mb, (0, 0, ztop), (0, 0, height), [(0, radius * .4, radius * .4), (1, 0, 0)], 4, th["stone"][0])
    for z in (1.25, 2.55, 3.55):
        rr = radius * (.8 - (.8 - .4) * (z - .66) / (ztop - .66))
        tube(mb, (0, 0, z - .06), (0, 0, z + .06), [(0, rr * 1.1, rr * 1.1), (1, rr * 1.1, rr * 1.1)], 4, th["cap"])
    for k in range(4):
        a = math.radians(45 + 90 * k)
        for j in range(4):
            z = .95 + j * .55
            rr = (radius * (.8 - (.8 - .4) * (z - .66) / (ztop - .66))) * .7071 + .006
            glyph(mb, (rr * math.cos(a), rr * math.sin(a), z), (-math.sin(a), math.cos(a), 0), (0, 0, 1), k + j, .3,
                  "glow_amber", .012)
    for k in range(4):
        a = math.radians(90 * k)
        wm.sweep(mb, [(radius * (.8 - .4 * i / 4) * math.cos(a) * 1.0, radius * (.8 - .4 * i / 4) * math.sin(a), .7 + i * .8)
                      for i in range(5)], [(.03, .03)] * 5, 5, th["cap"])
    for k in range(4):
        a = math.radians(45 + 90 * k)
        tx, ty = -math.sin(a), math.cos(a)
        px, pz = rng.uniform(-.12, .12), rng.uniform(3.6, 4.1)
        for _ in range(6):
            nx, nz = px + rng.uniform(-.1, .1), pz - rng.uniform(.35, .55)
            ap0 = radius * (.8 - .4 * (pz - .66) / (ztop - .66)) * .7071 + .008
            ap1 = radius * (.8 - .4 * (nz - .66) / (ztop - .66)) * .7071 + .008
            bar(mb, (ap0 * math.cos(a) + tx * px, ap0 * math.sin(a) + ty * px, pz),
                (ap1 * math.cos(a) + tx * nx, ap1 * math.sin(a) + ty * nx, nz), .016, "glow_red")
            px, pz = nx, nz
    ell(mb, (0, 0, height + .22), (.12, .12, .2), 10, 5, "glow_red")
    for _ in range(6):
        a = rng.uniform(0, 6.28)
        rb(mb, rng, (1.05 * math.cos(a) * radius, 1.05 * math.sin(a) * radius, .07), (.22, .18, .14), th["stone"][3],
           bw=.025, jit=.015, yaw=math.degrees(a))
    return mb, th


def ember_gate(seed=8):
    th = THEMES["ember"]
    mb, rng = start(seed)
    for sx in (-1, 1):
        x = sx * 2.7
        rb(mb, rng, (x, 0, .22), (1.4, 1.4, .44), th["stone"][2], bw=.05, jit=.008, taper=.05)
        rb(mb, rng, (x, 0, .58), (1.12, 1.12, .28), th["stone"][0], bw=.04, jit=.008)
        tube(mb, (x, 0, .7), (x, 0, 4.5), [(0, .52, .52), (.55, .42, .42), (1, .32, .32)], 4, th["stone"][1], 4)
        for z in (1.1, 2.2, 3.3):
            tube(mb, (x, 0, z), (x, 0, z + .18), [(0, .55, .55), (.5, .58, .58), (1, .52, .52)], 4, th["cap"])
        for z in (2.4,):
            for k in range(4):
                a = math.radians(45 + 90 * k)
                rr = (.52 - .2 * (z - .7) / 3.8) * .7071 + .008
                glyph(mb, (x + rr * math.cos(a), rr * math.sin(a), z), (-math.sin(a), math.cos(a), 0), (0, 0, 1), k + int(z),
                      .26, "glow_amber", .012)
        rb(mb, rng, (x, 0, 4.62), (.95, .95, .24), th["cap"], bw=.04, jit=.006, taper=.04)
        tube(mb, (x, 0, 4.74), (x, 0, 4.98), [(0, .42, .42), (.5, .5, .5), (1, .44, .44)], 12, th["stone"][3])
        tube(mb, (x, 0, 4.98), (x, 0, 5.04), [(0, .4, .4), (1, .36, .36)], 12, "#2A1A12")
        for k in range(5):
            a = k * 1.25
            ell(mb, (x + .2 * math.cos(a), .2 * math.sin(a), 5.04), (.07, .07, .05), 6, 3, "glow_red" if k % 2 else "glow_amber")
        flame(mb, x, 0, 5.02, 1.5)
        for k in range(4):
            a = math.radians(45 + 90 * k)
            tx, ty = -math.sin(a), math.cos(a)
            px, pz = rng.uniform(-.1, .1), rng.uniform(3.4, 4.0)
            for _ in range(4):
                nx, nz = px + rng.uniform(-.1, .1), pz - rng.uniform(.35, .55)
                ap0 = (.52 - .2 * (pz - .7) / 3.8) * .7071 + .012
                ap1 = (.52 - .2 * (nz - .7) / 3.8) * .7071 + .012
                bar(mb, (x + ap0 * math.cos(a) + tx * px, ap0 * math.sin(a) + ty * px, pz),
                    (x + ap1 * math.cos(a) + tx * nx, ap1 * math.sin(a) + ty * nx, nz), .015, "glow_red")
                px, pz = nx, nz
    rb(mb, rng, (0, 0, 4.4), (6.1, .85, .55), th["stone"][0], bw=.05, jit=.008)
    rb(mb, rng, (0, 0, 4.86), (4.2, .75, .38), th["stone"][3], bw=.05, jit=.008)
    rb(mb, rng, (0, 0, 5.12), (2.4, .6, .2), th["cap"], bw=.04, jit=.006)
    mb.box((0, -.44, 4.4), (3.6, .04, .08), "glow_amber")
    for i in range(5):
        glyph(mb, (-1.2 + i * .6, -.45, 4.86), (1, 0, 0), (0, 0, 1), i, .22, "glow_amber", .014)
    ell(mb, (0, 0, 5.34), (.17, .17, .17), 10, 5, "glow_amber")
    tube(mb, (0, 0, 5.2), (0, 0, 5.26), [(0, .26, .26), (1, .22, .22)], 10, "#2A1A12")
    for sx in (-1.9, -1.35, 1.35, 1.9):
        tube(mb, (sx, 0, 5.0), (sx + .06 * (1 if sx > 0 else -1), 0, 5.5 + .25 * (abs(sx) < 1.5)),
             [(0, .15, .13), (.5, .1, .09), (1, 0, 0)], 4, th["stone"][1])
    for _ in range(4):
        a = rng.uniform(0, 6.28)
        rb(mb, rng, (2.7 * rng.choice((-1, 1)) + math.cos(a) * 1.15, math.sin(a) * 1.15, .08), (.26, .2, .16),
           th["stone"][3], bw=.03, jit=.02, yaw=math.degrees(a))
    return mb, th
