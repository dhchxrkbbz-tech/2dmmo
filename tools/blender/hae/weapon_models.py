"""Main-hand weapons in the kingdom-smithing style: sword, mace, staff, wand, bow (tier 1 / tier 2).

t1: worn iron, wood, brown leather. t2: steel, dark wood, brass/gold, blue heraldic enamel, gems, engraving
and faint emissive runes (glow palette colours become the emissive map; the staff crystal glows strongest).
Built at real size in metres, then scaled by K so they read from the iso camera. 1024 painted albedo + normal + ORM.
Interface (ART-004/005): origin = grip, blade/head along +Z (Godot +Y), bow string on +Y (Godot -Z).
The bow is skinned: armature BowRig, bones Grip, LimbUpper, LimbLower, String; clips bow_draw, bow_hold,
bow_release (String moves DRAW m along +Y). Off-hands stay in hae/weapons.py.
"""
import math

import bpy
from mathutils import Vector

from hae import common as c

K = 1.25
SIZE = 1024
DRAW = 0.5
IRON, IRON_D, IRON_E = "#9A9FA9", "#565A64", "#C4C8CF"
STEEL, STEEL_D, STEEL_E = "#9AA1AC", "#525966", "#BFC5CE"
BRASS, GOLD = "#BF9441", "gold"
BLUE, BLUE_D = "cloth_blue", "#1E3D61"
LEATHER, LEATHER_D = "leather", "#4A2B19"
WOOD, WOOD_DARK, HORN, LINEN = "wood", "#4E301D", "#D8C9A0", "#E6DCBC"
GEM_BLUE, GEM_RED = "#3D78C8", "#A82626"
RUNE = "glow_cyan"
ARCANE = "glow_violet"  # the wand crystal glows in the arcane-blast colour
GLOW = {("sword", 2): 0.3, ("mace", 2): 0.4, ("bow", 2): 0.7, ("staff", 1): 0.8, ("staff", 2): 3.2, ("wand", 1): 0.9, ("wand", 2): 3.0}
CUR = {"b": [(0, "x")]}
GLYPHS = [
    (((0, 0), (0, 1)), ((0, .55), (.5, .95))),
    (((0, 0), (0, 1)), ((0, 1), (.5, .7)), ((.5, .7), (0, .4))),
    (((0, 0), (.5, 1)), ((.5, 0), (0, 1))),
    (((.25, 0), (.25, 1)), ((0, .75), (.5, .35))),
    (((0, 0), (0, 1)), ((.5, 0), (.5, 1)), ((0, .65), (.5, .35))),
    (((.25, 0), (.25, 1)), ((.25, .5), (0, .8)), ((.25, .5), (.5, .8))),
]


def _b(bones):
    return bones or CUR["b"]


def tube(mb, p0, p1, prof, n, col, sub=1, bones=None):
    mb.tube(p0, p1, prof, n, _b(bones), col, sub)


def ell(mb, ctr, r, n, rings, col, bones=None):
    mb.ellipsoid(ctr, r, n, rings, _b(bones), col)


def bar(mb, p0, p1, w, col, bones=None):
    """Thin diamond-section bar: engraving stroke, rune, inlay wire."""
    mb.tube(p0, p1, [(0, w, w), (1, w, w)], 4, _b(bones), col)


def prism(mb, pts, origin, ex, ey, thick, col, bones=None):
    """Flat plate: outline pts in the (ex, ey) plane at origin, extruded +-thick/2 along ex x ey."""
    o, ex, ey = Vector(origin), Vector(ex), Vector(ey)
    ez = ex.cross(ey).normalized() * (thick / 2)
    bones = _b(bones)
    top = [mb._vert(o + ex * x + ey * y + ez, bones, [(1, col)], 0) for x, y in pts]
    bot = [mb._vert(o + ex * x + ey * y - ez, bones, [(1, col)], 0) for x, y in pts]
    mb.bm.faces.new(top)
    mb.bm.faces.new(bot[::-1])
    for i in range(len(pts)):
        j = (i + 1) % len(pts)
        mb.bm.faces.new((top[i], bot[i], bot[j], top[j]))


