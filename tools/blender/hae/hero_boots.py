"""Hero-only boots for characters/humanoid_base.py: a sculpted leather boot per foot (SDF on a 1.3 mm grid, decimated
to a few hundred triangles). Flat sole with a welt ledge, flared heel block, rounded toe box, instep with two straps
and an ankle collar that runs up inside the sculpted boot shaft of the body leg (no gap, same leather colour).

Foot frame: toes point to -Y, sole bottom at z = 0, ankle bone at (s*LEG_XA, FOOT_DY, LEG_ANKLE) as in the rig.
Sole / heel / stitching / toe wear are painted per texel (paint_boots) from the flat leather colour.
"""
import math

import bmesh
import numpy as np

from hae import common as c
from hae import hero_body as hb
from hae import hero_head as hh
from hae import humanoid as h
from hae.hero_paint import srgb

PART_BOOT = hh.PART_BOOT
VOX = 0.0013
BOOT_COLOR = "#6B4426"
HEEL_BACK, TOE_TIP = 0.057, -0.236
SOLE_TOP, HEEL_TOP = 0.021, 0.036
STRAPS = (-0.082, -0.124)  # y of the two instep straps


def _pt(x0, y, z):
    return np.array([x0, y, z])


def leg_axis(s):
    return hb._n(np.array([s * h.leg_x(0.50), -0.004, 0.50]) - _pt(s * h.LEG_XA, h.FOOT_DY, h.LEG_ANKLE))


def add_cuff(obj, s, z0=0.165, seg=14):
    """Ankle cuff band as a lathed ring (clean rim; the sculpted shaft rises out of its flat top)."""
    ank = _pt(s * h.LEG_XA, h.FOOT_DY, h.LEG_ANKLE)
    a = leg_axis(s)
    cen = ank + a * (z0 - ank[2]) / a[2]
    b = hb._n(np.cross(a, (0, 1, 0)))
    cc = np.cross(a, b)
    prof = [(0.044, 0.0), (0.0535, 0.0), (0.0555, 0.003), (0.0555, 0.024), (0.0535, 0.027), (0.044, 0.027)]
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    rings = []
    for r, hh_ in prof:
        rings.append([bm.verts.new(cen + a * hh_ + r * (math.cos(2 * math.pi * k / seg) * b + math.sin(2 * math.pi * k / seg) * cc))
                      for k in range(seg)])
    for i in range(len(prof) - 1):
        for k in range(seg):
            q = (rings[i][k], rings[i][(k + 1) % seg], rings[i + 1][(k + 1) % seg], rings[i + 1][k])
            bm.faces.new(q)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bm.to_mesh(obj.data)
    bm.free()


def sculpt(s):
    x0 = s * h.LEG_XA
    ank = _pt(x0, h.FOOT_DY, h.LEG_ANKLE)
    up = leg_axis(s)
    lo = np.array([x0 - 0.075, TOE_TIP - 0.03, -0.004])
    hi = np.array([x0 + 0.075, HEEL_BACK + 0.03, 0.215])
    F = hb.Field(VOX, lo, hi)
    P = lambda y, z: _pt(x0, y, z)

    # Upper: heel counter, arch/ball body, instep rise and toe box, blended softly; cut flat at the sole top.
    upper = hb.Field(VOX, lo, hi)
    upper.add(hb.rcone(P(0.014, 0.02), P(0.0, 0.14), 0.0405, 0.044), 0.012)
    upper.add(hb.rcone(P(-0.04, 0.05), P(-0.16, 0.036), 0.043, 0.0455), 0.014)
    upper.add(hb.rcone(P(-0.035, 0.078), P(-0.105, 0.064), 0.039, 0.0415), 0.014)
    upper.add(hb.ellipsoid(P(-0.19, 0.036), (0.0475, 0.047, 0.034)), 0.012)
    at = lambda z: ank + up * (z - ank[2]) / up[2]
    upper.add(hb.rcone(ank + up * 0.01, at(0.17), 0.052, 0.052), 0.012)
    upper.clip(lambda p: SOLE_TOP - 0.012 - p[..., 2], lo, hi)
    upper.clip(lambda p: p[..., 2] - 0.176, lo, hi)

    # Sole slab with a pointed-oval footprint, bevelled by a smooth intersection.
    plan, plo, phi = hb.rcone(P(0.012, 0.0105), P(-0.183, 0.0105), 0.0435, 0.0525)
    zc = hz = SOLE_TOP / 2
    sole = hb.Field(VOX, lo, hi)
    sole.add((lambda p: -hb.smin(-plan(p), hz - np.abs(p[..., 2] - zc), 0.004), plo, phi), 0.0005)
    heel_f, hlo, hhi = hb.ellipsoid(P(0.012, 0.016), (0.0455, 0.0455, 0.022))
    heel = hb.Field(VOX, lo, hi)
    heel.add((lambda p: np.maximum(heel_f(p), -p[..., 2]), hlo, hhi), 0.0005)

    F.d = hb.smin(upper.d, sole.d, 0.004)
    F.d = hb.smin(F.d, heel.d, 0.006)
    F.clip(lambda p: -p[..., 2], lo, hi)
    F.blur(1)
    return F


