"""Living humanoid creatures and NPCs on the hero body (C-054).

build(spec) runs the hero pipeline of characters/humanoid_base.py (SDF body, head, hands, boots on the shared 26-bone
rig, baked clothing colours, texel-painted skin) with a per-creature recipe: head variant (ears, nose, brow, jaw, tusks),
body warp (hunch, belly, limb girth, head size; applied to the finished mesh, the rig stays the hero's so the hero's
clips play unchanged), painted face marks, and outfit pieces fitted to the sculpted body field (shells, straps, slabs,
weapons) merged into the same mesh and texture. Recipes live in hae/creatures_outfits.py.
"""
import math

import bmesh
import bpy
import numpy as np

from hae import common as c
from hae import hero_body as hb
from hae import hero_boots as hboot
from hae import hero_cloth as hcloth
from hae import hero_hair as hhair
from hae import hero_hands as hhand
from hae import hero_head as hh
from hae import hero_paint as hpaint
from hae import humanoid as h
from hae import human_parts as hp
from hae.hero_paint import srgb

TEX = 1024
TORSO_CHAIN = [(0.93, "Hips"), (1.09, "Spine"), (1.25, "Chest"), (1.42, "UpperChest")]


def _n(v):
    v = np.asarray(v, float)
    return v / np.linalg.norm(v)


class HeadVariant:
    """Extra face edits on top of the hero skull: ears (dict len/w/rise/back/thick), nose (len/w/drop), brow, jaw, chin,
    cheek (positive = fuller, negative = hollow), tusks (height in metres), mouth (width factor)."""

    def __init__(self, ears=None, nose=None, brow=0.0, jaw=0.0, chin=0.0, cheek=0.0, tusks=0.0, mouth=0.0):
        self.ears, self.nose, self.brow, self.jaw, self.chin, self.cheek, self.tusks = ears, nose, brow, jaw, chin, cheek, tusks
        self.mouth = mouth
        ex = 0.0
        if ears:
            ex = 0.074 + ears["len"] * math.cos(math.radians(ears["rise"])) + 0.03
        ny = 0.17 + (nose["len"] if nose else 0.0)
        self.lo = (-max(hh.HI[0], ex), -max(0.15, ny), hh.LO[2])
        self.hi = (max(hh.HI[0], ex), hh.HI[1], hh.HI[2])

    def apply(self, F, E, C, S):
        if self.ears:
            e = self.ears
            for s in (1, -1):
                base = np.array([s * 0.07, 0.012, 1.70])
                d = _n((s * 1.0, e["back"], math.tan(math.radians(e["rise"]))))
                rot = hb.frame(d, (0, -1, 0))
                ln, w, th = e["len"], e["w"], e.get("thick", 0.004)
                for t, wk, lk in ((0.3, 1.0, 0.32), (0.62, 0.66, 0.34), (0.9, 0.3, 0.2)):
                    F.add(hb.ellipsoid(base + d * ln * t, (w * wk, th * (1.2 - t * 0.5), ln * lk), rot), 0.012)
        if self.nose:
            n = self.nose
            ln, w, dr = n["len"], n.get("w", 0.0), n.get("drop", 0.0)
            C((0, -0.098, 1.715), (0, -0.1265 - ln, 1.676 - dr), 0.0075 + w, 0.0105 + w, k=0.012)
            E((0, -0.1265 - ln, 1.672 - dr), (0.0112 + w, 0.0108 + w * 0.6, 0.0102 + w * 0.6), k=0.01)
            if ln > 0.015:
                for s in (1, -1):
                    E((s * 0.0125, -0.1145 - ln * 0.8, 1.667 - dr), (0.0095 + w, 0.0095, 0.0085), k=0.006)
        if self.mouth:
            m = self.mouth
            E((0, -0.085, 1.64), (0.034 * m, 0.026, 0.022), k=0.02)
            S((0, -0.113, hh.MOUTH_Z), (0.024 * m, 0.012, 0.0016), k=0.003)
        if self.brow:
            b = self.brow
            E((0, -0.094, 1.751), (0.054, 0.011 + 0.006 * b, 0.009 + 0.005 * b), k=0.012)
        for s in (1, -1):
            if self.jaw:
                E((s * 0.05, -0.03, 1.622), (0.02 + 0.012 * self.jaw, 0.05, 0.028), k=0.02)
            if self.chin:
                E((s * 0.012, -0.085, 1.604), (0.018, 0.016 + 0.012 * self.chin, 0.016), k=0.015)
            if self.cheek > 0:
                E((s * 0.056, -0.066, 1.686), (0.02, 0.02, 0.018 * (1 + self.cheek)), k=0.02)
            elif self.cheek < 0:
                S((s * 0.058, -0.058, 1.676), (0.022, 0.02, 0.026), k=0.015)
            if self.tusks:
                C((s * 0.024, -0.098, 1.628), (s * 0.027, -0.108, 1.628 + self.tusks), 0.0048, 0.0012, k=0.003)


