"""Hero-only clothing for hae/hero_body.py: the base adventurer outfit as SDF edits of the body field
(loose tunic, blousing over the belt, flared hip-length skirt with side slits, laced placket, sleeve, cuff and
trouser folds, belt strap end and hip pouch), a metal buckle frame, and texel-painted seams with double stitching.
"""
import math

import numpy as np

from hae import common as c
from hae import hero_body as hb
from hae import humanoid as h
from hae.hero_paint import srgb

HEM_Z, SLIT_H, SLIT_W, SIDE_Y = 0.87, 0.065, 0.017, 0.01
PLACKET = (0.017, 1.445)  # half width, bottom
ELBOW_T = h.ELBOW_LEN / (h.ELBOW_LEN + h.FOREARM_LEN)
ARM_L = h.ELBOW_LEN + h.FOREARM_LEN
ACCESSORIES = []  # (name, (f, lo, hi), colour key); filled by dress(), read by the colouring


def rbox(cen, half, rot, rad):
    """Rounded box."""
    cen, half = np.asarray(cen, float), np.asarray(half, float)

    def f(p):
        q = np.abs((p - cen) @ rot) - (half - rad)
        return np.linalg.norm(np.maximum(q, 0), axis=-1) + np.minimum(q.max(-1), 0) - rad
    ext = np.abs(rot) @ half
    return f, cen - ext, cen + ext


def _surface(F, origin, d):
    rs = np.arange(0.0, 0.4, F.vox)
    pts = np.asarray(origin) + rs[:, None] * d
    return pts[int(np.argmax(F.sample(pts) > 0))]


def slit(p):
    """1 inside the side slits of the tunic skirt."""
    return ((1 - hb._sstep(np.abs(p[..., 1] - SIDE_Y), SLIT_W * 0.7, SLIT_W)) * (np.abs(p[..., 0]) > 0.1)
            * (1 - hb._sstep(p[..., 2], HEM_Z + SLIT_H - 0.006, HEM_Z + SLIT_H)))