def rune(mb, origin, ex, ey, glyph, h, hx=None, w=0.0011, col=RUNE, bones=None):
    """One glyph of GLYPHS (unit box 0.5 x 1) centred at origin in the (ex, ey) plane, height h."""
    o, ex, ey = Vector(origin), Vector(ex), Vector(ey)
    hx = hx or h
    for (x0, y0), (x1, y1) in GLYPHS[glyph % len(GLYPHS)]:
        bar(mb, o + ex * ((x0 - .25) * hx) + ey * ((y0 - .5) * h), o + ex * ((x1 - .25) * hx) + ey * ((y1 - .5) * h),
            w, col, bones)


def _wv(mb, pos, col, w):
    v = mb.bm.verts.new(pos)
    for bone, wt in (w or {}).items():
        if wt > 1e-4:
            v[mb.deform][mb._group(bone)] = wt
    mb.colors[v] = c.rgba(col)
    mb.wtag[v] = mb.tag
    return v


def loft(mb, rings, start=None, end=None):
    """rings: [[(pos, col, weights|None), ...]] with equal counts, bridged in order; start/end: pole
    positions closing the ends (None = ring centre)."""
    rows = [[_wv(mb, p, col, w) for p, col, w in ring] for ring in rings]
    for ring, row, pole, at in ((rings[0], rows[0], start, 0), (rings[-1], rows[-1], end, -1)):
        ctr = pole if pole is not None else sum((Vector(p) for p, _, _ in ring), Vector()) / len(ring)
        pv = [_wv(mb, ctr, ring[0][1], ring[0][2])]
        if at == 0:
            rows.insert(0, pv)
        else:
            rows.append(pv)
    for a, b in zip(rows, rows[1:]):
        mb._bridge(a, b, max(len(a), len(b)))


def sweep(mb, path, radii, n, cols, weights=None, side=None):
    """Elliptic tube along a polyline: radii [(rx, ry)] per point (0 = pole), cols per point or one colour,
    weights per point (dict) or None. rx lies along `side` (or d x Y), ry across."""
    path = [Vector(p) for p in path]
    cols = cols if isinstance(cols, list) else [cols] * len(path)
    weights = weights or [None] * len(path)
    rows = []
    for i, p in enumerate(path):
        d = (path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]).normalized()
        if side is not None:
            u = (Vector(side) - d * d.dot(Vector(side))).normalized()
        else:
            ref = Vector((0, 1, 0)) if abs(d.y) < 0.9 else Vector((1, 0, 0))
            u = d.cross(ref).normalized()
        v = d.cross(u)
        rx, ry = radii[i]
        col = cols[i]
        if rx == 0 and ry == 0:
            rows.append([_wv(mb, p, col if isinstance(col, str) else col(0, p), weights[i])])
            continue
        ring = []
        for k in range(n):
            a = 2 * math.pi * k / n
            q = p + u * (rx * math.cos(a)) + v * (ry * math.sin(a))
            ring.append(_wv(mb, q, col if isinstance(col, str) else col(a, q), weights[i]))
        rows.append(ring)
    for at in (0, -1):
        if len(rows[at]) > 1:
            pole = [_wv(mb, path[at], cols[at] if isinstance(cols[at], str) else cols[at](0, path[at]), weights[at])]
            if at == 0:
                rows.insert(0, pole)
            else:
                rows.append(pole)
    for a, b in zip(rows, rows[1:]):
        mb._bridge(a, b, max(len(a), len(b)))


def wrap(mb, z0, z1, r, n, base, wire, ridges=10, flat=1.0):
    """Leather/cord-wrapped grip along Z: ridges alternate base colour and wire/shadow colour."""
    prof = [(k / ridges, r if k % 2 else r * .9, (r if k % 2 else r * .9) * flat) for k in range(ridges + 1)]
    stops = [(k / ridges + .001, wire if k % 4 == 0 else base) for k in range(ridges + 1)]
    tube(mb, (0, 0, z0), (0, 0, z1), prof, n, stops)


def ring_band(mb, z0, z1, r, n, col):
    tube(mb, (0, 0, z0), (0, 0, z1), [(0, r * .94, r * .94), (.25, r, r), (.75, r, r), (1, r * .94, r * .94)], n, col)


# ---------------------------------------------------------------- sword