def _vert(mb, pos, weights, color):
    v = mb.bm.verts.new(tuple(pos))
    for b, w in weights.items():
        if w > 1e-4:
            v[mb.deform][mb._group(b)] = w
    mb.colors[v] = c.rgba(color)
    mb.wtag[v] = mb.tag
    return v


def chain_w(z, chain):
    if z <= chain[0][0]:
        return {chain[0][1]: 1.0}
    for (za, ba), (zb, bb) in zip(chain, chain[1:]):
        if z <= zb:
            k = (z - za) / (zb - za)
            k = k * k * (3 - 2 * k)
            return {ba: 1.0 - k, bb: k}
    return {chain[-1][1]: 1.0}


def w_torso(p):
    return chain_w(p[2], TORSO_CHAIN)


def w_bone(b):
    return lambda p: {b: 1.0}


def w_arm(side, s):
    sh, el, wr, _ = (np.array(v) for v in h._arm_pts(s))

    def f(p):
        t = float(np.clip(np.dot(np.asarray(p) - sh, wr - sh) / np.dot(wr - sh, wr - sh), 0, 1))
        k = float(hb._sstep(t, hcloth.ELBOW_T - 0.1, hcloth.ELBOW_T + 0.1))
        return {f"{side}UpperArm": 1.0 - k, f"{side}LowerArm": k}
    return f


def w_leg(side, s):
    hip, knee, ankle = hb.leg_pts(s)

    def f(p):
        k = float(hb._sstep(hip[2] - p[2], hip[2] - knee[2] - 0.08, hip[2] - knee[2] + 0.08))
        return {f"{side}UpperLeg": 1.0 - k, f"{side}LowerLeg": k}
    return f


def w_skirt(p):
    """Skirt/robe: Hips at the waist, blending into the leg the vertex hangs in front of / behind."""
    z, x = p[2], p[0]
    k = float(hb._sstep(0.93 - z, 0.0, 0.35)) * float(hb._sstep(abs(x), 0.0, 0.1))
    leg = "LeftUpperLeg" if x > 0 else "RightUpperLeg"
    return {"Hips": 1.0 - k, leg: k} if k > 1e-3 else {"Hips": 1.0}


