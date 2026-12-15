"""Rock shells of the three forest_isle caves (C-081, D-64). A's generator carves each cave room into the hillside as a flat,
sky-open cut; the shell roofs it: a rough ceiling arch over the room, a thick rock mass above it that follows the hill (top =
Coons patch of the terrain around the cut, mossy), arched mouth framed by slabs and boulders, hanging roots, stalactites and (crystal
caves) wall crystals and a glowing pool. Metres, Z up; cave-local frame of forest_caves_geo.py: Blender x = u, y = -v.

Pieces per cave (separate GLBs so the camera fade of OccluderFade only hits the part above the hero): `wall` (mouth frame, fades like a wall),
`roof_1..3` (slices of the room along v; ids contain "roof"). Materials carry only names (forest_bark_plate rock, forest_bark_furrow
roots, forest_crystal, forest_glow); Col: R = AO, G = moss, B = variation."""
import math
import random

from mathutils import Vector

from hae import forest_caves_geo as geo
from hae import forest_core as fc
from hae import forest_decor as fd
from hae.forest_core import Soup, nz, sstep

TAU = math.tau
UVK = 1.0 / fc.TILE
FOOT = -0.7
K_ARCH = 24
STEP = 1.1


def B(u, v, z):
    return (u, -v, z)


def lerp(a, b, t):
    return a + (b - a) * t


class Shell:
    def __init__(self, key):
        self.c = geo.Cave(key)
        c = self.c
        self.seed = c.seed
        self.rng = random.Random(c.seed)

    def N(self, x, y, z, s):
        return nz(x * s + self.seed * 1.7, y * s + self.seed * 0.31, z * s)

    def ceil(self, v):
        c = self.c
        mid = sum(c.hc) / 2
        h = lerp(c.mouth_h, mid, sstep(v, c.vf, c.vf + 9.0)) + 0.5 * self.N(0.0, v, 3.0, 0.2) + 0.25 * self.N(0.0, v, 9.0, 0.7)
        return min(max(h, c.mouth_h - 0.2), c.hc[1])

    def height(self, v):
        return max(self.ceil(v) * self.c.dome_fac(v) ** 0.8, 0.05)

    def arch_z(self, a, H, u):
        s = abs(u) / a if a > 1e-6 else 1.0
        return 0.0 if s >= 1.0 else H * (1 - s ** 3) ** (1 / 3)

    def surf(self, v, s):
        """Void surface at station v, ring parameter s in [-1, 1]: displaced (u, z)."""
        c = self.c
        a, H = c.half_w(v), self.height(v)
        u, z = a * s, self.arch_z(a, H, a * s) if a > 0 else 0.0
        w = sstep(z, 0.0, 1.2) * sstep(v - c.vf, 0.0, 1.5)
        if w > 0:
            cz = 0.45 * H
            dx, dz = u, z - cz
            n = math.hypot(dx, dz) or 1.0
            d = 0.8 * (0.55 * self.N(u, v, z, 0.33) + 0.3 * self.N(u, v, z, 0.9)) - 0.1
            d = min(max(d, -0.55), 0.4) * w
            u, z = u + dx / n * d, z + dz / n * d
        return u, z

    def ring(self, v):
        c = self.c
        pts = [(c.half_w(v), FOOT)]
        for k in range(K_ARCH + 1):
            pts.append(self.surf(v, math.cos(math.pi * k / K_ARCH)))
        pts.append((-c.half_w(v), FOOT))
        return pts

    def roof_z(self, u, v):
        c = self.c
        a = c.half_w(v)
        if v >= c.L or a < 0.05:
            return 0.0
        return self.arch_z(a, self.height(v), u)

    def bd(self, u, v):
        c = self.c
        vv = min(max(v, c.vf), c.L)
        return max(c.terr(u, v) + 0.15, self.ceil(vv) + 2.8)

    def top(self, u, v):
        c = self.c
        W, vf, Lp = c.Wp, c.vf, c.Lp
        s, t = (u + W) / (2 * W), (v - vf) / (Lp - vf)
        z = ((1 - t) * self.bd(u, vf) + t * self.bd(u, Lp) + (1 - s) * self.bd(-W, v) + s * self.bd(W, v)
             - ((1 - s) * (1 - t) * self.bd(-W, vf) + s * (1 - t) * self.bd(W, vf) + (1 - s) * t * self.bd(-W, Lp) + s * t * self.bd(W, Lp)))
        edge = min(u + W, W - u, v - vf, Lp - v)
        z += 1.3 * self.N(u, v, 1.0, 0.21) * sstep(edge, 0.0, 3.0) + 0.5 * self.N(u, v, 5.0, 0.6) * sstep(edge, 0.0, 2.0)
        return max(z, self.roof_z(u, v) + 1.3 * sstep(edge, 0.0, 1.0))


