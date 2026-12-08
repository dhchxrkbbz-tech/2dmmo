"""Hero-only hands for characters/humanoid_base.py: SDF palm (thenar/hypothenar pads), dorsal knuckles, four
three-phalanx fingers and a thumb with nails, on a 1.1 mm grid per hand. The right hand is posed in a weapon grip
around Socket_WeaponR, the left in a relaxed half-curl (bow/shield side). A wrist stub tucks under the sleeve cuff.

Hand frame (as human_parts.build_hand): d along the hand, n towards the palm, y front-to-back (index at -y).
The fingers stay skinned to the Hand bone only (the shared rig has no finger bones).
"""
import math

import numpy as np

from hae import common as c
from hae import hero_body as hb
from hae import hero_head as hh
from hae import humanoid as h
from hae.hero_paint import srgb

PART_HAND = hh.PART_HAND
VOX = 0.0011
# (y offset at the knuckle, phalanx lengths, base radius, spread deg) index..pinky
FINGERS = [(-0.0285, (0.042, 0.025, 0.020), 0.0094, -5.0),
           (-0.0095, (0.046, 0.028, 0.021), 0.0097, -1.0),
           (0.0095, (0.043, 0.027, 0.020), 0.0092, 3.0),
           (0.0275, (0.034, 0.020, 0.017), 0.0080, 8.0)]
PALM_LEN = 0.094
# Curl per joint (MCP, PIP, DIP) in degrees.
CURL = {"Right": (68, 88, 48), "Left": (24, 34, 20)}
THUMB = {"Right": (58, 46), "Left": (30, 24)}
NAILS = []  # (centre, along, across, normal, half_len, half_w) per finger, filled by the sculpt for the painter


def _frame(s):
    k = h.ARM_DIR
    d = np.array([s * k, 0.0, -k])
    n = np.array([-s * k, 0.0, -k])
    y = np.array([0.0, 1.0, 0.0])
    wrist, _ = (np.array(v) for v in h.hand_p(s))
    return wrist, d, n, y


def _rot(v, axis, deg):
    """Rotate v about axis (unit) by deg."""
    a = math.radians(deg)
    axis = axis / np.linalg.norm(axis)
    return v * math.cos(a) + np.cross(axis, v) * math.sin(a) + axis * np.dot(axis, v) * (1 - math.cos(a))


def _add_group(F, prims, k_in, k_out):
    """Union prims softly among themselves (k_in), then into F with a tighter blend (k_out) so parts keep creases."""
    G = hb.Field(F.vox, F.lo, F.lo + (F.n - 1) * F.vox)
    G.n, G.d = F.n.copy(), np.ones(F.n, np.float32)
    lo, hi = np.full(3, np.inf), np.full(3, -np.inf)
    for p in prims:
        G.add(p, k_in)
        lo, hi = np.minimum(lo, p[1]), np.maximum(hi, p[2])
    sl, _ = F._region(lo - 0.006, hi + 0.006)
    F.d[sl] = hb.smin(F.d[sl], G.d[sl], k_out)


