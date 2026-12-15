"""Forest island decoration props (C-079 crystals, C-080 swamp). Metres, Z up, ground / water line z=0.
Materials carry only a name; client/shaders/forest_kit.gd (ForestKit) assigns the shaders:
forest_crystal (crystal.gdshader; vertex colour rgb = hue, a = 0 base .. 1 tip), forest_cattail (foliage_wind; Col R sway,
G phase, B flutter), forest_glow (plain vertex colour, a = 0; lily pads and flowers), forest_bark_dead / forest_bark_furrow /
forest_bark_plate (bark shader, Col R = AO, G = moss)."""
import math
import random

from mathutils import Vector

from hae import forest_core as fc
from hae import forest_kit as fk
from hae.forest_core import Soup, nz, sstep

TAU = math.tau
CAT_CELLS = [(i * 256, 0, 256, 1024) for i in range(4)]


def poly(soup, pts, cols, inside, uvs=None):
    """Flat-shaded polygon wound outward relative to the interior point `inside`."""
    P = [Vector(p) for p in pts]
    m = len(P)
    uvs = uvs or [(0.0, 0.0)] * m
    n = Vector((0, 0, 0))
    for i in range(m):
        a, b = P[i], P[(i + 1) % m]
        n += Vector(((a.y - b.y) * (a.z + b.z), (a.z - b.z) * (a.x + b.x), (a.x - b.x) * (a.y + b.y)))
    if n.length < 1e-9:
        return
    c = sum(P, Vector()) / m
    order = list(range(m))
    if n.dot(c - inside) < 0:
        order.reverse()
        n = -n
    n = tuple(n.normalized())
    soup.face(*[soup.vert(P[i], uvs[i], cols[i], n) for i in order])


def rock_base(soup, rng, cx, cy, R, H, seed, uvs=0.7):
    """Lumpy low dome (sunk below ground). Col: R = AO, G = moss, B = variation."""
    n, rows = 16, [(1.0, -0.2 * H), (1.0, 0.0), (0.93, 0.35 * H), (0.74, 0.7 * H), (0.45, 0.93 * H), (0.12, H), (0.0, H * 1.0)]
    rings = []
    for i, (rf, z) in enumerate(rows):
        ring = []
        for j in range(n + 1):
            th = TAU * (j % n) / n
            k = 1.0 + 0.22 * nz(math.cos(th) * 1.3 + seed, math.sin(th) * 1.3, i * 0.2 + 2.0) + 0.05 * math.cos(5 * th + seed)
            r = R * rf * k
            zz = z + H * 0.1 * nz(math.cos(th) * 2 + seed, math.sin(th) * 2, 7.0) * sstep(z, 0.0, H)
            up = sstep(z, 0.2 * H, H)
            col = (0.55 + 0.45 * sstep(z, -0.1 * H, 0.5 * H), min(1.0, 0.35 + 0.65 * up) * (0.7 + 0.5 * (nz(th, seed, 0.5) + 0.5)), rng.random(), 1.0)
            ring.append(soup.vert((cx + r * math.cos(th), cy + r * math.sin(th), zz), (j / n * R * 2 * uvs, i * 0.6 * uvs), col))
        rings.append(ring)
    for a, b in zip(rings, rings[1:]):
        for j in range(n):
            soup.face(a[j], a[j + 1], b[j + 1], b[j])


# ------------------------------------------------------------------ crystals

HUES = [(0.10, 0.82, 0.58), (0.08, 0.68, 0.74), (0.20, 0.88, 0.66), (0.06, 0.58, 0.64)]


