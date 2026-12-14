"""Giant forest tree generator (C-071a). skeleton(spec) draws the whole tree once; emit(skel, lod) builds the
near / mid / far meshes from it. Metres, Z up, trunk axis through the origin at ground level."""
import math
import random

from mathutils import Vector

from hae import forest_core as fc
from hae.forest_core import Soup, card, nz, sstep, tube, wrap

SPECS = {
    # 1 broad dome, 2 forked / storm-broken, 3 tall irregular with stacked layers, 4 slender
    1: dict(name="prop_giant_tree_01", H=92, D=11.0, cb=38, seed=3, bark="furrow", roots=7, n_limbs=11, hollow=[(1.0, 1.2, 8.5, 0.5)],
            burls=7, stubs=5, lean=0.0, fork_z=0, low_limb=None, wet=2.2,
            reach=36, el=(12, 48), taper=0.55, sector=None, irr=0.12, asz=1.1, squash=0.6),
    2: dict(name="prop_giant_tree_02", H=78, D=8.0, cb=31, seed=7, bark="plate", roots=6, n_limbs=7, hollow=[],
            burls=4, stubs=6, lean=3.5, fork_z=43, low_limb=None, wet=0.4,
            reach=34, el=(18, 40), taper=0.1, sector=(0.9, 1.1), irr=0.35, asz=0.95, squash=0.7),
    3: dict(name="prop_giant_tree_03", H=88, D=12.5, cb=35, seed=11, bark="furrow", roots=8, n_limbs=10,
            hollow=[(4.2, 1.5, 7.0, 0.42), (2.0, 13.0, 19.0, 0.3)], burls=11, stubs=5, lean=-1.5, fork_z=0, low_limb=None, wet=5.0,
            reach=30, el=(30, 36), taper=0.0, sector=None, irr=0.4, asz=0.85, squash=0.38,
            tiers=[(34, 1.0, 20), (51, 0.78, 28), (67, 0.5, 36)]),
    4: dict(name="prop_giant_tree_04", H=62, D=6.5, cb=20, seed=17, bark="plate", roots=5, n_limbs=14,
            hollow=[], burls=3, stubs=4, lean=1.0, fork_z=0, low_limb=None, wet=3.5,
            reach=10, el=(66, 82), taper=0.8, sector=None, irr=0.12, asz=0.6, squash=1.0),
}


class Limb:
    def __init__(self, pts, radii, depth, tag):
        self.pts, self.radii, self.depth, self.tag = pts, radii, depth, tag


