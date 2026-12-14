"""Forest kit pieces (C-071a): walkable roots, fallen logs, undergrowth, mushrooms. Metres, Z up, ground z=0.
Walkable pieces export strips (centreline + width) in glTF space (y up) next to the review images."""
import math
import random

from mathutils import Vector

from hae import forest_core as fc
from hae.forest_core import Soup, nz, sstep, wrap

TAU = math.tau


# ------------------------------------------------------------------ flat-topped tube (roots, logs)


def flat_tube(soup, C, RW, RH, n=24, col=None, k=None, flat=0.7, inner=False, cap_start=False, cap_end=True, v0=0.0):
    """Tube whose cross-section is flat on top (superellipse) so the crest is walkable. C = centre points,
    RW / RH = half width / half height per point. Faces wind outward (inner=True flips them: hollow interiors)."""
    P = [Vector(p) for p in C]
    m = len(P)
    if k is None:
        k = max(3, int(round(TAU * max(max(RW), max(RH)) / fc.TILE)))
    rings, V = [], v0
    Z = Vector((0, 0, 1))
    for i, p in enumerate(P):
        T = (P[min(i + 1, m - 1)] - P[max(i - 1, 0)]).normalized()
        u = T.cross(Z)
        u = u.normalized() if u.length > 1e-4 else Vector((1, 0, 0))
        v = u.cross(T).normalized()
        reff = max((RW[i] + RH[i]) * 0.5, 0.05)
        if i:
            V += (p - P[i - 1]).length * k / (TAU * reff)
        ring = []
        for j in range(n + 1):
            th = TAU * j / n
            cs, sn = math.cos(th), math.sin(th)
            pw = flat if sn > 0 else 0.9
            x = RW[i] * math.copysign(abs(cs) ** pw, cs)
            y = RH[i] * math.copysign(abs(sn) ** pw, sn)
            pos = p + u * x + v * y
            rad = (u * x / max(RW[i], 1e-3) + v * y / max(RH[i], 1e-3)).normalized()
            cc = col(pos, rad, i, th) if col else (1, 0, 0, 1)
            ring.append(soup.vert(pos, (k * j / n, V), cc))
        rings.append(ring)
    for a, b in zip(rings, rings[1:]):
        for j in range(n):
            if inner:
                soup.face(a[j], b[j], b[j + 1], a[j + 1])
            else:
                soup.face(a[j], b[j], b[j + 1], a[j + 1])
    if cap_end:
        T = (P[-1] - P[-2]).normalized()
        pole = soup.vert(P[-1] + T * RW[-1] * 0.3, (0, V + 0.2), soup.col[rings[-1][0]])
        for j in range(n):
            soup.face(rings[-1][j], rings[-1][j + 1], pole)
    if cap_start:
        T = (P[1] - P[0]).normalized()
        pole = soup.vert(P[0] - T * RW[0] * 0.3, (0, v0 - 0.2), soup.col[rings[0][0]])
        for j in range(n):
            soup.face(rings[0][j + 1], rings[0][j], pole)
    return rings


def bark_col(moss_top=0.8, moss_all=0.1, ao_under=0.5, seed=1, ground_z=0.0):
    def f(pos, rad, i, th):
        up = rad.z
        ao = (ao_under + (1 - ao_under) * (up * 0.5 + 0.5)) * (0.85 + 0.3 * nz(pos.x * 0.3, pos.y * 0.3, pos.z * 0.3, 1.0))
        ao *= 0.5 + 0.5 * sstep(pos.z, -0.3, 0.8)
        m = sstep(up, 0.1, 0.8) * moss_top + moss_all
        m *= 0.45 + 0.9 * (nz(pos.x * 0.25 + seed, pos.y * 0.25, pos.z * 0.25) + 0.5)
        m += 0.25 * sstep(pos.z, 0.9, -0.2)
        return (max(0.05, min(1.0, ao)), max(0.0, min(1.0, m)), 0.5 + 0.5 * nz(pos.x * 0.08, pos.y * 0.08, pos.z * 0.08, 1.0), 1.0)
    return f