def crystal(soup, base, axis, h, r, rng, hue):
    """Hexagonal prism with a pointed pyramid tip; flat facets. Vertex a = height fraction along the crystal."""
    axis = Vector(axis).normalized()
    ref = Vector((1, 0, 0)) if abs(axis.x) < 0.9 else Vector((0, 1, 0))
    u = axis.cross(ref).normalized()
    v = axis.cross(u)
    rot = rng.uniform(0, TAU)
    tz = 0.7 + rng.uniform(-0.04, 0.05)
    levels = [(-0.12, r * 0.9), (tz, r)]
    rings = []
    for t, rr in levels:
        rings.append([Vector(base) + axis * (h * t) + (u * math.cos(rot + TAU * k / 6) + v * math.sin(rot + TAU * k / 6)) * rr for k in range(6)])
    off = (u * rng.uniform(-1, 1) + v * rng.uniform(-1, 1)) * r * 0.22
    apex = Vector(base) + axis * h + off
    inside = Vector(base) + axis * (h * 0.4)
    shade = rng.uniform(0.85, 1.15)
    col = lambda t: (hue[0] * shade, hue[1] * shade, hue[2] * shade, max(0.0, t))
    for k in range(6):
        k2 = (k + 1) % 6
        poly(soup, [rings[0][k], rings[0][k2], rings[1][k2], rings[1][k]], [col(0.0), col(0.0), col(tz), col(tz)], inside)
        poly(soup, [rings[1][k], rings[1][k2], apex], [col(tz), col(tz), col(1.0)], inside)


def crystal_cluster(name, seed, hmin, hmax, nmin, nmax, spire):
    rng = random.Random(seed)
    n = rng.randint(nmin, nmax)
    H = (hmin + hmax) * 0.5
    R = H * 0.38 if not spire else H * 0.3
    stone = Soup("forest_bark_plate")
    gem = Soup("forest_crystal")
    rock_base(stone, rng, 0, 0, R, H * 0.2 if not spire else H * 0.14, seed)
    if nmax >= 5:
        for q in range(2 if not spire else 3):
            a = rng.uniform(0, TAU)
            d = R * rng.uniform(0.7, 1.0)
            rock_base(stone, rng, math.cos(a) * d, math.sin(a) * d, R * rng.uniform(0.3, 0.45), H * rng.uniform(0.05, 0.1), seed + q + 1)
    hue0 = HUES[seed % len(HUES)]
    placed = []
    for q in range(n):
        dom = spire and q == 0
        if dom:
            pos = Vector((rng.uniform(-0.05, 0.05) * R, rng.uniform(-0.05, 0.05) * R, 0.0))
            h = hmax
            lean = rng.uniform(0.03, 0.1)
        else:
            for _ in range(20):
                a = rng.uniform(0, TAU)
                d = R * 0.85 * math.sqrt(rng.random()) * (0.45 + 0.55 * (q % 2))
                pos = Vector((math.cos(a) * d, math.sin(a) * d, 0.0))
                if all((pos - p).length > 0.22 * R for p in placed):
                    break
            frac = d / (R * 0.85)
            h = rng.uniform(hmin, hmax * (0.75 if spire else 1.0)) * (1.0 - 0.4 * frac) if not spire else rng.uniform(0.28, 0.7) * hmax * (1.0 - 0.3 * frac)
            h = max(h, hmin * 0.8)
            lean = 0.15 + 0.4 * frac + rng.uniform(0, 0.2)
        placed.append(pos)
        az = math.atan2(pos.y, pos.x) + rng.uniform(-0.6, 0.6)
        axis = Vector((math.sin(lean) * math.cos(az), math.sin(lean) * math.sin(az), math.cos(lean)))
        r = h * rng.uniform(0.085, 0.13) * (1.2 if dom else 1.0)
        rz = H * (0.1 + 0.05 * math.cos(q))
        crystal(gem, pos + Vector((0, 0, rz * 0.4)), axis, h, r, rng, HUES[(seed + q) % len(HUES)] if rng.random() < 0.5 else hue0)
    objs = [stone.build(name + "_rock"), gem.build(name)]
    return objs, dict(name=name, kind="decor_crystal", height=hmax, radius=round(R, 2), collision=dict(shape="circle", r=round(R * 0.7, 2)))


# ------------------------------------------------------------------ cattails


