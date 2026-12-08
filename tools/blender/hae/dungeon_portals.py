"""Dungeon / raid portal gateways (crypt violet, bastion cyan, sanctum amber): footprint 3.2 x 1.8 m, ~4.3 m tall,
origin at the ground centre of the stepped dais, opening faces +-Y (Godot +-Z). Stone arch of voussoirs over two
pylons, glowing swirl membrane (glow_* palette colour -> emissive map), themed ornament."""
import math

from hae import common as c
from hae import dungeon as d
from hae import weapon_models as wm

B = d.B
SPRING = 2.77
FLOOR = .34
IN_R = .85
OUT_R = 1.32
CZ = (SPRING + IN_R + FLOOR) / 2

THEME = {
    "crypt": dict(base="crypt", glow="glow_violet", dim="#4A2E7A", ornament="skull"),
    "bastion": dict(base="bastion", glow="glow_cyan", dim="#1E6F86", ornament="anchor"),
    "sanctum": dict(base="sanctum", glow="glow_amber", dim="#7A4A18", ornament="sun"),
}


def _outline(n=20, scale=1.0):
    """D-shaped opening outline: flat floor, straight sides, semicircular head; scaled about (0, cz)."""
    pts = []
    for k in range(n):
        a = 2 * math.pi * k / n
        x, z = math.cos(a), math.sin(a)
        if z >= 0:
            px, pz = IN_R * x, SPRING + IN_R * z
        else:
            px, pz = IN_R * x, SPRING + (SPRING - FLOOR) * z
        pts.append((px * scale, CZ + (pz - CZ) * scale))
    return pts


def _dome(s, flip):
    """Slightly concave disc: the centre sits deeper than the rim as seen from either side."""
    return (-.02 + .08 * (1 - s * s)) if not flip else (.14 - .08 * (1 - s * s))


def _mix(a, b, f):
    return tuple(a[k] + (b[k] - a[k]) * f for k in range(3)) + (1.0,)


def membrane(mb, th):
    """Double-sided vortex disc: spiral glow/dim gradient in vertex colour (baked to albedo + emissive), bright rim and core."""
    glow = c.rgba(th["glow"])
    dim = _mix(c.rgba(th["dim"]), (0, 0, 0), .55)
    n = 24
    scales = (1.0, .84, .66, .48, .3, .14)
    for flip in (False, True):
        rings = []
        for i, s in enumerate(scales):
            pts = _outline(n, s)
            ring = []
            for k, (x, z) in enumerate(pts):
                a = 2 * math.pi * k / n
                v = .5 + .5 * math.sin(2 * a + i * 1.25)
                f = 1.0 if i == 0 else max(min(1.0, max(0.0, (v - .3) * 2.2)), 1 - s * 2.4)
                ring.append(((x, _dome(s, flip), z), _mix(dim, glow, f)))
            rings.append((i / len(scales), ring[::-1] if flip else ring))
        rings.append((1.0, [((0, _dome(0, flip), CZ), glow)]))
        mb.rings(rings, B)