def sample_strip(Ctop, step=1.0):
    """Evenly spaced points along a polyline (list of Vector) -> list of Vectors."""
    out, acc = [Ctop[0]], 0.0
    for a, b in zip(Ctop, Ctop[1:]):
        acc += (b - a).length
        if acc >= step:
            out.append(b)
            acc = 0.0
    if (out[-1] - Ctop[-1]).length > 0.01:
        out.append(Ctop[-1])
    return out


def slope_max_deg(pts):
    best = 0.0
    for a, b in zip(pts, pts[1:]):
        h = math.hypot(b.x - a.x, b.y - a.y)
        if h > 1e-3:
            best = max(best, abs(math.degrees(math.atan2(b.z - a.z, h))))
    return round(best, 1)


# ------------------------------------------------------------------ roots


def root_piece(name, kind, seed):
    rng = random.Random(seed)
    soup = Soup("forest_bark_furrow")
    if kind == "arch":
        L, hs, rw0, rh0, ramp = 44.0, [5.2], 2.6, 1.5, 0.42
    elif kind == "sprawl":
        L, hs, rw0, rh0, ramp = 30.0, [2.2], 2.4, 1.2, 0.35
    elif kind == "twin":
        L, hs, rw0, rh0, ramp = 56.0, [2.9, 2.5], 2.4, 1.3, 0.30
    else:
        L, hs, rw0, rh0, ramp = 34.0, [3.2], 3.0, 1.8, 0.57
    n = 56
    top_pts, C, RW, RH = [], [], [], []
    ext = 5.0
    xs = [(-L / 2 - ext) + (L + 2 * ext) * i / n for i in range(n + 1)]
    for x in xs:
        t = (x + L / 2) / L
        if kind == "twin":
            hh = hs[0] * sstep(t, 0.0, 0.2) * sstep(t, 0.5, 0.3) + hs[1] * sstep(t, 0.5, 0.7) * sstep(t, 1.0, 0.8) + 0.35 * sstep(t, 0.0, 0.2) * sstep(t, 1.0, 0.8)
        elif kind == "ledge":
            hh = hs[0] * sstep(t, 0.05, 0.62)
        else:
            hh = hs[0] * sstep(t, 0.0, ramp) * sstep(t, 1.0, 1.0 - ramp)
        hh += 0.2 * nz(x * 0.09, seed, 0) * sstep(hh, 0.2, 0.9)
        y = 1.6 * math.sin(x * 0.11 + seed) + 1.1 * nz(x * 0.08, seed, 3.0)
        lift = 0.0
        rw = rw0 * (1.0 + 0.2 * nz(x * 0.2, seed, 1.0)) * (0.8 + 0.3 * sstep(hh, 0.0, 1.0))
        rh = rh0 * (1.0 + 0.15 * nz(x * 0.2, seed, 2.0)) * (0.75 + 0.25 * sstep(hh, 0.0, 1.0))
        if kind == "arch":
            rh *= 1.0 - 0.35 * sstep(hh, 3.0, 5.2)
        top = max(hh, -0.4 - rh * 0.5) if t > 0 and t < 1 else hh
        zc = hh - rh * 0.97
        if abs(x) > L / 2 and not (kind == "ledge" and x > 0):
            zc -= (abs(x) - L / 2) * 0.5
        C.append(Vector((x, y, zc)))
        RW.append(rw)
        RH.append(rh)
        top_pts.append(Vector((x, y, zc + rh * 0.97)))
    if kind == "ledge":
        for i in range(n // 2, n + 1):
            RW[i] *= 1.0 + 0.5 * sstep(i / n, 0.55, 0.75)
    flat_tube(soup, C, RW, RH, n=24, col=bark_col(0.6, 0.08, 0.45, seed), cap_start=True, cap_end=True)
    # side tendrils: thin roots running off into the ground
    for q in range(4):
        i = rng.randint(8, n - 8)
        side = 1 if q % 2 == 0 else -1
        p0 = C[i] + Vector((0, side * RW[i] * 0.8, RH[i] * 0.2))
        pts = [p0 + Vector((rng.uniform(-1, 1) * s * 0.4, side * s * 2.0, -s * 0.5 * s * 0.4)) for s in [0, 0.7, 1.4, 2.2, 3.0, 4.0]]
        pts = [Vector((p.x, p.y, max(p.z, -1.0 - 0.2 * (j)))) for j, p in enumerate(pts)]
        fc.tube(soup, pts, [0.32, 0.27, 0.22, 0.17, 0.13, 0.1], 8, col=bark_col(0.5, 0.2, 0.5, seed + q))
    ob = soup.build(name)
    walk = [p for p in top_pts if p.z > 0.12]
    strip = sample_strip(walk, 1.2)
    clear = [(top_pts[i].x, top_pts[i].z - 2 * RH[i] * 0.97) for i in range(n + 1) if top_pts[i].z > 0.12]
    walk_under = round(sum(1 for _, c_ in clear if c_ >= 2.5) * (L + 2 * ext) / n, 1)
    max_clear = round(max(c_ for _, c_ in clear), 2)
    meta = dict(name=name, kind="root", length=L, height=max(hs),
                walk=[dict(id=name, kind="strip", pts=[fc.to_y_up(p) for p in strip], width=round(min(2 * 0.5 * min(RW[i] for i in range(n + 1) if top_pts[i].z > 0.12), 2.0), 2),
                           slope_max_deg=slope_max_deg(strip), mat="bark")],
                body=[[round(p.x, 2), round(p.z, 2), round(-p.y, 2), round(rw, 2)] for p, rw in zip(C[::3], RW[::3])],
                underside_clearance_max_m=max_clear, underside_span_ge_2_5m=walk_under)
    return [ob], meta


# ------------------------------------------------------------------ logs


def log_piece(name, kind, seed):
    rng = random.Random(seed)
    soup = Soup("forest_bark_furrow")
    if kind == "solid":
        L, r, sink = 30.0, 2.2, 0.35
    elif kind == "hollow":
        L, r, sink = 26.0, 2.6, 0.3
    else:
        L, r, sink = 20.0, 2.0, 0.3
    n = int(L / 0.6)
    C, RW, RH, top = [], [], [], []
    for i in range(n + 1):
        s = i / n
        x = -L / 2 + L * s
        y = 0.9 * nz(x * 0.1, seed, 0) + 0.6 * math.sin(x * 0.08 + seed)
        rr = r * (1 - 0.14 * s) * (1 + 0.04 * nz(x * 0.4, seed, 2))
        zc = rr * (1 - sink) + 0.05 * nz(x * 0.3, seed, 1)
        C.append(Vector((x, y, zc)))
        RW.append(rr)
        RH.append(rr)
        top.append(Vector((x, y, zc + rr * 0.97)))
    col = bark_col(0.55, 0.1, 0.5, seed)
    rings = flat_tube(soup, C, RW, RH, n=28, col=col, cap_start=(kind != "hollow"), cap_end=(kind == "solid"), flat=0.62)
    # root ball at the start of the solid log: roots grow out of the log end and taper into the ground
    if kind == "solid":
        for q in range(9):
            a = TAU * q / 9 + rng.uniform(-0.2, 0.2)
            d = Vector((-0.8, math.cos(a), math.sin(a) * 0.7 + 0.15)).normalized()
            p0 = C[0] + Vector((2.2, math.cos(a) * r * 0.35, math.sin(a) * r * 0.3))
            ln = rng.uniform(5.0, 9.0) + 2.2
            pts = [p0 + d * ln * t + Vector((0, 0, -0.5 * ln * t ** 2.2)) for t in (0, 0.25, 0.5, 0.75, 1.0)]
            pts = [Vector((p.x, p.y, max(p.z, 0.2 - 0.5 * j))) for j, p in enumerate(pts)]
            fc.tube(soup, pts, [0.9 - 0.06 * (q % 3), 0.75, 0.5, 0.28, 0.05], 10, col=col,
                    lobe=lambda i, th, q=q: 1 + 0.2 * math.cos(2 * th + q) + 0.07 * math.cos(3 * th))
    # branch stubs
    for q in range(3):
        i = rng.randint(6, n - 8)
        a = rng.uniform(0.3, 2.8)
        d = Vector((rng.uniform(-0.3, 0.3), math.cos(a), math.sin(a))).normalized()
        p0 = C[i] + d * RW[i] * 0.8
        ln = rng.uniform(2.0, 4.5)
        pts = [p0, p0 + d * ln * 0.5, p0 + d * ln]
        fc.tube(soup, pts, [0.75, 0.5, 0.32], 8, col=col)
    if kind == "hollow":
        wall = 0.34
        irad = [rr - wall for rr in RW]
        inner = Soup("forest_bark_furrow")
        depth = n - 6
        Ci = C[:depth]
        flat_tube(inner, Ci, irad[:depth], irad[:depth], n=28, col=lambda pos, rad, i, th: (0.12, 0.35, 0.5, 1.0), cap_start=False,
                  cap_end=True, flat=0.62, k=3)
        # inner tube faces inwards: flip winding
        inner.f = [tuple(reversed(f)) for f in inner.f]
        # rim between outer end ring and inner start ring
        ob_in = inner.build(name + "_in")
        ob_out = soup.build(name)
        rim = Soup("forest_bark_furrow")
        ring_o = [rim.vert(soup.v[j], (0.2 * jj, 0.0), (0.5, 0.15, 0.5, 1.0)) for jj, j in enumerate(rings[0])]
        ring_i = [rim.vert(inner.v[j], (0.2 * jj, 0.6), (0.2, 0.0, 0.5, 1.0)) for jj, j in enumerate(range(29))]
        for jj in range(28):
            rim.face(ring_o[jj], ring_o[jj + 1], ring_i[jj + 1], ring_i[jj])
        ob_rim = rim.build(name + "_rim")
        objs = [ob_out, ob_in, ob_rim]
    elif kind == "broken":
        for q in range(9):
            a = TAU * q / 9 + rng.uniform(-0.2, 0.2)
            ln = rng.uniform(1.2, 4.2)
            p0 = C[-1] + Vector((-rng.uniform(0.0, 1.0), math.cos(a) * RW[-1] * 0.8, math.sin(a) * RW[-1] * 0.8))
            pts = [p0, p0 + Vector((ln * 0.5, math.cos(a) * 0.1, math.sin(a) * 0.1 + 0.15)), p0 + Vector((ln, 0.1 * math.cos(a), 0.3 + 0.2 * math.sin(a)))]
            fc.tube(soup, pts, [0.36, 0.2, 0.05], 6, col=lambda pos, rad, i, th: (0.55, 0.0, 0.9, 1.0))
        objs = [soup.build(name)]
    else:
        objs = [soup.build(name)]
    # ramp: a leaning limb from the ground up onto the log top (21 degrees)
    e = 1 if kind == "solid" else -1
    t0 = top[-1] if e > 0 else top[0]
    rl = (t0.z - 0.1) / math.tan(math.radians(21.0))
    rp, rw_, rh_ = [], [], []
    m = 20
    for i in range(m + 4):
        s_ = min(i / m, 1.0)
        extra = (i - m) / m if i > m else 0.0
        x = t0.x + e * (rl * (1 - s_) - extra * rl)
        zt = 0.02 + (t0.z - 0.12) * s_ - 0.0
        rp.append(Vector((x, t0.y + 0.25 * math.sin(s_ * 3), zt - 0.78 if i <= m else t0.z - 0.95)))
        rw_.append(2.1)
        rh_.append(0.8)
    ramp_soup = Soup("forest_bark_furrow")
    flat_tube(ramp_soup, rp, rw_, rh_, n=16, col=bark_col(0.55, 0.15, 0.5, seed + 9), cap_start=True, cap_end=True)
    objs.append(ramp_soup.build(name + "_ramp"))
    ramp_top = [Vector((p.x, p.y, p.z + 0.78)) for p in rp[:m + 1]]
    walk = [p for p in (ramp_top + (top[::-1] if e > 0 else top)) if p.z > 0.04]
    strip = sample_strip(walk, 1.2)
    meta = dict(name=name, kind="log", length=L, radius=round(r, 2),
                walk=[dict(id=name, kind="strip", pts=[fc.to_y_up(p) for p in strip], width=round(2 * 0.5 * min(min(RW), 2.0), 2),
                           slope_max_deg=slope_max_deg(strip), mat="bark")],
                body=[[round(p.x, 2), round(p.z, 2), round(-p.y, 2), round(rr, 2)] for p, rr in zip(C[::3], RW[::3])])
    return objs, meta


# ------------------------------------------------------------------ undergrowth

PLANT_CELLS = {  # atlas cells (x, y, w, h) of forest_plants_atlas.webp
    "sword": (0, 0, 512, 1024), "bracken": (512, 0, 512, 1024), "strap": (1024, 0, 512, 1024), "broad": (1536, 0, 512, 1024),
    "small": (0, 1024, 512, 1024), "flower": (512, 1024, 512, 1024), "litter": (1024, 1024, 512, 512), "ivy": (1536, 1024, 512, 1024),
}


def frond(soup, base, ang, L, width, cell, e0, droop, rng, col, segs=5, twist=0.0, glow=0.0):
    """Arching ribbon: starts at e0 elevation, bends down by droop (radians) along its length."""
    u0, v0, u1, v1 = fc.cell_uv(PLANT_CELLS[cell])
    d = Vector((math.cos(ang), math.sin(ang), 0))
    side = Vector((-math.sin(ang), math.cos(ang), 0))
    p = Vector(base)
    rows = []
    for i in range(segs + 1):
        t = i / segs
        w = width * 0.5
        ct = math.cos(twist * t)
        nrm = (d * -math.sin(e0 - droop * t) + Vector((0, 0, math.cos(e0 - droop * t)))).normalized()
        a = soup.vert(p - side * w * ct, (u0, v0 + (v1 - v0) * t), (col[0] * (0.55 + 0.45 * t), col[1], 0.5, glow), tuple(nrm * 0.4 + Vector((0, 0, 0.8))))
        b = soup.vert(p + side * w * ct, (u1, v0 + (v1 - v0) * t), (col[0] * (0.55 + 0.45 * t), col[1], 0.5, glow), tuple(nrm * 0.4 + Vector((0, 0, 0.8))))
        rows.append((a, b))
        e = e0 - droop * (t + 0.5 / segs)
        p = p + (d * math.cos(e) + Vector((0, 0, math.sin(e)))) * (L / segs)
    for (a0, b0), (a1, b1) in zip(rows, rows[1:]):
        soup.face(a0, b0, b1, a1)


def fern_plant(name, kind, seed):
    rng = random.Random(seed)
    soup = Soup("forest_plant")
    spec = {"sword": (22, (0.8, 1.3), 0.46, 1.0), "bracken": (13, (0.8, 1.15), 0.62, 1.2), "strap": (16, (0.5, 0.9), 0.3, 0.5),
            "small": (20, (0.4, 0.7), 0.46, 1.0), "broad": (11, (0.5, 0.85), 0.7, 0.4)}[kind]
    n, (l0, l1), wf, droop = spec
    for q in range(n):
        a = TAU * q / n + rng.uniform(-0.25, 0.25)
        L = rng.uniform(l0, l1)
        e0 = math.radians(rng.uniform(42, 70) if kind != "broad" else rng.uniform(55, 75))
        base = Vector((rng.uniform(-0.05, 0.05), rng.uniform(-0.05, 0.05), 0.02))
        frond(soup, base, a, L, L * wf, kind, e0, droop * rng.uniform(0.9, 1.5) + 0.2, rng, (1.0, rng.random()), twist=rng.uniform(-0.4, 0.4))
    return [soup.build(name)], dict(name=name, kind="undergrowth", radius=1.0, height=0.9)


def flowers(name, seed):
    rng = random.Random(seed)
    soup = Soup("forest_plant")
    for q in range(5):
        a = TAU * q / 5 + rng.uniform(-0.3, 0.3)
        frond(soup, Vector((rng.uniform(-0.15, 0.15), rng.uniform(-0.15, 0.15), 0.02)), a, rng.uniform(0.5, 0.75), 0.4, "flower",
              math.radians(rng.uniform(65, 82)), 0.25, rng, (1.0, rng.random()), glow=1.0)
    return [soup.build(name)], dict(name=name, kind="undergrowth_glow", radius=0.5, height=0.7)


def ivy(name, seed):
    """Ivy hugging a root: vertical hanging cards in an arc, plus a few trailing along the ground."""
    rng = random.Random(seed)
    soup = Soup("forest_plant")
    u0, v0, u1, v1 = fc.cell_uv(PLANT_CELLS["ivy"])
    for q in range(7):
        a = -1.1 + 2.2 * q / 6 + rng.uniform(-0.1, 0.1)
        base = Vector((math.sin(a) * 1.1, 0.0, 0.0))
        h = rng.uniform(1.1, 1.8)
        w = h * 0.5
        nrm = Vector((0, -1, 0.2)).normalized()
        n_ = Vector((math.cos(a) * 0.4, -1, 0.2)).normalized()
        c = Vector((base.x, 0.0, 0.0))
        idx = []
        for x, z, uu, vv in [(-1, 0, u0, v0), (1, 0, u1, v0), (1, 1, u1, v1), (-1, 1, u0, v1)]:
            p = c + Vector((x * w * 0.5 + 0.0, 0.1 * z * math.sin(q), z * h))
            idx.append(soup.vert(p, (uu, vv), (0.55 + 0.4 * z, rng.random(), 0.5, 0.0), tuple(n_)))
        soup.face(*idx)
    return [soup.build(name)], dict(name=name, kind="undergrowth", radius=1.3, height=1.8)


def litter(name, seed):
    rng = random.Random(seed)
    soup = Soup("forest_plant")
    u0, v0, u1, v1 = fc.cell_uv(PLANT_CELLS["litter"])
    for q in range(4):
        c = Vector((rng.uniform(-0.5, 0.5), rng.uniform(-0.5, 0.5), 0.03 + 0.012 * q))
        a = rng.uniform(0, TAU)
        s = rng.uniform(1.4, 2.0)
        idx = []
        for x, y, uu, vv in [(-1, -1, u0, v0), (1, -1, u1, v0), (1, 1, u1, v1), (-1, 1, u0, v1)]:
            idx.append(soup.vert(c + Vector((x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a), 0)) * s * 0.5,
                                 (uu, vv), (0.8 + 0.2 * rng.random(), rng.random(), 0.5, 0.0), (0, 0, 1)))
        soup.face(*idx)
    return [soup.build(name)], dict(name=name, kind="undergrowth", radius=1.3, height=0.05)