def solid_tube(soup, pts, radii, n, uv, col):
    P = [Vector(p) for p in pts]
    F = fc.frames(P)
    rings = []
    for i, p in enumerate(P):
        T, u, v = F[i]
        rings.append([soup.vert(p + (u * math.cos(TAU * j / n) + v * math.sin(TAU * j / n)) * max(radii[i], 0.002), uv, col(i)) for j in range(n + 1)])
    for a, b in zip(rings, rings[1:]):
        for j in range(n):
            soup.face(a[j], a[j + 1], b[j + 1], b[j])


def cat_blade(soup, base, ang, L, w, cell, lean, rng, tw):
    u0, v0, u1, v1 = fc.cell_uv(CAT_CELLS[cell], 1024)
    phase = rng.random()
    segs = 6
    d = Vector((math.cos(ang), math.sin(ang), 0))
    rows = []
    ps = []
    for i in range(segs + 1):
        t = i / segs
        ps.append(Vector(base) + d * (lean * t ** 1.8) + Vector((0, 0, L * t * (1 - 0.1 * t))))
    for i, p in enumerate(ps):
        t = i / segs
        T = (ps[min(i + 1, segs)] - ps[max(i - 1, 0)]).normalized()
        fa = ang + math.pi / 2 + tw * t
        s = Vector((math.cos(fa), math.sin(fa), 0))
        s = (s - T * s.dot(T)).normalized()
        nrm = s.cross(T).normalized()
        col = (t ** 1.3, phase, 1.0, 1.0)
        a = soup.vert(p - s * w * 0.5, (u0, v0 + (v1 - v0) * (1 - t)), col, tuple(nrm))
        m = soup.vert(p + nrm * w * 0.09, ((u0 + u1) * 0.5, v0 + (v1 - v0) * (1 - t)), col, tuple(nrm))
        b = soup.vert(p + s * w * 0.5, (u1, v0 + (v1 - v0) * (1 - t)), col, tuple(nrm))
        rows.append((a, m, b))
    for (a0, m0, b0), (a1, m1, b1) in zip(rows, rows[1:]):
        soup.face(a0, m0, m1, a1)
        soup.face(m0, b0, b1, m1)


def cattail_clump(name, seed, hmin, hmax, blades, heads, spread):
    rng = random.Random(seed)
    soup = Soup("forest_cattail")
    for i in range(blades):
        a = rng.uniform(0, TAU)
        d = spread * math.sqrt(rng.random()) * 0.9
        pos = (math.cos(a) * d, math.sin(a) * d, -0.05)
        h = rng.uniform(hmin * 0.75, hmax)
        out = a + rng.uniform(-0.5, 0.5)
        cat_blade(soup, pos, out, h, rng.uniform(0.11, 0.17), rng.randint(0, 1), rng.uniform(0.1, 0.38) * h, rng, rng.uniform(-0.9, 0.9))
    hu = fc.cell_uv(CAT_CELLS[2], 1024)
    su = fc.cell_uv(CAT_CELLS[3], 1024)
    huv = ((hu[0] + hu[2]) / 2, (hu[1] + hu[3]) / 2)
    suv = ((su[0] + su[2]) / 2, (su[1] + su[3]) / 2)
    for i in range(heads):
        a = rng.uniform(0, TAU)
        d = spread * math.sqrt(rng.random()) * 0.7
        h = rng.uniform(hmin * 0.85, hmax * 0.95)
        lean = rng.uniform(0.04, 0.2) * h
        la = rng.uniform(0, TAU)
        ox, oy = math.cos(a) * d, math.sin(a) * d
        ph = rng.random()

        def at(t):
            return (ox + math.cos(la) * lean * t ** 2, oy + math.sin(la) * lean * t ** 2, -0.05 + h * t)

        stalk = [at(t) for t in (0, 0.3, 0.6, 0.82)]
        solid_tube(soup, stalk, [0.011, 0.01, 0.009, 0.008], 5, suv, lambda k, ph=ph: ((k / 3) ** 1.3, ph, 0.2, 1.0))
        hl = rng.uniform(0.18, 0.26)
        z0 = 0.82
        head = [at(z0 + hl / h * t) for t in (0, 0.08, 0.3, 0.6, 0.9, 1.0)]
        solid_tube(soup, head, [0.002, 0.032, 0.038, 0.038, 0.028, 0.004], 7, huv, lambda k, ph=ph: (0.9, ph, 0.2, 1.0))
        tip = [head[-1], (head[-1][0], head[-1][1], head[-1][2] + 0.12), (head[-1][0], head[-1][1], head[-1][2] + 0.26)]
        solid_tube(soup, tip, [0.006, 0.004, 0.0015], 4, suv, lambda k, ph=ph: (1.0, ph, 0.6, 1.0))
    ob = soup.build(name)
    return [ob], dict(name=name, kind="decor_cattail", height=hmax, radius=spread, collision=None)


