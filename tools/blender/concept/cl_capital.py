"""The capital: one 110 m main tree with a spiral ramp, five platform levels, houses and suspension bridges,
plus satellite trees joined by long bridges. Concept dimensions, all metres."""
import math
import random

from mathutils import Matrix, Vector

import cl_city as K
from cl_core import MB, instance
from cl_tree import make_tree

LEVELS = [9.0, 21.0, 36.0, 52.0, 68.0]
RAMP_SLOPE = 1 / 6
RAMP_W = 3.4
DECK_W = 2.4
STREET_W = 3.8
STREET_DEPTH = 13.0
HALL_L, HALL_W = 25.0, 12.0
PLAZA_R = 12.5
PAD_HOOK = None
PAD_HOUSE_X = -0.6
GROUND_KEEPOUT = None
PAD_DROP = None
BRIDGE_OK = None
STATE = {"drop": False}


def wrapd(a):
    return (a + math.pi) % (2 * math.pi) - math.pi


def support_limbs(mb, c, ang, z, r_edge, trunk_r_fn, n=3, spread=0.35, rng=None):
    """Thick bark struts from the trunk up to the underside of a big cantilevered deck."""
    rng = rng or random
    for k in range(n):
        a = ang + (k - (n - 1) / 2) * spread
        dv = Vector((math.cos(a), math.sin(a), 0))
        z0 = z - 13.0 - rng.uniform(0, 4)
        p0 = Vector((c.x, c.y, z0)) + dv * (trunk_r_fn(z0) * 0.8)
        p1 = Vector((c.x, c.y, z - 0.6)) + dv * (r_edge * 0.82)
        mid = (p0 + p1) / 2 + Vector((0, 0, -2.5))
        pts = [p0.lerp(mid, i / 6) if i <= 6 else mid.lerp(p1, (i - 6) / 6) for i in range(13)]
        mb.tube("bark_iso", pts, lambda i, t: 1.15 - 0.55 * t, sides=12, cap0=False)


def lamp_bridge(mb, p0, p1, rng, sag, width=DECK_W):
    deck = K.bridge(mb, p0, p1, width=width, sag=sag, rng=rng)
    n = int((Vector(p1) - Vector(p0)).length / 9)
    d = Vector(p1) - Vector(p0)
    d.z = 0
    d.normalize()
    side = Vector((-d.y, d.x, 0))
    for i in range(1, n + 1):
        t = i / (n + 1)
        K.lantern(mb, deck(t) + side * (width / 2 + 0.05) + Vector((0, 0, 1.35)), light=(i % 2 == 1), size=0.8, watts=60)
    return deck


def ring_station(mb, c, z, r_in, r_out, rng, houses=2, lit=True):
    """Full ring deck around a satellite trunk with a couple of houses."""
    K.arc_deck(mb, c, r_in, r_out, 0.05, 2 * math.pi - 0.05, z, rng=rng)
    for k in range(houses):
        a = 1.0 + k * 3.0 + rng.uniform(-0.3, 0.3)
        rho = r_in + 3.6
        K.house2(mb, (c.x + math.cos(a) * rho, c.y + math.sin(a) * rho, z + 0.1), a - math.pi / 2,
                 6.4, 5.6, 3.1, 1, rng, open_door=0.8, lit=lit)
    for a in (0.0, 2.1, 4.2):
        K.lamp_post(mb, (c.x + math.cos(a) * (r_out - 0.6), c.y + math.sin(a) * (r_out - 0.6), z + 0.1), watts=100)