SWORD_ST = [(.085, .026, .0058, 0), (.11, .025, .0058, 0), (.15, .0243, .0057, 0), (.19, .024, .0055, 1), (.3, .0235, .0052, 1),
            (.46, .0225, .0047, 1), (.6, .0215, .0042, 1), (.68, .0205, .0039, .2), (.74, .018, .0035, 0),
            (.8, .0125, .003, 0), (.84, .0065, .0024, 0)]
SWORD_TIP = .875


def _blade_ring(z, w, h, f, blade, edge, full):
    fy = h * (.82 - .5 * f)
    fc = full if f > .05 else blade
    top = [(w, 0, edge), (.55 * w, .72 * h, blade), (.3 * w, .82 * h, fc), (.12 * w, fy, fc), (-.12 * w, fy, fc),
           (-.3 * w, .82 * h, fc), (-.55 * w, .72 * h, blade), (-w, 0, edge)]
    pts = top + [(x, -y, col) for x, y, col in reversed(top[1:-1])]
    return [((x, y, z), col, None) for x, y, col in pts]


def _blade_at(z):
    for a, b in zip(SWORD_ST, SWORD_ST[1:]):
        if a[0] <= z <= b[0]:
            k = (z - a[0]) / (b[0] - a[0])
            return [a[i] + (b[i] - a[i]) * k for i in range(4)]
    return list(SWORD_ST[-1])


def sword(mb, t):
    t2 = t == 2
    blade, edge, full = (STEEL, STEEL_E, STEEL_D) if t2 else (IRON, IRON_E, IRON_D)
    metal = BRASS if t2 else IRON_D
    loft(mb, [_blade_ring(z, w, h, f, blade, edge, full) for z, w, h, f in SWORD_ST],
         start=(0, 0, SWORD_ST[0][0] - .004), end=(0, 0, SWORD_TIP))
    wrap(mb, -.06, .06, .0165, 10, BLUE if t2 else LEATHER, GOLD if t2 else LEATHER_D, 12, .84)
    for z0, z1 in ((.052, .066), (-.068, -.054)):
        ring_band(mb, z0, z1, .0195, 10, metal)
    tube(mb, (0, 0, -.08), (0, 0, -.066), [(0, .011, .011), (1, .013, .013)], 8, metal)
    tube(mb, (0, -.012, -.1), (0, .012, -.1), [(0, .022, .022), (.2, .03, .03), (.8, .03, .03), (1, .022, .022)], 16, metal)
    ell(mb, (0, 0, -.131), (.007, .007, .005), 8, 3, metal)
    if t2:
        mb.box((0, 0, .075), (.044, .034, .032), BRASS, taper=.004)
        for s in (-1, 1):
            path = [(s * x, 0, z) for x, z in ((.018, .075), (.055, .074), (.09, .079), (.116, .092), (.128, .108))]
            sweep(mb, path, [(.012, .012), (.011, .012), (.01, .011), (.0095, .01), (.009, .009)], 8, BRASS)
            ell(mb, (s * .131, 0, .115), (.013, .013, .013), 10, 5, BRASS)
            for y in (-1, 1):
                ell(mb, (s * .131, y * .011, .115), (.0055, .004, .0055), 8, 4, GEM_BLUE)
        for y in (-1, 1):
            shield = [(-.013, .013), (.013, .013), (.013, 0), (0, -.017), (-.013, 0)]
            prism(mb, [(x * 1.25, z * 1.2) for x, z in shield], (0, y * .0172, .077), (1, 0, 0), (0, 0, 1), .003, GOLD)
            prism(mb, shield, (0, y * .0192, .077), (1, 0, 0), (0, 0, 1), .003, BLUE)
            ell(mb, (0, y * .0212, .079), (.0045, .0025, .0045), 8, 4, GEM_RED)
            prism(mb, [(-.011, 0), (.011, 0), (0, .025)], (0, y * .0055, .088), (1, 0, 0), (0, 0, 1), .002, BRASS)
            for x0, z0, x1, z1 in ((-.011, .118, 0, .136), (0, .136, .011, .118), (0, .136, 0, .152)):
                bar(mb, (x0, y * .0049, z0), (x1, y * .0049, z1), .0011, GOLD)
            for i, z in enumerate((.22, .29, .36, .43, .5)):
                h = _blade_at(z)[2]
                rune(mb, (0, y * (h * .32 + .0004), z), (1, 0, 0), (0, 0, 1), i + (y > 0) * 2, .026, .012)
            ell(mb, (0, y * .011, -.1), (.016, .0035, .016), 12, 4, BLUE)
            ell(mb, (0, y * .0135, -.1), (.0055, .003, .0055), 8, 4, GEM_RED)
    else:
        mb.box((0, 0, .075), (.036, .03, .026), IRON_D, taper=.003)
        tube(mb, (-.11, 0, .075), (.11, 0, .075),
             [(0, .011, .011), (.05, .014, .014), (.12, .01, .011), (.5, .012, .014), (.88, .01, .011),
              (.95, .014, .014), (1, .011, .011)], 8, IRON_D)
        for y in (-1, 1):
            ell(mb, (0, y * .015, .075), (.008, .002, .008), 8, 3, BLUE_D)
            ell(mb, (0, y * .011, -.1), (.012, .004, .012), 10, 4, IRON)