# ------------------------------------------------------------------ mesh helpers


class Out:
    def __init__(self):
        self.soups = {}

    def soup(self, piece, mat):
        key = (piece, mat)
        if key not in self.soups:
            self.soups[key] = Soup(mat)
        return self.soups[key]


def grid(out, mat, P, UV, COL, piece_of, ref, away, facing=None):
    """Quad grid P[i][j] (Blender coords) -> faces in the pieces piece_of(i, j) names; normals point away from / toward `ref`."""
    ni, nj = len(P), len(P[0])
    sg = 0.0
    for i in range(ni - 1):
        for j in range(nj - 1):
            a, b, d = Vector(P[i][j]), Vector(P[i + 1][j]), Vector(P[i][j + 1])
            cn = (Vector(P[i + 1][j + 1]) + a) * 0.5
            sg += (b - a).cross(d - a).dot(cn - Vector(ref))
    flip = (sg < 0) == away
    if facing is not None:
        i, j = ni // 2, nj // 3
        a, b, d = Vector(P[i][j]), Vector(P[i + 1][j]), Vector(P[i][j + 1])
        flip = (b - a).cross(d - a).dot(Vector(facing)) < 0
    cache = {}

    def vid(soup, i, j):
        k = (id(soup), i, j)
        if k not in cache:
            cache[k] = soup.vert(P[i][j], UV[i][j], COL[i][j])
        return cache[k]

    for i in range(ni - 1):
        for j in range(nj - 1):
            soup = out.soup(piece_of(i, j), mat)
            q = [vid(soup, i, j), vid(soup, i + 1, j), vid(soup, i + 1, j + 1), vid(soup, i, j + 1)]
            soup.face(*(q[::-1] if flip else q))


def rock_col(sh, u, v, z, moss=0.0, ao=1.0):
    var = 0.5 + 0.5 * sh.N(u, v, z, 1.3)
    return (min(1.0, ao * (0.8 + 0.2 * var)), min(1.0, moss), var, 1.0)


# ------------------------------------------------------------------ void skin (ceiling + inner walls)


def void_skin(sh, out):
    c = sh.c
    vs = []
    v = c.vf
    while v < c.L - 1e-6:
        vs.append(v)
        v += 1.0
    vs.append(c.L)
    P, UV, COL = [], [], []
    for v in vs:
        row, uvr, colr = [], [], []
        pts = sh.ring(v)
        arc = 0.0
        for k, (u, z) in enumerate(pts):
            if k:
                arc += math.hypot(u - pts[k - 1][0], z - pts[k - 1][1])
            row.append(B(u, v, z))
            uvr.append((v * UVK, arc * UVK))
            fm = sstep(v - c.vf, 0.0, 6.0)
            moss = (0.5 * (1 - fm) + 0.1) * (0.5 + 0.5 * sh.N(u, v, z, 0.5)) * (1.0 - sstep(z, 1.0, 4.0) * 0.6)
            colr.append(rock_col(sh, u, v, z, moss, 0.5 + 0.5 * sstep(z, -0.5, 3.0) - 0.15 * sstep(z, 4.0, 8.0)))
        P.append(row)
        UV.append(uvr)
        COL.append(colr)
    mid = (c.vf + c.L) / 2
    grid(out, "forest_bark_plate", P, UV, COL, lambda i, j: f"roof_{c.slice_of((vs[i] + vs[i + 1]) / 2) + 1}", B(0, mid, 2.0), away=False)
    return vs