def build_capital(loc, seed=7, hall_angle=0.25, plaza_angle=-2.6, ground=lambda x, y: 0.0, sat=True, houses_ground=True, leaf_sub=3, skip_canopy=False,
                  tree_obj_hook=None):
    rng = random.Random(seed)
    loc = Vector(loc)
    r0_, H_, hf_ = 6.5, 110.0, 3.2 + 13.0 * 0.5

    def rt0(z):
        return r0_ * (1 - 0.62 * (max(z, 0) / H_) ** 1.15)

    def ramp_R0(z):
        return rt0(z) * (1 + 2.7 * math.exp(-max(z, 0) / hf_ * 1.25)) + 1.0 + 14.0 * math.exp(-z / 3.0)

    def dry(zt):
        a, z = 0.0, 0.8
        while z < zt:
            R = ramp_R0(z) + RAMP_W / 2
            a += 0.9 * math.cos(math.atan(RAMP_SLOPE)) / R
            z += 0.9 * math.sin(math.atan(RAMP_SLOPE))
        return a
    a0_ramp = hall_angle - 4.85 - dry(21.0)
    lows = []
    for zz in (21.0, 36.0, 52.0):
        aLz = a0_ramp + dry(zz)
        lows += ([(zz, aLz + 5.73)] if zz == 21.0 else [(zz, aLz + 3.0), (zz, aLz + 5.73)])
    T = make_tree("main", 110, 13.0, seed, n_roots=8, n_limbs=8, low_limbs=lows, arches=1,
                  leaf_sub=leaf_sub, crown=0.34, canopy=not skip_canopy, canopy_z=(0.80, 0.99), tip_min_z=64.0, limb_range=(0.58, 0.82))
    for o in T.objs:
        o.location = loc
        if "leaf" in o.name:
            o.visible_shadow = False
    mb = MB(seed + 1)

    def cf(z):
        a = T.ax(z)
        return Vector((loc.x + a.x, loc.y + a.y, 0))

    def Rf(z):
        return T.rt(z) * (1 + 2.7 * math.exp(-max(z, 0) / T.hf * 1.25))

    def ramp_R(z):
        return Rf(z) + 1.0 + 14.0 * math.exp(-z / 3.0)

    pts = K.spiral_ramp(mb, cf, ramp_R, 0.8, 70.5, RAMP_SLOPE, RAMP_W, a0=a0_ramp, rng=rng,
                        brace_to=lambda z: T.rt(z), post_every=3.0)

    def ramp_angle(z):
        best = min(pts, key=lambda p: abs(p[0].z - z))
        return best[1]

    for p, a, R, c in pts[::5]:
        if p.z > 1.4 and p.z < 16:
            for s in (-1, 1):
                q = Vector((c.x + math.cos(a) * (R + s * 1.5), c.y + math.sin(a) * (R + s * 1.5), 0))
                g = ground(q.x, q.y)
                K.seg(mb, "beam", (q.x, q.y, g - 0.3), (q.x, q.y, p.z - 0.3), 0.34, 0.34)

    arcs_info = []
    info = {}
    for li, zL in enumerate(LEVELS):
        aL = ramp_angle(zL)
        r_in = Rf(zL) + 1.0 + RAMP_W + 0.9
        depth = (STREET_DEPTH + (3.0 if li in (1, 2) else 0.0)) if li < 4 else 8.5
        r_out = r_in + depth
        c = cf(zL)
        K.arc_deck(mb, c, Rf(zL) + 1.0 + RAMP_W - 0.1, r_in + 0.2, aL - 0.13, aL + 0.13, zL, rail_out=False, rng=rng)
        arcs = [(aL - 0.32, aL + 2.75), (aL + 3.25, aL + 5.5)] if li < 4 else [(aL - 0.3, aL + 5.6)]
        aP = plaza_angle
        for ai, (a0, a1) in enumerate(arcs):
            K.arc_deck(mb, c, r_in, r_out, a0, a1, zL, rng=rng, rail_in=True)
            K.braces(mb, c, r_in, r_out, a0, a1, zL, T.rt, drop=6.0 + li * 0.5)
            K.stays(mb, c, r_out, a0, a1, zL, up=14.0 + 2 * li, trunk_r_fn=T.rt)
            arcs_info.append((li, zL, a0, a1, r_in, r_out, c))
            rho = r_in + STREET_W + 0.4

            def blocked(am):
                if li == 1:
                    return -1.3 < wrapd(am - hall_angle) < 0.75
                if li == 2:
                    return abs(wrapd(am - aP)) < 0.62
                return False
            a = a0 + 0.18
            k = 0
            while a < a1 - 0.2:
                if blocked(a):
                    a += 0.05
                    continue
                if k % 5 == 4:
                    am = a + 0.5 / rho
                    K.lamp_post(mb, (c.x + math.cos(am) * (r_in + STREET_W - 0.2), c.y + math.sin(am) * (r_in + STREET_W - 0.2), zL + 0.1))
                    K.banner(mb, (c.x + math.cos(am) * (r_in + STREET_W + 1.8), c.y + math.sin(am) * (r_in + STREET_W + 1.8), zL + 4.4),
                             am + math.pi / 2, rng=rng)
                    a += 3.0 / rho
                    k += 1
                    continue
                w = rng.uniform(7.0, 9.0)
                d = rng.uniform(6.0, 6.8)
                am = a + (w / 2) / rho
                if am + (w / 2) / rho > a1 - 0.1 or blocked(am + (w / 2) / rho):
                    a += 0.05
                    continue
                cx, cy = c.x + math.cos(am) * (rho + d / 2), c.y + math.sin(am) * (rho + d / 2)
                floors = 2 if (li >= 1 and rng.random() < 0.4) else 1
                if rng.random() < 0.15 and li >= 1:
                    K.round_house(mb, (cx, cy, zL + 0.1), rng.uniform(3.5, 4.1), 3.4, rng)
                    a += (8.6 + 1.3) / rho
                else:
                    K.house2(mb, (cx, cy, zL + 0.1), am - math.pi / 2, w, d, 3.3, floors, rng,
                             open_door=0.85 if rng.random() < 0.4 else 0.0)
                    a += (w + 1.3) / rho
                k += 1

        if li == 1:
            rho_h = r_in + STREET_W + HALL_W / 2 + 0.3
            hc = (c.x + math.cos(hall_angle) * rho_h, c.y + math.sin(hall_angle) * rho_h, zL + 0.1)
            hall_top = K.great_hall(mb, hc, hall_angle - math.pi / 2, HALL_L, HALL_W, 5.8, True, rng)
            fore = hall_angle - 1.05
            for kk in range(3):
                af = fore + (kk - 1) * 0.3
                K.lamp_post(mb, (c.x + math.cos(af) * (r_in + STREET_W - 0.2), c.y + math.sin(af) * (r_in + STREET_W - 0.2), zL + 0.1), 3.5, watts=170)
            K.banner(mb, (c.x + math.cos(fore) * (r_in + STREET_W + 2.5), c.y + math.sin(fore) * (r_in + STREET_W + 2.5), zL + 4.6),
                     fore + math.pi / 2, w=1.2, h=3.4)
            info["hall"] = dict(center=Vector(hc), yaw=hall_angle - math.pi / 2, z=zL, angle=hall_angle, rho=rho_h)
        if li == 2:
            rho_p = r_out + 3.0
            pc_ = Vector((c.x + math.cos(aP) * rho_p, c.y + math.sin(aP) * rho_p, 0))
            K.plaza(mb, pc_, zL, PLAZA_R, rng, rail_gap=aP + math.pi)
            support_limbs(mb, c, aP, zL, rho_p + PLAZA_R, T.rt, n=4, spread=0.3, rng=rng)
            info["plaza"] = dict(center=Vector((pc_.x, pc_.y, zL)), angle=aP, R=PLAZA_R, z=zL)

    for (li, zL, a0, a1, r_in, r_out, c), (lj, zM, b0, b1, rj_in, rj_out, c2) in zip(arcs_info, arcs_info[1:]):
        if li == lj and li < 4:
            K.arc_deck(mb, c, r_in, r_in + STREET_W, a1 - 0.01, b0 + 0.01, zL, rail_out=True, rail_in=True, rng=rng)
    paths = [(lp, r) for lp, r in T.limb_paths[-6:]]
    pads = []
    main_mb = mb
    for pi, ((lp, r), zL) in enumerate(zip(paths, (21, 21, 36, 36, 52, 52))):
        STATE["drop"] = PAD_DROP is not None and PAD_DROP(pi)
        mb = MB(seed + 90 + pi) if STATE["drop"] else main_mb
        i = int(len(lp) * 0.7)
        p = lp[i] + loc
        z = p.z + r * 0.55 + 0.15
        pc = Vector((p.x, p.y, z))
        yaw = math.atan2(p.y - loc.y, p.x - loc.x)
        m = Matrix.Rotation(yaw, 3, "Z")
        pw, pd = 11.0, 9.0
        for kk in range(int(pw / 0.55)):
            x = -pw / 2 + (kk + 0.5) * pw / int(pw / 0.55)
            mb.box("plank", pc + m @ Vector((x, 0, 0)), (pw / int(pw / 0.55) - 0.04, pd, 0.2), basis=m, jit=0.3)
        for sy in (-1, 1):
            K.seg(mb, "beam", pc + m @ Vector((-pw / 2, sy * pd / 2, -0.2)), pc + m @ Vector((pw / 2, sy * pd / 2, -0.2)), 0.26, 0.26)
        for sx in (-1, 1):
            K.seg(mb, "beam", pc + m @ Vector((sx * pw / 2, -pd / 2, -0.2)), pc + m @ Vector((sx * pw / 2, pd / 2, -0.2)), 0.26, 0.26)
        corners = [pc + m @ Vector((sx * pw / 2, sy * pd / 2, 0.1)) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        for q in range(4):
            if q != 3:
                K.rail_run(mb, corners[q], corners[(q + 1) % 4])
        K.house2(mb, pc + m @ Vector((PAD_HOUSE_X, 0.0, 0.1)), yaw + math.pi, 6.4, 5.6, 3.1, 1, rng, open_door=0.8)
        K.lamp_post(mb, corners[0] + Vector((0.5, 0.5, 0)), 3.0)
        for sx, sy in ((-1, -1), (1, 1)):
            K.seg(mb, "beam", pc + m @ Vector((sx * 3.2, sy * 2.8, -0.3)), Vector((p.x, p.y, p.z + 0.1)), 0.3, 0.3)
        pads.append((pc, yaw, zL, m))
        if PAD_HOOK is not None and not STATE["drop"]:
            PAD_HOOK(pc, yaw, pw, pd)
        near = [a for a in arcs_info if a[1] == zL and True]
        if near:
            best, bd = None, 1e9
            for (li, zq, a0, a1, r_in, r_out, c) in near:
                for aa in (a0 + 0.1, a1 - 0.1, (a0 + a1) / 2):
                    e = Vector((c.x + math.cos(aa) * (r_out - 0.15), c.y + math.sin(aa) * (r_out - 0.15), zq + 0.1))
                    dd = (e - pc).length
                    if dd < bd and (BRIDGE_OK is None or BRIDGE_OK(e, c, None, 0)):
                        bd, best = dd, e
            if best is not None and bd > 9:
                tgt = pc + (best - pc).normalized() * 5.5
                tgt.z = pc.z
                lamp_bridge(mb, best, tgt, rng, sag=min(2.0, bd * 0.05))
    mb = main_mb
    STATE["drop"] = False

    sats = []
    if sat:
        specs = [(0.9, 62.0, 78, 8.0, 31), (2.55, 66.0, 70, 7.0, 32), (4.3, 58.0, 84, 9.0, 33)]
        for ang, dist, H, D, sd in specs:
            sp = loc + Vector((math.cos(ang) * dist, math.sin(ang) * dist, 0))
            S = make_tree(f"sat{sd}", H, D, sd, n_roots=6, n_limbs=6, leaf_sub=2, crown=0.28, canopy=not skip_canopy,
                          arches=0)
            for o in S.objs:
                o.location = sp
                if "leaf" in o.name:
                    o.visible_shadow = False
            sats.append((S, sp))
            for zL, hh in ((21.0, 0), (36.0, 1)):
                cs = Vector((sp.x + S.ax(zL).x, sp.y + S.ax(zL).y, 0))
                rin = S.rt(zL) + 0.8
                ring_station(mb, cs, zL, rin, rin + 6.0, rng, houses=2 if hh == 0 else 1)
                K.braces(mb, cs, rin, rin + 6.0, 0.05, 2 * math.pi - 0.05, zL, S.rt, drop=5.0, every=5.0)
                dirv = Vector((loc.x - sp.x, loc.y - sp.y, 0)).normalized()
                a_s = math.atan2(dirv.y, dirv.x)
                e_s = Vector((cs.x + dirv.x * (rin + 6.0 - 0.15), cs.y + dirv.y * (rin + 6.0 - 0.15), zL + 0.1))
                best, bd = None, 1e9
                for tier in (2, 1, 0):
                    for (li, zq, a0, a1, r_in, r_out, c) in arcs_info:
                        if zq != zL:
                            continue
                        for aa in [a0 + 0.1 + (a1 - a0 - 0.2) * q / 6 for q in range(7)]:
                            e = Vector((c.x + math.cos(aa) * (r_out - 0.15), c.y + math.sin(aa) * (r_out - 0.15), zq + 0.1))
                            dd = (e - e_s).length
                            if dd < bd and (BRIDGE_OK is None or BRIDGE_OK(e, c, e_s, tier)):
                                bd, best = dd, e
                    if best is not None:
                        break
                if best is not None:
                    lamp_bridge(mb, best, e_s, rng, sag=bd * 0.045)
        if len(sats) >= 2:
            (S1, p1), (S2, p2) = sats[0], sats[1]
            z = 21.0
            c1 = Vector((p1.x + S1.ax(z).x, p1.y + S1.ax(z).y, 0))
            c2 = Vector((p2.x + S2.ax(z).x, p2.y + S2.ax(z).y, 0))
            d = (c2 - c1).normalized()
            a1v = c1 + d * (S1.rt(z) + 5.85)
            a2v = c2 - d * (S2.rt(z) + 5.85)
            lamp_bridge(mb, Vector((a1v.x, a1v.y, z + 0.1)), Vector((a2v.x, a2v.y, 36.1)), rng, sag=4.0)

    if houses_ground:
        for k in range(10):
            a = 2 * math.pi * k / 10 + rng.uniform(-0.15, 0.15)
            rho = rng.uniform(46, 58)
            x, y = loc.x + math.cos(a) * rho, loc.y + math.sin(a) * rho
            g = ground(x, y)
            if GROUND_KEEPOUT is not None and GROUND_KEEPOUT(x, y):
                continue
            if k % 3 == 1:
                K.round_house(mb, (x, y, g), 3.6, 3.4, rng)
            else:
                K.house2(mb, (x, y, g), a + math.pi / 2, rng.uniform(8.0, 10.0), 6.6, 3.3, 2 if k % 2 else 1, rng, open_door=0.85 if k % 3 == 0 else 0.0)
            xl, yl = loc.x + math.cos(a + 0.18) * (rho - 7), loc.y + math.sin(a + 0.18) * (rho - 7)
            K.lamp_post(mb, (xl, yl, ground(xl, yl)), 3.4, watts=130)
    objs = mb.build("capital")
    info.update(tree=T, ramp=pts, arcs=arcs_info, sats=sats, rf=Rf, cf=cf, loc=loc)
    return T, objs, mb, pts, arcs_info, sats, info