# ---------------------------------------------------------------- mace

def mace(mb, t):
    t2 = t == 2
    metal = BRASS if t2 else IRON_D
    wrap(mb, -.11, .03, .0175, 10, BLUE if t2 else LEATHER, GOLD if t2 else LEATHER_D, 12)
    ell(mb, (0, 0, -.126), (.022, .022, .019), 12, 5, metal)
    ring_band(mb, .028, .045, .0195, 12, metal)
    tube(mb, (0, 0, .045), (0, 0, .44), [(0, .016, .016), (1, .0185, .0185)], 12, WOOD_DARK if t2 else WOOD, 3)
    if t2:
        ring_band(mb, .15, .165, .0195, 12, BRASS)
        tube(mb, (0, 0, .215), (0, 0, .25), [(0, .0185, .0185), (1, .0188, .0188)], 12,
             [(.2, BRASS), (.8, BLUE), (1, BRASS)])
    else:
        ring_band(mb, .2, .213, .0195, 12, IRON_D)
    for a in range(4):
        x, y = math.cos(a * math.pi / 2), math.sin(a * math.pi / 2)
        mb.box((x * .0178, y * .0178, .385), (.004 if abs(x) > .5 else .011, .011 if abs(x) > .5 else .004, .13), metal)
    tube(mb, (0, 0, .43), (0, 0, .47), [(0, .022, .022), (.5, .029, .029), (1, .024, .024)], 12, metal)
    tube(mb, (0, 0, .46), (0, 0, .64), [(0, .024, .024), (.5, .031, .031), (1, .022, .022)], 12, STEEL_D if t2 else IRON_D)
    n = 8 if t2 else 6
    th = .009 if t2 else .011
    flange = [(.02, .465), (.045, .48), (.068, .515), (.074, .555), (.066, .6), (.04, .632), (.02, .64)]
    for i in range(n):
        a = 2 * math.pi * i / n
        ex = (math.cos(a), math.sin(a), 0)
        prism(mb, flange, (0, 0, 0), ex, (0, 0, 1), th, STEEL if t2 else IRON)
        if t2:
            ez = Vector((math.sin(a), -math.cos(a), 0))
            for s in (-1, 1):
                o = ez * (s * (th / 2 + .0003))
                bar(mb, o + Vector(ex) * .036 + Vector((0, 0, .5)), o + Vector(ex) * .055 + Vector((0, 0, .58)),
                    .0011, RUNE)
    if t2:
        tube(mb, (0, 0, .636), (0, 0, .664), [(0, .026, .026), (.6, .024, .024), (1, .018, .018)], 12, BRASS)
        tube(mb, (0, 0, .664), (0, 0, .715), [(0, .011, .011), (1, 0, 0)], 8, STEEL)
        for i in range(6):
            a = 2 * math.pi * (i + .5) / 6
            ell(mb, (.024 * math.cos(a), .024 * math.sin(a), .664), (.0045, .0045, .0045), 6, 3, GOLD)
        for i in range(4):
            a = 2 * math.pi * (i + .5) / 4
            ell(mb, (.028 * math.cos(a), .028 * math.sin(a), .45), (.0055, .0055, .0055), 8, 4, GEM_BLUE)
        ell(mb, (0, 0, -.145), (.007, .007, .006), 8, 4, GEM_RED)
    else:
        ell(mb, (0, 0, .645), (.024, .024, .018), 10, 5, IRON_D)


