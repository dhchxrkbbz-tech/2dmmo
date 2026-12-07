"""The 22 armor bases fitted to the hero (toolkit: hae/armor_fit.py + hae/armor_kit.py).

Themes: *_a heavy (warrior / cleric: plate, mail, tabard), *_b light (ranger: leather, hoods, bracers);
t1 plain / worn iron + leather + linen, t2 noble steel + blue + gold. Set motifs (shared/data/sets.json):
Vanguard (sword_t2 / shield_t2: gold shield badge, blue gem, scrolled guard) on helmet_t2_a + chest_t2_a;
Windstalker (bow_t2: dark wood, blue bands, brass hexagon limb plates) on helmet_t2_b + chest_t2_b;
Dawnwarden (mace_t2: brass flanges as a sunburst, blue gems) on gloves_t2_a + boots_t2_a.
Uniques glow only through rune / eye geometry in glow-palette colours (separate emissive map).
"""
import math

from mathutils import Vector

from hae import armor_fit as F
from hae import armor_kit as K
from hae.armor_kit import (BLUE, BLUE_D, BRASS, DARK, GEM_BLUE, GEM_RED, GOLD, HOOD, HOOD_D, IRON, IRON_D,
                           LEATHER, LEATHER_D, LEATHER_L, LINEN, LINEN_D, MAIL, MAIL_D, SIDES, SOLE, STEEL,
                           STEEL_D, STEEL_L, TAU)

SHROUD, SHROUD_L, BONE, BONE_D = "#221B2C", "#382D47", "#B3A88E", "#7A715F"
VERD, VERD_D, BRONZE, PEARL, CORAL = "#3E6A5F", "#27443D", "#6B5636", "#C4BEAB", "#8A4A3C"
CHAR, CHAR_L, EMBER_CLOTH = "#272323", "#3D3532", "#4A1F19"
STONE, STONE_D, STONE_L = "#7A705C", "#4E463A", "#968A72"
VIOLET, CYAN, AMBER, RED = "glow_violet", "glow_cyan", "glow_amber", "glow_red"


def ribbed(a, b, every=2):
    """Row-striped colour (mail rows, quilting)."""
    return lambda i, j: a if i % every else b


def quilted(a, b, every=3):
    return lambda i, j: b if j % every == 0 else a


def ztop(lo, hi, p=4):
    return lambda th: hi - (hi - lo) * abs(math.sin(th)) ** p


def ridge(k, w=0.28, rows=None):
    """Front centre ridge offset for breastplates (theta measured from the front)."""
    def f(i, j, u, th):
        a = math.atan2(math.sin(th), math.cos(th))
        return k * F.gauss(a, w) * (0.4 + 0.6 * math.sin(math.pi * min(1.0, u * 1.1)))
    return f


def with_off(off, extra):
    return lambda i, j, u, v: off + extra(i, j, u, v)


def tangent_frame(n):
    n = Vector(n).normalized()
    ex = Vector((0, 0, 1)).cross(n)
    ex = ex.normalized() if ex.length > 1e-4 else Vector((1, 0, 0))
    return ex, n.cross(ex).normalized()


def shield_badge(col, gem=None, scale=1.0):
    def put(mb, p, n):
        ex, ey = tangent_frame(n)
        k = 2.6 * scale
        pts = [(-.013 * k, .013 * k), (.013 * k, .013 * k), (.013 * k, 0), (0, -.019 * k), (-.013 * k, 0)]
        F.prism(mb, pts, p, ex, ey, 0.005, col, bulge=0.004)
        inner = [(x * 0.62, y * 0.62 + 0.004 * k) for x, y in pts]
        F.prism(mb, inner, p + n * 0.0045, ex, ey, 0.002, BLUE)
        if gem:
            F.ell(mb, p + n * 0.007 + ey * 0.008 * k, (0.008 * scale, 0.008 * scale, 0.005), 8, 3, gem, (ex, ey, n))
    return put


def sunburst(col, gem, rays=10, r0=0.022, r1=0.05, gems4=True, lo=False):
    """Dawnwarden motif: mace_t2 flanges laid out as a rising sun, blue gem centre (lo: small, fewer tris)."""
    def put(mb, p, n):
        ex, ey = tangent_frame(n)
        for k in range(rays):
            a = TAU * k / rays
            d = ex * math.cos(a) + ey * math.sin(a)
            t = ex * -math.sin(a) + ey * math.cos(a)
            r = r1 if k % 2 == 0 else r1 * 0.72
            F.prism(mb, [(r0 * 0.8, -0.009), (r, 0.0), (r0 * 0.8, 0.009)], p, d, t, 0.004, col)
        F.ell(mb, p, (r0, r0, 0.008), *((8, 2) if lo else (12, 4)), col, (ex, ey, n))
        F.ell(mb, p + n * 0.006, (r0 * 0.55, r0 * 0.55, 0.006), *((6, 2) if lo else (8, 3)), gem, (ex, ey, n))
        if gems4:
            for k in range(4):
                a = TAU * (k + 0.5) / 4
                q = p + (ex * math.cos(a) + ey * math.sin(a)) * (r1 * 0.75)
                F.ell(mb, q + n * 0.003, (0.0055, 0.0055, 0.004), 6, 3, GEM_BLUE, (ex, ey, n))
    return put


def hex_plate(mb, p, along, n, length, col, w=1.0):
    """Windstalker motif: elongated hexagon brass plate (bow_t2 limb plates)."""
    along = Vector(along).normalized()
    side = Vector(n).cross(along).normalized()
    L = length / 2
    pts = [(-.009 * w, -L), (.009 * w, -L), (.013 * w, 0), (.009 * w, L), (-.009 * w, L), (-.013 * w, 0)]
    F.prism(mb, pts, p, side, along, 0.004, col, bulge=0.002)


def rune_row(mb, P, ctr, i, js, col, h=0.03, w=0.003, wrap=True, out=0.002):
    for k, j in enumerate(js):
        n = K.nrm(P, ctr, i, j, wrap)
        ey = (P[min(i + 1, len(P) - 1)][j] - P[max(i - 1, 0)][j]).normalized() * -1
        ex = n.cross(ey).normalized()
        F.rune(mb, P[i][j] + n * out, ex, ey, k + j, h, w, col)