def build_boot(rig, side, s, body_field, target_tris=270):
    S = hb._sstep
    detail = lambda q: np.maximum(0.9 * S(q[:, 2], 0.15, 0.17) * (1 - S(q[:, 2], 0.2, 0.22)), 0.5 * (1 - S(q[:, 2], 0.03, 0.05)))
    F = sculpt(s)
    drop = lambda cen: (body_field.sample(cen) < -0.004) & (cen[:, 2] > 0.215)
    obj = hb.field_to_mesh(F, f"Hero{side}Boot", target_tris, mode="tri", symmetric=False, drop=drop, detail=detail)
    hh.refine_long_edges(obj, F, max_len=0.045, passes=1)
    add_cuff(obj, s)
    me = obj.data
    attr = me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER")
    attr.data.foreach_set("color", list(c.rgba(BOOT_COLOR)) * len(me.loops))
    g = {n: obj.vertex_groups.new(name=f"{side}{n}") for n in ("Foot", "Toes", "LowerLeg")}
    for v in me.vertices:
        x, y, z = v.co
        ll = float(hb._sstep(z, 0.105, 0.2))
        toes = float(hb._sstep(y, h.FOOT_DY - 0.125, h.FOOT_DY - 0.17)) * (1 - ll)
        foot = 1 - ll - toes
        for k, w in (("LowerLeg", ll), ("Toes", toes), ("Foot", foot)):
            if w > 1e-4:
                g[k].add([v.index], w, "REPLACE")
    hh._tag(obj, PART_BOOT)
    return obj


COL = {"sole": "#2A1C14", "heel": "#3A261A", "strap": "#8A5E38", "cap": "#7C5230", "brass": "#C9A24A", "thread": "#D9C59C"}


