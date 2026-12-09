"""Off-hands in the kingdom-smithing style of hae/weapon_models.py: shield t1/t2, quiver t1/t2, tome t1/t2.

t1: worn iron, wood, brown leather. t2: steel, dark wood, brass/gold, blue enamel/leather, faint emissive runes
(glow colour -> separate emissive map). Sets: shield_t2 Vanguard (gold cross + red gem like sword_t2), quiver_t2
Windstalker (brass hexagon plates like bow_t2), tome_t2 Dawnwarden (gold sunburst like mace_t2).
Built in metres, scaled by K. Interface (ART-004/005): origin = hold/attach point, shield disc in XY with its face on
+Z (Godot +Y) and grip behind at -Z, quiver body leans along +Z with arrows on top, tome cover faces +Z with the spine
toward -X. 1024 painted albedo + normal + ORM. shield_t1: militia plank shield (worn iron, wood, rawhide, blue cord).
"""
import math

from mathutils import Vector

from hae import common as c
from hae import weapon_models as wm
from hae.weapon_models import (BLUE, BLUE_D, BRASS, GEM_BLUE, GEM_RED, GOLD, HORN, IRON, IRON_D, IRON_E, LEATHER, LEATHER_D,
                               LINEN, STEEL, STEEL_D, STEEL_E, WOOD, WOOD_DARK, bar, ell, prism, ring_band, rune,
                               sweep, tube)

K = 1.25
GLOW = {("shield", 2): 0.3, ("quiver", 2): 0.35, ("tome", 2): 0.4}
PAGE, PAGE_D = "#E6DCBC", "#B9AB82"


def _circ(r, z, n=16):
    return [(r * math.cos(2 * math.pi * i / n), r * math.sin(2 * math.pi * i / n), z) for i in range(n)]


# ---------------------------------------------------------------- shield (Vanguard)

SH_R = 0.33


def _dome(r):
    """Face height of the shield at radius r."""
    k = min(1.0, r / (.86 * SH_R))
    return .07 + .06 * (1 - k * k) ** 1.1


def shield_t1(mb):
    """Militia round shield: seven planed boards (alternating tones, gently dished), rawhide-wrapped rim laced with
    blue-dyed cord, worn iron rim band and two cross straps with rivets, iron boss on a blue-painted flange.
    Same size and back (grip bar, arm strap) as the t2 shield."""
    R = SH_R
    n = 7
    w = 2 * R / n
    for i in range(n):
        xa, xb = -R + i * w + .0015, -R + (i + 1) * w - .0015
        xc = (xa + xb) / 2
        pts = []
        for k in range(7):
            x = xa + (xb - xa) * k / 6
            pts.append((x - xc, -math.sqrt(max(R * R - x * x, 1e-6)) * .985))
        for k in range(7):
            x = xb - (xb - xa) * k / 6
            pts.append((x - xc, math.sqrt(max(R * R - x * x, 1e-6)) * .985))
        z = .013 - .05 * (xc / R) ** 2
        prism(mb, pts, (xc, 0, z), (1, 0, 0), (0, 1, 0), .026, (WOOD, WOOD_DARK, "#6B4A2E")[i % 3])
    dz = lambda x: .013 - .05 * (x / R) ** 2
    rim = [(R * math.cos(2 * math.pi * k / 24), R * math.sin(2 * math.pi * k / 24),
            dz(R * math.cos(2 * math.pi * k / 24))) for k in range(25)]
    sweep(mb, rim, [(.016, .024)] * 25, 8, LEATHER_D, side=(0, 0, 1))
    for k in range(24):
        a = 2 * math.pi * (k + .5) / 24
        z = dz(R * math.cos(a))
        p0 = (R * .975 * math.cos(a), R * .975 * math.sin(a), z + .02)
        p1 = (R * 1.035 * math.cos(a), R * 1.035 * math.sin(a), z + .006)
        bar(mb, p0, p1, .0042, BLUE_D)
    band = [(R * .9 * math.cos(2 * math.pi * k / 24), R * .9 * math.sin(2 * math.pi * k / 24),
             dz(R * .9 * math.cos(2 * math.pi * k / 24)) + .016) for k in range(25)]
    sweep(mb, band, [(.0035, .013)] * 25, 6, IRON_D, side=(0, 0, 1))
    for k in range(12):
        a = 2 * math.pi * k / 12
        ell(mb, (R * .9 * math.cos(a), R * .9 * math.sin(a), dz(R * .9 * math.cos(a)) + .021), (.0075, .0075, .005), 6, 3,
            IRON)
    for ang in (math.radians(35), math.radians(-35)):
        d = Vector((math.cos(ang), math.sin(ang), 0))
        path, radii = [], []
        for k in range(9):
            tt = -1 + 2 * k / 8
            q = d * (tt * R * .86)
            path.append((q.x, q.y, dz(q.x) + .016))
            radii.append((.0035, .017))
        sweep(mb, path, radii, 6, IRON_D, side=(0, 0, 1))
        for tt in (-.78, -.5, .5, .78):
            q = d * (tt * R * .86)
            ell(mb, (q.x, q.y, dz(q.x) + .021), (.007, .007, .005), 6, 3, IRON)
    tube(mb, (0, 0, .023), (0, 0, .031), [(0, .1, .1), (1, .1, .1)], 18, BLUE_D)
    tube(mb, (0, 0, .027), (0, 0, .039), [(0, .094, .094), (1, .086, .086)], 18, IRON_D)
    ell(mb, (0, 0, .041), (.066, .066, .05), 14, 6, IRON)
    for k in range(6):
        a = 2 * math.pi * (k + .5) / 6
        ell(mb, (.08 * math.cos(a), .08 * math.sin(a), .04), (.0075, .0075, .005), 6, 3, IRON_E)
    tube(mb, (0, -.18, -.045), (0, .18, -.045), [(0, .028, .02), (.5, .04, .026), (1, .028, .02)], 8, LEATHER_D, 1)
    for y in (-1, 1):
        mb.box((0, y * .17, -.02), (.06, .05, .03), IRON_D)
    tube(mb, (-.17, 0, -.012), (.17, 0, -.012), [(0, .022, .008), (.5, .026, .01), (1, .022, .008)], 8,
         [(1, LEATHER)], 2)
    for x in (-1, 1):
        mb.box((x * .17, 0, -.008), (.05, .06, .02), IRON_D)


