"""Giant tree generator, roots, logs and undergrowth for the concept renders."""
import math
import random

from mathutils import Matrix, Vector, noise

from cl_core import MB, instance, smooth, lin


def wrap(a):
    return (a + math.pi) % (2 * math.pi) - math.pi


class Tree:
    pass


def puff(mb, rng, c, r, sub=3, kids=7, mat="leaf"):
    """Leaf mass: one lumpy blob plus smaller puffs on its upper surface."""
    mb.blob(mat, c, r, sub=sub, squash=0.6, amp=0.3, freq=0.9, seed=rng.random() * 50, lump=0.5, lump_f=2.4)
    for _ in range(kids):
        a = rng.uniform(0, 6.28)
        e = rng.uniform(-0.1, 1.2)
        p = Vector((math.cos(a) * math.cos(e), math.sin(a) * math.cos(e), math.sin(e) * 0.6)) * r * 0.85
        mb.blob(mat, c + p, r * rng.uniform(0.28, 0.45), sub=max(2, sub - 1), squash=0.7, amp=0.3, freq=1.0,
                seed=rng.random() * 50, lump=0.5, lump_f=2.4)


def make_tree(name, H, D, seed, n_roots=7, limbs=True, canopy=True, n_limbs=7, low_limbs=(), sides=None,
              arches=1, leaf_sub=3, crown=0.30, coll=None, vines=8, canopy_z=(0.66, 0.98), tip_min_z=0.0, limb_range=(0.42, 0.78), leaf_scale=1.0, kids=7, leaf_mat="leaf"):
    """Giant tree in local coords (base at z=0). D = trunk diameter above the flare.
    low_limbs: heights of extra thick limbs (platform carriers)."""
    rng = random.Random(seed)
    mb = MB(seed)
    A = 1.5 + H * 0.025
    r0 = D / 2

    def ax(z):
        w = smooth(0, H * 0.55, z)
        return Vector((A * w * noise.noise(Vector((z * 0.011 + seed, 0.3, seed * .1))),
                       A * w * noise.noise(Vector((z * 0.011 + 3.1, seed, 0.7))), z))

    def rt(z):
        return r0 * (1 - 0.62 * (max(z, 0) / H) ** 1.15)

    root_ang = [2 * math.pi * k / n_roots + rng.uniform(-0.25, 0.25) for k in range(n_roots)]
    root_w = [rng.uniform(0.16, 0.26) for _ in range(n_roots)]
    hf = 3.2 + D * 0.5
    burls = [(rng.uniform(4, H * 0.55), rng.uniform(0, 6.28), rng.uniform(1.2, 3.5), rng.uniform(0.12, 0.3),
              rng.uniform(0.4, 1.1)) for _ in range(8)]
    n_ridge = max(10, int(2 * math.pi * rt(8) / 1.7))

    zs, z = [], -1.5
    while z < H:
        zs.append(z)
        z += 0.35 + 0.018 * max(z, 0)
    zs.append(H)
    pts = [ax(z) for z in zs]
    sides = sides or int(max(48, min(112, 2 * math.pi * r0 * 2.2 / 0.8)))

    def rmod(i, a):
        z = zs[i]
        zc = max(z, 0)
        lobe = 0.0
        for ra, rw in zip(root_ang, root_w):
            d = wrap(a - ra)
            lobe += math.exp(-(d / rw) ** 2)
        e = math.exp(-zc / hf * 1.25)
        k = 1 + (0.30 + 2.0 * min(lobe, 1.2)) * e
        ridge = abs(math.sin(n_ridge / 2 * a + zc * 0.045 + 2.6 * noise.noise(Vector((zc * 0.035, seed, a * 0.3)))))
        k *= 1 + 0.10 * (ridge - 0.5) + 0.05 * noise.noise(Vector((a * 3, zc * 0.12, seed)))
        rl = rt(z)
        for bz, ba, bwz, bwa, amp in burls:
            k += amp / rl * math.exp(-((zc - bz) / bwz) ** 2 - (wrap(a - ba) / bwa) ** 2)
        return k

    mb.tube("bark", pts, lambda i, t: rt(zs[i]) * (0.6 if zs[i] == H else 1.0), sides=sides, rad_mod=rmod,
            cap0=False)

    roots = []
    for k in range(n_roots):
        a = root_ang[k]
        d = Vector((math.cos(a), math.sin(a), 0))
        arch = k < arches
        L = rng.uniform(0.9, 1.6) * (D * (2.2 if arch else 1.5) + 8)
        rr0 = r0 * rng.uniform(0.22, 0.3) * (1.25 if arch else 1)
        p0 = d * (r0 * 1.0) + Vector((0, 0, 3.0 + D * 0.12))
        n = 26
        rp = []
        yaw_w = rng.uniform(-0.5, 0.5)
        for i in range(n + 1):
            s = i / n
            ang = a + yaw_w * s + 0.18 * noise.noise(Vector((s * 3, k, seed)))
            dist = r0 * 1.0 + s * L
            if arch:
                h = 3.0 + D * 0.12 - (3.0 + D * 0.12 - 0.2) * smooth(0, 1, s * 1.1) + rr0 * 1.5 * math.sin(math.pi * min(s * 1.25, 1)) * 2.0 - 1.4 * s
            else:
                h = (3.0 + D * 0.12) * (1 - s) ** 2.2 - 0.9 * s + 0.35 * noise.noise(Vector((s * 5, seed, k)))
            rp.append(Vector((math.cos(ang) * dist, math.sin(ang) * dist, h)))
        roots.append(rp)
        mb.tube("bark_iso", rp, lambda i, t, rr0=rr0: max(0.14, rr0 * (1 - t) ** 0.8 + 0.12), sides=14,
                rad_mod=lambda i, a2: 1 + 0.12 * math.sin(a2 * 3 + i * 0.6), cap0=False, cap1=True)

    tips = []
    limb_paths = []

    def limb(z0, ang, L, e0, e1, r_start, sub=1, canopy_here=True, droop=0.0):
        d = Vector((math.cos(ang), math.sin(ang), 0))
        base = ax(z0) + d * (rt(z0) * 0.55)
        p = Vector(base)
        n = 22
        lp = [Vector(p)]
        for i in range(n):
            t = i / n
            e = math.radians(e0 + (e1 - e0) * t) - droop * t * t
            dd = (d * math.cos(e) + Vector((0, 0, math.sin(e))))
            dd += Vector((noise.noise(Vector((t * 4, ang, seed))), noise.noise(Vector((t * 4, ang + 5, seed))), 0)) * 0.25
            p = p + dd.normalized() * (L / n)
            lp.append(Vector(p))
        mb.tube("bark_iso", lp, lambda i, t: r_start * (1 - 0.82 * t) + 0.25, sides=16,
                rad_mod=lambda i, a2: 1 + 0.1 * math.sin(a2 * 4 + i), cap0=False)
        if sub:
            for q in range(2 + int(sub)):
                t = rng.uniform(0.35, 0.8)
                idx = int(t * n)
                sp = lp[idx]
                a2 = ang + rng.choice((-1, 1)) * rng.uniform(0.5, 1.0)
                dd = Vector((math.cos(a2), math.sin(a2), 0))
                sl = L * rng.uniform(0.35, 0.55)
                sr = r_start * (1 - 0.82 * t) * 0.55 + 0.2
                spp = [Vector(sp)]
                pp = Vector(sp)
                for j in range(12):
                    tt = j / 12
                    e = math.radians(30 - 25 * tt)
                    v = dd * math.cos(e) + Vector((0, 0, math.sin(e)))
                    pp = pp + v.normalized() * (sl / 12)
                    spp.append(Vector(pp))
                mb.tube("bark_iso", spp, lambda i, t2, sr=sr: sr * (1 - 0.8 * t2) + 0.12, sides=10, cap0=False)
                tips.append(spp[-1])
        tips.append(lp[-1])
        limb_paths.append((lp, r_start))
        return lp

    if limbs:
        for i in range(n_limbs):
            z0 = H * rng.uniform(*limb_range)
            limb(z0, rng.uniform(0, 6.28), H * rng.uniform(0.2, 0.36), rng.uniform(30, 50), 5, rt(z0) * 0.34, sub=1)
        for zl, za in low_limbs:
            limb(zl, za, H * rng.uniform(0.17, 0.25), rng.uniform(5, 12), 0, rt(zl) * 0.3, sub=1, droop=0.2)

    if canopy:
        cr = H * crown
        nb = int(10 + H / 6)
        for j in range(nb):
            a = rng.uniform(0, 6.28)
            rad = cr * math.sqrt(rng.random())
            zc = H * rng.uniform(*canopy_z)
            rb = H * rng.uniform(0.11, 0.17) * leaf_scale
            c = ax(zc) + Vector((math.cos(a) * rad, math.sin(a) * rad, 0))
            puff(mb, rng, c, rb, leaf_sub, kids, leaf_mat)
        for tp in tips:
            if tp.z < tip_min_z:
                continue
            for q in range(2):
                puff(mb, rng, tp + Vector((rng.uniform(-4, 4), rng.uniform(-4, 4), rng.uniform(-1, 4))),
                     H * rng.uniform(0.09, 0.14) * leaf_scale, leaf_sub, kids, leaf_mat)

    for q in range(vines):
        if not tips:
            break
        tp = rng.choice(tips)
        ln = rng.uniform(8, 28)
        vp = [Vector((tp.x + 0.4 * math.sin(i * .6), tp.y, tp.z - ln * i / 10)) for i in range(11)]
        mb.tube("moss", vp, lambda i, t: 0.07 + 0.04 * (1 - t), sides=5, cap0=False)

    objs = mb.build(name, coll)
    t = Tree()
    t.objs, t.ax, t.rt, t.H, t.D, t.tips, t.roots, t.mb = objs, ax, rt, H, D, tips, roots, mb
    t.root_ang = root_ang
    t.limb_paths = limb_paths
    t.hf = hf
    return t