# ------------------------------------------------------------------ top skin and skirts


def top_skin(sh, out):
    c = sh.c
    W, vf, Lp = c.Wp, c.vf, c.Lp
    nu, nv = int(math.ceil(2 * W / STEP)), int(math.ceil((Lp - vf) / STEP))
    us = [-W + 2 * W * i / nu for i in range(nu + 1)]
    vs = [vf + (Lp - vf) * j / nv for j in range(nv + 1)]
    P, UV, COL = [], [], []
    for u in us:
        row, uvr, colr = [], [], []
        for v in vs:
            z = sh.top(u, v)
            row.append(B(u, v, z))
            uvr.append((u * UVK, v * UVK))
            edge = min(u + W, W - u, v - vf, Lp - v)
            moss = min(1.0, 0.55 + 0.45 * sh.N(u, v, 0.0, 0.3) + 0.3 * sstep(edge, 0.0, 3.0))
            colr.append(rock_col(sh, u, v, z, moss, 0.95))
        P.append(row)
        UV.append(uvr)
        COL.append(colr)
    mid = (c.vf + c.L) / 2
    grid(out, "forest_bark_plate", P, UV, COL, lambda i, j: f"roof_{c.slice_of((vs[j] + vs[j + 1]) / 2) + 1}", B(0, mid, -6.0), away=True)
    sides = [("L", lambda j: (-W, vs[j]), nv), ("R", lambda j: (W, vs[j]), nv)]
    for name, at, n in sides:
        skirt(sh, out, [at(j) for j in range(n + 1)], lambda u, v: (-1 if u < 0 else 1, 0))
    skirt(sh, out, [(u, Lp) for u in us], lambda u, v: (0, 1))


def skirt(sh, out, pts, nrm):
    """Vertical rock band from the top edge down to 0.9 m below the terrain along a perimeter polyline."""
    c = sh.c
    cols = []
    top_h = []
    bot_h = []
    for u, v in pts:
        t = sh.top(u, v)
        nx, nv_ = nrm(u, v)
        b = min(c.terr(u, v), c.terr(u + nx * 1.5, v + nv_ * 1.5)) - 0.9
        top_h.append(t)
        bot_h.append(min(b, t - 0.9))
    m = max(2, int(math.ceil(max(t - b for t, b in zip(top_h, bot_h)) / 1.8)))
    P, UV, COL = [], [], []
    run = 0.0
    for i, (u, v) in enumerate(pts):
        if i:
            run += math.hypot(u - pts[i - 1][0], v - pts[i - 1][1])
        nx, nv_ = nrm(u, v)
        row, uvr, colr = [], [], []
        for k in range(m + 1):
            f = k / m
            z = lerp(bot_h[i], top_h[i], f)
            push = 0.35 * sh.N(u, v, z, 0.45) * sstep(f, 0.0, 0.15) * (1 - sstep(f, 0.9, 1.0))
            row.append(B(u + nx * push, v + nv_ * push, z))
            uvr.append((run * UVK, z * UVK))
            colr.append(rock_col(sh, u, v, z, 0.55 * sstep(f, 0.85, 1.0), 0.55 + 0.4 * f))
        P.append(row)
        UV.append(uvr)
        COL.append(colr)
    mid_v = (c.vf + c.L) / 2
    grid(out, "forest_bark_plate", P, UV, COL, lambda i, j: f"roof_{c.slice_of((pts[i][1] + pts[i + 1][1]) / 2) + 1}", B(0, mid_v, -2.0), away=True)