# ------------------------------------------------------------------ lily pads

PAD_G = [(0.10, 0.27, 0.07), (0.13, 0.32, 0.08), (0.16, 0.30, 0.07), (0.09, 0.22, 0.06)]


def lily_pad(soup, cx, cy, R, rng, z0=0.02):
    n = 16
    notch = rng.uniform(0, TAU)
    nw = rng.uniform(0.18, 0.3)
    g = PAD_G[rng.randint(0, 3)]
    tint = rng.uniform(0.85, 1.2)
    cols = []
    ring_fr = [0.0, 0.45, 0.8, 1.0]
    rings = []
    for i, f in enumerate(ring_fr):
        ring = []
        for j in range(n + 1):
            th = notch + nw * 0.5 + (TAU - nw) * j / n
            r = R * f
            z = z0 + 0.012 * (f ** 2) + 0.004 * math.sin(th * 3 + cx)
            e = 0.75 + 0.25 * (1 - f) if f else 1.0
            col = (g[0] * tint * e * (1.0 + 0.5 * (f > 0.9)), g[1] * tint * e, g[2] * tint * e, 0.0)
            ring.append(soup.vert((cx + r * math.cos(th), cy + r * math.sin(th), z), (j / n, f), col, (0.0, 0.0, 1.0)))
        rings.append(ring)
    for a, b in zip(rings, rings[1:]):
        for j in range(n):
            soup.face(a[j], b[j], b[j + 1], a[j + 1])
    return rings


def lily_flower(soup, cx, cy, z, s, rng, pink):
    petal = (0.92, 0.9, 0.86) if not pink else (0.9, 0.55, 0.65)
    tip = (0.95, 0.94, 0.92) if not pink else (0.95, 0.72, 0.78)
    np_ = 7
    for k in range(np_):
        a = TAU * k / np_ + rng.uniform(-0.1, 0.1)
        for layer, (rad, up, wid) in enumerate([(0.085, 0.07, 0.04), (0.05, 0.1, 0.03)]):
            aa = a + layer * math.pi / np_
            ca, sa = math.cos(aa), math.sin(aa)
            b1 = (cx + (-sa) * wid * s, cy + ca * wid * s, z + 0.01)
            b2 = (cx + sa * wid * s, cy - ca * wid * s, z + 0.01)
            tp = (cx + ca * rad * s, cy + sa * rad * s, z + up * s)
            mid = (cx + ca * rad * 0.45 * s, cy + sa * rad * 0.45 * s, z + up * 0.65 * s + 0.015 * s)
            c0 = petal + (0.15,)
            c1 = tip + (0.15,)
            poly(soup, [b1, mid, b2], [c0, c0, c0], Vector((cx, cy, z - 0.2)))
            poly(soup, [b1, tp, mid], [c0, c1, c0], Vector((cx, cy, z - 0.2)))
            poly(soup, [mid, tp, b2], [c0, c1, c0], Vector((cx, cy, z - 0.2)))
    yc = (0.9, 0.7, 0.18, 0.15)
    for k in range(5):
        a = TAU * k / 5
        poly(soup, [(cx, cy, z + 0.05 * s), (cx + math.cos(a) * 0.02 * s, cy + math.sin(a) * 0.02 * s, z + 0.03 * s),
                    (cx + math.cos(a + 1.2) * 0.02 * s, cy + math.sin(a + 1.2) * 0.02 * s, z + 0.03 * s)], [yc] * 3, Vector((cx, cy, z)))