# ---------------------------------------------------------------- staff

def staff(mb, t):
    t2 = t == 2
    metal = BRASS if t2 else IRON_D
    wood = WOOD_DARK if t2 else WOOD
    if t2:
        tube(mb, (0, 0, -.6), (0, 0, .9), [(0, .016, .016), (.5, .018, .018), (1, .02, .02)], 12, wood, 4)
        tube(mb, (0, 0, -.665), (0, 0, -.6), [(0, 0, 0), (.4, .014, .014), (1, .019, .019)], 10, BRASS)
    else:
        zs = [-.6, -.4, -.25, -.1, .12, .3, .45, .6, .75, .9]
        path = [(.004 * math.sin(z * 9), .003 * math.cos(z * 7), z) for z in zs]
        radii = [(r, r * .92) for r in (.017, .019, .017, .018, .018, .02, .018, .021, .019, .021)]
        sweep(mb, path, radii, 10, wood)
        tube(mb, (0, 0, -.66), (0, 0, -.59), [(0, .011, .011), (.3, .019, .019), (1, .019, .019)], 10, IRON_D)
    wrap(mb, -.09, .11, .021, 12, BLUE if t2 else LEATHER, GOLD if t2 else LEATHER_D, 12)
    if t2:
        tube(mb, (0, 0, .88), (0, 0, .97), [(0, .02, .02), (.2, .026, .026), (.35, .022, .022), (.7, .024, .024),
                                             (1, .03, .03)], 12, [(.25, BRASS), (.6, BLUE), (1, BRASS)])
        for i in range(4):
            a = 2 * math.pi * (i + .5) / 4
            ell(mb, (.0245 * math.cos(a), .0245 * math.sin(a), .925), (.006, .006, .006), 8, 4, GEM_BLUE)
            rz = [(.022, .965), (.05, 1.0), (.068, 1.07), (.062, 1.15), (.035, 1.2), (.012, 1.222)]
            a = 2 * math.pi * i / 4
            sweep(mb, [(r * math.cos(a), r * math.sin(a), z) for r, z in rz],
                  [(.009, .009), (.008, .008), (.007, .007), (.006, .006), (.005, .005), (0, 0)], 6, GOLD)
        tube(mb, (0, 0, 1.03), (0, 0, 1.19), [(0, 0, 0), (.45, .034, .034), (1, 0, 0)], 6, RUNE)
        for i in range(6):
            a = 2 * math.pi * i / 6
            o = (.095 * math.cos(a), .095 * math.sin(a), 1.11 + .012 * math.sin(3 * a))
            rune(mb, o, (-math.sin(a), math.cos(a), 0), (0, 0, 1), i, .024, .018, .0016)
        tube(mb, (0, 0, 1.235), (0, 0, 1.275), [(0, 0, 0), (.5, .009, .009), (1, 0, 0)], 6, RUNE)
        for i in range(3):
            for y in (-1, 1):
                z = .58 + i * .09
                r = .016 + .004 * (z + .6) / 1.5
                rune(mb, (0, y * (r + .0003), z), (1, 0, 0), (0, 0, 1), i * 2 + (y > 0), .03, .014, .0012)
        for z in (.4, .82):
            ring_band(mb, z, z + .014, .021, 12, BRASS)
    else:
        tube(mb, (0, 0, .89), (0, 0, .97), [(0, .021, .021), (.5, .026, .026), (1, .023, .023)], 10, IRON_D)
        for i in range(3):
            a = 2 * math.pi * i / 3 + math.pi / 6
            rz = [(.014, .955), (.03, 1.0), (.045, 1.06), (.042, 1.12), (.022, 1.165)]
            sweep(mb, [(r * math.cos(a), r * math.sin(a), z) for r, z in rz],
                  [(.012, .011), (.01, .009), (.008, .008), (.0065, .0065), (0, 0)], 6, wood)
        tube(mb, (0, 0, 1.035), (0, 0, 1.14), [(0, 0, 0), (.42, .022, .022), (1, 0, 0)], 6, RUNE)
        ring_band(mb, .855, .875, .0215, 10, BLUE)
        sweep(mb, [(.02, -.004, .862), (.034, -.008, .8), (.04, -.012, .73), (.037, -.014, .67)],
              [(.012, .002), (.011, .002), (.01, .002), (.009, .002)], 6, BLUE_D, side=(1, 0, 0))