def make_log(name, length, r, seed, coll=None, stubs=3, mossy=True):
    """Fallen log along local +Z; place with place_along()."""
    rng = random.Random(seed)
    mb = MB(seed)
    n = int(length / 0.9)
    p = [Vector((0.25 * noise.noise(Vector((i * 0.15, seed, 0))), 0.25 * noise.noise(Vector((i * 0.15, seed, 5))),
                 length * i / n)) for i in range(n + 1)]
    nr = max(8, int(2 * math.pi * r / 0.9))
    rid = max(8, int(2 * math.pi * r / 0.9))

    def rm(i, a):
        return 1 + 0.06 * (abs(math.sin(rid / 2 * a + noise.noise(Vector((i * 0.08, seed, 0))) * 2)) - 0.5) + \
            0.04 * noise.noise(Vector((a * 2, i * 0.2, seed)))
    mb.tube("bark", p, lambda i, t: r * (1.0 - 0.18 * t), sides=36, rad_mod=rm, cap0=False, cap1=False)
    c0, c1 = Vector(p[0]), Vector(p[-1])
    mb.tube("cut", [c0 + Vector((0, 0, -0.03)), c0 + Vector((0, 0, 0.1))], r * 0.97, sides=36,
            rad_mod=lambda i, a: 1 + 0.03 * math.sin(a * 5))
    mb.tube("cut", [c1 + Vector((0, 0, -0.1)), c1 + Vector((0, 0, 0.03))], r * 0.82 * 0.97, sides=36,
            rad_mod=lambda i, a: 1 + 0.03 * math.sin(a * 5))
    for k in range(stubs):
        zz = rng.uniform(0.2, 0.8) * length
        a = rng.uniform(0, 6.28)
        rr = r * (1.0 - 0.18 * zz / length)
        b = Vector((math.cos(a) * rr * 0.9, math.sin(a) * rr * 0.9, zz))
        d = Vector((math.cos(a), math.sin(a), 0.2)).normalized()
        sl = rng.uniform(1.5, 4.0)
        mb.tube("bark_iso", [b - d * 0.4, b + d * sl * 0.5, b + d * sl], lambda i, t: r * 0.14 * (1 - 0.5 * t),
                sides=8, cap0=False)
    if mossy:
        for k in range(int(length / 2.5)):
            zz = rng.uniform(0.05, 0.95) * length
            a = rng.uniform(-0.7, 0.7) + math.pi / 2  # top side after laying (local +x becomes up)
            rr = r * (1.0 - 0.18 * zz / length)
            c = Vector((math.cos(a - math.pi / 2) * rr * 0.85, math.sin(a - math.pi / 2) * rr * 0.85, zz))
            mb.blob("moss", c, rng.uniform(0.5, 1.3), sub=2, squash=0.5, amp=0.4, freq=1.5, seed=k + seed)
    return mb.build(name, coll)