# ------------------------------------------------------------------ facade, slabs, boulders, roots


def facade(sh, out):
    c = sh.c
    vf, W, aM = c.vf, c.Wp, c.aM
    arch = sorted(sh.ring(vf)[1:-1], key=lambda p: p[0])
    cols = []
    u = -W
    left = []
    while u < -aM - 0.6:
        left.append(u)
        u += 1.1
    for u in left:
        cols.append((u, c.terr(u, vf) - 0.9, False))
    for u, z in arch:
        cols.append((u, z, True))
    for u in [-x for x in reversed(left)]:
        cols.append((u, c.terr(u, vf) - 0.9, False))
    m = 7
    P, UV, COL = [], [], []
    run = 0.0
    for i, (u, zb, is_arch) in enumerate(cols):
        zt = max(sh.top(u, vf), zb + 1.0)
        if i:
            run += abs(u - cols[i - 1][0])
        row, uvr, colr = [], [], []
        for k in range(m + 1):
            f = k / m
            z = lerp(zb, zt, f)
            w = sstep(k, 0.0, 2.0) * (1 - sstep(k, m - 1.5, m))
            if not is_arch:
                w = max(w, 0.35 * (1 - sstep(k, m - 1.5, m)))
            push = 0.45 * sh.N(u, 0.0, z, 0.5) * w
            row.append(B(u, vf - push, z))
            uvr.append((run * UVK, z * UVK))
            colr.append(rock_col(sh, u, vf, z, 0.7 * sstep(f, 0.85, 1.0) + 0.15, 0.6 + 0.35 * sstep(z, 0.0, 3.0)))
        P.append(row)
        UV.append(uvr)
        COL.append(colr)
    grid(out, "forest_bark_plate", P, UV, COL, lambda i, j: "wall", B(0, vf + 6.0, 3.0), away=True)


def slab(sh, out, d, piece="wall"):
    n = 6
    rng = random.Random(sh.seed + int(d["u"] * 10) + 7)
    soup = out.soup(piece, "forest_bark_plate")
    yaw, lean = d["yaw"], d["lean"]
    cz = d["z0"] + d["hz"]
    for ax in range(3):
        for sg in (-1, 1):
            P, UV, COL = [], [], []
            for i in range(n + 1):
                r, ur, cr = [], [], []
                for j in range(n + 1):
                    a, b = -1 + 2 * i / n, -1 + 2 * j / n
                    p = [0.0, 0.0, 0.0]
                    p[ax], p[(ax + 1) % 3], p[(ax + 2) % 3] = sg, a, b
                    L = math.sqrt(sum(x * x for x in p))
                    q = [lerp(p[k], p[k] / L * 1.25, 0.4) for k in range(3)]
                    bump = 1.0 + 0.16 * sh.N(p[0] * 2 + d["u"], p[1] * 2 + d["v"], p[2] * 2, 1.1) + 0.05 * rng.uniform(-1, 1)
                    x, y, z = q[0] * d["hx"] * bump, q[1] * d["hy"] * bump, q[2] * d["hz"] * bump
                    x += z * lean
                    u = d["u"] + x * math.cos(yaw) - y * math.sin(yaw)
                    v = d["v"] + x * math.sin(yaw) + y * math.cos(yaw)
                    zz = max(cz + z, d["z0"] + 0.0)
                    r.append(B(u, v, zz))
                    ur.append(((u + v) * UVK, zz * UVK))
                    cr.append(rock_col(sh, u, v, zz, 0.7 * sstep(q[2], 0.2, 0.9), 0.65 + 0.3 * sstep(q[2], -0.8, 0.4)))
                P.append(r)
                UV.append(ur)
                COL.append(cr)
            grid(out, "forest_bark_plate", P, UV, COL, lambda i, j: piece, B(d["u"], d["v"], cz), away=True)