def moss_mat(name, seed):
    rng = random.Random(seed)
    soup = Soup("forest_moss")
    R = rng.uniform(1.0, 1.6)
    rings, per = 7, 28
    idx = [[soup.vert((0, 0, 0.16 * R), (0, 0), (1, 1, 0.5, 1))]]
    for r_i in range(1, rings + 1):
        rr = r_i / rings
        ring = []
        for j in range(per):
            a = TAU * j / per
            rad = R * rr * (1 + 0.28 * nz(math.cos(a) * 1.3 + seed, math.sin(a) * 1.3, 0))
            z = 0.16 * R * (1 - rr ** 2) ** 0.7 + 0.04 * nz(rad * 3, a, seed) - 0.02
            p = (math.cos(a) * rad, math.sin(a) * rad, max(z, -0.02))
            ring.append(soup.vert(p, (p[0] / 1.2, p[1] / 1.2), (1 - 0.55 * rr ** 2.5, 1, 0.5, 1)))
        idx.append(ring)
    for j in range(per):
        soup.face(idx[0][0], idx[1][j], idx[1][(j + 1) % per])
    for a, b in zip(idx[1:], idx[2:]):
        for j in range(per):
            soup.face(a[j], b[j], b[(j + 1) % per], a[(j + 1) % per])
    return [soup.build(name)], dict(name=name, kind="undergrowth", radius=round(R, 2), height=0.16)