class Ctx:
    """Fitting context: mb collects the outfit mesh, F is the finished body field, HF the head field."""

    def __init__(self, mb, F, HF):
        self.mb, self.F, self.HF = mb, F, HF

    def radii(self, field, a, b, ts, thetas, rmax=0.3):
        a, b = np.asarray(a, float), np.asarray(b, float)
        z = _n(b - a)
        ref = np.array([0, -1.0, 0]) if abs(z[1]) < 0.9 else np.array([1.0, 0, 0])
        x = _n(np.cross(ref, z))
        y = np.cross(z, x)
        rs = np.arange(0.0, rmax, 0.003)
        out = np.empty((len(ts), len(thetas)))
        dirs = np.cos(thetas)[:, None] * x + np.sin(thetas)[:, None] * y
        for i, t in enumerate(ts):
            cen = a + (b - a) * t
            pts = cen + rs[None, :, None] * dirs[:, None, :]
            v = hh._field_at(field, pts.reshape(-1, 3)).reshape(len(thetas), len(rs))
            out_ = v > 0
            first = out_.argmax(1)
            has = out_.any(1) & (first > 0)
            j = np.maximum(first, 1)
            r0, r1 = rs[j - 1], rs[j]
            v0, v1 = v[np.arange(len(thetas)), j - 1], v[np.arange(len(thetas)), j]
            r = r0 + (r1 - r0) * np.clip(v0 / np.where(np.abs(v0 - v1) > 1e-9, v0 - v1, 1e-9), 0, 1)
            out[i] = np.where(has, r, np.where(out_.any(1), 0.02, rmax))
        for _ in range(2):
            out = (np.roll(out, 1, 1) + 2 * out + np.roll(out, -1, 1)) / 4
        return a, b, x, y, out

    def shell(self, field, a, b, t0, t1, off, color, wfn, rows=6, n=20, rmax=0.3, lip=0.0015):
        """Shell hugging `field` around the axis a->b between t0 and t1, with a thin lip at both ends.
        off and color may be callables of (t, theta); returns the vertex rings."""
        ts = np.linspace(t0, t1, rows)
        th = np.arange(n) * 2 * math.pi / n
        a, b, x, y, R = self.radii(field, a, b, ts, th, rmax)
        offf = off if callable(off) else (lambda t, q: off)
        colf = color if callable(color) else (lambda t, q: color)

        def ring(i, extra):
            t = ts[i]
            cen = a + (b - a) * t
            pts = []
            for k in range(n):
                d = math.cos(th[k]) * x + math.sin(th[k]) * y
                pos = cen + d * (R[i][k] + (extra if extra is not None else offf(t, th[k])))
                pts.append(_vert(self.mb, pos, wfn(pos), colf(t, th[k])))
            return pts
        seq = [ring(0, lip)] + [ring(i, None) for i in range(rows)] + [ring(rows - 1, lip)]
        for r0, r1 in zip(seq, seq[1:]):
            self.mb._bridge(r0, r1, n)
        return seq

    def slab(self, p0, p1, w0, w1, thick, color, wfn, rows=3, sway=0.0, tilt=0.0):
        """Flat hanging panel from p0 (top) to p1 (bottom): width w0 -> w1 (x), thickness along y, optional sway/tilt."""
        p0, p1 = np.asarray(p0, float), np.asarray(p1, float)
        rings = []
        for i in range(rows + 1):
            t = i / rows
            cen = p0 + (p1 - p0) * t + np.array([sway * math.sin(t * math.pi), tilt * t * t, 0.0])
            w = w0 + (w1 - w0) * t
            pts = []
            for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                pos = cen + np.array([sx * w, sy * thick, 0.0])
                pts.append(_vert(self.mb, pos, wfn(pos), color))
            rings.append(pts)
        for r0, r1 in zip(rings, rings[1:]):
            self.mb._bridge(r0, r1, 4)
        self.mb.bm.faces.new(rings[0][::-1])
        self.mb.bm.faces.new(rings[-1])

    def drape(self, z_top, z_bot, half_deg, off, color, wfn, folds=5, amp=0.012, rows=8, cols=9, flare=0.05, thick=0.006,
              sag=0.0, taper=0.0):
        """Cloth hanging over the front of the body: a curved double-sided sheet following the torso field above the belt and
        falling away below it, with vertical folds and a wavy hem."""
        zs = np.linspace(z_top, z_bot, rows)
        qs = math.radians(90) + np.linspace(-half_deg, half_deg, cols) * math.pi / 180
        zr = [max(z, 0.97) for z in zs]
        base = {}
        for z in set(zr):
            base[z] = self.radii(self.F, (0, 0.01, z), (0, 0.01, z + 0.05), [0.0], qs, 0.3)[4][0]
        x, y = np.array([-1.0, 0, 0]), np.array([0, -1.0, 0])
        outer, inner = [], []
        for i, z in enumerate(zs):
            u = i / (rows - 1)
            hang = max(0.0, 0.97 - z)
            row_o, row_i = [], []
            for j, q in enumerate(qs):
                e = (j - (cols - 1) / 2) / ((cols - 1) / 2)
                fold = amp * math.sin(e * folds * 1.1 + 0.7 * u) * (0.3 + u)
                r = base[zr[i]][j] + off + fold + flare * hang * (1 - 0.3 * abs(e)) + sag * u * (1 - e * e)
                zz = z + 0.02 * math.sin(e * 3.1 + 1.0) * u * u
                w = 1.0 - taper * u
                d = math.cos(q) * x * 1.0 + math.sin(q) * y
                cen = np.array([0.0, 0.01, zz])
                pos = cen + d * r
                pos[0] *= w
                row_o.append(_vert(self.mb, pos, wfn(pos), color))
                pos_i = cen + d * (r - thick)
                pos_i[0] *= w
                row_i.append(_vert(self.mb, pos_i, wfn(pos_i), color))
            outer.append(row_o)
            inner.append(row_i)
        new = self.mb.bm.faces.new
        for i in range(rows - 1):
            for j in range(cols - 1):
                new((outer[i][j], outer[i][j + 1], outer[i + 1][j + 1], outer[i + 1][j]))
                new((inner[i][j + 1], inner[i][j], inner[i + 1][j], inner[i + 1][j + 1]))
        for i in range(rows - 1):
            new((outer[i][0], outer[i + 1][0], inner[i + 1][0], inner[i][0]))
            new((outer[i + 1][-1], outer[i][-1], inner[i][-1], inner[i + 1][-1]))
        for j in range(cols - 1):
            new((outer[0][j + 1], outer[0][j], inner[0][j], inner[0][j + 1]))
            new((outer[-1][j], outer[-1][j + 1], inner[-1][j + 1], inner[-1][j]))

    def ribbon(self, path, width, off, color, wfn, field=None, closed=False, axis_z=True):
        """Strap following the body: path = [(centre_xyz_on_axis, direction)] cast onto the field; width across, thick 0.006."""
        field = field or self.F
        pts = []
        for cen, d in path:
            d = _n(d)
            rs = np.arange(0.0, 0.34, 0.003)
            v = hh._field_at(field, np.asarray(cen) + rs[:, None] * d)
            idx = int(np.argmax(v > 0)) if (v > 0).any() else len(rs) - 1
            pts.append((np.asarray(cen) + d * (rs[idx] + off), d))
        rings = []
        m = len(pts)
        for i, (p, d) in enumerate(pts):
            tan = pts[min(i + 1, m - 1)][0] - pts[max(i - 1, 0)][0]
            side = _n(np.cross(tan, d)) * width
            out = d * 0.007
            ring = []
            for sk, ok in ((-1, -0.4), (-1, 1.0), (1, 1.0), (1, -0.4)):
                pos = p + side * sk + out * ok
                ring.append(_vert(self.mb, pos, wfn(pos), color))
            rings.append(ring)
        for r0, r1 in zip(rings, rings[1:]):
            self.mb._bridge(r0, r1, 4)
        if closed:
            self.mb._bridge(rings[-1], rings[0], 4)
        else:
            self.mb.bm.faces.new(rings[0][::-1])
            self.mb.bm.faces.new(rings[-1])

    def box(self, centre, size, color, bone, taper=0.0, yaw=0.0):
        n0 = len(self.mb.bm.verts)
        self.mb.box(centre, size, color, taper, yaw)
        self.mb.bm.verts.ensure_lookup_table()
        for v in list(self.mb.bm.verts)[n0:]:
            v[self.mb.deform][self.mb._group(bone)] = 1.0

    def blob(self, centre, radii, color, bone, n=10, rings=5):
        self.mb.ellipsoid(centre, radii, n, rings, [(0, bone)], color)

    def cone(self, base, tip, r, color, bone, n=6, r_tip=0.0):
        self.mb.tube(base, tip, [(0, r, r), (1, r_tip, r_tip)], n, [(0, bone)], color)

    def rod(self, p0, p1, r0, r1, color, bone, n=8):
        self.mb.tube(p0, p1, [(0, r0, r0), (1, r1, r1)], n, [(0, bone)], color)