def boulder(sh, out, u, v, R, H, seed):
    soup = out.soup("wall", "forest_bark_plate")
    rng = random.Random(seed)
    n0 = len(soup.v)
    fd.rock_base(soup, rng, u, -v, R, H, seed)
    z0 = min(sh.c.terr(u + R * math.cos(a), v + R * math.sin(a)) for a in (0, 1.6, 3.1, 4.7)) + 0.1
    for i in range(n0, len(soup.v)):
        x, y, z = soup.v[i]
        soup.v[i] = (x, y, z + z0)
        soup.uv[i] = ((x + y) * UVK, (z + z0) * UVK)


def roots(sh, out):
    c = sh.c
    rng = random.Random(sh.seed + 33)
    soup = out.soup("wall", "forest_bark_furrow")
    for k in range(10):
        u = rng.uniform(-c.aM - 2.2, c.aM + 2.2)
        v = c.vf - rng.uniform(0.1, 0.6)
        z0 = sh.top(u, c.vf) - 0.5 - rng.uniform(0.0, 1.5)
        z0 = max(z0, c.mouth_h + 0.6)
        zlen = min(rng.uniform(1.8, 4.2), z0 - (c.mouth_h - 0.5 if abs(u) < c.aM * 0.7 else 1.8))
        sway = rng.uniform(-0.4, 0.4)
        pts = [B(u + sway * t * t, v - 0.15 * t, z0 - zlen * t) for t in (0.0, 0.3, 0.6, 0.85, 1.0)]
        r0 = rng.uniform(0.05, 0.11)
        fd.solid_tube(soup, pts[::-1], [0.012, r0 * 0.35, r0 * 0.55, r0 * 0.8, r0], 6, (0.5, rng.random()), lambda i: (0.7, 0.05, rng.random(), 1.0))


def stalactites(sh, out, count):
    c = sh.c
    rng = random.Random(sh.seed + 77)
    made = 0
    while made < count:
        v = rng.uniform(c.vf + 1.5, c.L - 1.0)
        a = c.half_w(v)
        u = rng.uniform(-a * 0.82, a * 0.82)
        zc = sh.roof_z(u, v)
        if zc < 3.0:
            continue
        su, sz = sh.surf(v, u / a)
        zc = sz + 0.25
        ln = rng.uniform(0.5, 1.7) * (1.2 if made % 7 == 0 else 1.0)
        r0 = rng.uniform(0.13, 0.32)
        jx, jy = rng.uniform(-0.08, 0.08), rng.uniform(-0.08, 0.08)
        soup = out.soup(f"roof_{c.slice_of(v) + 1}", "forest_bark_plate")
        pts = [B(su, v, zc), B(su + jx, v + jy, zc - ln * 0.5), B(su + jx * 1.5, v + jy * 1.5, zc - ln)]
        fd.solid_tube(soup, pts[::-1], [0.015, r0 * 0.55, r0], 7, (su * UVK, zc * UVK), lambda i, tw=rng.random(): (0.55 - 0.1 * i, 0.0, tw, 1.0))
        made += 1


def wall_crystals(sh, out, count):
    c = sh.c
    rng = random.Random(sh.seed + 91)
    for k in range(count):
        v = rng.uniform(c.vf + 2.0, c.L - 1.5)
        s = rng.choice((-1, 1)) * math.sin(rng.uniform(0.15, 1.45)) if k % 3 else rng.uniform(-0.6, 0.6)
        u, z = sh.surf(v, s)
        if z < 0.8:
            continue
        H = sh.height(v)
        dx, dz = -u, H * 0.45 - z
        n = math.hypot(dx, dz) or 1.0
        axis = Vector((dx / n + rng.uniform(-0.3, 0.3), rng.uniform(-0.3, 0.3), dz / n + rng.uniform(-0.25, 0.25)))
        base = Vector(B(u, v, z)) - axis.normalized() * 0.28
        h = rng.uniform(0.5, 1.5)
        soup = out.soup(f"roof_{c.slice_of(v) + 1}", "forest_crystal")
        for q in range(rng.randint(1, 3)):
            jit = Vector((rng.uniform(-0.18, 0.18), rng.uniform(-0.18, 0.18), rng.uniform(-0.18, 0.18)))
            fd.crystal(soup, base + jit, (axis + jit * 1.6).normalized(), h * rng.uniform(0.55, 1.0), rng.uniform(0.07, 0.15), rng,
                       fd.HUES[(k + q) % len(fd.HUES)])