def dress(F):
    lo, hi = (-0.34, -0.22, 0.8), (0.34, 0.24, 1.56)

    def torso_w(p):
        return 1 - hb._sstep(np.abs(p[..., 0]), 0.2, 0.27)

    def tunic(p):
        z = p[..., 2]
        th = np.arctan2(p[..., 1], p[..., 0])
        body = hb.band(z, hb.BELT[1], hb.COLLAR[0], 0.01) * (0.006 * torso_w(p) + 0.003 * (1 - torso_w(p)))
        blouse = hb.band(z, hb.BELT[1], 1.165, 0.012) * torso_w(p) * (0.005 + 0.0018 * np.sin(th * 13 + 1.3 * np.sin(z * 90)))
        t = np.clip((hb.BELT[0] - z) / (hb.BELT[0] - HEM_Z), 0, 1)
        skirt = (hb._sstep(z, HEM_Z - 0.0012, HEM_Z + 0.0012) * (1 - hb._sstep(z, hb.BELT[0] - 0.004, hb.BELT[0] + 0.004))
                 * (0.008 + 0.013 * t ** 1.3 + 0.0022 * t * np.sin(th * 9)) * (1 - slit(p)) * (np.abs(p[..., 0]) < 0.32))
        # Diagonal drag folds from the armpits towards the sternum.
        drag = (hb.band(z, 1.2, 1.38, 0.03) * (hb._sstep(np.abs(p[..., 0]), 0.06, 0.1) * (1 - hb._sstep(np.abs(p[..., 0]), 0.17, 0.2)))
                * (p[..., 1] < 0) * 0.0012 * np.sin((np.abs(p[..., 0]) * 0.8 + z) * 2 * math.pi / 0.032))
        return body + blouse + skirt + drag
    F.inflate(tunic, 1.0, lo, hi)
    # Laced placket at the neck opening.
    F.inflate(lambda p: (1 - hb._sstep(np.abs(p[..., 0]), PLACKET[0] - 0.002, PLACKET[0])) * (p[..., 1] < -0.04)
              * hb.band(p[..., 2], PLACKET[1], hb.COLLAR[0] + 0.01, 0.003), 0.004, (-0.03, -0.2, 1.42), (0.03, 0.0, 1.58))

    for s in (1, -1):
        sh, _, wr, _ = h._arm_pts(s)

        def sleeve(p, s=s):
            t, dist = hb.arm_t(p, s)
            near = (dist < 0.1) & (s * p[..., 0] > 0.18)
            elbow = hb.band(t, ELBOW_T - 0.07, ELBOW_T + 0.07, 0.03) * 0.0028 * np.sin(t * ARM_L / 0.014 * 2 * math.pi + 2 * p[..., 1] / 0.03)
            bunch = hb.band(t, 0.74, hb.CUFF[0], 0.02) * (0.002 + 0.0018 * np.sin(t * ARM_L / 0.012 * 2 * math.pi))
            return near * (elbow + bunch)
        F.inflate(sleeve, 1.0, np.minimum(sh, wr) - 0.1, np.maximum(sh, wr) + 0.1)
        x0, x1 = sorted((s * 0.06, s * 0.32))

        def trousers(p):
            z = p[..., 2]
            knee = hb.band(z, hb.BOOT_TOP + 0.01, 0.64, 0.03) * 0.0026 * np.sin(z / 0.015 * 2 * math.pi + 25 * p[..., 0])
            stack = hb.band(z, hb.BOOT_TOP, hb.BOOT_TOP + 0.045, 0.01) * (0.0022 + 0.0016 * np.sin(z / 0.011 * 2 * math.pi))
            return knee + stack
        F.inflate(trousers, 1.0, (x0, -0.22, 0.45), (x1, 0.24, 0.7))

    # Belt strap end hanging past the buckle, and a leather pouch on the right hip.
    ACCESSORIES.clear()
    front = F.width_at((hb.BELT[0] + hb.BELT[1]) / 2, axis=1)[0]
    tongue = rbox((0.034, front - 0.008, hb.BELT[0] - 0.004), (0.012, 0.0048, 0.028),
                  hb.frame((0.25, 0.0, 1.0), (0, -1, 0)), 0.003)
    F.add(tongue, 0.004)
    ACCESSORIES.append(("tongue", tongue, "belt"))
    probe = _surface(F, (0, -0.025, 1.0), (-1.0, 0.0, 0.0))
    g = np.array([F.sample(probe + e * 0.012)[0] - F.sample(probe - e * 0.012)[0] for e in np.eye(3)])
    d = hb._n((g[0], g[1], 0.0))
    rot = hb.frame((0, 0, 1), -d)

    def at(z, dist, half, rad):
        return rbox(_surface(F, (0, -0.025, z), (-1.0, 0.0, 0.0)) + d * dist, half, rot, rad)

    pouch = at(0.995, 0.023, (0.04, 0.023, 0.046), 0.009)
    flap = at(1.022, 0.03, (0.042, 0.026, 0.018), 0.004)
    loop = at(1.04, 0.002, (0.013, 0.004, 0.036), 0.0025)
    toggle = at(1.012, 0.059, (0.006, 0.004, 0.006), 0.003)
    for prim, k in ((pouch, 0.004), (flap, 0.003), (loop, 0.002), (toggle, 0.002)):
        F.add(prim, k)
    ACCESSORIES.extend([("pouch", pouch, "pouch"), ("flap", flap, "pouch"), ("loop", loop, "pouch"), ("toggle", toggle, "pouch")])


def accessory_color(p, cols):
    pts = np.asarray(p, float)[None]
    for name, (f, lo, hi), key in ACCESSORIES:
        if np.all(pts[0] > lo - 0.002) and np.all(pts[0] < hi + 0.002) and f(pts)[0] < 0.0015:
            return cols[key]
    return None


def build_buckle(mb, front, color):
    """Open rectangular buckle frame with a prong, sitting on the belt front."""
    zc, y = (hb.BELT[0] + hb.BELT[1]) / 2, front - 0.004
    w, hgt, r = 0.022, 0.03, 0.0032
    B = [(0, "Hips")]
    corners = [(-w, zc - hgt), (w, zc - hgt), (w, zc + hgt), (-w, zc + hgt)]
    for (x0, z0), (x1, z1) in zip(corners, corners[1:] + corners[:1]):
        mb.tube((x0, y, z0), (x1, y, z1), [(0, r, r), (1, r, r)], 6, B, color)
    mb.tube((-w * 0.2, y - 0.002, zc), (w * 0.95, y - 0.0025, zc), [(0, r * 0.65, r * 0.65), (1, r * 0.5, r * 0.5)], 5, B, color)


def _label(flat, cols):
    keys = list(cols)
    ref = np.array([c.rgba(cols[k])[:3] for k in keys])
    d = np.sum((flat[:, None, :] - ref[None]) ** 2, -1)
    return np.array(keys)[np.argmin(d, 1)]