def sculpt(side, s):
    wrist, d, n, y = _frame(s)
    P = lambda a, b=0.0, cc=0.0: wrist + d * a + y * b + n * cc
    curl = CURL[side]
    pts = [wrist - d * 0.06, P(PALM_LEN + 0.12, 0, 0.06), P(0.02, -0.07, 0.05), P(0.02, 0.05, -0.03)]
    lo, hi = np.min(pts, 0) - 0.02, np.max(pts, 0) + 0.02
    F = hb.Field(VOX, lo, hi)
    E = lambda cen, r, rot, k: F.add(hb.ellipsoid(cen, r, rot), k)
    R = hb.frame(d, n)  # local x = across (y-ish), local y = palm normal, local z = along

    # Wrist stub (hidden under the cuff), carpus, palm block, pads.
    _, el, wr, _ = (np.array(v) for v in h._arm_pts(s))
    a2 = (wr - el) / np.linalg.norm(wr - el)
    F.add(hb.rcone(el + a2 * 0.245 * 0.84, wrist + d * 0.008, 0.0315, 0.0285), 0.01)
    F.clip(lambda p: -((p - (el + a2 * 0.245 * 0.84)) @ a2), lo, hi)
    E(P(0.018, 0.0, 0.002), (0.034, 0.016, 0.022), R, 0.012)
    E(P(0.058, 0.002, 0.002), (0.041, 0.0125, 0.042), R, 0.014)
    E(P(0.036, -0.03, 0.012), (0.017, 0.013, 0.03), hb.frame(d - y * 0.4, n), 0.01)
    E(P(0.05, 0.031, 0.01), (0.013, 0.011, 0.033), R, 0.01)

    # Fingers: each its own soft group (phalanges + joints + dorsal knuckle), creased against neighbours.
    NAILS.clear()
    for i, (yb, lens, r0, spread) in enumerate(FINGERS):
        base = P(PALM_LEN - 0.004 - 0.003 * abs(i - 1.2), yb, 0.0)
        axis = np.cross(d, n)  # rotating d about d x n by +angle bends it towards the palm (n)
        dirv = _rot(d, n, -spread * s)  # positive spread fans towards +y (the little finger side)
        prims = [hb.ellipsoid(base - n * 0.006, (r0 * 1.15, r0 * 0.75, r0 * 1.1), R)]  # knuckle
        pos, ang = base, 0.0
        r = r0
        for j, L in enumerate(lens):
            ang += curl[j] * (0.92 + 0.06 * i)  # little fingers curl a touch more
            v = _rot(dirv, axis, ang)
            end = pos + v * L
            r1 = r * (0.9 if j < 2 else 0.82)
            prims.append(hb.rcone(pos, end, r, r1))
            prims.append(hb.ellipsoid(pos, (r * 1.08, r * 0.98, r * 1.0), hb.frame(v, n)))
            if j == 2:
                nn = np.cross(v, np.cross(n, v))
                nn = -nn / np.linalg.norm(nn)  # dorsal (back of the hand) direction at the fingertip
                NAILS.append((pos + v * L * 0.55 + nn * r1 * 0.9, v, np.cross(v, nn), nn, L * 0.42, r1 * 0.75))
            pos, r = end, r1
        _add_group(F, prims, 0.004, 0.0016)

    # Thumb: metacarpal from the carpus, two phalanges, opposing towards the palm.
    th = THUMB[side]
    cmc = P(0.014, -0.024, 0.01)
    mdir = hb._n(d * 0.55 - y * 0.5 + n * 0.55)
    mcp = cmc + mdir * 0.036
    axis = hb._n(np.cross(mdir, n + y * 0.6))  # opposes across the palm towards the fingers
    v1 = _rot(mdir, axis, th[0] * 0.6)
    ip = mcp + v1 * 0.03
    v2 = _rot(v1, axis, th[1])
    tip = ip + v2 * 0.024
    prims = [hb.rcone(cmc, mcp, 0.0155, 0.0125), hb.rcone(mcp, ip, 0.0118, 0.0106), hb.rcone(ip, tip, 0.0104, 0.0086)]
    nn = -hb._n(np.cross(v2, np.cross(n, v2)))
    NAILS.append((ip + v2 * 0.014 + nn * 0.0078, v2, np.cross(v2, nn), nn, 0.0095, 0.0066))
    _add_group(F, prims, 0.005, 0.004)

    F.blur(1)
    return F


def build_hand(rig, side, s, target_tris=640):
    F = sculpt(side, s)
    obj = hb.field_to_mesh(F, f"Hero{side}Hand", target_tris, mode="tri", symmetric=False)
    me = obj.data
    attr = me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER")
    attr.data.foreach_set("color", list(c.rgba(_skin())) * len(me.loops))
    wrist, d, n, y = _frame(s)
    hand = obj.vertex_groups.new(name=f"{side}Hand")
    fore = obj.vertex_groups.new(name=f"{side}LowerArm")
    for v in me.vertices:
        w = float(hb._sstep(np.dot(np.array(v.co) - wrist, d), -0.03, 0.012))
        if w > 0:
            hand.add([v.index], w, "REPLACE")
        if w < 1:
            fore.add([v.index], 1 - w, "REPLACE")
    hh._tag(obj, PART_HAND)
    return obj


def _skin():
    from hae import human_parts as hp
    return hp.SKIN


def cuff_cut(s):
    """Arm parameter beyond which the body's own wrist skin is hidden inside the hand stub."""
    return hb.CUFF[1] + 0.005


def paint_hands(px, P, flat, ao, part):
    """Hand skin from flat colour + AO (matches the face), lighter warm palms, nails, knuckle creases."""
    sel = np.nonzero(part == PART_HAND)[0]
    p = P[sel]
    base = hh.skin_shade(flat[sel], ao[sel])
    nail_col = np.array(c.rgba("#D7A88F")[:3])
    rim = np.array(c.rgba("#8E5A44")[:3])
    for cen, along, across, nrm, hl, hw in NAILS:
        q = p - cen
        u, v, w = q @ along, q @ across, q @ nrm
        e = (u / hl) ** 2 + (v / hw) ** 2
        on = (e < 1.0) & (np.abs(w) < 0.004)
        edge = on & (e > 0.72)
        base[on] = base[on] * 0.35 + nail_col * 0.65
        base[edge] = base[edge] * 0.6 + rim * 0.4
    px[sel, :3] = srgb(base)