def grip():
    wr, tip = h.hand_p(-1)
    return (wr[0] + tip[0]) / 2, (wr[2] + tip[2]) / 2


def drop_front_faces(mb, test):
    """Remove outfit faces whose centre satisfies test((x, y, z)); used for the hood opening."""
    bm = mb.bm
    gone = [f for f in bm.faces if test(f.calc_center_median())]
    bmesh.ops.delete(bm, geom=gone, context="FACES")


def _weights_matrix(obj):
    names = [g.name for g in obj.vertex_groups]
    W = np.zeros((len(obj.data.vertices), len(names)))
    for v in obj.data.vertices:
        for g in v.groups:
            W[v.index, g.group] = g.weight
    return names, W


def _seg_offset(co, a, b):
    ab = b - a
    t = np.clip(((co - a) @ ab) / (ab @ ab), 0, 1)
    return co - (a + t[:, None] * ab)


def warp(obj, p):
    """Proportion warp of the finished mesh (rest pose): the rig is untouched. All factors are optional."""
    me = obj.data
    co = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    names, W = _weights_matrix(obj)
    wsum = lambda *ns: sum(W[:, names.index(n)] for n in ns if n in names) if any(n in names for n in ns) else np.zeros(len(co))
    sm = lambda x, a, b_: np.clip((x - a) / (b_ - a), 0, 1) ** 2 * (3 - 2 * np.clip((x - a) / (b_ - a), 0, 1))
    hs = p.get("head", 1.0)
    if hs != 1.0:
        wh = np.clip(wsum("Head") + 0.5 * wsum("Neck"), 0, 1)
        ctr = np.array([0.0, 0.01, 1.66])
        co += (co - ctr) * ((hs - 1.0) * wh)[:, None] * np.array(p.get("head_xyz", (1.0, 1.0, 1.0)))
    wt = np.clip(wsum("Hips", "Spine", "Chest", "UpperChest"), 0, 1)
    tx = p.get("torso_x", 1.0)
    if tx != 1.0:
        co[:, 0] *= 1.0 + (tx - 1.0) * wt
        co[:, 1] *= 1.0 + (p.get("torso_y", tx) - 1.0) * wt
    belly = p.get("belly", 0.0)
    if belly:
        g = np.exp(-(((co[:, 2] - 1.05) / 0.15) ** 2)) * wt
        co[:, 1] -= belly * g * (co[:, 1] < 0.05)
        co[:, 0] *= 1.0 + 0.5 * belly * g
    for side, s in (("Left", 1), ("Right", -1)):
        for k, pts, groups in (("arm_r", [np.array(v) for v in h._arm_pts(s)[:3]], (f"{side}UpperArm", f"{side}LowerArm")),
                               ("leg_r", [np.array(v) for v in hb.leg_pts(s)], (f"{side}UpperLeg", f"{side}LowerLeg"))):
            f = p.get(k, 1.0)
            if f == 1.0:
                continue
            wa = np.clip(wsum(*groups), 0, 1)
            if k == "arm_r":
                wa = wa * (1 - sm(np.abs(co[:, 0]), 0.2, 0.0) * 0)
            off = np.where((np.linalg.norm(_seg_offset(co, pts[0], pts[1]), axis=1)
                            < np.linalg.norm(_seg_offset(co, pts[1], pts[2]), axis=1))[:, None],
                           _seg_offset(co, pts[0], pts[1]), _seg_offset(co, pts[1], pts[2]))
            co += off * ((f - 1.0) * wa)[:, None]
    part = np.zeros(len(co), int)
    pa = me.attributes["hero_part"].data
    for poly in me.polygons:
        part[list(poly.vertices)] = pa[poly.index].value
    al = p.get("arm_len", 1.0)
    for side, s in (("Left", 1), ("Right", -1)):
        sh = np.array(h._arm_pts(s)[0])
        if al != 1.0:
            wa = np.clip(wsum(f"{side}UpperArm", f"{side}LowerArm", f"{side}Hand"), 0, 1)
            co += (co - sh) * ((al - 1.0) * wa)[:, None]
        hsx = p.get("hand_s", 1.0)
        if hsx != 1.0:
            m = (part == hh.PART_HAND) & (s * co[:, 0] > 0)
            wr = np.array(h.hand_p(s)[0])
            co[m] = wr + (co[m] - wr) * hsx
        bow = p.get("bow", 0.0)
        if bow:
            wl = np.clip(wsum(f"{side}UpperLeg", f"{side}LowerLeg"), 0, 1)
            t = np.clip((co[:, 2] - 0.1) / 0.83, 0, 1)
            co[:, 0] += s * bow * np.sin(t * math.pi) * wl * (s * co[:, 0] > 0)
        fs = p.get("foot_s", 1.0)
        if fs != 1.0:
            m = (part == hh.PART_BOOT) & (s * co[:, 0] > 0)
            ank = np.array([s * h.LEG_XA, h.FOOT_DY, 0.0])
            co[m, 0] = ank[0] + (co[m, 0] - ank[0]) * (1 + (fs - 1) * 0.6)
            yy = co[m, 1] - ank[1]
            co[m, 1] = ank[1] + yy * np.where(yy < 0, fs, 1.0)
            co[m, 2] *= 1 + (fs - 1) * 0.4 * (co[m, 2] < 0.1)
    hump = p.get("hump", 0.0)
    if hump:
        co[:, 1] += hump * np.exp(-(((co[:, 2] - 1.36) / 0.12) ** 2)) * np.clip(co[:, 1] / 0.1 + 0.3, 0, 1) * (np.abs(co[:, 0]) < 0.3)
    hunch, sink = p.get("hunch", 0.0), p.get("sink", 0.0)
    if hunch:
        co[:, 1] -= hunch * sm(co[:, 2], 0.95, 1.65) ** 1.4
    if sink:
        co[:, 2] -= sink * sm(co[:, 2], 1.3, 1.62)
    ls = p.get("leg_short", 0.0)
    if ls:
        co[:, 2] -= ls * sm(co[:, 2], 0.1, 0.93)
    shift = p.get("head_shift")
    if shift:
        wh = np.clip(wsum("Head"), 0, 1)
        co += np.outer(wh, shift)
    me.vertices.foreach_set("co", co.ravel())
    me.update()