# ---------------------------------------------------------------- wand

def wand(mb, t):
    t2 = t == 2
    metal = BRASS if t2 else IRON_D
    wood = WOOD_DARK if t2 else WOOD
    zs = [-.08, -.02, .06, .14, .22, .29]
    path = [(.003 * math.sin(z * 11), .002 * math.cos(z * 9), z) for z in zs]
    radii = [(r, r * .93) for r in (.0115, .0125, .0115, .0105, .0095, .0085)]
    sweep(mb, path, radii, 10, wood)
    wrap(mb, -.055, .045, .0135, 10, BLUE if t2 else LEATHER, GOLD if t2 else LEATHER_D, 9)
    tube(mb, (0, 0, -.1), (0, 0, -.075), [(0, .006, .006), (.4, .0145, .0145), (1, .0125, .0125)], 10, metal)
    ring_band(mb, .05, .062, .0135, 10, metal)
    tube(mb, (0, 0, .27), (0, 0, .3), [(0, .0095, .0095), (.5, .0135, .0135), (1, .0115, .0115)], 10, metal)
    if t2:
        tube(mb, (0, 0, .3), (0, 0, .322), [(0, .011, .011), (1, .016, .016)], 10, BRASS)
        tube(mb, (0, 0, .325), (0, 0, .39), [(0, 0, 0), (.45, .0165, .0165), (1, 0, 0)], 8, ARCANE)
        for i in range(4):
            a = 2 * math.pi * (i + .5) / 4
            rz = [(.015, .318), (.023, .34), (.024, .365), (.012, .392)]
            sweep(mb, [(r * math.cos(a), r * math.sin(a), z) for r, z in rz],
                  [(.0065, .0065), (.0055, .0055), (.005, .005), (0, 0)], 6, GOLD)
        for i in range(3):
            a = 2 * math.pi * i / 3
            ell(mb, (.0155 * math.cos(a), .0155 * math.sin(a), .296), (.004, .004, .004), 8, 4, GEM_BLUE)
        for i in range(3):
            rune(mb, (0, -.0108, .1 + i * .045), (1, 0, 0), (0, 0, 1), i * 2, .018, .01, .0009, ARCANE)
            rune(mb, (0, .0108, .1 + i * .045), (1, 0, 0), (0, 0, 1), i * 2 + 1, .018, .01, .0009, ARCANE)
    else:
        tube(mb, (0, 0, .3), (0, 0, .315), [(0, .0105, .0105), (1, .0125, .0125)], 10, metal)
        tube(mb, (0, 0, .322), (0, 0, .372), [(0, 0, 0), (.45, .0125, .0125), (1, 0, 0)], 8, ARCANE)
        for i in range(3):
            a = 2 * math.pi * i / 3 + math.pi / 6
            rz = [(.011, .312), (.018, .335), (.019, .355), (.009, .372)]
            sweep(mb, [(r * math.cos(a), r * math.sin(a), z) for r, z in rz],
                  [(.0058, .0058), (.005, .005), (.0045, .0045), (0, 0)], 6, wood)


# ---------------------------------------------------------------- bow

BOW_L = .74


def _bow_y(u):
    return .18 * max(0.0, (u - .13) / .87) ** 1.6 - .05 * min(1.0, max(0.0, (u - .8) / .2)) ** 2


def _bow_w(s):
    u = abs(s)
    limb = "LimbUpper" if s > 0 else "LimbLower"
    if u < .12:
        return {"Grip": 1.0}
    if u > .35:
        return {limb: 1.0}
    k = (u - .12) / .23
    k = k * k * (3 - 2 * k)
    return {"Grip": 1 - k, limb: k}