def paint_cloth(px, P, flat, part, cols, threads):
    """Seam grooves with double stitching on tunic, trousers and leather."""
    sel = np.nonzero(part == 0)[0]
    p = P[sel]
    lab = _label(flat[sel], cols)
    x, y, z = p[:, 0], p[:, 1], p[:, 2]
    ax = np.abs(x)
    th = np.arctan2(y, x)
    a = px[sel, :3]
    W = 0.0013

    seams = []  # (distance to seam line, coordinate along it, region mask, thread key)
    tunic = lab == "tunic"
    seams.append((np.abs(y - SIDE_Y), z, tunic & (ax > 0.11) & (z > HEM_Z + SLIT_H) & (z < 1.38), "tunic"))
    seams.append((np.abs(y - 0.004), x, tunic & (z > 1.43) & (ax > 0.06) & (ax < 0.25), "tunic"))
    seams.append((np.abs(z - (HEM_Z + 0.009)), th * 0.15, tunic & (z < HEM_Z + 0.02), "tunic"))
    seams.append((np.abs(z - (hb.BELT[1] + 0.0)), th * 0.15, (lab == "belt") & (z > hb.BELT[1] - 0.008), "leather"))
    seams.append((np.abs(z - (hb.BELT[1] - 0.006)), th * 0.15, lab == "belt", "leather"))
    seams.append((np.abs(z - (hb.BELT[0] + 0.006)), th * 0.15, lab == "belt", "leather"))
    seams.append((np.abs(z - (hb.COLLAR[0] + 0.006)), th * 0.1, lab == "cuff", "tunic"))
    for s in (1, -1):
        t, dist = hb.arm_t(p, s)
        arm = (s * x > 0.18) & (dist < 0.11)
        sh, el, wr, _ = (np.array(v) for v in h._arm_pts(s))
        axv = hb._n(wr - sh)
        out = hb._n(hb.UP - (hb.UP @ axv) * axv)
        rel = p - sh
        seams.append((np.abs(t - 0.075) * ARM_L, rel @ np.cross(axv, out), tunic & arm, "tunic"))
        under = (rel @ out < 0)
        seams.append((np.abs(rel @ hb.FRONT), t * ARM_L, tunic & arm & under & (t > 0.12), "tunic"))
        seams.append((np.abs(t - (hb.CUFF[0] + 0.012)) * ARM_L, rel @ np.cross(axv, out), (lab == "cuff") & arm, "tunic"))
        hip, knee, ankle = hb.leg_pts(s)
        lc = hip + (ankle - hip) * np.clip((hip[2] - z) / (hip[2] - ankle[2]), 0, 1)[:, None]
        leg = (lab == "pants") & (s * x > 0.02) & (z < HEM_Z)
        lat = (p - lc)[:, 0] * s
        seams.append((np.abs((p - lc)[:, 1]), z, leg & (lat > 0), "tunic"))
        seams.append((np.abs((p - lc)[:, 1]), z, leg & (lat < 0) & (z < 0.8), "tunic"))

    for dist, along, mask, tk in seams:
        groove = mask * (1 - hb._sstep(dist, W * 0.4, W))
        a[:] = a * (1 - 0.3 * groove)[:, None]
        tc = srgb(np.array(c.rgba(threads[tk])[:3])) * 0.8
        dash = (np.modf(np.abs(along) / 0.008)[0] < 0.6)
        for off in (0.0024, -0.0024):
            st = mask * dash * (1 - hb._sstep(np.abs(dist - abs(off)), 0.0002, 0.0006))
            a[:] = a * (1 - 0.4 * st)[:, None] + tc * (0.4 * st)[:, None]

    zb, pitch, ex = PLACKET[1], 0.02, 0.0095
    lace = tunic & (ax < PLACKET[0] - 0.002) & (y < -0.04) & (z > zb + 0.004) & (z < hb.COLLAR[0] - 0.004)
    w = np.modf((z - zb) / pitch)[0]
    cord = np.minimum(np.abs(x - ex * (2 * w - 1)), np.abs(x + ex * (2 * w - 1)))
    eye = np.hypot(ax - ex, np.minimum(w, 1 - w) * pitch)
    cord_c, eye_c = srgb(np.array(c.rgba("#7A5A3C")[:3])), srgb(np.array(c.rgba("#0F0805")[:3]))
    k1 = lace * (1 - hb._sstep(cord, 0.0015, 0.0021))
    k2 = lace * (1 - hb._sstep(eye, 0.0016, 0.0024))
    a[:] = a * (1 - k1)[:, None] + cord_c * k1[:, None]
    a[:] = a * (1 - k2)[:, None] + eye_c * k2[:, None]
    px[sel, :3] = a