def lily_group(name, seed, count, spread, flowers):
    rng = random.Random(seed)
    soup = Soup("forest_glow")
    placed = []
    attempts = 0
    while len(placed) < count and attempts < 400:
        attempts += 1
        a = rng.uniform(0, TAU)
        d = spread * math.sqrt(rng.random())
        R = rng.uniform(0.22, 0.5) * (1.0 - 0.3 * d / spread)
        if all(math.hypot(d * math.cos(a) - px, d * math.sin(a) - py) > R + pr + 0.03 for px, py, pr in placed):
            placed.append((d * math.cos(a), d * math.sin(a), R))
    for k, (px, py, R) in enumerate(placed):
        lily_pad(soup, px, py, R, rng, 0.02 + 0.003 * (k % 3))
    for k in range(flowers):
        px, py, R = placed[rng.randint(0, len(placed) - 1)]
        lily_flower(soup, px + rng.uniform(-0.1, 0.1) * R, py + rng.uniform(-0.1, 0.1) * R, 0.035, rng.uniform(0.8, 1.2) * (R / 0.35) ** 0.5, rng, k % 2 == 1)
    return [soup.build(name)], dict(name=name, kind="decor_lily", radius=spread, collision=None)


# ------------------------------------------------------------------ snags and bog log


def dead_col(moss_low, seed):
    base = fk.bark_col(0.12, 0.04, 0.4, seed)

    def f(pos, rad, i, th):
        r, g, b, a = base(pos, rad, i, th)
        g = min(1.0, g + moss_low * sstep(pos.z, 0.9, 0.0) * (0.5 + 0.5 * (nz(pos.x * 0.8, pos.y * 0.8, pos.z * 0.6, 1.0) + 0.5)))
        return (r, g, b, a)
    return f


def splinter(soup, p0, d, ln, r0, col, rng):
    pts = [p0, p0 + d * ln * 0.5 + Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), 0)) * ln * 0.06, p0 + d * ln]
    fc.tube(soup, pts, [r0, r0 * 0.6, 0.012], 5, col=col, cap="none")


def snag(name, seed, H, R0, kind):
    rng = random.Random(seed)
    soup = Soup("forest_bark_dead")
    col = dead_col(0.9, seed)
    n = 11
    pts, rad = [], []
    lx, ly = rng.uniform(-1, 1) * 0.04 * H, rng.uniform(-1, 1) * 0.04 * H
    for i in range(n + 1):
        t = i / n
        z = H * 0.88 * t - 0.25
        pts.append(Vector((lx * t ** 2 + 0.03 * nz(t * 3, seed, 1), ly * t ** 2 + 0.03 * nz(t * 3, seed, 2), z)))
        rad.append(R0 * (1.0 + 0.55 * (1 - t) ** 4.0) * (1.0 - 0.38 * t) * (1.0 + 0.05 * nz(t * 9, seed, 3)))
    lobe = lambda i, th: 1 + 0.14 * math.cos(3 * th + seed) + 0.07 * math.cos(5 * th) + 0.04 * nz(th * 2, i * 0.5, seed)
    fc.tube(soup, pts, rad, 14, lobe=lobe, col=col, cap="none")
    top = pts[-1]
    rt = rad[-1] * 0.95
    for k in range(5 if kind == "tall" else 6):
        a = TAU * k / 6 + rng.uniform(-0.3, 0.3)
        p0 = top + Vector((math.cos(a) * rt * 0.55, math.sin(a) * rt * 0.55, -0.12))
        ln = H * rng.uniform(0.07, 0.2) * (1.6 if k == 0 else 1.0)
        d = (Vector((math.cos(a) * 0.12, math.sin(a) * 0.12, 1.0))).normalized()
        splinter(soup, p0, d, ln, rt * rng.uniform(0.22, 0.4), col, rng)
    fc.tube(soup, [top + Vector((0, 0, -0.1)), top + Vector((0, 0, 0.0))], [rt * 0.98, rt * 0.8], 14, lobe=lobe, col=col, cap="round")
    for q in range(4):
        a = TAU * q / 4 + rng.uniform(-0.4, 0.4)
        d = Vector((math.cos(a), math.sin(a), 0))
        p0 = pts[0] + d * R0 * 0.7 + Vector((0, 0, 0.55))
        rp = [p0, p0 + d * R0 * 1.0 + Vector((0, 0, -0.25)), p0 + d * R0 * 1.9 + Vector((0, 0, -0.5)), p0 + d * R0 * 2.8 + Vector((0, 0, -0.62))]
        fc.tube(soup, rp, [R0 * 0.5, R0 * 0.34, R0 * 0.2, R0 * 0.1], 7, col=col, cap="none")
    if kind == "tall":
        a = rng.uniform(0, TAU)
        i = n * 6 // 10
        d = Vector((math.cos(a) * 0.9, math.sin(a) * 0.9, 0.35)).normalized()
        p0 = pts[i] + d * rad[i] * 0.7
        fc.tube(soup, [p0 - d * 0.1, p0 + d * H * 0.12, p0 + d * H * 0.2 + Vector((0, 0, -0.05))], [rad[i] * 0.3, rad[i] * 0.2, rad[i] * 0.1], 6, col=col, cap="round")
    return [soup.build(name)], dict(name=name, kind="decor_snag", height=H, radius=round(R0 * 1.6, 2), collision=dict(shape="circle", r=round(R0 * 0.9, 2)))


