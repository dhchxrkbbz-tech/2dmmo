"""Hero-only hair for characters/humanoid_base.py: wavy, medium-length, swept back, dark warm brown.

The hair is an SDF on the head's grid: a cap that tapers to nothing at the hairline plus flattened, tapering,
waving locks laid along great-circle paths over the scalp (front locks lifted for volume, back locks reaching the
collar, one loose strand over the right temple). Only the outer shell is meshed; strands, lock edges and sheen
are painted per texel along each lock (paint_hair).
"""
import math

import bmesh
import bpy
import numpy as np

from hae import common as c
from hae import hero_body as hb
from hae import hero_head as hh
from hae.hero_paint import srgb

PART_HAIR = hh.PART_HAIR
C0 = np.array([0.0, 0.012, 1.735])
CAP = 0.006
# Hairline as elevation (deg) over azimuth (deg; 0 = front, +90 = character's left): temples, sideburns, nape.
HAIRLINE = [(-180, -50), (-150, -40), (-120, -12), (-97, 12), (-82, -25), (-76, -4), (-56, 20), (-30, 37), (0, 32),
            (30, 37), (56, 20), (76, -4), (82, -25), (97, 12), (120, -12), (150, -40), (180, -50)]
HL_TH, HL_PH = (np.array(v, float) for v in zip(*HAIRLINE))


def sdir(th, ph):
    t, p = math.radians(th), math.radians(ph)
    return np.array([math.sin(t) * math.cos(p), -math.cos(t) * math.cos(p), math.sin(p)])


# (start, via, end) as (azimuth, elevation); lift = extra height at the root; w/t = half width/thickness (m);
# amp/freq/phase = lateral wave.
LOCKS = [
    # Front: lifted at the hairline, swept back over the crown.
    dict(path=((-26, 38), (-40, 72), (-150, -8)), lift=0.016, w=0.016, t=0.0075, amp=0.006, freq=1.3, phase=0.0),
    dict(path=((-11, 37), (-15, 76), (-172, 2)), lift=0.02, w=0.017, t=0.008, amp=0.007, freq=1.1, phase=1.7),
    dict(path=((4, 36), (8, 78), (176, 4)), lift=0.021, w=0.017, t=0.008, amp=0.0065, freq=1.2, phase=3.1),
    dict(path=((18, 37), (28, 75), (150, -2)), lift=0.018, w=0.016, t=0.0078, amp=0.006, freq=1.25, phase=4.4),
    dict(path=((33, 39), (50, 66), (128, -10)), lift=0.013, w=0.015, t=0.007, amp=0.005, freq=1.4, phase=0.9),
    # Sides: from the temples back over the top of the ears.
    dict(path=((45, 27), (95, 30), (122, -26)), lift=0.008, w=0.015, t=0.0068, amp=0.005, freq=1.5, phase=2.2),
    dict(path=((62, 15), (105, 12), (140, -36)), lift=0.006, w=0.014, t=0.0065, amp=0.0045, freq=1.6, phase=5.0),
    dict(path=((88, 11), (118, -5), (152, -45)), lift=0.004, w=0.013, t=0.006, amp=0.004, freq=1.7, phase=0.4),
    dict(path=((-44, 28), (-92, 32), (-120, -24)), lift=0.009, w=0.015, t=0.0068, amp=0.0055, freq=1.45, phase=3.6),
    dict(path=((-63, 16), (-104, 14), (-138, -34)), lift=0.006, w=0.014, t=0.0065, amp=0.0045, freq=1.55, phase=1.1),
    dict(path=((-89, 10), (-117, -4), (-150, -44)), lift=0.004, w=0.013, t=0.006, amp=0.004, freq=1.65, phase=4.0),
    # Back: from the crown down to the collar.
    dict(path=((160, 80), (160, 22), (157, -58)), lift=0.008, w=0.018, t=0.0085, amp=0.007, freq=1.2, phase=2.6),
    dict(path=((180, 84), (183, 16), (186, -61)), lift=0.008, w=0.019, t=0.0088, amp=0.0075, freq=1.15, phase=5.5),
    dict(path=((-160, 80), (-162, 21), (-160, -58)), lift=0.008, w=0.018, t=0.0085, amp=0.007, freq=1.25, phase=0.2),
    dict(path=((135, 70), (130, 10), (127, -48)), lift=0.006, w=0.016, t=0.0075, amp=0.006, freq=1.35, phase=3.9),
    dict(path=((-135, 70), (-130, 10), (-127, -48)), lift=0.006, w=0.016, t=0.0075, amp=0.006, freq=1.3, phase=1.4),
    # Loose strand falling over the right temple.
    dict(path=((-12, 56), (-28, 48), (-44, 27)), lift=0.012, w=0.011, t=0.0055, amp=0.004, freq=1.0, phase=0.6),
]
NSEG = 18
LOCK_W = 1.45  # widths above are the lock spacing; locks overlap so the hair reads as one mass with grooves
SCALP_GAP = 0.0025  # hair shell closer than this to the scalp is a sliver at the hairline: dropped