def place_along(objs, a, b, roll=0.0):
    """Orient local +Z of objects from point a to point b (a = origin)."""
    a, b = Vector(a), Vector(b)
    q = Vector((0, 0, 1)).rotation_difference((b - a).normalized())
    e = (q @ Matrix.Rotation(roll, 3, "Z").to_quaternion()).to_euler()
    for o in objs:
        o.location = a
        o.rotation_mode = "XYZ"
        o.rotation_euler = e


# ---------------------------------------------------------------- undergrowth
def fern_variant(name, seed, size=1.0, fronds=11):
    rng = random.Random(seed)
    mb = MB(seed)
    for f in range(fronds):
        a = 2 * math.pi * f / fronds + rng.uniform(-0.2, 0.2)
        L = size * rng.uniform(0.8, 1.35)
        e0 = math.radians(rng.uniform(35, 65))
        d = Vector((math.cos(a), math.sin(a), 0))
        n = 9
        pos = Vector((0, 0, 0.04))
        L_pts, R_pts = [], []
        side = Vector((-math.sin(a), math.cos(a), 0))
        for i in range(n + 1):
            t = i / n
            e = e0 - math.radians(95) * t * t
            w = size * 0.2 * math.sin(math.pi * (0.1 + 0.9 * t)) ** 0.8 * (1.0 if i % 2 == 0 else 0.62)
            L_pts.append(pos + side * w)
            R_pts.append(pos - side * w)
            pos = pos + (d * math.cos(e) + Vector((0, 0, math.sin(e)))) * (L / n)
        for i in range(n):
            mb.quad("fern", [L_pts[i], R_pts[i], R_pts[i + 1], L_pts[i + 1]], jit=0.2)
    return mb.build(name)