def paint_boots(px, P, flat, ao, part):
    sel = np.nonzero(part == PART_BOOT)[0]
    if not len(sel):
        return
    p = P[sel]
    sg = np.where(p[:, 0] > 0, 1.0, -1.0)
    lx, y, z = (p[:, 0] - sg * h.LEG_XA) * sg, p[:, 1], p[:, 2]  # lx > 0: towards the inside... outer is lx > 0
    L = lambda hx: srgb(np.array(c.rgba(hx)[:3]))
    S = hb._sstep
    n = (np.sin(p @ np.array([310.0, 170.0, 230.0])) + np.sin(p @ np.array([-190.0, 260.0, 140.0]))
         + 0.5 * np.sin(p @ np.array([720.0, -540.0, 610.0]))) / 2.5
    aoe = np.where(z < 0.03, 0.85, 0.55 + 0.45 * ao[sel])
    a = srgb(flat[sel] * (0.6 + 0.4 * aoe)[:, None] * (1.0 + 0.07 * n)[:, None])

    def lay(color, w, k=1.0):
        w = np.clip(w, 0, 1)[:, None] * k
        a[:] = a * (1 - w) + np.asarray(color) * w

    # Toe cap: lighter leather behind a curved seam, scuffed at the tip.
    seam_y = -0.168 - 14.0 * lx * lx
    cap = 1 - S(y, seam_y - 0.0008, seam_y + 0.0008)
    lay(L(COL["cap"]), cap * S(z, 0.02, 0.026), 0.55)
    scuff = np.clip(n * 1.4 + 0.2, 0, 1) * S(y, -0.19, -0.23) * (1 - S(z, 0.05, 0.075))
    lay(L("#A67848"), scuff, 0.5)
    # Straps with edge shadow and a brass buckle on the outer side.
    for sy in STRAPS:
        dy = np.abs(y - sy)
        zt = S(z, 0.032, 0.044)
        lay(L(COL["strap"]), (1 - S(dy, 0.0058, 0.0104)) * zt, 0.85)
        lay(L("#2C1A0E"), (1 - S(np.abs(dy - 0.0092), 0.0006, 0.0032)) * zt, 0.3)
    # Buckle on the outer side of the front strap: brass frame, dark opening, prong bar.
    side = S(lx, 0.03, 0.037)
    qy, qz = np.abs(y - STRAPS[0]) - 0.0058, np.abs(z - 0.055) - 0.0105
    sd = np.hypot(np.maximum(qy, 0), np.maximum(qz, 0)) + np.minimum(np.maximum(qy, qz), 0)
    lay(L("#1A0F08"), (1 - S(sd, -0.0022, -0.0012)) * side, 0.95)
    lay(L(COL["brass"]), (1 - S(sd, -0.0004, 0.0004)) * S(sd, -0.0026, -0.0016) * side, 0.95)
    lay(L(COL["brass"]), (1 - S(np.abs(z - 0.055), 0.0004, 0.0012)) * (1 - S(np.abs(y - STRAPS[0] - 0.0012), 0.0046, 0.0052)) * side, 0.95)
    # Ankle cuff: the collar's rim shows as a stitched band where the boot meets the sculpted shaft.
    lay(L("#2C1A0E"), (1 - S(np.abs(z - 0.166), 0.0006, 0.0022)) * (z < 0.2), 0.55)
    cd = np.modf(np.arctan2(lx, y + 0.02) / 0.07)[0] < 0.6
    lay(L(COL["thread"]) * 0.8, (1 - S(np.abs(z - 0.181), 0.0003, 0.0009)) * cd * (z < 0.2), 0.7)
    # Sole, heel block and welt groove.
    sole = 1 - S(z, SOLE_TOP - 0.0015, SOLE_TOP)
    heel = (1 - S(z, HEEL_TOP - 0.002, HEEL_TOP)) * S(y, -0.025, -0.015)
    lay(L(COL["heel"]), heel)
    lay(L(COL["sole"]), sole)
    lay(L("#150D08"), (1 - S(np.abs(z - 0.0225), 0.0004, 0.0013)), 0.7)
    # Welt stitching around the upper and a vertical heel-counter seam.
    th = np.arctan2(lx, y + 0.09)
    dash = np.modf(np.abs(th) / 0.045)[0] < 0.6
    st = (1 - S(np.abs(z - 0.0275), 0.0003, 0.0009)) * dash * (z > 0.02)
    lay(L(COL["thread"]) * 0.8, st, 0.7)
    hd = np.modf(np.abs(z) / 0.007)[0] < 0.6
    seam = (1 - S(np.abs(lx), 0.0006, 0.0014)) * (y > 0.03) * hd * (z > 0.03) * (z < 0.13)
    lay(L(COL["thread"]) * 0.8, seam, 0.6)
    lay(L("#1B120B"), (1 - S(np.abs(lx), 0.0, 0.0012)) * (y > 0.03) * (z > 0.03) * (z < 0.13), 0.35)
    # Dirt creeping up from the sole.
    lay(L("#2B1C12"), (1 - S(z, 0.02, 0.06)) * (0.6 + 0.4 * n), 0.25)
    px[sel, :3] = a


def cut_body(obj, z=0.18):
    """Cut the body legs along a clean horizontal ring under the cuff band; everything below is inside the boots."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    geom = list(bm.verts) + list(bm.edges) + list(bm.faces)
    bmesh.ops.bisect_plane(bm, geom=geom, plane_co=(0, 0, z), plane_no=(0, 0, 1), clear_inner=True, clear_outer=False)
    bm.to_mesh(obj.data)
    bm.free()