# ------------------------------------------------------------------ mushrooms


def lathe(soup, profile, n, colf, cx=0.0, cy=0.0, z0=0.0, tilt=(0.0, 0.0), uvs=1.0):
    """Surface of revolution: profile = [(radius, z), ...] bottom to top; colf(t, th, r, z) -> rgba."""
    rows = []
    for i, (r, z) in enumerate(profile):
        ring = []
        for j in range(n + 1):
            th = TAU * j / n
            x = cx + r * math.cos(th) + tilt[0] * z
            y = cy + r * math.sin(th) + tilt[1] * z
            ring.append(soup.vert((x, y, z0 + z), (j / n * uvs, i / (len(profile) - 1) * uvs), colf(i / (len(profile) - 1), th, r, z)))
        rows.append(ring)
    for a, b in zip(rows, rows[1:]):
        for j in range(n):
            soup.face(a[j], a[j + 1], b[j + 1], b[j])
    return rows


def mushroom(soup, rng, cx, cy, h, cr, kind, giant=False, glow_col=(0.2, 0.95, 0.85)):
    """One closed lathe surface: stem -> gill underside -> rounded rim -> smooth cap top. The stem ends at the cap
    underside. Glow only from the gills, spots and rim; the cap body is dark and opaque."""
    n = 16 if not giant else 44
    hb = h * (0.78 if kind != "tall" else 0.7)
    sr = h * (0.07 if not giant else 0.09)
    cap_h = cr * {"bell": 0.62, "flat": 0.34, "tall": 0.8}[kind]
    tilt = (rng.uniform(-0.05, 0.05), rng.uniform(-0.05, 0.05))
    prof = []
    ns = 7 if not giant else 12
    for i in range(ns + 1):
        t = i / ns
        prof.append((sr * (1.0 + 0.9 * (1 - t) ** 4 + 0.25 * (1 - t)) * (1.0 + 0.15 * t), hb * t, "stem"))
    ng = 5
    for i in range(1, ng + 1):
        u = i / ng
        prof.append((sr * 1.15 + (cr * 0.97 - sr * 1.15) * u, hb - cr * 0.05 * math.sin(math.pi * u) + cr * 0.03 * u, "gill"))
    nr_ = 4
    for i in range(1, nr_ + 1):
        a = -0.6 + (math.pi / 2 + 0.6) * 0.25 * i / nr_
        prof.append((cr * math.cos(a) * 1.0, hb + cr * 0.03 + cap_h * 0.12 * (math.sin(a) + 0.6), "rim"))
    nt = 9 if not giant else 14
    for i in range(1, nt + 1):
        a = 0.25 * math.pi / 2 + (math.pi / 2 - 0.25 * math.pi / 2) * i / nt
        prof.append((max(cr * math.cos(a) * 0.98, 0.0), hb + cr * 0.03 + cap_h * (0.12 * 0.6 + 0.88 * math.sin(a) ** 0.85), "top"))
    seed = rng.random() * 50
    rows = []
    for i, (r, z, tag) in enumerate(prof):
        ring = []
        for j in range(n + 1):
            th = TAU * j / n
            x = cx + r * math.cos(th) + tilt[0] * z
            y = cy + r * math.sin(th) + tilt[1] * z
            if tag == "stem":
                fib = 0.85 + 0.15 * math.sin(th * 12 + z * 2)
                col = (0.5 * fib, 0.44 * fib, 0.36 * fib, 0.0)
            elif tag == "gill":
                gl = 0.55 + 0.45 * abs(math.sin(th * (36 if giant else 20)))
                col = (glow_col[0] * 0.55 * gl, glow_col[1] * 0.55 * gl, glow_col[2] * 0.6 * gl, 0.55 + 0.4 * gl)
            elif tag == "rim":
                col = (glow_col[0] * 0.7, glow_col[1] * 0.7, glow_col[2] * 0.7, 0.8)
            else:
                sp = nz(math.cos(th) * r * 5 / cr + seed, math.sin(th) * r * 5 / cr, z * 0.5)
                mott = 0.8 + 0.4 * nz(math.cos(th) * r * 14 / cr, math.sin(th) * r * 14 / cr, seed)
                if sp > 0.24 and r < cr * 0.9:
                    col = (min(1, glow_col[0] * 1.1), min(1, glow_col[1] * 1.1), min(1, glow_col[2] * 1.1), 1.0)
                else:
                    col = (glow_col[0] * 0.28 * mott, glow_col[1] * 0.2 * mott, glow_col[2] * 0.3 * mott, 0.06)
            ring.append(soup.vert((x, y, z), (j / n, i / (len(prof) - 1)), col))
        rows.append(ring)
    for a_, b_ in zip(rows, rows[1:]):
        for j in range(n):
            soup.face(a_[j], a_[j + 1], b_[j + 1], b_[j])