def bow(mb, t):
    t2 = t == 2
    CUR["b"] = [(0, "Grip")]
    wood = WOOD_DARK if t2 else WOOD
    us = [0, .03, .06, .09, .13, .18, .25, .34, .45, .56, .67, .77, .85, .91, .96]
    ss = [-u for u in reversed(us[1:])] + us
    path, radii, cols, wts = [], [], [], []
    for s in ss:
        u = abs(s)
        path.append((0, _bow_y(u) - .006 * max(0.0, 1 - u / .15), s * BOW_L))
        k = min(1.0, max(0.0, (u - .13) / .84))
        radii.append(((.019 + .002 * min(1, u / .13)) * (1 - k) + .009 * k, .013 * (1 - min(1, u / .16)) + .011 * (1 - k) + .006 * k))
        if u < .09:
            base = (BLUE if int(u / .03) % 2 == 0 else GOLD) if t2 else (LEATHER if int(u / .03) % 2 == 0 else LEATHER_D)
            cols.append(base)
        elif t2 and u > .13:
            cols.append(lambda a, q: BLUE if math.sin(a) < -.35 else WOOD_DARK)
        else:
            cols.append(wood)
        wts.append(_bow_w(s))
    tip = lambda s: (0, _bow_y(1.0), s * BOW_L * 1.008)
    path = [tip(-1)] + path + [tip(1)]
    radii = [(0, 0)] + radii + [(0, 0)]
    cols = [GOLD if t2 else HORN] + cols + [GOLD if t2 else HORN]
    wts = [{"LimbLower": 1.0}] + wts + [{"LimbUpper": 1.0}]
    sweep(mb, path, radii, 8, cols, wts, side=(1, 0, 0))
    for s, limb in ((-1, "LimbLower"), (1, "LimbUpper")):
        b = [(0, limb)]
        p = Vector((0, _bow_y(.955), s * BOW_L * .955))
        tube(mb, p - Vector((0, 0, .02)), p + Vector((0, 0, .02)), [(0, .011, .009), (.5, .012, .01), (1, .011, .009)],
             8, GOLD if t2 else HORN, bones=b)
        ring_band(mb, s * .12 - .009, s * .12 + .009, .023, 10, BRASS if t2 else LEATHER_D)
        y_tip = _bow_y(.985)
        tube(mb, (0, y_tip, s * BOW_L * .975), (0, _bow_y(1.0), 0), [(0, .0026, .0026), (1, .0026, .0026)], 5,
             LINEN, bones=[(0, limb), (1, "String")])
        if t2:
            for i, u in enumerate((.42, .55, .68)):
                q = Vector((0, _bow_y(u), s * BOW_L * u))
                k = min(1.0, max(0.0, (u - .13) / .84))
                ry = .011 * (1 - k) + .006 * k
                rune(mb, q + Vector((0, -ry - .0003, 0)), (1, 0, 0), (0, 0, s), i + (s > 0) * 3, .03, .012, .0011,
                     bones=b)
    ys = _bow_y(1.0)
    tube(mb, (0, ys, -.035), (0, ys, .035), [(0, .0042, .0042), (1, .0042, .0042)], 6,
         BLUE if t2 else LEATHER_D, bones=[(0, "String")])
    if t2:
        ell(mb, (0, ys, .006), (.0055, .0055, .0055), 6, 3, GOLD, bones=[(0, "String")])
        for z in (-.07, .07):
            ell(mb, (0, -.031, z), (.009, .004, .011), 8, 4, BRASS)
        ell(mb, (0, -.032, .095), (.011, .005, .013), 10, 4, BRASS)
        ell(mb, (0, -.036, .095), (.0065, .003, .008), 8, 4, GEM_BLUE)
        for x in (-1, 1):
            prism(mb, [(-.006, -.1), (.006, -.1), (.008, 0), (.006, .1), (-.006, .1), (-.008, 0)], (x * .0205, -.005, 0),
                  (0, 1, 0), (0, 0, 1), .003, BRASS)
    else:
        prism(mb, [(-.009, -.01), (.009, -.01), (.009, .01), (-.009, .01)], (.021, .004, .045), (0, 1, 0), (0, 0, 1),
              .006, LEATHER_D)