def pool(sh, out, spec):
    pu, pv, pr = spec
    c = sh.c
    soup = out.soup("wall", "forest_crystal")
    n = 24
    ctr = soup.vert(B(pu, pv, 0.07), (0, 0), (0.08, 0.7, 0.62, 0.55))
    ring = []
    for k in range(n):
        a = TAU * k / n
        r = pr * (1 + 0.1 * sh.N(math.cos(a), math.sin(a), 0, 1.7))
        ring.append(soup.vert(B(pu + r * math.cos(a), pv + r * math.sin(a), 0.06), (0, 0), (0.06, 0.55, 0.5, 0.25)))
    for k in range(n):
        soup.face(ctr, ring[(k + 1) % n], ring[k])
    stone = out.soup("wall", "forest_bark_plate")
    rng = random.Random(sh.seed + 12)
    for k in range(9):
        a = TAU * (k + rng.uniform(-0.2, 0.2)) / 9
        R = rng.uniform(0.35, 0.6)
        n0 = len(stone.v)
        fd.rock_base(stone, rng, pu + (pr + 0.3) * math.cos(a), -(pv + (pr + 0.3) * math.sin(a)), R, R * rng.uniform(0.8, 1.2), sh.seed + k)
        for i in range(n0, len(stone.v)):
            x, y, z = stone.v[i]
            stone.v[i] = (x, y, z + 0.02)
            stone.uv[i] = ((x + y) * UVK, z * UVK)


# ------------------------------------------------------------------ forecourt cliffs (goblin cave, C-083)

FC_STEP = 0.9
FC_ROW = 1.1
FC_FRONT = (14.3, 33.5)


def fc_cross(c, sgn, axis, a, z):
    """First terrain crossing of height z walking out from the room (axis u: |u| at station v=a; axis v: v at column u=a)."""
    if axis == "u":
        u = c.hw
        while c.terr(sgn * u, a) < z and u < c.hw + 14.0:
            u += 0.05
        return u
    v = c.fore - 2.0
    while c.terr(sgn * a, v) < z and v < c.Lp:
        v += 0.05
    return v


def fc_push(sh, sgn, a, z, zmax):
    """Inward displacement of the layered rock face: strata with overhanging ledges."""
    t = sstep(z, 0.2, 1.5) * (1 - sstep(z, zmax - 1.2, zmax - 0.2))
    layer_h = 1.55 + 0.35 * sh.N(sgn * 3.0, a, 0.0, 0.25)
    q = z / layer_h + 0.35 * sh.N(sgn, a, z, 0.3)
    k = math.floor(q)
    f = q - k
    amp = 0.35 + 0.35 * (0.5 + 0.5 * nz(k * 1.7 + sgn * 4.1, a * 0.35, 0.0))
    ledge = amp * (1 - sstep(f, 0.55, 0.95)) * (0.6 + 0.4 * sstep(f, 0.0, 0.2))
    facet = 0.2 * sh.N(sgn * 9.0, a, z, 0.8)
    return 0.12 + (ledge + facet) * t