def _scalp(F, d):
    """First point outside the head field along direction d from C0."""
    rs = np.arange(0.04, 0.16, F.vox)
    pts = C0 + rs[:, None] * d
    vals = F.sample(pts)
    i = int(np.argmax(vals > 0))
    return pts[i]


def hairline_margin(p):
    """Degrees above (+) or below (-) the hairline for points p."""
    rel = p - C0
    th = np.degrees(np.arctan2(rel[..., 0], -rel[..., 1]))
    ph = np.degrees(np.arctan2(rel[..., 2], np.hypot(rel[..., 0], rel[..., 1])))
    return ph - np.interp(th, HL_TH, HL_PH)


def _cap_ramp(p):
    return hb._sstep(hairline_margin(p), 0.0, 5.0)


def _add_lock(F, lk):
    """One lock in its own scratch field (segments blend softly), merged into F with a tight crease blend."""
    L = hb.Field(F.vox, F.lo, F.lo + (F.n - 1) * F.vox)
    L.n, L.d = F.n.copy(), np.ones(F.n, np.float32)
    pts, nrm = lk["pts"], lk["nrm"]
    lo, hi = np.full(3, np.inf), np.full(3, -np.inf)
    for i in range(NSEG):
        a, b = pts[i], pts[i + 1]
        rot = hb.frame(b - a, (nrm[i] + nrm[i + 1]) / 2)
        r = ((lk["w"][i] + lk["w"][i + 1]) / 2, (lk["t"][i] + lk["t"][i + 1]) / 2, np.linalg.norm(b - a))
        prim = hb.ellipsoid((a + b) / 2, r, rot)
        L.add(prim, 0.006)
        lo, hi = np.minimum(lo, prim[1]), np.maximum(hi, prim[2])
    sl, _ = F._region(lo - 0.01, hi + 0.01)
    F.d[sl] = hb.smin(F.d[sl], L.d[sl], 0.0035)


def lock_paths(F):
    """Centre line, normal, half width and half thickness per lock (NSEG+1 samples each)."""
    out = []
    for lk in LOCKS:
        a, v, b = (sdir(*q) for q in lk["path"])
        pts, nrm = [], []
        for i in range(NSEG + 1):
            t = i / NSEG
            d = (1 - t) ** 2 * a + 2 * (1 - t) * t * v + t * t * b
            d /= np.linalg.norm(d)
            base = _scalp(F, d)
            ramp = float(_cap_ramp(base[None])[0])
            # Roots grow out of the scalp, rise to full volume a quarter of the way back, then settle.
            rise = (t / 0.25) * math.exp(1 - t / 0.25)
            pts.append(base + d * (CAP * ramp + lk["t"] * (0.25 + 0.45 * min(t / 0.12, 1)) + lk["lift"] * rise))
            nrm.append(d)
        pts, nrm = np.array(pts), np.array(nrm)
        tang = np.gradient(pts, axis=0)
        tang /= np.linalg.norm(tang, axis=1, keepdims=True)
        side = np.cross(nrm, tang)
        side /= np.linalg.norm(side, axis=1, keepdims=True)
        ts = np.linspace(0, 1, NSEG + 1)
        pts = pts + side * (lk["amp"] * np.sin(2 * math.pi * lk["freq"] * ts + lk["phase"]))[:, None]
        root = 0.55 + 0.45 * hb._sstep(ts, 0.0, 0.18)
        w = lk["w"] * LOCK_W * (1 - 0.65 * ts ** 2) * root
        th = lk["t"] * (1 - 0.5 * ts ** 2) * root
        out.append(dict(pts=pts, nrm=nrm, w=w, t=th, ts=ts, phase=lk["phase"]))
    return out


def sculpt(head):
    F = hb.Field(head.vox, head.lo, head.lo + (head.n - 1) * head.vox)
    F.n, F.d = head.n.copy(), head.d.copy()
    # Cap: the head inflated by CAP inside the hairline, tapering to the bare scalp at the hairline.
    nz = F.n[2]
    zs = F.lo[2] + np.arange(nz) * F.vox
    xs = F.lo[0] + np.arange(F.n[0]) * F.vox
    ys = F.lo[1] + np.arange(F.n[1]) * F.vox
    X, Y = np.meshgrid(xs, ys, indexing="ij")
    for k in range(nz):
        if zs[k] < 1.6:
            continue
        p = np.stack([X, Y, np.full_like(X, zs[k])], -1)
        F.d[:, :, k] -= (CAP * _cap_ramp(p)).astype(np.float32)
    paths = lock_paths(head)
    for lk in paths:
        _add_lock(F, lk)
    return F, paths