def skeleton(spec):
    rng = random.Random(spec["seed"])
    H, D, cb = spec["H"], spec["D"], spec["cb"]
    seed = spec["seed"]
    r0 = D / 2
    A = 1.0 + H * 0.02
    lean = spec["lean"]

    def ax(z):
        w = sstep(z, 0, H * 0.55)
        return Vector((A * w * nz(z * 0.011, 0.3, seed * 0.1) + lean * (max(z, 0) / H) ** 1.5 * 2,
                       A * w * nz(z * 0.011 + 3.1, seed, 0.7), z))

    def rt(z):
        zc = max(z, 0)
        return r0 * (1 - 0.5 * (zc / H) ** 1.3)

    hf = 5.0 + D * 0.9
    n_r = spec["roots"]
    rang = [math.tau * k / n_r + rng.uniform(-0.2, 0.2) for k in range(n_r)]
    rw = [rng.uniform(0.15, 0.24) for _ in range(n_r)]
    ramp = [rng.uniform(0.8, 1.3) for _ in range(n_r)]
    burls = [(rng.uniform(5, cb), rng.uniform(0, math.tau), rng.uniform(1.2, 3.2), rng.uniform(0.1, 0.25), rng.uniform(0.5, 1.4))
             for _ in range(spec["burls"])]
    hollow = spec["hollow"]
    wetang = rng.uniform(0, math.tau)

    def lobe_k(z, a):
        zc = max(z, 0)
        L = sum(am * math.exp(-(wrap(a - ra) / w) ** 2) for ra, w, am in zip(rang, rw, ramp))
        e = math.exp(-zc / hf * 1.1)
        k = 1 + (0.25 + 1.7 * min(L, 1.15)) * e
        k *= 1 + 0.06 * nz(a * 1.3, zc * 0.045, seed) + 0.025 * nz(a * 6, zc * 0.2, seed)
        rl = rt(z)
        for bz, ba, bwz, bwa, amp in burls:
            k += amp / rl * math.exp(-((zc - bz) / bwz) ** 2 - (wrap(a - ba) / bwa) ** 2)
        dent = 0.0
        for th, z0, z1, w in hollow:
            if z0 < zc < z1:
                hz = math.sin(math.pi * (zc - z0) / (z1 - z0)) ** 0.55
                ang = max(0.0, 1 - (wrap(a - th) / w) ** 2)
                dent = max(dent, hz * ang ** 0.7)
                rim = math.exp(-((abs(wrap(a - th)) - w) / (0.18 * w)) ** 2) * hz
                k += 0.12 * rim
        k -= 0.62 * dent
        return max(k, 0.25), dent

    sk = dict(trunk_top=(spec["fork_z"] + 2.0) if spec["fork_z"] else H * 0.94, spec=spec, ax=ax, rt=rt, lobe_k=lobe_k, rang=rang, hf=hf, wetang=wetang, limbs=[], anchors=[], strands=[],
              stubs=[], rng=rng)
    limbs, anchors = sk["limbs"], sk["anchors"]

    def grow(p0, d0, L, r_start, r_end, depth, steps, up=0.35, wob=0.35, tag=0):
        d = Vector(d0).normalized()
        p = Vector(p0)
        pts = [Vector(p)]
        for i in range(steps):
            t = (i + 1) / steps
            sw = Vector((nz(t * 3, tag, seed + 1), nz(t * 3, tag + 7, seed + 2), nz(t * 3, tag + 3, seed + 3) * 0.5)) * wob
            d = (d + sw * 0.35 + Vector((0, 0, up * (0.55 - t) * 0.22))).normalized()
            p = p + d * (L / steps)
            pts.append(Vector(p))
        rad = []
        for i in range(steps + 1):
            t = i / steps
            rad.append((r_end + (r_start - r_end) * (1 - t) ** 0.8) * (1 + 0.5 * math.exp(-t * 9)))
        lb = Limb(pts, rad, depth, tag)
        limbs.append(lb)
        return lb

    def anchor(p, s, kind="tip"):
        anchors.append((Vector(p), s * spec.get("asz", 1.0), kind))

    def azim(d, ang_off, el):
        a = math.atan2(d.y, d.x) + ang_off
        return Vector((math.cos(a) * math.cos(el), math.sin(a) * math.cos(el), math.sin(el)))

    def children(parent, depth, n, trange, lscale, rscale, spread, el0, steps, tagbase):
        L0 = (parent.pts[-1] - parent.pts[0]).length
        for q in range(n):
            t = rng.uniform(*trange)
            idx = min(int(t * (len(parent.pts) - 1)), len(parent.pts) - 2)
            pp = parent.pts[idx]
            dd = (parent.pts[idx + 1] - parent.pts[idx]).normalized()
            side = 1 if q % 2 == 0 else -1
            el = math.radians(el0 + rng.uniform(-12, 12))
            nd = (dd * 0.6 + azim(dd, side * rng.uniform(*spread), el) * 0.9).normalized()
            rs = parent.radii[idx] * rscale
            ch = grow(pp, nd, max(L0 * lscale * rng.uniform(0.8, 1.2), 3.0), rs, rs * 0.3, depth, steps, tag=tagbase + q * 5 + depth)
            yield ch

    a_gold = 2.399963
    n_l = spec["n_limbs"]
    a0 = rng.uniform(0, math.tau)
    top = H * 0.95
    tiers = spec.get("tiers")
    for i in range(n_l):
        f = i / max(n_l - 1, 1)
        z0 = cb + (top - cb) * (f ** 0.9) * 0.78
        ang = a0 + i * a_gold
        tier_k, tier_el = 1.0, None
        if tiers:
            tz, tier_k, tier_el = tiers[i % len(tiers)]
            z0 = tz + rng.uniform(-1.5, 1.5)
            f = (i % len(tiers)) / max(len(tiers) - 1, 1)
        if spec["sector"]:
            c0, hw = spec["sector"]
            ang = c0 + (((i * 0.618) % 1.0) * 2 - 1) * hw
        base = ax(z0)
        d = Vector((math.cos(ang), math.sin(ang), 0))
        L = spec["reach"] * tier_k * (1 - spec["taper"] * f) * rng.uniform(1 - spec["irr"], 1 + spec["irr"] * 0.5) * 1.15
        rs = rt(z0) * (0.40 - 0.1 * f)
        p0 = base + d * (rt(z0) * 0.5)
        el = math.radians((tier_el if tier_el is not None else spec["el"][0] + (spec["el"][1] - spec["el"][0]) * f) + rng.uniform(-6, 6))
        dd = d * math.cos(el) + Vector((0, 0, math.sin(el)))
        pr = grow(p0, dd, L, rs, rs * 0.38, 0, 20, up=0.9, tag=i * 11)
        sec = list(children(pr, 1, 4, (0.28, 0.8), 0.5, 0.62, (0.5, 1.0), 22, 12, i * 11))
        for sb in sec:
            ter = list(children(sb, 2, 3, (0.25, 0.85), 0.55, 0.6, (0.5, 1.1), 18, 8, i * 11 + 100))
            anchor(sb.pts[-1], 7.0, "tip")
            for tb in ter:
                anchor(tb.pts[-1], 6.4, "tip")
                mid = tb.pts[len(tb.pts) // 2]
                anchor(mid, 5.4, "mid")
            for q in range(2):
                anchor(sb.pts[int(len(sb.pts) * rng.uniform(0.5, 0.9))], 5.6, "mid")
        for e in (-1, 1):
            dd2 = azim((pr.pts[-1] - pr.pts[-3]).normalized(), e * 0.5, math.radians(18))
            fk = grow(pr.pts[-1], dd2, L * 0.4, pr.radii[-1] * 0.75, pr.radii[-1] * 0.3, 1, 10, tag=i * 11 + 50 + e)
            anchor(fk.pts[-1], 7.6, "tip")
            for q in range(2):
                anchor(fk.pts[int(len(fk.pts) * rng.uniform(0.4, 0.9))], 6.0, "mid")
        for q in range(3):
            anchor(pr.pts[int(len(pr.pts) * rng.uniform(0.45, 0.95))] + Vector((0, 0, 1.5)), 6.0, "mid")
            sp = pr.pts[int(len(pr.pts) * rng.uniform(0.5, 0.95))]
            sk["strands"].append(Vector(sp))
    if spec["fork_z"]:
        fz = spec["fork_z"]
        for e in (-1, 1):
            d = Vector((math.cos(a0 + e * 1.1), math.sin(a0 + e * 1.1), 0))
            dd = d * 0.45 + Vector((0, 0, 1.0))
            ld = grow(ax(fz) + d * 0.8, dd, (H - fz) * 1.05, rt(fz) * 0.62, rt(fz) * 0.2, 0, 22, up=0.9, wob=0.2, tag=900 + e)
            for sb in children(ld, 1, 4, (0.3, 0.9), 0.3, 0.5, (0.5, 1.0), 30, 10, 950 + e * 3):
                anchor(sb.pts[-1], 5.0, "tip")
                for tb in children(sb, 2, 2, (0.3, 0.8), 0.5, 0.6, (0.5, 1.0), 24, 7, 980 + e * 5):
                    anchor(tb.pts[-1], 4.2, "tip")
            anchor(ld.pts[-1], 6.0, "tip")
            for q in range(5):
                anchor(ld.pts[int(len(ld.pts) * rng.uniform(0.55, 0.95))], 4.4, "mid")
    else:
        for q in range(5):
            anchor(ax(H * rng.uniform(0.86, 0.99)) + Vector((rng.uniform(-3, 3), rng.uniform(-3, 3), 0)), 5.0, "tip")
    if spec["low_limb"]:
        zl, ang = spec["low_limb"]
        d = Vector((math.cos(ang), math.sin(ang), 0))
        lb = grow(ax(zl) + d * rt(zl) * 0.5, d * 0.92 + Vector((0, 0, 0.18)), H * 0.26, rt(zl) * 0.3, rt(zl) * 0.1, 0, 20, up=0.0, wob=0.25, tag=777)
        for sb in children(lb, 1, 3, (0.35, 0.8), 0.4, 0.55, (0.5, 1.0), 14, 10, 800):
            anchor(sb.pts[-1], 4.4, "tip")
        anchor(lb.pts[-1], 5.0, "tip")
        for q in range(4):
            anchor(lb.pts[int(len(lb.pts) * rng.uniform(0.4, 0.95))], 4.0, "mid")
    for q in range(spec["stubs"]):
        z = rng.uniform(7, cb * 1.05)
        a = rng.uniform(0, math.tau)
        sk["stubs"].append((z, a, rng.uniform(2.2, 4.5), rng.uniform(0.45, 0.8)))
        if rng.random() < 0.6:
            sk["strands"].append(Vector((0, 0, 0)))
    sk["roots"] = []
    for k in range(n_r):
        a = rang[k]
        L = (8 + D * 1.3) * rng.uniform(0.8, 1.4)
        rr0 = r0 * rng.uniform(0.3, 0.4)
        sk["roots"].append((a, L, rr0, rng.uniform(-0.5, 0.5), rng.random() < 0.25))
    return sk


def shell_blob(soup, c, r, squash, nu, nv, rng, shade, hue, amp=0.3):
    """Opaque inner leaf mass: lumpy ellipsoid with smooth outward normals (tilted up), fine leaf texture.
    shade(z, d_up) -> value per vertex."""
    cell = rng.choice(fc.LEAF_CELLS["mass"])
    u0, v0, u1, v1 = fc.cell_uv(cell)
    seed = rng.random() * 50
    rows = []
    for j in range(nv + 1):
        el = math.pi * j / nv - math.pi / 2
        ring = []
        for i in range(nu + 1):
            az = math.tau * (i % nu) / nu
            d = Vector((math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el)))
            rr = r * (1 + amp * nz(d.x * 1.3 + seed, d.y * 1.3, d.z * 1.3) + 0.5 * amp * nz(d.x * 3.1 + seed, d.y * 3.1, d.z * 3.1))
            p = c + Vector((d.x * rr, d.y * rr, d.z * rr * squash))
            nn = (d * 0.8 + Vector((0, 0, 0.35))).normalized()
            ring.append(soup.vert(p, (u0 + (0.1 + 0.8 * i / nu) * (u1 - u0), v0 + (0.1 + 0.8 * j / nv) * (v1 - v0)),
                                  (shade(p.z, d.z), hue, 0.5, 1.0), tuple(nn)))
        rows.append(ring)
    for a_, b_ in zip(rows, rows[1:]):
        for i in range(nu):
            soup.face(a_[i], a_[i + 1], b_[i + 1], b_[i])