def _bow_rig(mesh_obj):
    s = K
    yt, y0 = _bow_y(1.0) * s, _bow_y(.15) * s
    arm = c.make_armature("BowRig", [
        ("Grip", None, (0, 0, 0), (0, 0, .1 * s), True),
        ("LimbUpper", "Grip", (0, y0, .12 * s), (0, yt, BOW_L * s), True),
        ("LimbLower", "Grip", (0, y0, -.12 * s), (0, yt, -BOW_L * s), True),
        ("String", "Grip", (0, yt, 0), (0, yt + .06, 0), True),
    ])
    c.bind_mesh(mesh_obj, arm)
    bend = 14.0

    def pose(clip, f, pull, b):
        clip.key(f, rot={"LimbUpper": (-b, 0, 0), "LimbLower": (b, 0, 0)}, loc={"String": (0, pull, 0)})

    clip = c.Clip(arm, "bow_draw")
    for f, k in ((0, 0), (6, .25), (14, .85), (18, 1.0)):
        pose(clip, f, DRAW * k, bend * k)
    clip.push()
    clip = c.Clip(arm, "bow_hold")
    for f, k in ((0, 1.0), (10, .985), (20, 1.01), (30, 1.0)):
        pose(clip, f, DRAW * k, bend * k)
    clip.push()
    clip = c.Clip(arm, "bow_release")
    for f, k in ((0, 1.0), (2, -.14), (4, .07), (6, -.03), (9, .01), (12, 0)):
        pose(clip, f, DRAW * k, bend * k)
    clip.push()


def _glow_attribute(obj, key=RUNE):
    """Corner attribute Glow: the rune colour where the vertex colour is RUNE, else black (exact match, so
    thin engraving strokes glow even where the painted bake shifts their colour)."""
    rune_c = c.rgba(key)
    col = obj.data.color_attributes["Col"]
    glow = obj.data.color_attributes.new("Glow", "FLOAT_COLOR", "CORNER")
    for i, d in enumerate(col.data):
        hit = all(abs(a - b) < 2e-3 for a, b in zip(d.color[:3], rune_c[:3]))
        glow.data[i].color = rune_c if hit else (0.0, 0.0, 0.0, 1.0)


def _glow_map(obj, strength):
    """Bake the Glow attribute into <name>_emissive and wire it as emission at `strength`."""
    nt = obj.active_material.node_tree
    out, bsdf = nt.nodes["Material Output"], nt.nodes["Principled BSDF"]
    surf = out.inputs["Surface"].links[0].from_socket
    attr = nt.nodes.new("ShaderNodeAttribute")
    attr.attribute_name = "Glow"
    emit = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(attr.outputs["Color"], emit.inputs["Color"])
    nt.links.new(emit.outputs["Emission"], out.inputs["Surface"])
    img = bpy.data.images.new(f"{obj.name}_emissive", SIZE, SIZE)
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    c._bake_pass(obj, nt, tex, "EMIT", SIZE)
    nt.links.new(surf, out.inputs["Surface"])
    nt.nodes.remove(attr)
    nt.nodes.remove(emit)
    img.pack()
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = strength


BUILDERS = {"sword": sword, "mace": mace, "staff": staff, "wand": wand, "bow": bow}


def build(kind: str, tier: int, name: str) -> None:
    """Build one main-hand weapon GLB at the --out path."""
    c.reset_scene()
    CUR["b"] = [(0, "x")]
    mb = c.MeshBuilder()
    mb.bevel_boxes = True
    BUILDERS[kind](mb, tier)
    for v in mb.bm.verts:
        v.co *= K
    rigged = kind == "bow"
    obj = mb.to_object(name, skinned=rigged)
    obj.data.materials.append(c.painted_vertex_material(f"mat_{name}", noise_scale=8.0))
    c.finalize(obj)
    c.smart_uv(obj)
    glow = GLOW.get((kind, tier), 0.0)
    glow_key = ARCANE if kind == "wand" else RUNE
    _glow_attribute(obj, glow_key)
    c.bake_albedo(obj, SIZE, wear=f"t{tier}", edge_wear=0.55, pbr="full")
    if glow:
        _glow_map(obj, glow)
    for a in ("Col", "Glow"):
        obj.data.color_attributes.remove(obj.data.color_attributes[a])
    c.STATE.update(pbr=True, wind=False)
    if rigged:
        _bow_rig(obj)
    print(f"[hae] tris={c.tri_count()} tex={SIZE} glow={glow}")
    c.export_glb(c.parse_out())