def iris_color(px, P, part, color):
    sel = np.nonzero(part == hh.PART_EYE)[0]
    q = P[sel]
    s = np.where(q[:, 0] > 0, 1.0, -1.0)
    d = q - np.stack([s * hh.EYE_X, np.full_like(s, hh.EYE_Y), np.full_like(s, hh.EYE_Z)], 1)
    r = np.linalg.norm(d, axis=1)
    th = np.arccos(np.clip(-d[:, 1] / r, -1, 1))
    k = ((th < 0.53) & (th > 0.2)).astype(float)[:, None] * 0.9
    px[sel, :3] = px[sel, :3] * (1 - k) + srgb(np.array(c.rgba(color)[:3])) * k


def skin_vary(px, P, part, v):
    """Goblin skin: low-frequency olive/green variation, darker hands and ear rims, warts."""
    L = lambda hx: srgb(np.array(c.rgba(hx)[:3]))
    for pid in (hh.PART_HEAD, hh.PART_HAND):
        sel = np.nonzero(part == pid)[0]
        q = P[sel]
        n = (np.sin(q @ np.array([37.0, 29.0, 41.0])) + np.sin(q @ np.array([-23.0, 47.0, 19.0]) + 1.7)) / 2
        k = (np.clip(n * 0.5 + 0.5, 0, 1) * v.get("olive_k", 0.5))[:, None]
        a = px[sel, :3]
        a[:] = a * (1 - k) + L(v["olive"]) * k
        dark = np.zeros(len(sel))
        if pid == hh.PART_HAND:
            dark = np.full(len(sel), v.get("hand_dark", 0.4))
        else:
            dark = v.get("ear_dark", 0.35) * hb._sstep(np.abs(q[:, 0]), 0.085, 0.12)
        kd = dark[:, None]
        a[:] = a * (1 - kd) + L(v["dark"]) * kd
        cell = np.floor(q * 55.0)
        rnd = np.modf(np.abs(np.sin(cell @ np.array([12.9898, 78.233, 37.719])) * 43758.5453))[0]
        cen = (cell + 0.5) / 55.0
        spot = (rnd > 1.0 - v.get("warts", 0.02)) * (1 - hb._sstep(np.linalg.norm(q - cen, axis=1), 0.003, 0.0075))
        if pid == hh.PART_HEAD:
            spot = spot * (q[:, 1] < 0.03) * (q[:, 2] < 1.76) * (q[:, 2] > 1.6)
        kw = (spot * 0.8)[:, None]
        a[:] = a * (1 - kw) + L(v["wart"]) * kw
        px[sel, :3] = a