def smooth_boundary(obj, passes=2, k=0.5):
    """Pull the open edge of the hair (hairline, drop cut) along itself: the staircase of dropped triangles becomes a line."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    for _ in range(passes):
        new = {}
        for v in bm.verts:
            nb = [e.other_vert(v) for e in v.link_edges if e.is_boundary]
            if v.is_boundary and len(nb) == 2:
                new[v] = v.co + k * ((nb[0].co + nb[1].co) / 2 - v.co)
        for v, co in new.items():
            v.co = co
    bm.to_mesh(obj.data)
    bm.free()


def build_hair(head_field, color, target_tris=1900):
    F, paths = sculpt(head_field)
    covered = lambda cen: head_field.sample(cen) < SCALP_GAP
    obj = hb.field_to_mesh(F, "HeroHair", target_tris, mode="tri", symmetric=False, drop=covered)
    smooth_boundary(obj)
    me = obj.data
    col = c.rgba(color)
    attr = me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER")
    attr.data.foreach_set("color", list(col) * len(me.loops))
    obj.vertex_groups.new(name="Head").add(list(range(len(me.vertices))), 1.0, "REPLACE")
    hh._tag(obj, PART_HAIR)
    return obj, F, paths


def _segments(paths):
    A, B, N, W, T, PH = [], [], [], [], [], []
    for li, lk in enumerate(paths):
        for i in range(NSEG):
            A.append(lk["pts"][i])
            B.append(lk["pts"][i + 1])
            N.append(lk["nrm"][i])
            W.append(lk["w"][i])
            T.append(lk["ts"][i])
            PH.append(lk["phase"] + li * 1.37)
    return [np.array(v) for v in (A, B, N, W, T, PH)]


def paint_hair(px, P, flat, ao, part, paths, light="#6E4A2C"):
    """Strands along each lock, darker lock edges, a broken sheen band on the crests, from flat colour + AO."""
    sel = np.nonzero(part == PART_HAIR)[0]
    A, B, N, W, T, PH = _segments(paths)
    AB = B - A
    L2 = np.sum(AB * AB, 1)
    tang = AB / np.sqrt(L2)[:, None]
    side = np.cross(N, tang)
    side /= np.linalg.norm(side, axis=1, keepdims=True)
    hl = np.array(c.rgba(light)[:3])
    for s in range(0, len(sel), 8192):
        ii = sel[s:s + 8192]
        p = P[ii]
        ap = p[:, None, :] - A[None]
        tt = np.clip(np.einsum("nsk,sk->ns", ap, AB) / L2, 0, 1)
        q = A[None] + tt[..., None] * AB[None]
        d2 = np.sum((p[:, None, :] - q) ** 2, -1)
        j = np.argmin(d2, 1)
        rel = p - q[np.arange(len(ii)), j]
        u = np.einsum("nk,nk->n", rel, side[j])
        w = W[j]
        tl = T[j] + tt[np.arange(len(ii)), j] / NSEG
        ph = PH[j]
        strand = np.sin(u / 0.00095 + ph * 5 + 2.2 * np.sin(tl * 9 + ph))
        fine = np.modf(np.abs(np.sin(np.floor(u / 0.00045) * 12.9898 + j * 78.233) * 43758.5453))[0]
        edge = 0.65 * hb._sstep(np.abs(u) / w, 0.5, 1.15)
        crest = np.exp(-(u / (0.5 * w)) ** 2) * (0.5 + 0.5 * np.sin(tl * math.pi * 2.4 + ph))
        base = flat[ii] * (0.5 + 0.5 * ao[ii])[:, None]
        col = base * (1 + 0.16 * strand + 0.12 * (fine - 0.5))[:, None] * (1 - 0.4 * edge)[:, None]
        k = (0.17 * crest)[:, None]
        col = col * (1 - k) + hl * (0.5 + 0.5 * ao[ii])[:, None] * k
        px[ii, :3] = srgb(col)


def paint_roots(px, P, part, hair_field, color):
    """Short root specks on the skin just outside the hair edge, so the hairline is not a hard cut."""
    sel = np.nonzero(part == hh.PART_HEAD)[0]
    p = P[sel]
    m = hairline_margin(p)
    rel = p - C0
    th = np.abs(np.degrees(np.arctan2(rel[:, 0], -rel[:, 1])))
    near = (m < 0.5) & (m > -3.5) & (th < 72) & (p[:, 1] < 0.0)
    cell = np.floor(p * 1100.0)
    rnd = np.modf(np.abs(np.sin(cell @ np.array([12.9898, 78.233, 37.719])) * 43758.5453))[0]
    w = (near * np.clip((m + 3.5) / 3.5, 0, 1) * (0.15 + 0.3 * (rnd > 0.55)))[:, None]
    hc = srgb(np.array(c.rgba(color)[:3]))
    px[sel, :3] = px[sel, :3] * (1 - w) + hc * w