def fringe(soup, centre, n, size, cell, rng, val, hue, clump, grid=2, bulge=0.16, upb=0.3):
    """Leaf-cluster card (alpha-scissor) bulged outwards; normals bent away from the cluster centre."""
    n = Vector(n).normalized()
    ref = Vector((0, 0, 1)) if abs(n.z) < 0.9 else Vector((1, 0, 0))
    a = n.cross(ref).normalized()
    b = n.cross(a)
    sp = rng.uniform(0, math.tau)
    a, b = a * math.cos(sp) + b * math.sin(sp), b * math.cos(sp) - a * math.sin(sp)
    u0, v0, u1, v1 = fc.cell_uv(cell)
    flip = rng.random() < 0.5
    ids = []
    for iy in range(grid + 1):
        for ix in range(grid + 1):
            x, y = ix / grid * 2 - 1, iy / grid * 2 - 1
            p = centre + a * x * size * 0.5 + b * y * size * 0.5 + n * bulge * size * (1 - 0.5 * (x * x + y * y))
            nn = ((p - clump).normalized() + Vector((0, 0, upb))).normalized()
            uu = u0 + ((1 - x) if flip else (1 + x)) * 0.5 * (u1 - u0)
            vv = v0 + (1 + y) * 0.5 * (v1 - v0)
            ids.append(soup.vert(p, (uu, vv), (val, hue, 0.5, 1.0), tuple(nn)))
    w = grid + 1
    for iy in range(grid):
        for ix in range(grid):
            i0 = iy * w + ix
            soup.face(ids[i0], ids[i0 + 1], ids[i0 + w + 1], ids[i0 + w])