def build(theme, seed, name):
    th = THEME[theme]
    base = d.THEMES[th["base"]]
    mb, rng = d.start(seed)
    stone = base["stone"]
    for k, (rx, ry, h) in enumerate(((1.62, .92, .16), (1.45, .8, .16))):
        mb.tube((0, 0, k * .16), (0, 0, k * .16 + h), [(0, rx, ry), (.5, rx * 1.01, ry * 1.01), (1, rx * .97, ry * .97)], 20, B,
                [(1, stone[3] if k == 0 else stone[1])], 1)
    z0 = .32
    for sx in (-1, 1):
        x = sx * (IN_R + .38)
        d.rb(mb, rng, (x, 0, z0 + .17), (.84, .86, .34), stone[3], bw=.04, jit=.006)
        z = z0 + .34
        hts = (.6, .6, .58)
        for i, h in enumerate(hts):
            w = .7 - i * .0
            d.rb(mb, rng, (x + rng.uniform(-.01, .01), 0, z + h / 2), (w, .74 + rng.uniform(0, .04), h - .02),
                 rng.choice(stone), bw=.03, jit=.01)
            z += h
        d.rb(mb, rng, (x, 0, z + .1), (.88, .86, .2), base["cap"], bw=.035, jit=.006)
        d.rb(mb, rng, (x, 0, z + .26), (.8, .78, .14), stone[2], bw=.03, jit=.006)
        top = z + .33
    n = 9
    mid = (IN_R + OUT_R) / 2
    for i in range(n):
        a = math.pi * (i + .5) / n
        ln = math.pi * mid / n
        key = i == n // 2
        d.rb(mb, rng, (mid * math.cos(a), 0, SPRING + mid * math.sin(a)),
             (OUT_R - IN_R + (.1 if key else 0), .74 if not key else .86, ln - .02 + (.06 if key else 0)),
             base["cap"] if key else rng.choice(stone), bw=.03, jit=.008, roll=-math.degrees(a))
    d.rb(mb, rng, (0, 0, SPRING + OUT_R + .18), (1.0, .8, .24), base["cap"], bw=.04, jit=.006)
    membrane(mb, th)
    glow = th["glow"]
    for i in range(0, n, 2):
        if i == n // 2:
            continue
        a = math.pi * (i + .5) / n
        r = IN_R + .1
        for y in (-1, 1):
            d.glyph(mb, (r * math.cos(a), y * .375, SPRING + r * math.sin(a)), (1, 0, 0), (0, 0, 1), i, .12, glow, .008)
    for sx in (-1, 1):
        for y in (-1, 1):
            d.glyph(mb, (sx * 1.2, y * .375, 1.5), (1, 0, 0), (0, 0, 1), 2 + (sx > 0) * 3, .26, glow, .013)
    orn = th["ornament"]
    kz = SPRING + OUT_R + .05
    for y in (-1, 1):
        if orn == "skull":
            d.ell(mb, (0, y * .43, kz), (.19, .05, .22), 10, 5, "#D8CDB0")
            d.ell(mb, (0, y * .45, kz - .2), (.12, .04, .08), 8, 4, "#D8CDB0")
            for s in (-1, 1):
                d.ell(mb, (s * .075, y * .47, kz + .03), (.05, .02, .055), 6, 3, "#1A1612")
            d.ell(mb, (0, y * .47, kz - .06), (.025, .02, .035), 6, 3, "#1A1612")
        elif orn == "anchor":
            wm.sweep(mb, [(0, y * .45, kz + .2), (0, y * .45, kz - .22)], [(.03, .02)] * 2, 6, "#BF9441")
            wm.sweep(mb, [(-.18, y * .45, kz - .12), (-.12, y * .45, kz - .22), (0, y * .45, kz - .26), (.12, y * .45, kz - .22),
                          (.18, y * .45, kz - .12)], [(.028, .02)] * 5, 6, "#BF9441")
            d.tube(mb, (-.12, y * .45, kz + .1), (.12, y * .45, kz + .1), [(0, .022, .022), (1, .022, .022)], 6, "#BF9441")
            d.ell(mb, (0, y * .45, kz + .22), (.05, .03, .05), 8, 4, "#BF9441")
        else:
            d.ell(mb, (0, y * .45, kz), (.16, .03, .16), 12, 5, "#C9A24A")
            for k in range(12):
                a = 2 * math.pi * k / 12
                ln = .27 if k % 2 == 0 else .22
                wm.prism(mb, [(-.025, 0), (.025, 0), (0, ln - .16)], (.16 * math.cos(a), y * .45, kz + .16 * math.sin(a)),
                         (-math.sin(a), 0, math.cos(a)), (math.cos(a), 0, math.sin(a)), .02, "#C9A24A")
    if theme == "crypt":
        for sx in (-1, 1):
            d.vine(mb, rng, base, sx * (IN_R + .38 + rng.uniform(-.2, .2)), -.43, top - .1, rng.uniform(1.4, 2.0), -1, 5)
            d.ell(mb, (sx * 1.38, .1, .45), (.22, .18, .25), 8, 4, base["moss"])
        d.rb(mb, rng, (-IN_R - .38 + .02, 0, top + .08), (.5, .6, .12), base["moss"], bw=.03, jit=.02)
        for _ in range(5):
            a = rng.uniform(0, 6.28)
            d.rb(mb, rng, (1.5 * math.cos(a), 1.0 * math.sin(a), .34), (.2, .18, .14), stone[1], bw=.025, jit=.015,
                 yaw=math.degrees(a))
        for _ in range(3):
            x = rng.uniform(-1.3, 1.3)
            d.tube(mb, (x - .14, -.7, .4), (x + .14, -.66, .43), [(0, .03, .03), (.5, .022, .022), (1, .03, .03)], 6,
                   base["accent"])
    elif theme == "bastion":
        for sx in (-1, 1):
            for zb in (1.0, 1.9):
                for y in (-1, 1):
                    mb.box((sx * (IN_R + .38), y * .38, zb), (.74, .04, .12), d.IRON)
                    for k in (-1, 1):
                        d.ell(mb, (sx * (IN_R + .38) + k * .24, y * .405, zb), (.025, .02, .025), 6, 3, d.IRON_D)
            for _ in range(8):
                d.ell(mb, (sx * (IN_R + .38) + rng.uniform(-.3, .3), -.4, rng.uniform(.4, 1.6)),
                      (rng.uniform(.04, .07), .035, .04), 6, 3, base["accent"])
            wm.sweep(mb, [(sx * 1.4 + .03 * math.sin(i * 2), -.44, 2.0 - .3 * i) for i in range(6)], [(.04, .007)] * 6, 5,
                     "#2E5A3A", side=(1, 0, 0))
        for k in range(3):
            d.tube(mb, (-.6 + k * .5, -.9, .32), (-.6 + k * .5, -.9, .32 + .18 + .05 * k), [(0, .05, .05), (1, .015, .015)], 5,
                   "#C86A5A")
    else:
        for sx in (-1, 1):
            for y in (-1, 1):
                mb.box((sx * (IN_R + .38), y * .39, 1.4), (.74, .03, .05), d.GOLD)
                mb.box((sx * (IN_R + .38), y * .39, 2.0), (.74, .03, .05), d.GOLD)
            d.tube(mb, (sx * 1.5, 0, top), (sx * 1.5, 0, top + .1), [(0, .17, .17), (1, .15, .15)], 10, "#2A1A12")
            d.flame(mb, sx * 1.5, 0, top + .08, .8)
        for i in range(4):
            d.crack(mb, rng, rng.uniform(-1.4, 1.4), -.44, rng.uniform(1.4, 2.0), -1, 4, "glow_red", .012, .2)
    d.finish(mb, name, base, 1024, emissive=True)