def fc_strip(sh, out, sgn, axis, params, rng):
    """One lined cliff face: columns along `params`, rows by height; returns nothing, adds rock + hanging roots."""
    c = sh.c
    P, UV, COL, tops = [], [], [], []
    run = 0.0
    for i, a in enumerate(params):
        if i:
            run += params[i] - params[i - 1]
        if axis == "u":
            zmax = max(c.terr(sgn * (c.hw + 0.25 * k), a) for k in range(60))
            taper = 1.0
        else:
            zmax = max(c.terr(sgn * a, c.fore - 2.0 + 0.4 * k) for k in range(50))
            taper = 1.0 - 0.8 * sstep(a, FC_FRONT[1] - 5.0, FC_FRONT[1])
        ztop = max(zmax * taper - 0.15, 0.3)
        m = max(3, int(math.ceil((ztop + 0.6) / FC_ROW)))
        pts, uvr, colr = [], [], []
        for k in range(m + 1):
            z = -0.6 + (ztop + 0.6) * k / m
            zc = min(max(z, 0.1), ztop)
            cr = fc_cross(c, sgn, axis, a, zc)
            d = fc_push(sh, sgn, a, max(z, 0.1), ztop)
            if axis == "u":
                pts.append(B(sgn * (cr - d), a, z))
            else:
                pts.append(B(sgn * a, cr - d, z))
            uvr.append((run * UVK, z * UVK))
            f = z / max(ztop, 0.1)
            colr.append(rock_col(sh, sgn * a, cr, z, 0.18 + 0.7 * sstep(f, 0.82, 1.0) + 0.2 * sh.N(a, cr, z, 0.5), 0.5 + 0.4 * f))
        top = pts[-1]
        for dx, dz in ((0.7, 0.25), (1.6, 0.2), (2.6, 0.1)):
            if axis == "u":
                uu = abs(top[0]) + dx
                pts.append(B(sgn * uu, a, c.terr(sgn * uu, a) + dz + 0.25 * sh.N(uu, a, 0.0, 0.5)))
                colr.append(rock_col(sh, sgn * uu, a, 0.0, 0.95, 0.95))
            else:
                vv = -top[1] + dx
                pts.append(B(sgn * a, vv, c.terr(sgn * a, vv) + dz + 0.25 * sh.N(a, vv, 0.0, 0.5)))
                colr.append(rock_col(sh, sgn * a, vv, 0.0, 0.95, 0.95))
            uvr.append((run * UVK, (ztop + dx) * UVK))
        tops.append((pts[-4], ztop))
        P.append(pts), UV.append(uvr), COL.append(colr)
    cols = max(len(r) for r in P)
    for r, ur, cr in zip(P, UV, COL):
        while len(r) < cols:
            r.append(r[-1]), ur.append(ur[-1]), cr.append(cr[-1])
    ref = B(0.0, (c.fore + c.vf) / 2, 3.0) if axis == "u" else B(sgn * 20.0, c.fore - 6.0, 3.0)
    grid(out, "forest_bark_plate", P, UV, COL, lambda i, j: "wall", ref, away=False, facing=(-sgn, 0.0, 0.0) if axis == "u" else (0.0, 1.0, 0.0))
    soup = out.soup("wall", "forest_bark_furrow")
    for _ in range(6):
        i = rng.randrange(1, len(params) - 1)
        top, ztop = tops[i]
        if ztop < 4.0:
            continue
        ln = min(rng.uniform(1.8, 4.5), ztop - 1.0)
        r0 = rng.uniform(0.05, 0.1)
        sway = rng.uniform(-0.3, 0.3)
        tu, tv, tz = top[0], -top[1], top[2] + 0.2
        ix, iv = (-sgn, 0.0) if axis == "u" else (0.0, -1.0)
        line = [B(tu + ix * (0.12 + 0.1 * t), tv + iv * (0.12 + 0.1 * t) + sway * t * t, tz - ln * t) for t in (0.0, 0.3, 0.6, 0.85, 1.0)]
        fd.solid_tube(soup, line[::-1], [0.012, r0 * 0.35, r0 * 0.55, r0 * 0.8, r0], 6, (0.5, rng.random()), lambda q: (0.7, 0.05, rng.random(), 1.0))


