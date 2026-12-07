"""Fitted armor parts on top of hae/armor_fit.py: torso / sleeve / plate shells, pauldrons, tassets, tabard,
belt, cloak, helmet shell, mail / cloth neck guards, gloves (offset hero hand + cuff + plates) and boots
(bone-derived last + measured shaft). All sizes in metres, A-pose, -Y = front, +X = character's left."""
import math

import bpy
from mathutils import Vector

from hae import armor_fit as F

# Darker, desaturated noble-military palette (weapons: hae/weapon_models.py).
STEEL, STEEL_D, STEEL_L = "#878E97", "#4A505A", "#A9AFB7"
IRON, IRON_D = "#74777D", "#424449"
MAIL, MAIL_D = "#6A7078", "#4A4F57"
BLUE, BLUE_D = "#284B6E", "#1A3149"
GOLD, BRASS = "#C4933C", "#9C7A3E"
LEATHER, LEATHER_D, LEATHER_L = "#5C3923", "#3A2416", "#7A5034"
LINEN, LINEN_D = "#A39880", "#776E5C"
HOOD, HOOD_D = "#4A5442", "#30382C"
SOLE = "#2C211A"
GEM_BLUE, GEM_RED = "#3D78C8", "#A82626"
DARK = "#16141A"
TZ = "torso+legs+upperarm_L+upperarm_R"
SIDES = (("L", 1), ("R", -1))
TAU = 2 * math.pi