def shroom_cluster(name, seed, kind):
    rng = random.Random(seed)
    soup = Soup("forest_glow")
    cols = {"bell": (0.2, 0.95, 0.85), "flat": (1.0, 0.62, 0.2), "tall": (0.7, 0.5, 1.0)}
    n = rng.randint(4, 7)
    for q in range(n):
        a = rng.uniform(0, TAU)
        rad = 0 if q == 0 else rng.uniform(0.06, 0.28)
        h = rng.uniform(0.1, 0.26) * (1.5 if q == 0 else 1.0)
        cr = h * rng.uniform(0.5, 0.75)
        if kind == "tall":
            h *= 1.4
            cr *= 0.7
        mushroom(soup, rng, math.cos(a) * rad, math.sin(a) * rad, h, cr, kind, glow_col=cols[kind])
    return [soup.build(name)], dict(name=name, kind="glow_mushroom", radius=0.4, height=0.4)


def shroom_giant(name, seed, glow_col):
    rng = random.Random(seed)
    soup = Soup("forest_glow")
    h = 5.2 if seed % 2 else 4.4
    cr = 2.8 if seed % 2 else 2.3
    mushroom(soup, rng, 0, 0, h, cr, "bell" if seed % 2 else "flat", giant=True, glow_col=glow_col)
    for q in range(5):
        a = rng.uniform(0, TAU)
        rad = rng.uniform(0.9, 1.3)
        mushroom(soup, rng, math.cos(a) * rad, math.sin(a) * rad, rng.uniform(0.4, 0.8), rng.uniform(0.25, 0.4), "bell", glow_col=glow_col)
    return [soup.build(name)], dict(name=name, kind="glow_mushroom_giant", height=h, cap_radius=cr,
                                    collision=dict(shape="circle", r=0.6, profile=[[0, 0.75], [1.5, 0.55], [h, 0.5]]))


def run(builder, *args):
    """Entry for prop scripts: builder returns (objects, meta)."""
    out = fc.out_path()
    fc.clear_scene()
    objs, meta = builder(*args)
    objs = [o for o in objs if o]
    fc.export_objects(objs, out)
    meta["tris"] = fc.tri_total(objs)
    fc.write_meta(meta["name"], meta)
    print(f"[hae] tris={meta['tris']}")