def forecourt(sh, out):
    c = sh.c
    v0, v1 = c.fore, c.vf + 0.4
    nvs = int(math.ceil((v1 - v0) / FC_STEP))
    vs = [v0 + (v1 - v0) * i / nvs for i in range(nvs + 1)]
    nus = int(math.ceil((FC_FRONT[1] - FC_FRONT[0]) / FC_STEP))
    us = [FC_FRONT[0] + (FC_FRONT[1] - FC_FRONT[0]) * i / nus for i in range(nus + 1)]
    rng = random.Random(sh.seed + 303)
    for sgn in (-1, 1):
        fc_strip(sh, out, sgn, "u", vs, rng)
        fc_strip(sh, out, sgn, "v", us, rng)
    for i, (u, v, R) in enumerate(c.foot_rocks()):
        boulder(sh, out, u, v, R, R * 0.9, c.seed * 10 + 50 + i)


# ------------------------------------------------------------------ pieces


def cave_piece(name, key, piece):
    sh = Shell(key)
    c = sh.c
    out = Out()
    void_skin(sh, out)
    top_skin(sh, out)
    facade(sh, out)
    for d in c.slabs():
        slab(sh, out, d)
    for i, (u, v, R, H) in enumerate(c.boulders()):
        boulder(sh, out, u, v, R, H, c.seed * 10 + i)
    roots(sh, out)
    if getattr(c, "fore", None):
        forecourt(sh, out)
    stalactites(sh, out, 34 if key == "goblin" else 30)
    if c.crystals:
        wall_crystals(sh, out, c.crystals)
    if c.pool:
        pool(sh, out, c.pool)
    objs = []
    for (pc, mat), soup in sorted(out.soups.items()):
        if pc == piece and soup.f:
            objs.append(soup.build(f"{name}_{mat}"))
    if not objs:
        raise ValueError(f"{name}: empty piece")
    return objs, dict(name=name, kind="cave_shell", cave=key, piece=piece)


# ------------------------------------------------------------------ bones


def bones(name, seed):
    rng = random.Random(seed)
    soup = Soup("forest_glow")
    bone = lambda: (0.78 + rng.uniform(-0.05, 0.05), 0.72 + rng.uniform(-0.05, 0.05), 0.58 + rng.uniform(-0.05, 0.05), 0.0)
    for k in range(7):
        a = rng.uniform(0, TAU)
        d = rng.uniform(0.0, 0.7)
        L = rng.uniform(0.32, 0.55)
        ang = rng.uniform(0, TAU)
        cx, cy = math.cos(a) * d, math.sin(a) * d
        dx, dy = math.cos(ang) * L / 2, math.sin(ang) * L / 2
        col = bone()
        fd.solid_tube(soup, [(cx - dx, cy - dy, 0.03), (cx, cy, 0.04), (cx + dx, cy + dy, 0.03)], [0.035, 0.022, 0.035], 5, (0.5, 0.5), lambda i, c=col: c)
        for sgn in (-1, 1):
            e = Vector((cx + sgn * dx, cy + sgn * dy, 0.04))
            fd.solid_tube(soup, [e - Vector((0, 0, 0.03)), e + Vector((0, 0, 0.0)), e + Vector((0, 0, 0.035))], [0.012, 0.045, 0.012], 5, (0.5, 0.5), lambda i, c=col: c)
    sx, sy = rng.uniform(-0.25, 0.25), rng.uniform(-0.25, 0.25)
    col = bone()
    fd.solid_tube(soup, [(sx, sy, 0.02), (sx, sy, 0.1), (sx, sy, 0.19), (sx, sy, 0.24)], [0.07, 0.13, 0.1, 0.02], 8, (0.5, 0.5), lambda i, c=col: c)
    for sgn in (-1, 1):
        fd.solid_tube(soup, [(sx + sgn * 0.05, sy - 0.1, 0.12), (sx + sgn * 0.05, sy - 0.14, 0.12)], [0.03, 0.03], 5, (0.5, 0.5), lambda i: (0.08, 0.07, 0.06, 0.0))
    return [soup.build(name)], dict(name=name, kind="decor", height=0.3, radius=0.9)