def sstep(x, a, b):
    t = min(1.0, max(0.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


def gridpts(H, zone, od, U, V, off, rmax=0.4, gap=0.03, plate=None, hang=0.0, wrap=False, R=None):
    """Measured grid: od(u, v) -> (origin, unit dir); R = body radius + off(i, j, u, v)."""
    if R is None:
        R = F.fill([[H.far(zone, *od(u, v), rmax, gap) for v in V] for u in U])
    if hang:
        for i in range(1, len(U)):
            R[i] = [max(r, p - hang) for r, p in zip(R[i], R[i - 1])]
    if plate:
        R = F.smooth(R, *plate, wrap=wrap)
    P = []
    for i, u in enumerate(U):
        row = []
        for j, v in enumerate(V):
            o, d = od(u, v)
            k = off(i, j, u, v) if callable(off) else off
            row.append(o + d * (R[i][j] + k))
        P.append(row)
    ctr = [od(u, V[len(V) // 2])[0] for u in U]
    return P, ctr


def put(mb, P, ctr, col, wrap=False, thick=0.0, lip=None, inner=None, cap=(False, False)):
    C = [[col(i, j) if callable(col) else col for j in range(len(P[0]))] for i in range(len(P))]
    return F.surface(mb, P, C, wrap, thick, lip, ctr, inner, cap)


def nrm(P, ctr, i, j, wrap=True):
    rows, cols = len(P), len(P[0])
    a = P[min(i + 1, rows - 1)][j] - P[max(i - 1, 0)][j]
    if wrap:
        b = P[i][(j + 1) % cols] - P[i][(j - 1) % cols]
    else:
        b = P[i][min(j + 1, cols - 1)] - P[i][max(j - 1, 0)]
    n = a.cross(b)
    if n.length < 1e-9:
        n = P[i][j] - ctr[i]
    n.normalize()
    return n if n.dot(P[i][j] - ctr[i]) >= 0 else -n


def rowpath(P, ctr, i, out=0.0, wrap=True, js=None):
    js = range(len(P[0])) if js is None else js
    return [P[i][j] + nrm(P, ctr, i, j, wrap) * out for j in js]


def colpath(P, ctr, j, out=0.0, wrap=True, iz=None):
    iz = range(len(P)) if iz is None else iz
    return [P[i][j] + nrm(P, ctr, i, j, wrap) * out for i in iz]


def rim(mb, path, r, col, closed=False, n=4, flat=1.0):
    F.sweep(mb, path, (r, r * flat), n, col, closed=closed)


def rivets(mb, P, ctr, i, js, r, col, wrap=True, out=0.0):
    for j in js:
        n = nrm(P, ctr, i, j, wrap)
        F.stud(mb, P[i][j] + n * out, n, r, col)


def stitch(mb, path, col, w=0.0026, every=2, nrms=None):
    """Dashed stitch line along a path (short strips on every second segment)."""
    for k in range(0, len(path) - 1, every):
        a, b = path[k], path[k + 1]
        F.bar(mb, a.lerp(b, 0.15), a.lerp(b, 0.85), w, col, nrms[k] if nrms else None)


def banded(a, b, rows, w, first=False, last=True):
    """lin(a, b, rows) plus a row w inside each banded end (a crisp trim band between the last two rows)."""
    U = F.lin(a, b, rows)
    sg = 1 if b >= a else -1
    if last:
        U[len(U) - 1:len(U) - 1] = [b - sg * w * 1.3, b - sg * w]
    if first:
        U[1:1] = [a + sg * w, a + sg * w * 1.3]
    return U


def bandcol(col, trim, nrows, first=False, last=True, ncols=None, sides=False):
    """Colour fn: trim on the banded end rows (and the two outer columns when sides)."""
    base = col if callable(col) else (lambda i, j: col)
    if not trim:
        return base

    def f(i, j):
        if (last and i >= nrows - 2) or (first and i <= 1):
            return trim
        if sides and (j <= 1 or j >= ncols - 2):
            return trim
        return base(i, j)
    return f


# ------------------------------------------------------------------ origin / direction functions

def torso_od(yc=0.012, pivot=1.30, r0=0.13):
    """Torso rays: horizontal below `pivot`; above it they start at the pivot and rise towards height z at
    radius r0, so the sloped shoulder / trapezius tops are measured (and offset) along their normals."""
    def od(z, th):
        if z <= pivot:
            return Vector((0, yc, z)), Vector((math.sin(th), -math.cos(th), 0))
        return Vector((0, yc, pivot)), Vector((math.sin(th) * r0, -math.cos(th) * r0, z - pivot)).normalized()
    return od


def limb_od(axis):
    def od(t, th):
        p, _ = axis.at(t)
        d, f, s = axis.frame(t)
        return p, f * math.cos(th) + s * math.sin(th)
    return od


def sphere_od(C, A, e1, e2):
    C, A, e1, e2 = (Vector(x) for x in (C, A, e1, e2))
    return lambda phi, beta: (C, (A * math.cos(phi) + (e1 * math.cos(beta) + e2 * math.sin(beta)) * math.sin(phi)).normalized())


def arm_axis(H, s):
    side = "Left" if s > 0 else "Right"
    a, b, c_ = H.head(f"{side}UpperArm"), H.head(f"{side}LowerArm"), H.head(f"{side}Hand")
    tip = c_ + (c_ - b).normalized() * 0.10
    ax = F.Axis([a, b, c_, tip], mirror=s < 0)
    L = ax.L
    ax.t_elbow = (b - a).length / L
    ax.t_wrist = ((b - a).length + (c_ - b).length) / L
    return ax


def leg_axis(H, s):
    side = "Left" if s > 0 else "Right"
    hip, knee, ankle = H.head(f"{side}UpperLeg"), H.head(f"{side}LowerLeg"), H.head(f"{side}Foot")
    top = hip + Vector((-s * 0.012, 0, 0.13))
    ax = F.Axis([top, hip, knee, ankle], mirror=s < 0, blend=0.04)
    return ax


def t_for_z(axis, z):
    lo, hi = 0.0, 1.0
    for _ in range(40):
        m = (lo + hi) / 2
        if axis.at(m)[0].z > z:
            lo = m
        else:
            hi = m
    return (lo + hi) / 2


# ------------------------------------------------------------------ torso layers

def torso_layer(mb, H, z0, z1, off, col, rows=10, n=20, plate=(0, 1, 1), thick=0.005, zone="torso+legs",
                ztop=None, part_zone="torso+legs", rigid=0.0, bands=(None, None), bw=0.05, lip=2):
    """Closed torso shell z0..z1 (ztop(th) overrides z1 per column, e.g. lower under the arms);
    bands = (bottom, top) trim colours."""
    mb.part(part_zone, rigid)
    V = [TAU * j / n for j in range(n)]
    U = banded(0.0, 1.0, rows, bw, bool(bands[0]), bool(bands[1]))
    if bands[0] or bands[1]:
        b0, b1 = bands
        base = col if callable(col) else (lambda i, j, c_=col: c_)
        nr = len(U)
        col = lambda i, j: b0 if (b0 and i <= 1) else (b1 if (b1 and i >= nr - 2) else base(i, j))
    od0 = torso_od()

    def od(u, th):
        top = ztop(th) if ztop else z1
        return od0(z0 + (top - z0) * u, th)
    P, ctr = gridpts(H, zone, od, U, V, off, plate=plate, wrap=True)
    put(mb, P, ctr, col, wrap=True, thick=thick, lip=lip)
    return P, ctr, od


def sleeve(mb, H, s, t0, t1, off, col, rows=6, n=12, plate=(0, 1, 1), flare=None, thick=0.005):
    """Upper-arm sleeve; t0 / t1 in shoulder (0) .. elbow (1) units (the chest hides the UpperArm zone,
    so chest sleeves reach ~1.04)."""
    ax = arm_axis(H, s)
    te = ax.t_elbow
    mb.part(f"arm_{'L' if s > 0 else 'R'}+upperarm_{'L' if s > 0 else 'R'}")
    U = F.lin(t0 * te, t1 * te, rows)
    V = [TAU * j / n for j in range(n)]
    o = (lambda i, j, u, v: off + flare(u / te)) if flare else off
    P, ctr = gridpts(H, f"arm_{'L' if s > 0 else 'R'}", limb_od(ax), U, V, o, rmax=0.2, plate=plate, wrap=True)
    put(mb, P, ctr, col, wrap=True, thick=thick, lip=1)
    return P, ctr, ax


def pauldron(mb, H, s, lames, col, trim=None, dome=(0.1, 0.72, 0.03), rivet=None, span=(-55, 235), n=12,
             tilt=30, spike=None):
    """Layered shoulder: dome (phi0, phi1, off) over the shoulder ball + lames [(phi0, phi1, off)] over the
    outer arc. Measured on torso + upper arm, smoothed, rigid-ish (upper arm / shoulder blend)."""
    sd = "L" if s > 0 else "R"
    side = "Left" if s > 0 else "Right"
    ua = H.head(f"{side}UpperArm")
    C = Vector((ua.x - s * 0.015, 0.0, ua.z - 0.015))
    a = math.radians(tilt)
    A = Vector((s * math.sin(a), 0, math.cos(a)))
    e1 = Vector((0, -1, 0))
    e2 = A.cross(e1) * s
    od = sphere_od(C, A, e1, e2)
    zone = f"torso+upperarm_{sd}"
    out = []
    mb.part(f"upperarm_{sd}+torso", rigid=0.75)
    p0, p1, off = dome
    U = banded(p0, p1, 4, 0.07, last=bool(trim))
    V = [TAU * j / n for j in range(n)]
    P, ctr = gridpts(H, zone, od, U, V, off, rmax=0.3, plate=(1, 1, 2), wrap=True)
    put(mb, P, ctr, bandcol(col, trim, len(U)), wrap=True, thick=0.006, lip=1, cap=(True, False))
    out.append((P, ctr))
    if spike:
        k = len(U) // 2
        for j in spike[0]:
            j %= len(P[0])
            n_ = nrm(P, ctr, k, j)
            tip = P[k][j] + n_ * spike[1]
            F.sweep(mb, [P[k][j] - n_ * 0.005, P[k][j] + n_ * spike[1] * 0.5, tip],
                    [(0.022, 0.022), (0.013, 0.013), (0.0, 0.0)], 6, spike[2])
    b0, b1 = (math.radians(x) for x in span)
    Vb = F.lin(b0, b1, n - 2)
    for k, (q0, q1, off) in enumerate(lames):
        mb.part(f"upperarm_{sd}+torso", rigid=0.75)
        U = banded(q0, q1, 3, 0.06, last=bool(trim))
        P, ctr = gridpts(H, zone, od, U, Vb, off, rmax=0.3, plate=(1, 1, 2))
        put(mb, P, ctr, bandcol(col, trim, len(U)), thick=0.005, lip=1)
        if rivet:
            rivets(mb, P, ctr, 1, range(1, len(Vb) - 1, 3), 0.006, rivet, wrap=False)
        out.append((P, ctr))
    return out


def shoulder_cap(mb, H, s, col, trim=None, off=0.022):
    """Leather / cloth cap: a dome only (light armor)."""
    return pauldron(mb, H, s, [], col, trim, dome=(0.1, 0.95, off), n=12)


def skirt(mb, H, s, z0, z1, th0, th1, off, col, rows=5, cols=7, plates=1, step=0.006, trim=None, rivet=None,
          hang=0.003, zigzag=0.0, flare=0.018):
    """Per-leg skirt panel / tasset from z0 down to z1 over theta th0..th1 (degrees, 0 front, 90 outer side),
    `plates` stacked lames (each lower one steps out). Weights: Hips at the belt blending into the own thigh
    (explicit), so each panel swings with its leg."""
    sd = "L" if s > 0 else "R"
    side = "Left" if s > 0 else "Right"
    ax = leg_axis(H, s)
    od0 = limb_od(ax)
    od = lambda t, th: od0(t, -th)

    def wfun(co):
        k = 0.85 * sstep(z0 - co.z, 0.02, 0.16)
        return F.norm4({"Hips": 1 - k, f"{side}UpperLeg": k})
    V = F.lin(math.radians(th0), math.radians(th1), cols)
    zs = F.lin(z0, z1, plates + 1)
    res = []
    for k in range(plates):
        mb.part(f"thigh_{sd}+hips", wfun=wfun)
        za, zb = zs[k] + (0.02 if k else 0.0), zs[k + 1]
        U = [t_for_z(ax, z) for z in banded(za, zb, rows if plates == 1 else 3, 0.012, last=bool(trim))]

        def o(i, j, u, v, k=k):
            f = i / max(1, len(U) - 1)
            zz = 0.0
            if zigzag:
                zz = zigzag * (1 if j % 2 else -0.4) * f * f
            return off + k * step + flare * (f + k) / plates + zz
        P, ctr = gridpts(H, f"legs+torso", od, U, V, o, rmax=0.35, plate=(1, 1, 2), hang=hang)
        if zigzag:
            for j in range(cols):
                d = (j % 2) * zigzag * 2.2
                P[-1][j] = P[-1][j] + Vector((0, 0, d))
        put(mb, P, ctr, bandcol(col, trim, len(U)), thick=0.005, lip=1)
        if rivet:
            rivets(mb, P, ctr, 0, range(1, cols - 1, 2), 0.0055, rivet, wrap=False, out=0.001)
        res.append((P, ctr))
    return res


def tabard(mb, H, z0, z1, hw, off, col, border=None, back=False, rows=7, cols=5, emblem=None, flare=0.02):
    """Split centre flap (front or back) hanging from the belt: two halves, each Hips at the top blending
    into its own thigh (explicit weights), so the leg swinging forward never pushes through it."""
    sgn = 1 if back else -1
    out = []
    for side, sx in (("Left", 1), ("Right", -1)):
        def wfun(co, side=side):
            k = sstep(z0 - co.z, 0.03, 0.2)
            return F.norm4({"Hips": 1 - k + 1e-3, f"{side}UpperLeg": k})
        mb.part("hips", wfun=wfun)
        U = banded(z0, z1, rows, 0.015, last=bool(border))
        V = banded(0.006, hw, cols, 0.012, last=bool(border))
        nr, nc = len(U), len(V)

        def od(z, x, sx=sx):
            return Vector((sx * x, 0.02, z)), Vector((0, sgn, 0))
        o = lambda i, j, u, v, nr=nr: off + flare * (i / (nr - 1)) ** 1.5 + 0.016 * (1 - (v / hw) ** 2)
        P, ctr = gridpts(H, "torso+legs", od, U, V, o, rmax=0.3, plate=(1, 1, 1), hang=0.002)
        for i in range(nr):
            widen = 1 + 0.18 * i / (nr - 1)
            for j in range(nc):
                P[i][j].x *= widen
        bc = bandcol(col, border, nr, last=True)
        put(mb, P, ctr, (lambda i, j: border if border and j >= nc - 2 else bc(i, j)), thick=0.004, lip=1)
        out.append((P, ctr))
    if emblem:
        mb.part("hips", rigid=1.0)
        P, ctr = out[0]
        p = P[1][0] + Vector((-P[1][0].x, 0, -0.03))
        emblem(mb, p + Vector((0, sgn * 0.006, 0)), Vector((0, sgn, 0)))
    return out


def belt(mb, H, z, hgt, off, col, buckle=None, n=22, studs=None, pouch=None):
    mb.part("hips+torso+legs", rigid=0.0)
    U = [z - hgt / 2, z - hgt / 2 + 0.004, z + hgt / 2 - 0.004, z + hgt / 2]
    V = [TAU * j / n for j in range(n)]
    o = lambda i, j, u, v: off + (0.0 if 0 < i < 3 else -0.002)
    P, ctr = gridpts(H, "torso+legs", torso_od(), U, V, o, plate=(1, 1, 1), wrap=True)
    put(mb, P, ctr, col, wrap=True, thick=0.004, lip=1)
    if buckle:
        n0 = nrm(P, ctr, 1, 0)
        p = (P[1][0] + P[2][0]) / 2 + n0 * 0.004
        F.prism(mb, [(-.03, -.026), (.03, -.026), (.03, .026), (-.03, .026)], p, (1, 0, 0), (0, 0, 1), 0.006, buckle,
                bulge=0.003)
        F.prism(mb, [(-.018, -.014), (.018, -.014), (.018, .014), (-.018, .014)], p + n0 * 0.004, (1, 0, 0),
                (0, 0, 1), 0.004, col)
    if studs:
        for j in range(2, n - 1, 3):
            nn = nrm(P, ctr, 1, j)
            F.stud(mb, (P[1][j] + P[2][j]) / 2, nn, 0.005, studs)
    if pouch:
        j = n // 4 + 2
        nn = nrm(P, ctr, 1, j)
        p = P[0][j] + nn * 0.02 - Vector((0, 0, 0.045))
        side = Vector((0, 0, 1)).cross(nn).normalized()
        F.prism(mb, [(-.045, -.05), (.045, -.05), (.05, .04), (-.05, .04)], p, side, (0, 0, 1), 0.03, pouch, bulge=0.008)
        F.prism(mb, [(-.048, -.0), (.048, -.0), (.05, .045), (-.05, .045)], p + nn * 0.017, side, (0, 0, 1), 0.006,
                LEATHER_D)
    return P, ctr


def strap(mb, H, pts_z_th, off, w, col, zone=TZ, buckle=None):
    """Strap lying on the torso through (z, theta_deg) control points (bandolier / harness)."""
    mb.part(zone)
    od = torso_od()
    path, ns = [], []
    for z, th in pts_z_th:
        o, d = od(z, math.radians(th))
        r = H.far(zone, o, d, 0.4) or 0.15
        path.append(o + d * (r + off))
        ns.append(d)
    F.sweep(mb, path, (w * 0.5, 0.004), 4, col, up=None)
    if buckle:
        k = len(path) // 2
        F.stud(mb, path[k] + ns[k] * 0.004, ns[k], 0.012, buckle)
    return path


def cloak(mb, H, col, trim, z_bottom=0.56, widen=0.55, span=70, rows=8, cols=9, tatter=0.0, back=0.2,
          lining=None, folds=0.022):
    """Cloak hanging from the upper back; returns the CloakRig bone chain (model space)."""
    z_top = 1.50
    od = torso_od()
    tops = []
    vs = banded(-1.0, 1.0, cols, 0.05, first=bool(trim), last=bool(trim))
    cols = len(vs)
    for v in vs:
        th = math.radians(180 + span * v)
        o, d = od(z_top, th)
        r = H.far("torso", o, d, 0.4) or 0.15
        tops.append(o + d * (r + 0.035))
    yc = sum(p.y for p in tops) / cols
    chain = F.cloak_chain((0, yc - 0.02, z_top), (0, yc + back + 0.05, z_bottom))
    mb.part("torso", wfun=F.cloak_weights(chain))
    L = z_top - z_bottom
    P = []
    fs = banded(0.0, 1.0, rows, 0.035 / L, last=bool(trim))
    rows = len(fs)
    for i, f in enumerate(fs):
        row = []
        for j, t in enumerate(tops):
            v = vs[j]
            x = t.x * (1 + widen * f ** 0.8)
            y = t.y + back * f ** 0.7 + 0.03 * (1 - v * v) * f + folds * math.cos(v * math.pi * 2.5) * f ** 0.8
            z = z_top - L * f - 0.03 * abs(v) * f
            if tatter and i >= rows - 2:
                z += tatter * ((j * 7) % 3) / 2
            row.append(Vector((x, y, z)))
        P.append(row)
    ctr = [Vector((0, p[cols // 2].y - 0.25, p[0].z)) for p in P]
    put(mb, P, ctr, bandcol(col, trim, rows, ncols=cols, sides=True), thick=0.005, inner=lining)
    return chain, P, ctr


def cloak_clasps(mb, H, col, gem=None):
    """Clasps at the front of both shoulders where the cloak hangs from."""
    mb.part("torso", rigid=1.0)
    od = torso_od()
    for s in (1, -1):
        o, d = od(1.47, math.radians(s * 62))
        r = H.far(TZ, o, d, 0.4) or 0.15
        p = o + d * (r + 0.032)
        F.ell(mb, p, (0.022, 0.022, 0.009), 8, 3, col, (Vector((0, 0, 1)).cross(d), Vector((0, 0, 1)), d))
        if gem:
            F.ell(mb, p + d * 0.008, (0.009, 0.009, 0.005), 6, 2, gem, (Vector((0, 0, 1)).cross(d), Vector((0, 0, 1)), d))


# ------------------------------------------------------------------ head

HEAD_C = Vector((0, 0.012, 1.725))
SKULL_R = (0.083, 0.106, 0.11)


def head_dir(phi, beta):
    return Vector((math.sin(phi) * math.sin(beta), -math.sin(phi) * math.cos(beta), math.cos(phi)))


def head_r(H, d):
    """Helmet inner radius along d from HEAD_C: skull ellipsoid (hair is hidden under helmets) or the
    measured face / ears / jaw where they stick out (everything measured when the hero has a Hair node)."""
    a, b, c_ = SKULL_R
    sk = 1.0 / math.sqrt((d.x / a) ** 2 + (d.y / b) ** 2 + (d.z / c_) ** 2)
    m = H.far("head", HEAD_C, d, 0.25, 0.02)
    if m is None:
        return sk
    p = HEAD_C + d * m
    if H.has_hair or p.z < 1.705 or (d.y < -0.55 and p.z < 1.765):
        return max(sk, m)
    return sk


def helm_shell(mb, H, rim_phi, off, col, rows=9, n=24, plate=(1, 1, 2), thick=0.006, extra=None, lip=2):
    """Helmet shell: rows from the crown (phi 0.12) to rim_phi(beta) (radians), columns around."""
    mb.part("head")
    V = [TAU * j / n for j in range(n)]
    U = F.lin(0.0, 1.0, rows)
    phis = [[0.12 + (rim_phi(b) - 0.12) * u for b in V] for u in U]
    R = [[head_r(H, head_dir(phis[i][j], V[j])) for j in range(n)] for i in range(rows)]
    R = F.smooth(R, *plate, wrap=True)
    P = []
    for i in range(rows):
        P.append([HEAD_C + head_dir(phis[i][j], V[j]) * (R[i][j] + (extra(i, j, phis[i][j], V[j]) if extra else 0) + off)
                  for j in range(n)])
    ctr = [HEAD_C] * rows
    put(mb, P, ctr, col, wrap=True, thick=thick, lip=lip, cap=(True, False))
    return P, ctr


def neck_guard(mb, H, z0, z1, off0, off1, col, rows=5, n=20, front=True, zone="neck+head+torso", z0b=None):
    """Mail aventail / cloth cowl draping from the neck at z0 (z0b at the back) over the shoulders: rays
    from the neck axis tilt from horizontal down to atan((z0 - z1) / 0.12), offset off0 -> off1;
    front=False leaves the throat open (theta +-55 deg)."""
    mb.part("neck+head+torso")
    if front:
        V = [TAU * j / n for j in range(n)]
    else:
        V = F.lin(math.radians(55), math.radians(305), n)
    zb = z0 if z0b is None else z0b
    drop = math.atan2(z0 - z1, 0.12)

    def od(u, th):
        top = z0 + (zb - z0) * (1 - math.cos(th)) / 2
        e = drop * u * (1 + 0.25 * (top - z0) / max(zb - z0, 1e-3)) if zb != z0 else drop * u
        return (Vector((0, 0.02, top)),
                Vector((math.sin(th) * math.cos(e), -math.cos(th) * math.cos(e), -math.sin(e))))
    U = F.lin(0.0, 1.0, rows)
    o = lambda i, j, u, v: off0 + (off1 - off0) * (i / (rows - 1)) ** 1.3
    P, ctr = gridpts(H, zone, od, U, V, o, rmax=0.35, plate=(1, 1, 2), wrap=front, hang=0.0)
    put(mb, P, ctr, col, wrap=front, thick=0.004, lip=1 if front else None)
    return P, ctr


# ------------------------------------------------------------------ hands

def hand_frame(H, s):
    side = "Left" if s > 0 else "Right"
    W = H.head(f"{side}Hand")
    tail = next(Vector(b[3]) for b in F.h.BONES if b[0] == f"{side}Hand")
    d = (tail - W).normalized()
    D = d.cross(Vector((0, 1, 0))) * s
    lat = d.cross(D).normalized()
    return W, d, D.normalized(), lat


def glove_hand(mb, H, s, off, col, target=260):
    """Offset copy of the hero hand (keeps the authored grip / half-curl pose). col(local) -> hex where
    local = (along, dorsal, lateral) metres from the wrist."""
    sd = "L" if s > 0 else "R"
    bone = f"{'Left' if s > 0 else 'Right'}Hand"
    mb.part(f"hand_{sd}")
    W, d, D, lat = hand_frame(H, s)
    polys = [p for p in H.polys if all(H.top[v] == bone for v in p)]
    vids = sorted({v for p in polys for v in p})
    idx = {v: k for k, v in enumerate(vids)}
    me = bpy.data.meshes.new("tmp_hand")
    me.from_pydata([H.co[v] for v in vids], [], [[idx[v] for v in p] for p in polys])
    ob = bpy.data.objects.new("tmp_hand", me)
    bpy.context.scene.collection.objects.link(ob)
    tris = sum(len(p) - 2 for p in polys)
    if tris > target:
        mod = ob.modifiers.new("dec", "DECIMATE")
        mod.ratio = target / tris
        mod.use_collapse_triangulate = True
    dg = bpy.context.evaluated_depsgraph_get()
    ev = ob.evaluated_get(dg)
    m2 = ev.to_mesh()
    vm = []
    for v in m2.vertices:
        q = Vector(v.co) + Vector(v.normal) * off
        loc = q - W
        vm.append(F.wv(mb, q, col((loc.dot(d), loc.dot(D), loc.dot(lat)))))
    for p in m2.polygons:
        try:
            f = mb.bm.faces.new([vm[i] for i in p.vertices])
        except ValueError:
            continue
        f.normal_update()
        if f.normal.dot(p.normal) < 0:
            f.normal_flip()
    ev.to_mesh_clear()
    bpy.data.objects.remove(ob, do_unlink=True)
    bpy.data.meshes.remove(me)
    return W, d, D, lat


def cuff(mb, H, s, t0, t1, off, col, flare=0.0, rows=4, n=12, thick=0.005, plate=(1, 1, 2), trim=None):
    """Glove / bracer cuff on the forearm (arm-axis t0..t1; t_wrist = ax.t_wrist), flaring towards t0."""
    sd = "L" if s > 0 else "R"
    ax = arm_axis(H, s)
    mb.part(f"forearm_{sd}+hand_{sd}")
    U = banded(t0, t1, rows, 0.012 / ax.L, first=bool(trim), last=False)
    V = [TAU * j / n for j in range(n)]
    o = lambda i, j, u, v: off + flare * ((t1 - u) / (t1 - t0)) ** 1.5
    P, ctr = gridpts(H, f"forearm_{sd}+hand_{sd}", limb_od(ax), U, V, o, rmax=0.15, plate=plate, wrap=True)
    put(mb, P, ctr, bandcol(col, trim, len(U), first=True, last=False), wrap=True, thick=thick, lip=1)
    return P, ctr, ax


def hand_plate(mb, H, s, u0, u1, hw, off, col, rows=4, cols=5, trim=None, thick=0.004):
    """Plate over the back of the hand (u along the hand from the wrist, hw half width)."""
    sd = "L" if s > 0 else "R"
    W, d, D, lat = hand_frame(H, s)
    mb.part(f"hand_{sd}", rigid=1.0)
    od = lambda u, v: (W + d * u + lat * v - D * 0.06, D)
    U = F.lin(u0, u1, rows)
    V = F.lin(-hw, hw, cols)
    P, ctr = gridpts(H, f"hand_{sd}", od, U, V, off, rmax=0.12, gap=0.02, plate=(1, 1, 1))
    put(mb, P, ctr, col, thick=thick)
    if trim:
        rim(mb, rowpath(P, ctr, 0, 0.002, False), 0.004, trim)
    return P, ctr


# ------------------------------------------------------------------ feet

def foot_frame(H, s):
    side = "Left" if s > 0 else "Right"
    A, T = H.head(f"{side}Foot"), H.head(f"{side}Toes")
    sole = H.extent(f"foot_{'L' if s > 0 else 'R'}", 2)[0]
    return A, T, max(sole, -0.01)


def boot_last(mb, H, s, off, col, sole_col=SOLE, rows=9, n=12, toe_round=1.0, high=0.0, toe_col=None):
    """Boot foot from the Foot / Toes bones (heel 9 cm behind the ankle, toe 5.5 cm ahead of the Toes head),
    superellipse sections with a flat sole; transferred Foot / Toes / LowerLeg weights."""
    sd = "L" if s > 0 else "R"
    A, T, sole = foot_frame(H, s)
    mb.part(f"foot_{sd}+shin_{sd}")
    y_heel, y_toe = A.y + 0.085, T.y - 0.055
    ys = F.lin(y_heel, y_toe, rows)
    P, ctr = [], []
    for i, y in enumerate(ys):
        f = i / (rows - 1)
        x = A.x + (T.x - A.x) * min(1.0, (A.y - y) / max(A.y - T.y, 1e-3)) if y < A.y else A.x
        x += s * 0.004 * f
        hw = 0.040 + 0.012 * sstep(f, 0.0, 0.62) - 0.02 * sstep(f, 0.8, 1.0) * toe_round
        top = 0.135 + high - (0.07 + high * 0.5) * sstep(f, 0.3, 0.78) - 0.02 * sstep(f, 0.85, 1.0)
        top = max(top, 0.045)
        rnd = 1 - 0.3 * sstep(f, 0.0, 0.08) * 0 - 0.0
        if i == 0:
            hw, top = hw * 0.75, top * 0.95
        hh = (top - sole) / 2
        zc = sole + hh
        row = []
        for j in range(n):
            a = TAU * j / n
            cx, cz = math.cos(a), math.sin(a)
            ex, ez = abs(cx) ** 0.7 * (1 if cx >= 0 else -1), abs(cz) ** 0.7 * (1 if cz >= 0 else -1)
            row.append(Vector((x + (hw + off) * ex * s, y, zc + (hh + off * 0.6) * ez * rnd)))
        P.append(row)
        ctr.append(Vector((x, y, zc)))
    C = [[sole_col if P[i][j].z < sole + 0.016 else (toe_col if toe_col and i >= rows - 3 else col) for j in range(n)]
         for i in range(rows)]
    F.surface(mb, P, C, True, 0.0, None, ctr, None, (True, True))
    return P, ctr, A, T, sole


def shaft(mb, H, s, z_top, z_bot, off, col, flare=0.0, rows=5, n=12, plate=(1, 1, 2), thick=0.005, trim=None):
    """Boot shaft / greave around the lower leg from z_top down to z_bot (flare added at the top)."""
    sd = "L" if s > 0 else "R"
    ax = leg_axis(H, s)
    mb.part(f"shin_{sd}+foot_{sd}")
    zs = banded(z_top, z_bot, rows, 0.012, first=bool(trim), last=False)
    U = [t_for_z(ax, z) for z in zs]
    V = [TAU * j / n for j in range(n)]
    o = lambda i, j, u, v: off + flare * max(0.0, (zs[i] - z_bot) / (z_top - z_bot)) ** 2
    P, ctr = gridpts(H, f"shin_{sd}+foot_{sd}", limb_od(ax), U, V, o, rmax=0.2, plate=plate, wrap=True)
    put(mb, P, ctr, bandcol(col, trim, len(U), first=True, last=False), wrap=True, thick=thick, lip=1)
    return P, ctr, ax


def knee_cop(mb, H, s, off, col, trim=None, size=1.0, wing=True):
    sd = "L" if s > 0 else "R"
    side = "Left" if s > 0 else "Right"
    K = H.head(f"{side}LowerLeg") + Vector((0, 0.01, 0.0))
    mb.part(f"leg_{sd}", rigid=0.8)
    od = sphere_od(K, (0, -1, 0), (0, 0, 1), (s, 0, 0))
    U = banded(0.1, 1.0 * size, 3, 0.1, last=bool(trim))
    V = [TAU * j / 10 for j in range(10)]
    P, ctr = gridpts(H, f"leg_{sd}", od, U, V, off, rmax=0.2, plate=(1, 1, 2), wrap=True)
    put(mb, P, ctr, bandcol(col, trim, len(U)), wrap=True, thick=0.005, lip=1, cap=(True, False))
    if wing:
        n_ = nrm(P, ctr, 2, 3)
        F.prism(mb, [(-0.0, -0.035), (0.055, -0.02), (0.06, 0.02), (0.0, 0.035)], P[2][3] + n_ * 0.002,
                Vector((s, 0.25, 0)).normalized(), (0, 0, 1), 0.005, col, bulge=0.004)
    return P, ctr