def crown(sk, lod, leaf, shell, rng):
    """Canopy for all LODs: dark opaque shell blobs wrapped in ragged fringe cards (LOD1 / LOD2); LOD0 keeps the
    detailed twig cards and adds the shell underneath."""
    spec = sk["spec"]
    anchors = sk["anchors"]
    sq = spec.get("squash", 0.65)
    zlo = min(p.z for p, _, _ in anchors) - 4
    zhi = max(p.z for p, _, _ in anchors) + 6

    def grad(z):
        return 0.5 + 0.5 * min(1.0, max(0.0, (z - zlo) / (zhi - zlo))) ** 0.8

    for (p, s, kind) in anchors:
        hue = min(1.0, max(0.0, 0.5 + 0.5 * nz(p.x * 0.045, p.y * 0.045, p.z * 0.035, 1.0) + rng.uniform(-0.2, 0.2)))
        val = 0.8 + 0.3 * rng.random()
        if lod == 0:
            if kind == "tip":
                shell_blob(shell, p, s * 0.95, sq, 9, 5, rng, lambda z, dz: val * 0.74 * grad(z) * (0.8 + 0.2 * dz), hue)
            cnt = int(30 * (1.0 if kind == "tip" else 0.8))
            for q in range(cnt):
                v = Vector((rng.gauss(0, 1), rng.gauss(0, 1), rng.gauss(0, 1) * 0.55))
                if v.length > 2.0:
                    v *= 2.0 / v.length
                cp = p + v * s * 0.62
                nrm = (Vector((rng.gauss(0, 1), rng.gauss(0, 1), rng.gauss(0, 1))) * 0.7 + Vector((0, 0, 1.0 if rng.random() < 0.7 else -1.0))).normalized()
                dist = (cp - p).length / max(s * 0.6, 0.1)
                sh = max(0.35, min(1.0, 0.55 + 0.35 * min(dist, 1.2) + 0.15 * (cp.z - p.z) / s)) * val * grad(cp.z)
                size = rng.uniform(4.0, 6.4) * (s / 4.4)
                cell = rng.choice(fc.LEAF_CELLS["cluster"] + fc.LEAF_CELLS["dense"] * 4)
                fc.card(leaf, cp, nrm, size, cell, rng, (sh, min(1.0, hue * 0.8 + rng.random() * 0.2), 0.5, 1.0), clump=p + Vector((0, 0, s * 0.1)))
            continue
        if lod == 1:
            if kind == "mid" and rng.random() < 0.8:
                continue
            nv_, nu_, ncards, csz, grid = 7, 11, (6 if kind == "tip" else 4), (1.55, 2.1), 2
            rs = s * 1.0
        else:
            if kind == "mid" and rng.random() < 0.7:
                continue
            nv_, nu_, ncards, csz, grid = 5, 8, 3, (2.0, 2.7), 1
            rs = s * 1.15
        shell_blob(shell, p, rs, sq, nu_, nv_, rng, lambda z, dz: val * 0.85 * grad(z) * (0.8 + 0.2 * dz), hue)
        for q in range(ncards):
            if q < 2:
                a_ = rng.uniform(0, math.tau)
                d = Vector((math.cos(a_) * 0.55, math.sin(a_) * 0.55, -0.85)).normalized()
            else:
                a_ = rng.uniform(0, math.tau)
                el = rng.uniform(-0.7, 1.0)
                d = Vector((math.cos(a_) * math.cos(el), math.sin(a_) * math.cos(el), math.sin(el)))
            cp = p + Vector((d.x, d.y, d.z * sq)) * rs * 0.82
            n = (d + Vector((rng.gauss(0, 0.35), rng.gauss(0, 0.35), rng.gauss(0, 0.35)))).normalized()
            val_c = val * grad(cp.z) * (0.88 + 0.12 * d.z)
            fringe(leaf, cp, n, rs * rng.uniform(*csz), rng.choice(fc.LEAF_CELLS["fringe"]), rng, val_c, hue, p, grid=grid)