def crack(mb, P, ctr, pts_ij, col, w=0.004, wrap=True):
    """Glowing crack line through grid vertices (ember / stone seams)."""
    path = []
    for i, j in pts_ij:
        i, j = min(i, len(P) - 1), j % len(P[0])
        n = K.nrm(P, ctr, i, j, wrap)
        path.append((P[i][j] + n * 0.0015, n))
    for (a, na), (b, nb) in zip(path, path[1:]):
        F.bar(mb, a, b, w, col, na)


# ================================================================== CHESTS

def chest_t1_a(mb, H):
    """Mail Hauberk: quilted linen gambeson, riveted mail shirt with split skirt, iron spaulders."""
    K.torso_layer(mb, H, 1.36, 1.565, 0.009, quilted(LINEN, LINEN_D), rows=4, n=18)
    K.torso_layer(mb, H, 0.96, 1.44, 0.016, ribbed(MAIL, MAIL_D), rows=9, n=18,
                  ztop=ztop(1.33, 1.46))
    for s_, s in SIDES:
        K.sleeve(mb, H, s, 0.0, 1.04, 0.012, ribbed(MAIL, MAIL_D), rows=6, n=12)
        K.skirt(mb, H, s, 0.985, 0.74, -35, 95, 0.03, ribbed(MAIL, MAIL_D), rows=6, cols=6, hang=0.002)
        K.skirt(mb, H, s, 0.985, 0.75, 100, 230, 0.03, ribbed(MAIL, MAIL_D), rows=6, cols=6, hang=0.002)
        K.pauldron(mb, H, s, [(0.68, 1.02, 0.034)], IRON, None, dome=(0.1, 0.72, 0.03), rivet=IRON_D, n=14)
    K.belt(mb, H, 1.03, 0.05, 0.034, LEATHER, buckle=IRON_D, pouch=LEATHER)
    P, ctr = K.neck_guard(mb, H, 1.565, 1.50, 0.016, 0.03, LINEN, rows=3, n=16, zone="neck+torso")


def chest_t1_b(mb, H):
    """Hide Jerkin: laced leather jerkin, shoulder caps, short split leather skirt, bandolier."""
    P, ctr, _ = K.torso_layer(mb, H, 0.97, 1.555, 0.011, lambda i, j: LEATHER_L if j in (5, 6, 12, 13) else LEATHER,
                              rows=10, n=18)
    lace = [(1.10 + 0.05 * k, 0) for k in range(8)]
    mb.part(K.TZ)
    for k in range(7):
        z0, z1 = 1.12 + 0.05 * k, 1.17 + 0.05 * k
        for sx in (1, -1):
            o0, d0 = K.torso_od()(z0, math.radians(-7 * sx))
            o1, d1 = K.torso_od()(z1, math.radians(7 * sx))
            r0 = H.far(K.TZ, o0, d0, 0.4) or 0.12
            r1 = H.far(K.TZ, o1, d1, 0.4) or 0.12
            F.bar(mb, o0 + d0 * (r0 + 0.016), o1 + d1 * (r1 + 0.016), 0.004, LINEN_D, d0)
    for s_, s in SIDES:
        K.sleeve(mb, H, s, 0.0, 1.04, 0.012, LEATHER, rows=4, n=12)
        K.shoulder_cap(mb, H, s, LEATHER_L, LEATHER_D, off=0.022)
        K.skirt(mb, H, s, 0.99, 0.76, -30, 90, 0.026, LEATHER, rows=4, cols=5, trim=LEATHER_D)
        K.skirt(mb, H, s, 0.99, 0.78, 95, 215, 0.026, LEATHER, rows=4, cols=5, trim=LEATHER_D)
    K.belt(mb, H, 1.035, 0.045, 0.026, LEATHER_D, buckle=IRON, pouch=LEATHER_L)
    K.strap(mb, H, [(1.49, -150), (1.46, -40), (1.30, 0), (1.12, 35), (1.02, 70), (1.0, 120), (1.12, 170),
                    (1.32, 200), (1.47, 215)], 0.03, 0.04, LEATHER_D, buckle=IRON)


def _vanguard_plate(mb, H, steel, trim, rivet_col, ridge_k=0.016):
    P, ctr, od = K.torso_layer(mb, H, 1.0, 1.5, with_off(0.022, ridge(ridge_k)), steel, rows=8, n=20,
                               plate=(1, 1, 2), thick=0.007, ztop=ztop(1.37, 1.51), bands=(trim, trim), bw=0.045)
    K.rivets(mb, P, ctr, 2, range(1, 20, 3), 0.0055, rivet_col, out=0.001)
    return P, ctr


def chest_t2_a(mb, H):
    """Vanguard Cuirass: ridged steel breastplate with gold rolled edges and shield badge, mail sleeves,
    laminated pauldrons and tassets, blue tabard with gold border, blue cloak."""
    K.torso_layer(mb, H, 1.30, 1.55, 0.012, ribbed(MAIL, MAIL_D), rows=4, n=16, thick=0.0)
    P, ctr = _vanguard_plate(mb, H, STEEL, GOLD, GOLD)
    i = 6
    n = K.nrm(P, ctr, i, 0)
    mb.part("torso", rigid=1.0)
    shield_badge(GOLD, GEM_BLUE, 1.0)(mb, P[i][0] + n * 0.004, n)
    K.torso_layer(mb, H, 1.53, 1.595, 0.016, STEEL, rows=3, n=16, plate=(1, 1, 2), thick=0.006, bands=(None, GOLD),
                  lip=1, zone="neck", part_zone="neck+torso")
    for s_, s in SIDES:
        K.sleeve(mb, H, s, 0.0, 1.04, 0.012, ribbed(MAIL, MAIL_D), rows=5, n=10)
        K.pauldron(mb, H, s, [(0.68, 1.0, 0.037), (0.95, 1.28, 0.043)], STEEL, GOLD,
                   dome=(0.1, 0.74, 0.032), rivet=GOLD, n=10)
        K.skirt(mb, H, s, 0.99, 0.72, -12, 105, 0.034, STEEL, rows=3, cols=5, plates=2, step=0.007, trim=GOLD)
    K.belt(mb, H, 1.0, 0.045, 0.04, LEATHER_D, buckle=GOLD, n=18)
    K.tabard(mb, H, 0.985, 0.57, 0.085, 0.044, BLUE, GOLD, rows=6, cols=3, emblem=shield_badge(GOLD, None, 0.9))
    chain, _, _ = K.cloak(mb, H, BLUE, GOLD, z_bottom=0.5, lining=BLUE_D, cols=7, folds=0.035)
    K.cloak_clasps(mb, H, GOLD, GEM_BLUE)
    return chain