def mushroom_variant(name, seed, glow="glow_cyan", scale=1.0, giant=False):
    rng = random.Random(seed)
    mb = MB(seed)
    n = 1 if giant else rng.randint(3, 6)
    for k in range(n):
        if giant:
            c = Vector((0, 0, 0))
            hh = 5.0 * scale
            sr = 0.55 * scale
            cr = 2.8 * scale
        else:
            a = rng.uniform(0, 6.28)
            rad = 0 if k == 0 else rng.uniform(0.08, 0.3) * scale
            c = Vector((math.cos(a) * rad, math.sin(a) * rad, 0))
            hh = rng.uniform(0.12, 0.3) * scale
            sr = hh * 0.12
            cr = hh * rng.uniform(0.45, 0.7)
        sp = [c + Vector((0.05 * hh * math.sin(i), 0, hh * i / 5)) for i in range(6)]
        mb.tube("shroom_stem", sp, lambda i, t: sr * (1 + 0.5 * (1 - t) ** 2), sides=10, cap0=False)
        mb.blob(glow if not giant else "glow_giant", c + Vector((0, 0, hh)), cr, sub=2 if not giant else 3,
                squash=0.42, amp=0.08, freq=1.0, seed=seed + k)
        if giant:
            for q in range(14):
                a = rng.uniform(0, 6.28)
                rr = cr * rng.uniform(0.15, 0.8)
                zz = hh + cr * 0.42 * math.sqrt(max(0.0, 1 - (rr / cr) ** 2)) * 0.98
                mb.blob("glow_cyan", c + Vector((math.cos(a) * rr, math.sin(a) * rr, zz)), rng.uniform(0.15, 0.3) * scale,
                        sub=1, squash=0.5)
    return mb.build(name)


def flower_variant(name, seed, glow="glow_pink"):
    rng = random.Random(seed)
    mb = MB(seed)
    for k in range(rng.randint(3, 6)):
        a = rng.uniform(0, 6.28)
        rad = rng.uniform(0.05, 0.35)
        h = rng.uniform(0.35, 0.7)
        base = Vector((math.cos(a) * rad, math.sin(a) * rad, 0))
        sp = [base + Vector((0.04 * math.sin(i + k), 0.03 * math.cos(i), h * i / 4)) for i in range(5)]
        mb.tube("fern", sp, 0.012, sides=4, cap0=False)
        mb.blob(glow, sp[-1] + Vector((0, 0, 0.03)), 0.06, sub=1, squash=0.8, amp=0.0)
    return mb.build(name)


def moss_mound_variant(name, seed, r=1.0):
    mb = MB(seed)
    mb.blob("moss", Vector((0, 0, 0)), r, sub=3, squash=0.32, amp=0.5, freq=1.2, seed=seed, lump=0.4, lump_f=3)
    return mb.build(name)


def litter_patch(name, center, radius, n, ground, seed=1, coll=None):
    rng = random.Random(seed)
    mb = MB(seed)
    cols = [(0.9, 0.55, 0.3), (0.8, 0.65, 0.25), (0.55, 0.3, 0.2), (0.6, 0.5, 0.2), (0.35, 0.4, 0.2)]
    for i in range(n):
        a = rng.uniform(0, 6.28)
        r = radius * math.sqrt(rng.random())
        x, y = center[0] + math.cos(a) * r, center[1] + math.sin(a) * r
        z = ground(x, y) + 0.03
        s = rng.uniform(0.07, 0.16)
        t = rng.uniform(0, 6.28)
        u = Vector((math.cos(t), math.sin(t), 0)) * s
        v = Vector((-math.sin(t), math.cos(t), 0.15)) * s * 0.6
        c = Vector((x, y, z))
        mb.quad("litter", [c - u - v, c + u - v, c + u + v, c - u + v], tint=rng.choice(cols), jit=0.2)
    return mb.build(name, coll)