def emit(sk, lod):
    spec = sk["spec"]
    H, D, cb = spec["H"], spec["D"], spec["cb"]
    seed = spec["seed"]
    ax, rt, lobe_k = sk["ax"], sk["rt"], sk["lobe_k"]
    rng = random.Random(seed * 100 + lod)
    bark = Soup("forest_bark_" + spec["bark"])
    leaf = Soup("forest_leaf")
    r0 = D / 2
    wet = sk["wetang"]

    zs, z = [], -3.0
    step0, step1 = [(0.45, 0.028), (0.9, 0.055), (3.0, 0.12)][lod]
    ttop = sk["trunk_top"]
    while z < ttop:
        zs.append(z)
        z += step0 + step1 * max(z, 0)
    zs.append(ttop)
    n_tr = [128 if D >= 10 else 96, 56, 18][lod]
    cache = {}

    def lobe(i, th):
        zz = zs[i]
        k, dent = lobe_k(zz, th)
        cache[(i, round(th / math.tau * n_tr) % n_tr)] = (k, dent)
        return k

    def tcol(pos, rad, i, th):
        k, dent = cache.get((i, round(th / math.tau * n_tr) % n_tr), (1.0, 0.0))
        z = zs[i]
        ao = (0.45 + 0.55 * sstep(z, -0.5, 8.0)) * (0.7 + 0.3 * sstep(k, 1.0, 2.2)) * (1 - 0.92 * dent)
        ao *= 0.85 + 0.3 * nz(pos.x * 0.2, pos.y * 0.2, pos.z * 0.08)
        side = max(0.0, math.cos(wrap(th - wet)))
        m = sstep(z, 36, 3) * 0.55 + side * 0.5 * sstep(z, 60, 8) + (0.1 if k < 1.5 and z < 14 else 0.0)
        m += 0.6 * nz(pos.x * 0.12, pos.y * 0.12, pos.z * 0.05) + 0.25 * nz(pos.x * 0.6, pos.y * 0.6, pos.z * 0.3)
        m = min(1.0, max(0.0, (m - 0.42) * 1.9))
        m *= 1 - dent * 0.7
        return (min(1.0, ao), m, 0.5 + 0.5 * nz(pos.x * 0.05, pos.y * 0.05, pos.z * 0.03), 1.0)

    pts = [ax(z) for z in zs]
    rad = [rt(z) for z in zs]
    tube(bark, pts, rad, n_tr, lobe=lobe, col=tcol, k=int(round(math.tau * r0 / fc.TILE)), cap="round")

    # hollow interiors: dark disc recessed behind each hollow
    # (the dent is carved by lobe_k; the colour channel already darkens it)

    def lcol(depth):
        def f(pos, radial, i, th):
            up = radial.z
            ao = 0.55 + 0.45 * (up * 0.5 + 0.5)
            ao *= 0.85 + 0.3 * nz(pos.x * 0.3, pos.y * 0.3, pos.z * 0.2)
            m = sstep(up, 0.15, 0.85) * (0.75 if depth == 0 else 0.35) * sstep(pos.z, 90, 25)
            m *= 0.5 + 0.8 * nz(pos.x * 0.2, pos.y * 0.2, pos.z * 0.2)
            return (ao, max(0.0, min(1.0, m)), 0.5 + 0.5 * nz(pos.x * 0.07, pos.y * 0.07, pos.z * 0.07), 1.0)
        return f

    # limbs
    maxdepth = [3, 2, 1][lod]
    for lb in sk["limbs"]:
        if lb.depth >= maxdepth:
            continue
        P, R = lb.pts, lb.radii
        if lod == 1:
            idx = list(range(0, len(P), 2))
            if idx[-1] != len(P) - 1:
                idx.append(len(P) - 1)
            P = [P[i] for i in idx]
            R = [R[i] for i in idx]
        elif lod == 2:
            idx = list(range(0, len(P), 5))
            if idx[-1] != len(P) - 1:
                idx.append(len(P) - 1)
            P = [P[i] for i in idx]
            R = [R[i] for i in idx]
        n = [[22, 14, 9], [12, 8, 6], [8, 6, 5]][lod][min(lb.depth, 2)]
        tube(bark, P, R, n, col=lcol(lb.depth))

    # dead stubs: thick, tapered, broken with a jagged splintered end
    if lod < 2:
        for si, (z, a, ln, rr) in enumerate(sk["stubs"]):
            kz, _ = lobe_k(z, a)
            d = Vector((math.cos(a), math.sin(a), 0))
            base = ax(z) + d * (rt(z) * kz * 0.7)
            dd = (d + Vector((0, 0, 0.55))).normalized()
            sp = [base + dd * ln * t + Vector((0, 0, -0.1 * ln * t * t)) for t in (0, 0.3, 0.65, 1.0)]
            tube(bark, sp, [rr * 2.0, rr * 1.35, rr * 0.95, rr * 0.7], 14 if lod == 0 else 8,
                 lobe=lambda i, th, si=si: 1 + (0.45 * abs(math.sin(th * 3.5 + si)) * nz(th * 2, si, 3) if i == 3 else 0.0), col=lcol(2), cap="round")
            if lod == 0:
                for q in range(3):
                    th = q * 2.1 + si
                    tip = sp[-1] + Vector((math.cos(th), math.sin(th), 0)) * rr * 0.35
                    tube(bark, [tip, tip + dd * ln * 0.25 + Vector((0, 0, 0.3)), tip + dd * ln * 0.5 + Vector((0, 0, 0.7))], [rr * 0.22, rr * 0.14, 0.03], 5, col=lcol(2))

    # buttress roots grow out of the lobes: start inside the trunk, taper to a point that sinks into the ground
    if lod < 2:
        for ri, (a, L, rr0, yaw, arch) in enumerate(sk["roots"]):
            z_s = rr0 * 0.8 + 0.8
            kz, _ = lobe_k(z_s, a)
            d0 = rt(z_s) * kz * 0.5
            reach = rt(z_s) * kz * 0.5 + L
            rp, rads = [], []
            nr = 26 if lod == 0 else 12
            cx = ax(0)
            for i in range(nr + 1):
                s = i / nr
                ang = a + yaw * s * s + 0.1 * nz(s * 3, ri, seed)
                dist = d0 + s ** 0.9 * reach
                h = z_s * (1 - s) ** 1.8 + 0.25 * nz(s * 5, seed, ri) * s - 0.5 * rr0 * s ** 3
                if arch and 0.3 < s < 0.7:
                    h += rr0 * 0.9 * math.sin(math.pi * (s - 0.3) / 0.4)
                rp.append(Vector((cx.x + math.cos(ang) * dist, cx.y + math.sin(ang) * dist, h)))
                rads.append(max(0.05, rr0 * 1.3 * (1 - s) ** 0.8 + 0.06 * (1 - s)))
            ph = ri * 1.7
            tube(bark, rp, rads, 18 if lod == 0 else 9,
                 lobe=lambda i, th, ph=ph: 1 + 0.22 * math.cos(2 * th + ph + i * 0.15) + 0.08 * math.cos(3 * th + ph * 2),
                 col=lcol(0), cap="round")

    # leaves
    anchors = sk["anchors"]
    lrng = rng
    crown_pts = [p for p, _, _ in anchors]
    shell = Soup("forest_shell")
    crown(sk, lod, leaf, shell, lrng)
    # hanging strands
    if lod == 0:
        stride = 1
        for si, sp in enumerate(sk["strands"][::stride]):
            if sp.length < 0.01:
                z = lrng.uniform(10, cb)
                a = lrng.uniform(0, math.tau)
                kz, _ = lobe_k(z, a)
                sp = ax(z) + Vector((math.cos(a), math.sin(a), 0)) * rt(z) * kz * 0.97
                ln = lrng.uniform(4, 9)
            else:
                ln = lrng.uniform(9, 20)
            ang = lrng.uniform(0, math.tau)
            nrm = Vector((math.cos(ang), math.sin(ang), 0.0))
            w = lrng.uniform(0.7, 1.1)
            card(leaf, sp - Vector((0, 0, ln * 0.5)), nrm, w, lrng.choice(fc.LEAF_CELLS["strand"]), lrng, (0.6, lrng.random(), 0.5, 1.0),
                 aspect=ln / w, flat_n=tuple(nrm), spin=0.0)

    meta = None
    if lod == 0:
        rl = max(math.hypot(p.x - ax(p.z).x, p.y - ax(p.z).y) for p in crown_pts)
        prof = []
        for zz in [0, 0.5, 1, 2, 3, 4.5, 6, 8, 10, 13, 16, 20, 26, 32, 40, 52]:
            ks = [lobe_k(zz, math.tau * j / 72)[0] for j in range(72)]
            mean, mx = sum(ks) / 72, max(ks)
            prof.append([zz, round(rt(zz) * (mean + 0.35 * (mx - mean)), 2)])
        meta = dict(name=spec["name"], height=H, crown_radius=round(rl * 0.92, 1), crown_base=cb, trunk_diameter_mid=D,
                    profile=prof, bark=spec["bark"])
    return bark, leaf, shell, meta


def build_and_export(idx):
    from hae import forest_core as fc
    spec = SPECS[idx]
    out = fc.out_path()
    sk = skeleton(spec)
    stats = []
    for lod in range(3):
        fc.clear_scene()
        bark, leaf, shell, meta = emit(sk, lod)
        objs = [o for o in (bark.build(f"{spec['name']}_bark"), leaf.build(f"{spec['name']}_leaf"), shell.build(f"{spec['name']}_shell")) if o]
        path = out if lod == 0 else out.replace(".glb", f"_lod{lod}.glb")
        fc.export_objects(objs, path)
        stats.append(fc.tri_total(objs))
        if meta:
            meta0 = meta
    meta0["tris"] = stats
    fc.write_meta(spec["name"], meta0)
    print(f"[hae] tris={stats}")