def chest_t2_b(mb, H):
    """Windstalker Brigandine: blue cloth brigandine studded with brass, leather shoulder lames, brass
    hexagon limb plates down the chest, split leather skirt over blue cloth strips, short hooded-cut cloak."""
    P, ctr, _ = K.torso_layer(mb, H, 0.98, 1.54, 0.014, BLUE_D, rows=8, n=18, plate=(0, 1, 1),
                              bands=(None, LEATHER_D), ztop=ztop(1.44, 1.55))
    for i in range(2, 8, 2):
        K.rivets(mb, P, ctr, i, [j for j in range(18) if j % 2 == i // 2 % 2 and j not in (0, 9)], 0.0045, BRASS)
    mb.part(K.TZ, rigid=1.0)
    for j, ln in ((17, 0.06), (0, 0.1), (1, 0.06)):
        n = K.nrm(P, ctr, 6, j)
        hex_plate(mb, P[6][j] + n * 0.004, P[7][j] - P[5][j], n, ln, BRASS, w=1.2 if j == 0 else 1.0)
    for s_, s in SIDES:
        K.sleeve(mb, H, s, 0.0, 1.04, 0.012, LEATHER, rows=4, n=10)
        K.pauldron(mb, H, s, [(0.7, 1.0, 0.03)], LEATHER, BRASS, dome=(0.1, 0.74, 0.026), n=12)
        K.skirt(mb, H, s, 0.995, 0.70, -20, 80, 0.03, BLUE, rows=4, cols=4)
        K.skirt(mb, H, s, 0.995, 0.72, -10, 120, 0.036, LEATHER, rows=4, cols=5, plates=2, step=0.005, trim=BRASS)
        K.skirt(mb, H, s, 0.995, 0.72, 135, 225, 0.03, LEATHER, rows=4, cols=4)
    K.belt(mb, H, 1.03, 0.05, 0.036, LEATHER_D, buckle=BRASS, studs=BRASS)
    chain, _, _ = K.cloak(mb, H, BLUE, BRASS, z_bottom=0.72, widen=0.3, back=0.15, lining=BLUE_D)
    K.cloak_clasps(mb, H, BRASS, GEM_BLUE)
    return chain


def chest_lich_shroud(mb, H):
    """Lich's Shroud: tattered grave-robe over a bone ribcage plate, bone-spiked mantle, violet runes,
    ragged spectral cloak."""
    K.torso_layer(mb, H, 0.97, 1.56, 0.012, SHROUD, rows=9, n=18)
    mb.part(K.TZ, rigid=0.6)
    od = K.torso_od()
    for k in range(4):
        z = 1.40 - 0.07 * k
        for sx in (1, -1):
            pts = []
            for a in (6, 22, 40, 58, 72):
                o, d = od(z - 0.0006 * a, math.radians(sx * a))
                r = H.far(K.TZ, o, d, 0.4) or 0.13
                pts.append(o + d * (r + 0.024))
            F.sweep(mb, pts[:4], [(0.009, 0.006)] * 3 + [(0.004, 0.004)], 4, BONE)
    spine = []
    for z in F.lin(1.45, 1.10, 6):
        o, d = od(z, 0.0)
        spine.append(o + d * ((H.far(K.TZ, o, d, 0.4) or 0.12) + 0.028))
    F.sweep(mb, spine, (0.012, 0.009), 6, BONE_D)
    for s_, s in SIDES:
        K.sleeve(mb, H, s, 0.0, 1.04, 0.014, SHROUD_L, rows=5, n=10, flare=lambda u: 0.035 * max(0.0, u - 0.5) / 0.54)
        K.pauldron(mb, H, s, [(0.7, 1.05, 0.034)], SHROUD_L, BONE_D, dome=(0.1, 0.75, 0.03), n=10,
                   spike=([1, 4, 7], 0.09, BONE))
        K.skirt(mb, H, s, 0.99, 0.46, -40, 100, 0.03, SHROUD, rows=6, cols=6, zigzag=0.02, flare=0.06)
        Ps = K.skirt(mb, H, s, 0.99, 0.44, 100, 235, 0.03, SHROUD, rows=6, cols=6, zigzag=0.02, flare=0.06)
        P, ctr = Ps[0]
        rune_row(mb, P, ctr, 1, [1, 3], VIOLET, h=0.05, w=0.005, wrap=False)
    Pb, cb = K.belt(mb, H, 1.03, 0.06, 0.032, SHROUD_L)
    rune_row(mb, Pb, cb, 1, range(1, 22, 5), VIOLET, h=0.035, w=0.0045)
    K.neck_guard(mb, H, 1.58, 1.47, 0.03, 0.07, SHROUD_L, rows=3, n=14, front=False)
    chain, Pc, cc = K.cloak(mb, H, SHROUD, None, z_bottom=0.36, widen=0.7, tatter=0.07, back=0.24,
                            lining=SHROUD_L)
    mb.part("torso", wfun=F.cloak_weights(chain))
    for j in (2, 5, 8):
        P2 = Pc
        F.bar(mb, P2[2][j] + Vector((0, 0.006, 0)), P2[6][j] + Vector((0, 0.006, 0)), 0.004, VIOLET, (0, 1, 0))
    K.cloak_clasps(mb, H, BONE, CYAN)
    return chain


def chest_cinder_cuirass(mb, H):
    """Cinder Cuirass: blackened plate split by glowing ember seams, spiked heavy pauldrons, charred cloak."""
    K.torso_layer(mb, H, 1.30, 1.55, 0.012, CHAR_L, rows=4, n=16, thick=0.0)
    P, ctr = _vanguard_plate(mb, H, CHAR, CHAR_L, CHAR_L, ridge_k=0.022)
    mb.part(K.TZ, rigid=0.0)
    crack(mb, P, ctr, [(1, 2), (2, 1), (3, 1), (4, 0), (5, 21), (6, 20), (7, 20)], RED)
    crack(mb, P, ctr, [(2, 5), (3, 4), (4, 4), (5, 3), (6, 3)], AMBER)
    crack(mb, P, ctr, [(1, 17), (2, 18), (3, 18), (4, 19)], RED)
    n = K.nrm(P, ctr, 5, 0)
    mb.part(K.TZ, rigid=1.0)
    F.ell(mb, P[5][0] + n * 0.008, (0.03, 0.03, 0.014), 10, 4, CHAR_L, (*tangent_frame(n), n))
    F.ell(mb, P[5][0] + n * 0.017, (0.016, 0.016, 0.008), 8, 3, AMBER, (*tangent_frame(n), n))
    K.torso_layer(mb, H, 1.53, 1.61, 0.02, CHAR, rows=3, n=16, plate=(1, 1, 2), thick=0.006, lip=1, zone="neck", part_zone="neck+torso")
    for s_, s in SIDES:
        K.sleeve(mb, H, s, 0.0, 1.04, 0.012, ribbed(MAIL_D, DARK), rows=5, n=10)
        lam = K.pauldron(mb, H, s, [(0.7, 1.02, 0.042), (0.98, 1.3, 0.05)], CHAR, CHAR_L,
                         dome=(0.1, 0.74, 0.036), spike=([2, 5], 0.11, CHAR_L), n=10)
        Pp, cp = lam[1]
        mb.part(f"upperarm_{s_}+torso", rigid=0.75)
        crack(mb, Pp, cp, [(1, 2), (1, 5), (1, 8)], RED, wrap=False)
        K.skirt(mb, H, s, 0.99, 0.64, -12, 110, 0.036, CHAR, rows=3, cols=5, plates=2, step=0.008, trim=CHAR_L)
    K.belt(mb, H, 1.0, 0.05, 0.042, CHAR_L, buckle=AMBER, n=20)
    K.tabard(mb, H, 0.985, 0.60, 0.08, 0.046, EMBER_CLOTH, CHAR_L, rows=6, cols=3)
    chain, Pc, cc = K.cloak(mb, H, EMBER_CLOTH, None, z_bottom=0.48, widen=0.6, tatter=0.05, lining=CHAR, cols=7)
    mb.part("torso", wfun=F.cloak_weights(chain))
    K.rim(mb, [p + Vector((0, 0.004, 0.004)) for p in Pc[-1]], 0.005, RED, flat=0.6)
    K.cloak_clasps(mb, H, CHAR_L, AMBER)
    return chain


# ================================================================== HELMETS

def _rim(front, side, back, sharp=4.0):
    """Rim polar angle per azimuth (radians): front / side / back values blended smoothly."""
    def f(b):
        c = math.cos(b)
        w_front = max(0.0, c) ** sharp
        w_back = max(0.0, -c) ** 2
        return math.radians(front * w_front + back * w_back + side * (1 - w_front - w_back))
    return f


def helmet_t1_a(mb, H):
    """Iron Nasal Helm: riveted conical spangenhelm with brow band and nasal, mail aventail."""
    tip = lambda i, j, phi, b: 0.022 * max(0.0, 1 - phi / 0.9) ** 2
    P, ctr = K.helm_shell(mb, H, _rim(80, 95, 100), 0.012, IRON, rows=8, n=20, extra=tip)
    band = K.rowpath(P, ctr, 7, 0.003) + [K.rowpath(P, ctr, 7, 0.003)[0]]
    K.rim(mb, band, 0.009, IRON_D, n=4, flat=0.5)
    K.rivets(mb, P, ctr, 6, range(0, 20, 2), 0.005, IRON_D)
    for j in (0, 5, 10, 15):
        K.rim(mb, K.colpath(P, ctr, j, 0.002, iz=range(1, 8)), 0.006, IRON_D, n=4, flat=0.5)
    n = K.nrm(P, ctr, 7, 0)
    nose_top = P[7][0] + n * 0.005
    F.sweep(mb, [nose_top, nose_top + Vector((0, -0.012, -0.05)), nose_top + Vector((0, -0.01, -0.075))],
            [(0.011, 0.004), (0.010, 0.004), (0.008, 0.004)], 4, IRON_D, up=(1, 0, 0))
    K.neck_guard(mb, H, 1.66, 1.50, 0.03, 0.05, ribbed(MAIL, MAIL_D), rows=5, n=18, front=False, z0b=1.7,
                 zone="neck+head+torso")


def _hood(mb, H, col, col_d, trim=None, peak=0.03, mantle=True, face=(70, 112, 125)):
    pk = lambda i, j, phi, b: peak * max(0.0, -math.cos(b)) * max(0.0, 1 - phi / 1.2) + 0.012 * (phi / 2.0)
    P, ctr = K.helm_shell(mb, H, _rim(*face, sharp=2.5), 0.02, col, rows=9, n=20, extra=pk, plate=(1, 1, 3),
                          thick=0.008, lip=2)
    if trim:
        K.rim(mb, K.rowpath(P, ctr, 8, 0.002) + [K.rowpath(P, ctr, 8, 0.002)[0]], 0.006, trim, n=4)
    if mantle:
        K.neck_guard(mb, H, 1.60, 1.46, 0.03, 0.04, col_d, rows=4, n=18, front=True, zone="neck+head+torso", z0b=1.68)
    return P, ctr


def helmet_t1_b(mb, H):
    """Hunter's Hood: grey-green wool hood with a leather brow band and a cowl collar."""
    P, ctr = _hood(mb, H, HOOD, HOOD_D, None)
    i = 5
    K.rim(mb, K.rowpath(P, ctr, i, 0.004) + [K.rowpath(P, ctr, i, 0.004)[0]], 0.008, LEATHER, n=4, flat=0.5)
    K.stitch(mb, K.colpath(P, ctr, 10, 0.002, iz=range(0, 9)), HOOD_D)


def helmet_t2_a(mb, H):
    """Vanguard Helm: closed steel helm with eye slit and breaths, gold brow band with the shield badge,
    gold-edged ridge comb and a blue crest."""
    def comb(i, j, phi, b):
        return 0.008 * F.gauss(math.sin(b), 0.15) * (1 if math.cos(b) < 0.2 or phi < 0.6 else 0.3)
    P, ctr = K.helm_shell(mb, H, _rim(130, 112, 108), 0.016, STEEL, rows=10, n=22, extra=comb, thick=0.007)
    rows = len(P)
    K.rim(mb, K.rowpath(P, ctr, rows - 1, 0.002) + [K.rowpath(P, ctr, rows - 1, 0.002)[0]], 0.006, GOLD, n=4)
    brow = 4
    band = K.rowpath(P, ctr, brow, 0.003)
    K.rim(mb, band + [band[0]], 0.009, GOLD, n=4, flat=0.5)
    mb.part("head", rigid=1.0)
    slit_i = 5
    for j in list(range(19, 22)) + list(range(0, 4)):
        a, b = P[slit_i][j], P[slit_i][(j + 1) % 22]
        n = K.nrm(P, ctr, slit_i, j)
        F.bar(mb, a + n * 0.002, b + n * 0.002, 0.012, DARK, n)
    for j in (19, 20, 2, 3):
        for i in (7, 8):
            n = K.nrm(P, ctr, i, j)
            F.ell(mb, P[i][j] + n * 0.001, (0.004, 0.004, 0.002), 6, 2, DARK, (*tangent_frame(n), n))
    n = K.nrm(P, ctr, 3, 0)
    shield_badge(GOLD, GEM_BLUE, 0.7)(mb, P[3][0] + n * 0.006, n)
    crest = [P[i][11] + K.nrm(P, ctr, i, 11) * 0.012 for i in range(7, -1, -1)] + \
            [P[i][0] + K.nrm(P, ctr, i, 0) * 0.012 for i in range(1, 3)]
    F.sweep(mb, crest, [(0.016, 0.006), (0.028, 0.008), (0.034, 0.008), (0.036, 0.009), (0.034, 0.009),
                        (0.03, 0.008), (0.026, 0.008), (0.02, 0.007), (0.012, 0.006), (0.006, 0.005)], 6, BLUE,
            up=(0, 0, 1))
    K.neck_guard(mb, H, 1.6, 1.50, 0.03, 0.05, STEEL, rows=3, n=18, front=True, z0b=1.68)


def helmet_t2_b(mb, H):
    """Windstalker Hood: deep blue hood with a brass circlet set with a hexagon limb plate and blue gems,
    brass-edged cowl."""
    P, ctr = _hood(mb, H, BLUE_D, BLUE, BRASS, peak=0.02)
    i = 5
    band = K.rowpath(P, ctr, i, 0.004)
    K.rim(mb, band + [band[0]], 0.007, BRASS, n=4, flat=0.5)
    n = K.nrm(P, ctr, i, 0)
    mb.part("head", rigid=1.0)
    hex_plate(mb, P[i][0] + n * 0.007, P[i + 1][0] - P[i - 1][0], n, 0.05, BRASS, w=1.1)
    for j in (4, 16):
        n = K.nrm(P, ctr, i, j)
        F.ell(mb, P[i][j] + n * 0.007, (0.007, 0.007, 0.004), 6, 3, GEM_BLUE, (*tangent_frame(n), n))


def helmet_whisper_cowl(mb, H):
    """Cowl of Whispers: tall peaked spectral hood, face lost in darkness with two cyan eyes, violet runes
    along the hood edge."""
    pk = lambda i, j, phi, b: 0.09 * max(0.0, -math.cos(b) * 0.6 + 0.4) * max(0.0, 1 - phi / 0.9) ** 1.5 +         0.02 * (phi / 2.0) + 0.02 * max(0.0, math.cos(b)) * (phi > 1.0)
    rim = _rim(122, 118, 130, sharp=2.0)
    n, rows = 20, 10

    def col(i, j):
        b = TAU * j / n
        phi = 0.12 + (rim(b) - 0.12) * i / (rows - 1)
        return DARK if (math.cos(b) > 0.62 and phi > math.radians(58)) else SHROUD
    P, ctr = K.helm_shell(mb, H, rim, 0.024, col, rows=rows, n=n, extra=pk, plate=(1, 1, 3), thick=0.01)
    mb.part("head", rigid=1.0)
    for j in (1, n - 1):
        i = min(range(rows), key=lambda k: abs(P[k][j].z - 1.712))
        nn = K.nrm(P, ctr, i, j)
        F.ell(mb, P[i][j] + nn * 0.002, (0.013, 0.013, 0.004), 6, 2, CYAN, (*tangent_frame(nn), nn))
    rune_row(mb, P, ctr, 4, [3, 5, 7, 13, 15, 17], VIOLET, h=0.04, w=0.005)
    edge = []
    for j in list(range(n - 4, n)) + list(range(0, 5)):
        b = TAU * j / n
        i = min(range(rows), key=lambda k: abs(0.12 + (rim(b) - 0.12) * k / (rows - 1) - math.radians(58)))
        edge.append(P[i][j] + K.nrm(P, ctr, i, j) * 0.006)
    K.rim(mb, edge, 0.012, SHROUD_L, n=5, flat=0.6)
    K.neck_guard(mb, H, 1.60, 1.42, 0.04, 0.085, SHROUD_L, rows=4, n=18, front=True, z0b=1.68)


def helmet_colossus_visage(mb, H):
    """Colossus Visage: carved stone helm-mask with a heavy brow, broad horns of rock and amber glowing eye
    slits and forehead seams."""
    blocky = lambda i, j, phi, b: 0.012 * (1 if phi < 0.8 else 0) + 0.01 * F.gauss(math.cos(b) - 1, 0.3) * (phi > 1.1)
    P, ctr = K.helm_shell(mb, H, _rim(124, 112, 106), 0.02, STONE, rows=10, n=20, extra=blocky, thick=0.012)
    rows = len(P)
    K.rim(mb, K.rowpath(P, ctr, 4, 0.006) + [K.rowpath(P, ctr, 4, 0.006)[0]], 0.016, STONE_D, n=4, flat=0.6)
    mb.part("head", rigid=1.0)
    for sx in (1, -1):
        j = 3 if sx > 0 else 17
        n = K.nrm(P, ctr, 3, j)
        base = P[3][j] + n * 0.006
        out = Vector((sx, 0, 0))
        F.sweep(mb, [base - n * 0.01, base + out * 0.06 + Vector((0, 0.01, 0.03)),
                     base + out * 0.13 + Vector((0, 0.02, 0.1)), base + out * 0.15 + Vector((0, 0.03, 0.2))],
                [(0.04, 0.035), (0.032, 0.028), (0.02, 0.018), (0.0, 0.0)], 7, STONE_L)
        for i in (5, 6):
            pass
    for j in (19, 1):
        a, b = P[6][j], P[6][(j + 1) % 20]
        n = K.nrm(P, ctr, 6, j)
        F.bar(mb, a + n * 0.004, b + n * 0.004, 0.009, AMBER, n)
    crack(mb, P, ctr, [(1, 0), (2, 0), (3, 1), (4, 1)], AMBER)
    crack(mb, P, ctr, [(2, 0), (3, 19), (4, 18)], AMBER)
    n = K.nrm(P, ctr, 8, 0)
    F.prism(mb, [(-0.012, 0.03), (0.012, 0.03), (0.02, -0.02), (-0.02, -0.02)], P[8][0] + n * 0.008,
            *tangent_frame(n), 0.016, STONE_D, bulge=0.006)
    K.neck_guard(mb, H, 1.6, 1.49, 0.034, 0.06, STONE_D, rows=3, n=18, front=True, z0b=1.68)


# ================================================================== GLOVES

def _glove_base(mb, H, s, col_fn, off=0.0035):
    return K.glove_hand(mb, H, s, off, col_fn)


def gloves_t1_a(mb, H):
    """Iron-Backed Gloves: leather gloves with a riveted iron back plate and flared iron cuff."""
    for s_, s in SIDES:
        _glove_base(mb, H, s, lambda q: LEATHER)
        P, ctr, ax = K.cuff(mb, H, s, ax_t(H, s, -0.13), ax_t(H, s, 0.015), 0.012, IRON, flare=0.018, trim=IRON_D)
        Ph, ch = K.hand_plate(mb, H, s, 0.01, 0.075, 0.035, 0.008, IRON)
        K.rivets(mb, Ph, ch, 1, [0, 4], 0.005, IRON_D, wrap=False)


def ax_t(H, s, dz):
    ax = K.arm_axis(H, s)
    return ax.t_wrist + dz / ax.L


def gloves_t1_b(mb, H):
    """Hide Gloves: soft leather gloves with laced bracers."""
    for s_, s in SIDES:
        _glove_base(mb, H, s, lambda q: LEATHER_L if q[0] > 0.085 else LEATHER)
        P, ctr, ax = K.cuff(mb, H, s, ax_t(H, s, -0.15), ax_t(H, s, 0.01), 0.01, LEATHER, flare=0.008, rows=4,
                            plate=(0, 1, 1), trim=LEATHER_D)
        mb.part(f"forearm_{s_}", rigid=0.0)
        for i in range(3):
            a = P[i][4] + K.nrm(P, ctr, i, 4) * 0.002
            b = P[i + 1][2] + K.nrm(P, ctr, i + 1, 2) * 0.002
            c_ = P[i + 1][6] + K.nrm(P, ctr, i + 1, 6) * 0.002
            F.bar(mb, a, b, 0.003, LINEN_D, K.nrm(P, ctr, i, 4))
            F.bar(mb, a, c_, 0.003, LINEN_D, K.nrm(P, ctr, i, 4))


def gloves_t2_a(mb, H):
    """Dawnwarden Gauntlets: flared steel cuffs with brass studs, blue wrist wraps, steel hand plates with
    gold edges, gold knuckle studs and a brass sunburst on the back of the hand."""
    for s_, s in SIDES:
        _glove_base(mb, H, s, lambda q: LEATHER_D if q[0] > 0.09 else STEEL_D)
        P, ctr, ax = K.cuff(mb, H, s, ax_t(H, s, -0.14), ax_t(H, s, -0.01), 0.013, STEEL, flare=0.024, trim=GOLD)
        Pw, cw, _ = K.cuff(mb, H, s, ax_t(H, s, -0.012), ax_t(H, s, 0.012), 0.009, ribbed(BLUE, BLUE_D), rows=3,
                           n=12, thick=0.0)
        mb.part(f"forearm_{s_}", rigid=0.5)
        for j in (1, 4, 7, 10):
            n = K.nrm(P, ctr, 1, j)
            F.stud(mb, (P[1][j] + P[2][j]) / 2 + n * 0.002, n, 0.006, BRASS)
        Ph, ch = K.hand_plate(mb, H, s, 0.01, 0.08, 0.037, 0.009, STEEL, trim=GOLD)
        K.rivets(mb, Ph, ch, 3, [0, 2, 4], 0.0055, GOLD, wrap=False)
        mb.part(f"hand_{s_}", rigid=1.0)
        i, j = len(Ph) // 2 - 1, len(Ph[0]) // 2
        n = K.nrm(Ph, ch, i, j, wrap=False)
        sunburst(BRASS, GEM_BLUE, rays=8, r0=0.007, r1=0.018, gems4=False, lo=True)(mb, Ph[i][j] + n * 0.004, n)


def gloves_t2_b(mb, H):
    """Warden's Bracers: dark leather gloves, tooled leather bracers with blue inlay, brass buckled straps."""
    for s_, s in SIDES:
        _glove_base(mb, H, s, lambda q: LEATHER_D)
        P, ctr, ax = K.cuff(mb, H, s, ax_t(H, s, -0.16), ax_t(H, s, 0.0), 0.012, LEATHER, flare=0.01, rows=5,
                            plate=(0, 1, 1), trim=BRASS)
        K.rim(mb, K.rowpath(P, ctr, 4, 0.002) + [K.rowpath(P, ctr, 4, 0.002)[0]], 0.005, BRASS, n=4)
        mb.part(f"forearm_{s_}", rigid=0.5)
        n = K.nrm(P, ctr, 2, 3)
        F.prism(mb, [(-0.018, -0.04), (0.018, -0.04), (0.018, 0.04), (-0.018, 0.04)], P[2][3] + n * 0.003,
                (P[0][3] - P[4][3]).normalized().cross(n), (P[0][3] - P[4][3]).normalized(), 0.003, BLUE)
        for i in (1, 3):
            K.rim(mb, K.rowpath(P, ctr, i, 0.004) + [K.rowpath(P, ctr, i, 0.004)[0]], 0.004, LEATHER_D, n=4,
                  flat=0.4)
            n = K.nrm(P, ctr, i, 7)
            F.stud(mb, P[i][7] + n * 0.006, n, 0.008, BRASS)


def gloves_warlord_gauntlets(mb, H):
    """Warlord's Gauntlets (Drowned Warlord): verdigris bronze gauntlets with fin crests, coral spurs,
    barnacle pearls and cyan tide runes."""
    for s_, s in SIDES:
        _glove_base(mb, H, s, lambda q: VERD_D if q[0] > 0.09 else VERD, off=0.004)
        P, ctr, ax = K.cuff(mb, H, s, ax_t(H, s, -0.16), ax_t(H, s, 0.0), 0.014, VERD, flare=0.036, rows=5, trim=BRONZE)
        mb.part(f"forearm_{s_}", rigid=0.6)
        j = 3
        n = K.nrm(P, ctr, 1, j)
        along = (P[0][j] - P[4][j]).normalized()
        F.prism(mb, [(0, 0), (0.07, 0.01), (0.05, 0.03), (0.0, 0.11)], P[4][j] + n * 0.002, n, along, 0.006, BRONZE)
        for i, jj in ((1, 7), (2, 9), (3, 8), (2, 11)):
            nn = K.nrm(P, ctr, i, jj)
            F.stud(mb, P[i][jj] + nn * 0.002, nn, 0.007, PEARL)
        for jj in (5, 10):
            nn = K.nrm(P, ctr, 1, jj)
            F.sweep(mb, [P[1][jj], P[1][jj] + nn * 0.03 + along * 0.02, P[1][jj] + nn * 0.05 + along * 0.05],
                    [(0.008, 0.008), (0.005, 0.005), (0.0, 0.0)], 5, CORAL)
        rune_row(mb, P, ctr, 2, [0, 2, 11], CYAN, h=0.028, w=0.003)
        Ph, ch = K.hand_plate(mb, H, s, 0.0, 0.085, 0.04, 0.01, VERD, trim=BRONZE)
        K.rivets(mb, Ph, ch, 2, [1, 3], 0.006, PEARL, wrap=False)


# ================================================================== BOOTS

def boots_t1_a(mb, H):
    """Iron-Shod Boots: leather boots with an iron shin plate, iron toe cap and strap."""
    for s_, s in SIDES:
        K.boot_last(mb, H, s, 0.008, LEATHER, toe_col=IRON)
        P, ctr, ax = K.shaft(mb, H, s, 0.51, 0.1, 0.014, LEATHER, flare=0.012, trim=LEATHER_D)
        _shin_plate(mb, H, s, 0.49, 0.18, IRON, IRON_D)
        K.rim(mb, K.rowpath(P, ctr, 4, 0.004) + [K.rowpath(P, ctr, 4, 0.004)[0]], 0.006, LEATHER_D, n=4, flat=0.5)


def _shin_plate(mb, H, s, z0, z1, col, rivet=None, th=(-62, 62), off=0.03, trim=None):
    sd = "L" if s > 0 else "R"
    ax = K.leg_axis(H, s)
    mb.part(f"shin_{sd}", rigid=0.6)
    U = [K.t_for_z(ax, z) for z in F.lin(z0, z1, 5)]
    V = F.lin(math.radians(th[0]), math.radians(th[1]), 6)
    P, ctr = K.gridpts(H, f"shin_{sd}+foot_{sd}", K.limb_od(ax), U, V, off, rmax=0.2, plate=(1, 1, 2))
    K.put(mb, P, ctr, col, thick=0.005)
    if rivet:
        K.rivets(mb, P, ctr, 0, [1, 4], 0.005, rivet, wrap=False)
        K.rivets(mb, P, ctr, 4, [1, 4], 0.005, rivet, wrap=False)
    if trim:
        K.rim(mb, K.rowpath(P, ctr, 0, 0.002, wrap=False), 0.0045, trim, n=4)
    return P, ctr


def boots_t1_b(mb, H):
    """Hide Boots: soft leather boots with a turned-down cuff and criss-cross leg wraps."""
    for s_, s in SIDES:
        K.boot_last(mb, H, s, 0.007, LEATHER)
        P, ctr, ax = K.shaft(mb, H, s, 0.47, 0.1, 0.012, LEATHER, flare=0.006, plate=(0, 1, 1))
        Pc, cc, _ = K.shaft(mb, H, s, 0.535, 0.44, 0.024, LEATHER_L, flare=0.012, rows=3)
        mb.part(f"shin_{'L' if s > 0 else 'R'}")
        for i in range(1, len(P) - 1):
            for j in range(0, 12, 4):
                a = P[i][j] + K.nrm(P, ctr, i, j) * 0.003
                b = P[i + 1][(j + 2) % 12] + K.nrm(P, ctr, i + 1, (j + 2) % 12) * 0.003
                F.bar(mb, a, b, 0.008, LEATHER_D, K.nrm(P, ctr, i, j))


def boots_t2_a(mb, H):
    """Dawnwarden Greaves: full steel greaves with a gold-edged knee cop, laminated sabatons, a brass
    sunburst on the shin and a blue ankle wrap."""
    for s_, s in SIDES:
        Pl, cl, A, T, sole = K.boot_last(mb, H, s, 0.012, STEEL_D, toe_col=STEEL)
        mb.part(f"foot_{s_}", rigid=0.4)
        for k, i in enumerate((5, 7)):
            K.rim(mb, K.rowpath(Pl, cl, i, 0.003, js=range(0, 8)), 0.006, STEEL, n=4, flat=0.5)
        P, ctr, ax = K.shaft(mb, H, s, 0.52, 0.11, 0.02, STEEL, flare=0.01, trim=GOLD)
        Pw, cw, _ = K.shaft(mb, H, s, 0.17, 0.12, 0.03, ribbed(BLUE, BLUE_D), rows=3, thick=0.0)
        K.knee_cop(mb, H, s, 0.026, STEEL, GOLD, size=0.85)
        mb.part(f"shin_{s_}", rigid=0.6)
        i = len(P) // 2
        n = K.nrm(P, ctr, i, 0)
        sunburst(BRASS, GEM_BLUE, rays=8, r0=0.011, r1=0.027, gems4=False, lo=True)(mb, P[i][0] + n * 0.004, n)


def boots_t2_b(mb, H):
    """Warden's Boots: tall dark leather riding boots, blue turned cuff with brass trim, two brass-buckled
    straps and a brass toe tip."""
    for s_, s in SIDES:
        K.boot_last(mb, H, s, 0.008, LEATHER_D, toe_col=LEATHER_D)
        P, ctr, ax = K.shaft(mb, H, s, 0.5, 0.1, 0.013, LEATHER_D, flare=0.008, plate=(0, 1, 1))
        Pc, cc, _ = K.shaft(mb, H, s, 0.56, 0.48, 0.024, BLUE, flare=0.014, rows=3, trim=BRASS)
        for i in (2, 4):
            K.rim(mb, K.rowpath(P, ctr, i, 0.004) + [K.rowpath(P, ctr, i, 0.004)[0]], 0.007, LEATHER, n=4,
                  flat=0.45)
            n = K.nrm(P, ctr, i, 4)
            mb.part(f"shin_{s_}", rigid=0.5)
            F.prism(mb, [(-0.012, -0.012), (0.012, -0.012), (0.012, 0.012), (-0.012, 0.012)], P[i][4] + n * 0.009,
                    *tangent_frame(n), 0.004, BRASS)


def boots_tidewalker_greaves(mb, H):
    """Tidewalker Greaves: verdigris greaves with a calf fin, shell knee cop, pearl studs and cyan wave runes."""
    for s_, s in SIDES:
        K.boot_last(mb, H, s, 0.012, VERD_D, toe_col=VERD)
        P, ctr, ax = K.shaft(mb, H, s, 0.53, 0.1, 0.02, lambda i, j: VERD_D if i in (4, 5) else VERD, flare=0.02,
                             trim=BRONZE, rows=6)
        K.knee_cop(mb, H, s, 0.03, PEARL, BRONZE, size=1.1)
        mb.part(f"shin_{s_}", rigid=0.6)
        for j, k in ((6, 1.0), (3, 0.6)):
            a_, b_ = P[2][j], P[5][j]
            along = (a_ - b_).normalized()
            n = K.nrm(P, ctr, 3, j)
            o = (a_ + b_) / 2 + n * 0.002
            F.prism(mb, [(0, -0.12 * k), (0.045 * k, -0.07 * k), (0.09 * k, 0.05 * k), (0.055 * k, 0.1 * k), (0, 0.11 * k)],
                    o, n, along, 0.006, BRONZE)
        rune_row(mb, P, ctr, 4, [0, 11, 1], CYAN, h=0.045, w=0.004)
        for i, j in ((6, 3), (6, 9), (2, 0)):
            nn = K.nrm(P, ctr, i, j)
            F.stud(mb, P[i][j] + nn * 0.002, nn, 0.008, PEARL)


# ================================================================== registry / build

SPEC = {
    "chest_t1_a": (chest_t1_a, 2048, "t1", 0.0), "chest_t1_b": (chest_t1_b, 2048, "t1", 0.0),
    "chest_t2_a": (chest_t2_a, 2048, "t2", 0.0), "chest_t2_b": (chest_t2_b, 2048, "t2", 0.0),
    "chest_lich_shroud": (chest_lich_shroud, 2048, "unique", 2.2),
    "chest_cinder_cuirass": (chest_cinder_cuirass, 2048, "unique", 2.6),
    "helmet_t1_a": (helmet_t1_a, 1024, "t1", 0.0), "helmet_t1_b": (helmet_t1_b, 1024, "t1", 0.0),
    "helmet_t2_a": (helmet_t2_a, 1024, "t2", 0.0), "helmet_t2_b": (helmet_t2_b, 1024, "t2", 0.0),
    "helmet_whisper_cowl": (helmet_whisper_cowl, 1024, "unique", 2.4),
    "helmet_colossus_visage": (helmet_colossus_visage, 1024, ("unique", {"nometal": 1, "chips": 0.4, "dirt": 0.2}), 2.4),
    "gloves_t1_a": (gloves_t1_a, 1024, "t1", 0.0), "gloves_t1_b": (gloves_t1_b, 1024, "t1", 0.0),
    "gloves_t2_a": (gloves_t2_a, 1024, "t2", 0.0), "gloves_t2_b": (gloves_t2_b, 1024, "t2", 0.0),
    "gloves_warlord_gauntlets": (gloves_warlord_gauntlets, 1024, "unique", 2.2),
    "boots_t1_a": (boots_t1_a, 1024, ("t1", {"contact": 0.5}), 0.0),
    "boots_t1_b": (boots_t1_b, 1024, ("t1", {"contact": 0.5}), 0.0),
    "boots_t2_a": (boots_t2_a, 1024, ("t2", {"contact": 0.4}), 0.0),
    "boots_t2_b": (boots_t2_b, 1024, ("t2", {"contact": 0.4}), 0.0),
    "boots_tidewalker_greaves": (boots_tidewalker_greaves, 1024, ("unique", {"contact": 0.3}), 2.2),
}


def build(name: str) -> None:
    fn, size, wear, glow = SPEC[name]
    F.build(name, name.split("_")[0], fn, size, wear, glow)