def bog_log(name, seed, L, r0):
    rng = random.Random(seed)
    soup = Soup("forest_bark_furrow")
    n = int(L / 0.5)
    C, RW, RH = [], [], []
    for i in range(n + 1):
        s = i / n
        x = -L / 2 + L * s
        y = 0.35 * nz(x * 0.2, seed, 0) + 0.25 * math.sin(x * 0.3 + seed)
        rr = r0 * (1 - 0.22 * s) * (1 + 0.05 * nz(x * 0.5, seed, 2)) * (1.0 + 0.25 * (1 - sstep(s, 0.0, 0.1)))
        C.append(Vector((x, y, 0.03 * nz(x * 0.3, seed, 1) + 0.04)))
        RW.append(rr)
        RH.append(rr)
    col = fk.bark_col(0.95, 0.22, 0.5, seed)
    flat_tube = fk.flat_tube
    flat_tube(soup, C, RW, RH, n=18, col=col, cap_start=True, cap_end=False, flat=0.9)
    p_end = C[-1]
    for q in range(8):
        a = TAU * q / 8 + rng.uniform(-0.2, 0.2)
        ln = rng.uniform(0.3, 1.1)
        p0 = p_end + Vector((-rng.uniform(0.1, 0.5), math.cos(a) * RW[-1] * 0.7, math.sin(a) * RW[-1] * 0.7))
        pts = [p0, p0 + Vector((ln * 0.5, math.cos(a) * 0.04, math.sin(a) * 0.04 + 0.04)), p0 + Vector((ln, 0.05 * math.cos(a), 0.12 + 0.08 * math.sin(a)))]
        fc.tube(soup, pts, [0.17, 0.1, 0.02], 5, col=lambda pos, rad, i, th: (0.6, 0.0, 0.9, 1.0), cap="none")
    for q in range(3):
        i = rng.randint(n // 5, n * 4 // 5)
        a = rng.uniform(0.6, 2.5)
        d = Vector((rng.uniform(-0.3, 0.3), math.cos(a), math.sin(a))).normalized()
        p0 = C[i] + d * RW[i] * 0.8
        ln = rng.uniform(0.7, 1.5)
        fc.tube(soup, [p0, p0 + d * ln * 0.5, p0 + d * ln], [0.16, 0.1, 0.05], 6, col=col, cap="round")
    return [soup.build(name)], dict(name=name, kind="decor_log", length=L, radius=round(r0, 2),
                                    collision=dict(shape="box", size=[round(L, 1), round(2 * r0 * 0.9, 1)]))