def shield(mb, t):
    if t == 1:
        shield_t1(mb)
        return
    R = SH_R
    z1 = .14
    prof, cols = [], []
    rows = [(0, .8 * R), (.012, .95 * R), (.045, R), (.062, .985 * R), (.068, .9 * R)]
    for k in range(1, 10):
        r = .86 * R * (1 - k / 9) if k < 9 else 0.0
        rows.append((_dome(r) if r > 0 else _dome(0) + .001, r))
    rows[-1] = (_dome(0), 0)
    for z, r in rows:
        prof.append((z / z1, r, r))
        cols.append((z / z1, STEEL_D if z < .012 else (STEEL if z <= .0685 else BLUE)))
    stops, last = [], None
    for tt, col in cols:
        if last is not None and col != last[1]:
            stops.append(last)
        last = (tt, col)
    stops.append((1.0, last[1]))
    tube(mb, (0, 0, 0), (0, 0, z1), prof, 18, stops)
    ring_band(mb, .064, .076, .905 * R, 18, BRASS)
    ring_band(mb, .036, .056, R * 1.004, 18, BRASS)
    ring_band(mb, _dome(.5 * R) - .004, _dome(.5 * R) + .004, .5 * R, 18, GOLD)
    for i in range(16):
        a = 2 * math.pi * i / 16
        ex, ey = (-math.sin(a), math.cos(a), 0), (math.cos(a), math.sin(a), 0)
        o = (.945 * R * math.cos(a), .945 * R * math.sin(a), .0685)
        if i % 2 == 0:
            rune(mb, (o[0], o[1], o[2] + .0006), ex, ey, i // 2, .026, .014, .0013)
        else:
            ell(mb, (o[0], o[1], o[2]), (.0085, .0085, .006), 6, 3, GOLD)
    for i in range(4):
        a = i * math.pi / 2 + math.pi / 4
        s = Vector((-math.sin(a), math.cos(a), 0))
        path, radii = [], []
        for r in (.07, .12, .17, .22, .26, .285):
            path.append((r * math.cos(a), r * math.sin(a), _dome(r) + .002))
            radii.append((.016 - .003 * (r - .07) / .22, .0035))
        sweep(mb, path, radii, 5, GOLD, side=s)
        a2 = a + math.pi / 4
        rr = .19
        o = Vector((rr * math.cos(a2), rr * math.sin(a2), _dome(rr) + .004))
        emb = [(-.03, .036), (.03, .036), (.03, 0), (0, -.048), (-.03, 0)]
        ex = Vector((-math.sin(a2), math.cos(a2), 0))
        ey = Vector((math.cos(a2), math.sin(a2), 0))
        prism(mb, [(x * 1.18, y * 1.18 - .003) for x, y in emb], o, ex, ey, .004, GOLD)
        prism(mb, emb, o + Vector((0, 0, .0022)), ex, ey, .004, BLUE_D)
        ell(mb, o + Vector((0, 0, .008)), (.0075, .0075, .004), 6, 3, GEM_BLUE if i % 2 else GEM_RED)
    ell(mb, (0, 0, _dome(0) + .012), (.062, .062, .036), 12, 5, STEEL_E)
    ring_band(mb, _dome(0) - .004, _dome(0) + .012, .066, 12, BRASS)
    ell(mb, (0, 0, _dome(0) + .042), (.022, .022, .014), 10, 5, GOLD)
    ell(mb, (0, 0, _dome(0) + .05), (.011, .011, .009), 8, 4, GEM_RED)
    for i in range(8):
        a = 2 * math.pi * (i + .5) / 8
        ell(mb, (.052 * math.cos(a), .052 * math.sin(a), _dome(0) + .018), (.0065, .0065, .005), 5, 3, GOLD)
    tube(mb, (0, -.18, -.045), (0, .18, -.045), [(0, .028, .02), (.5, .04, .026), (1, .028, .02)], 8, LEATHER_D, 1)
    for y in (-1, 1):
        mb.box((0, y * .17, -.02), (.06, .05, .03), BRASS)
    tube(mb, (-.17, 0, -.012), (.17, 0, -.012), [(0, .022, .008), (.5, .026, .01), (1, .022, .008)], 8,
         [(1, LEATHER)], 2)
    for x in (-1, 1):
        mb.box((x * .17, 0, -.008), (.05, .06, .02), BRASS)


# ---------------------------------------------------------------- quiver (Windstalker)

Q0, Q1 = Vector((-.03, .08, -.2)), Vector((.07, .08, .3))
QD = (Q1 - Q0).normalized()
QU = QD.cross(Vector((0, 1, 0))).normalized()
QV = QD.cross(QU)
QR = [(0, .05), (.05, .058), (.45, .066), (.85, .072), (1, .077)]


def _qr(tt):
    for (a, ra), (b, rb) in zip(QR, QR[1:]):
        if a <= tt <= b:
            return ra + (rb - ra) * (tt - a) / (b - a)
    return QR[-1][1]


def _qpoint(tt, ang, lift=0.0):
    """Point on the quiver body at fraction tt along the axis and angle ang (0 = +QV side), lifted outward."""
    r = _qr(tt) + lift
    return Q0 + (Q1 - Q0) * tt + QU * (r * 1.08 * math.sin(ang)) + QV * (r * math.cos(ang))


def _qframe(tt, ang):
    """(origin, tangent, axis, outward) for plates lying on the body."""
    o = _qpoint(tt, ang)
    out = (QU * math.sin(ang) * 1.0 + QV * math.cos(ang)).normalized()
    tan = QD.cross(out).normalized()
    ax = (QD - out * QD.dot(out)).normalized()
    return o, tan, ax, out


def arrow_top(mb, base, direction, length, shaft, vane_a, vane_b):
    d = Vector(direction).normalized()
    top = Vector(base) + d * length
    mb.tube(base, top, [(0, .0055, .0055), (1, .0055, .0055)], 6, [(0, "x")], [(.8, shaft), (1, "#5A3720")], 1)
    ref = Vector((1, 0, 0)) if abs(d.x) < .9 else Vector((0, 1, 0))
    ex = d.cross(ref).normalized()
    for k in range(3):
        a = 2 * math.pi * k / 3 + .4
        side = (ex * math.cos(a) + d.cross(ex) * math.sin(a)).normalized()
        o = top - d * .095 + side * .006
        pts = [(0, 0), (.034, 0), (.048, .018), (.04, .06), (.008, .08), (0, .06)]
        prism(mb, [(-x * .5 * (1 if True else 0) + .0, y) for x, y in pts], o, side, d, .0016,
              vane_a if k < 2 else vane_b)


def quiver(mb, t):
    t2 = t == 2
    body = BLUE if t2 else LEATHER
    trim = BRASS if t2 else IRON_D
    arrows = [(.025, .01, .5, .17), (-.022, .012, .45, .2), (.01, -.027, .4, .15), (-.012, .03, .44, .22),
              (.032, -.014, .38, .13), (-.03, -.012, .42, .18)]
    tube(mb, Q0, Q1, [(a, r, r * .86) for a, r in QR], 16,
         [(.04, trim), (.93, body), (1.0, trim)], 2)
    tube(mb, Q0 - QD * .06, Q0 + QD * .02, [(0, 0, 0), (.3, .02, .018), (1, .05, .043)], 10, trim)
    ell(mb, Q0 - QD * .068, (.013, .013, .013), 8, 4, GOLD if t2 else IRON)
    tube(mb, Q0 + (Q1 - Q0) * .9, Q1 + QD * .012, [(0, .074 * 1.0, .064), (.2, .078, .068), (1, .0795, .0685)],
         16, trim)
    for tt in (.3, .66):
        tube(mb, Q0 + (Q1 - Q0) * (tt - .015), Q0 + (Q1 - Q0) * (tt + .015),
             [(0, _qr(tt) * 1.025, _qr(tt) * .88), (1, _qr(tt) * 1.025, _qr(tt) * .88)], 16,
             LEATHER_D if not t2 else BLUE_D)
        o, tan, ax, out = _qframe(tt, 0)
        mb.box(o + out * .002 + tan * 0, (.026, .01, .03), trim, taper=.002)
    for k, (dx, dy, tt, ext) in enumerate(arrows):
        base = Q0 + (Q1 - Q0) * .6 + QU * dx + QV * dy
        top_len = .7 * (1 - .6) + ext + .05 + .06 * (k % 3)
        d = (QD + QU * dx * 1.6 + QV * dy * 1.6).normalized()
        va, vb = (("cloth_blue", "lightest") if t2 else ("#D8D1BC", "#B5AD97"))
        arrow_top(mb, base, d, .47, "#D8C9A0", va, vb)
    if t2:
        centers = [(.3, 0), (.5, 0), (.7, 0), (.4, .52), (.6, .52), (.4, -.52), (.6, -.52)]
        for i, (tt, ang) in enumerate(centers):
            o, tan, ax, out = _qframe(tt, ang)
            o = o + out * .003
            hexp = [(.034 * math.cos(math.pi / 3 * k + math.pi / 6), .034 * math.sin(math.pi / 3 * k + math.pi / 6))
                    for k in range(6)]
            hexp2 = [(x * .76, y * .76) for x, y in hexp]
            prism(mb, hexp, o, tan, ax, .0045, BRASS)
            prism(mb, hexp2, o + out * .0016, tan, ax, .0045, BLUE_D)
            rune(mb, o + out * .0048, tan, ax, i, .026, .014, .0012)
        for tt, ang in ((.18, .0), (.82, .0), (.18, 2.6), (.82, 2.6), (.18, -2.6), (.82, -2.6)):
            o, tan, ax, out = _qframe(tt, ang)
            ell(mb, o + out * .002, (.0085, .0085, .0085), 6, 3, GOLD)
    else:
        for tt, ang in ((.2, 0.5), (.8, -.5), (.2, -.5), (.8, .5)):
            o, tan, ax, out = _qframe(tt, ang)
            ell(mb, o + out * .002, (.007, .007, .007), 6, 3, IRON)


# ---------------------------------------------------------------- tome (Dawnwarden)

def _band_y(mb, x, z, y0, y1, r, col):
    tube(mb, (x, y0, z), (x, y1, z), [(0, r, r), (.2, r * 1.04, r * 1.04), (.8, r * 1.04, r * 1.04), (1, r, r)], 12, col)


def tome(mb, t):
    t2 = t == 2
    cover = BLUE if t2 else LEATHER
    cover_d = BLUE_D if t2 else LEATHER_D
    metal = BRASS if t2 else IRON_D
    mb.box((.0, 0, .05), (.2, .28, .046), PAGE, taper=.002)
    for z in (.0285, .0715):
        mb.box((.003, 0, z), (.215, .3, .014), cover, taper=.003)
    tube(mb, (-.105, -.15, .05), (-.105, .15, .05), [(0, .036, .036), (.04, .037, .037), (.96, .037, .037),
                                                     (1, .036, .036)], 14, cover, 2)
    for y in (-.1, 0, .1):
        _band_y(mb, -.105, .05, y - .008, y + .008, .0385, cover_d if not t2 else GOLD)
    for k in range(5):
        z = .033 + .0085 * k
        bar(mb, (.1005, -.136, z), (.1005, .136, z), .0007, PAGE_D)
        bar(mb, (-.095, .1405, z), (.098, .1405, z), .0007, PAGE_D)
        bar(mb, (-.095, -.1405, z), (.098, -.1405, z), .0007, PAGE_D)
    for sy in (-1, 1):
        for z, sz in ((.0285, -1), (.0715, 1)):
            pts = [(0, 0), (.045, 0), (.045, .008), (.008, .008), (.008, .045), (0, .045)]
            prism(mb, pts, (.1105, sy * .15, z + sz * .0075), (-1, 0, 0), (0, -sy, 0), .0035, metal)
    if t2:
        zc = .0785
        ell(mb, (0, 0, zc + .004), (.044, .044, .01), 18, 5, GOLD)
        ell(mb, (0, 0, zc + .011), (.02, .02, .009), 10, 4, GEM_BLUE)
        for i in range(16):
            a = 2 * math.pi * i / 16
            ln = .074 if i % 2 == 0 else .06
            ex = (-math.sin(a), math.cos(a), 0)
            ey = (math.cos(a), math.sin(a), 0)
            w = .0085 if i % 2 == 0 else .006
            o = (.044 * math.cos(a), .044 * math.sin(a), zc + .0015)
            prism(mb, [(-w, 0), (w, 0), (0, ln - .044)], o, ex, ey, .0025, GOLD)
        for i in range(8):
            a = 2 * math.pi * (i + .5) / 8
            ex = (-math.sin(a), math.cos(a), 0)
            ey = (math.cos(a), math.sin(a), 0)
            rune(mb, (.092 * math.cos(a) * .86 + 0, .092 * math.sin(a) * 1.0, zc + .0006), ex, ey, i, .016, .009, .001)
        for y in (-1, 1):
            ell(mb, (.082, y * .115, zc + .002), (.0065, .0065, .0045), 6, 3, GEM_RED)
            ell(mb, (-.07, y * .115, zc + .002), (.0065, .0065, .0045), 6, 3, GEM_RED)
        mb.box((.108, 0, .05), (.012, .05, .05), BRASS, taper=.0015)
        ell(mb, (.116, 0, .05), (.0045, .0085, .0085), 8, 4, GEM_RED)
    else:
        ell(mb, (0, 0, .0785 + .003), (.03, .03, .007), 12, 4, IRON)
        for i in range(4):
            a = math.pi / 2 * i + math.pi / 4
            ell(mb, (.046 * math.cos(a), .046 * math.sin(a), .0785 + .002), (.007, .007, .005), 6, 3, IRON)
        tube(mb, (.105, -.0125, .058), (.105, .0125, .058), [(0, .0075, .007), (1, .0075, .007)], 6, IRON_D)
        mb.box((.0, 0, .0795), (.205, .026, .005), LEATHER_D)
        mb.box((.104, 0, .05), (.011, .03, .05), LEATHER_D)
        ell(mb, (.112, 0, .05), (.004, .008, .008), 8, 4, IRON)
        prism(mb, [(-.006, 0), (.006, 0), (.006, -.07), (0, -.08), (-.006, -.07)], (.04, -.1405, .05), (1, 0, 0),
              (0, 1, 0), .0025, "cloth_red")


BUILDERS = {"shield": shield, "quiver": quiver, "tome": tome}


def build(kind: str, tier: int, name: str) -> None:
    """Build one off-hand GLB at the --out path (static, one baked material, optional rune emissive map)."""
    c.reset_scene()
    wm.CUR["b"] = [(0, "x")]
    mb = c.MeshBuilder()
    mb.bevel_boxes = True
    BUILDERS[kind](mb, tier)
    for v in mb.bm.verts:
        v.co *= K
    obj = mb.to_object(name, skinned=False)
    obj.data.materials.append(c.painted_vertex_material(f"mat_{name}", noise_scale=8.0))
    c.finalize(obj)
    c.smart_uv(obj)
    glow = GLOW.get((kind, tier), 0.0)
    wm._glow_attribute(obj)
    c.bake_albedo(obj, wm.SIZE, wear=f"t{tier}", edge_wear=0.55, pbr="full")
    if glow:
        wm._glow_map(obj, glow)
    for a in ("Col", "Glow"):
        obj.data.color_attributes.remove(obj.data.color_attributes[a])
    c.STATE.update(pbr=True, wind=False)
    print(f"[hae] tris={c.tri_count()} tex={wm.SIZE} glow={glow}")
    c.export_glb(c.parse_out())