def face_marks(px, P, part, marks):
    """Painted lines / spots on the head albedo: dict(kind line|dot, a/b or at, w, color, k)."""
    sel = part == hh.PART_HEAD
    q = P[sel]
    a = px[sel, :3]
    for m in marks:
        col = srgb(np.array(c.rgba(m["color"])[:3]))
        if m["kind"] == "line":
            a0, b0 = np.array(m["a"]), np.array(m["b"])
            ab = b0 - a0
            t = np.clip(((q - a0) @ ab) / (ab @ ab), 0, 1)
            dist = np.linalg.norm(q - (a0 + t[:, None] * ab), axis=1)
            w = (1 - hb._sstep(dist, m["w"] * 0.5, m["w"])) * (q[:, 1] < 0.0)
        else:
            dist = np.linalg.norm(q - np.array(m["at"]), axis=1)
            w = (1 - hb._sstep(dist, m["w"] * 0.6, m["w"])) * (q[:, 1] < 0.0) * np.sign(q[:, 0] * np.sign(m["at"][0] or 1) + 1e-9).clip(0, 1)
        k = (np.clip(w, 0, 1) * m.get("k", 0.9))[:, None]
        a[:] = a * (1 - k) + col * k
    px[sel, :3] = a


def build(spec):
    """Build one creature GLB at the --out path from its recipe dict (see hae/creatures_outfits.py)."""
    hp.SKIN = spec["skin"]
    cols = {"skin": hp.SKIN, "tunic": "#6B5A3E", "cuff": "#3A2E24", "belt": "#2E2118", "pants": "#3A3630", "boot": "#2E2118",
            "boot_top": "#3A2A1E", "pouch": "#4A3624"}
    cols.update(spec.get("cols", {}))
    threads = {"tunic": spec.get("thread", "#B9A77E"), "leather": "#9C855C"}
    hboot.BOOT_COLOR = cols["boot"]
    hboot.COL.update(spec.get("boot_cols", {}))
    buckle = spec.get("buckle", "#8A8F99")
    hair_col = spec.get("hair_color", "#3A2616")
    use_hair = spec.get("hair", False)
    variant = HeadVariant(**spec["head"]) if spec.get("head") else None

    c.reset_scene()
    scene = bpy.context.scene
    scene.frame_start = 0
    rig = h.make_rig()
    body, field = hb.build_body(rig, cols, spec.get("body_faces", 2200))
    head, head_field = hh.build_head(rig, hp.SKIN, hair_col, lip=spec.get("lip", "#A35E50"),
                                     target_tris=spec.get("head_tris", 2300), variant=variant)
    eyes = hh.build_eyes(spec.get("eye_vertex", "#6B4E2A"))
    parts_list = [head, eyes]
    hair = hair_field = locks = None
    if use_hair:
        hair, hair_field, locks = hhair.build_hair(head_field, hair_col, spec.get("hair_tris", 1700))
        hb.drop_faces(head, lambda cen: (hair_field.sample(cen) < -0.0025) & (hhair.hairline_margin(cen) > -2.0))
        parts_list.append(hair)
    hands = [hhand.build_hand(rig, side, s, spec.get("hand_tris", 520)) for side, s in (("Left", 1), ("Right", -1))]

    def under_hand(cen):
        hidden = np.zeros(len(cen), bool)
        for s in (1, -1):
            t, dist = hb.arm_t(cen, s)
            hidden |= (s * cen[:, 0] > 0.3) & (t > hhand.cuff_cut(s)) & (dist < 0.06)
        return hidden
    hb.drop_faces(body, under_hand)
    boots = [hboot.build_boot(rig, side, s, field, spec.get("boot_tris", 240)) for side, s in (("Left", 1), ("Right", -1))]
    hboot.cut_body(body)

    mb = c.MeshBuilder()
    hcloth.build_buckle(mb, field.width_at(1.04, axis=1)[0], buckle)
    ctx = Ctx(mb, field, head_field)
    spec["outfit"](ctx)
    parts = mb.to_object("Parts")
    print("[hae] part_tris " + " ".join(f"{o.name}={sum(len(p.vertices) - 2 for p in o.data.polygons)}"
                                         for o in (body, head, eyes, *([hair] if hair else []), *hands, *boots, parts)))
    bpy.ops.object.select_all(action="DESELECT")
    for o in (parts, *parts_list, *hands, *boots, body):
        o.select_set(True)
    bpy.context.view_layer.objects.active = body
    bpy.ops.object.join()
    body.name = body.data.name = "Body"
    body.data.materials.append(c.painted_vertex_material(f"mat_{spec['id']}"))
    c.finalize(body)
    hh.smooth_organic(body)
    c.smart_uv(body)
    hh.boost_texels(body)
    c.bake_albedo(body, TEX, ao=0.55, wear=spec.get("wear", "body"), island=0.15, pbr="full")
    P, flat, part = hpaint.texel_maps(body, TEX)
    ao = hpaint.read_image("Body_orm")[:, 0]
    labels = np.full(len(part), "", dtype=object)
    labels[part == 0] = hcloth._label(flat[part == 0], cols)

    def albedo(px):
        hh.base_skin(px, P, flat, ao, part)
        hh.paint_face(px, P, part, hair_col if use_hair else "#2A2018")
        if use_hair:
            hhair.paint_roots(px, P, part, hair_field, hair_col)
        hh.paint_eyes(px, P, part)
        if spec.get("iris"):
            iris_color(px, P, part, spec["iris"])
        if use_hair:
            hhair.paint_hair(px, P, flat, ao, part, locks)
        hhand.paint_hands(px, P, flat, ao, part)
        hboot.paint_boots(px, P, flat, ao, part)
        hcloth.paint_cloth(px, P, flat, part, {k: cols[k] for k in ("skin", "tunic", "cuff", "belt", "pants", "boot", "boot_top", "pouch")}, threads)
        hpaint.unify(px, P, ao, part, labels)
        if spec.get("skin_vary"):
            skin_vary(px, P, part, spec["skin_vary"])
        if spec.get("marks"):
            face_marks(px, P, part, spec["marks"])

    hpaint.edit_image("Body_albedo", albedo, part)
    hpaint.edit_image("Body_orm", lambda px: hh.paint_orm(px, part), part)
    hpaint.edit_image("Body_normal", lambda px: hh.paint_normal(px, part), part)
    body.data.color_attributes.remove(body.data.color_attributes["Col"])
    if spec.get("warp"):
        warp(body, spec["warp"])
    c.bind_mesh(body, rig)
    bpy.context.view_layer.objects.active = rig
    h.animate(rig)
    from hae import npc
    npc._talk(rig, False)
    if spec.get("height"):
        skin_part = body.data.attributes["hero_part"].data
        top = max(body.data.vertices[i].co.z for poly in body.data.polygons if skin_part[poly.index].value == hh.PART_HEAD
                  for i in poly.vertices)
        k = spec["height"] / top
        root = bpy.data.objects.new("Root", None)
        scene.collection.objects.link(root)
        root.scale = (k, k, k)
        rig.parent = root
        print(f"[hae] height_scale={k:.3f}")
    scene.frame_set(0)
    print(f"[hae] tris={c.tri_count()}")
    c.export_glb(c.parse_out(), "NLA_TRACKS")
