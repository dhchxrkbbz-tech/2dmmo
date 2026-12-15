"""Hand-painted fur for the quadrupeds, written texel by texel on top of common.bake_albedo (see hero_paint).

The fur is drawn as brush strokes that follow the coat: long thin strokes along the body (towards the tail, drooping on the
flanks) and down the legs, stretched value noise sampled in object space, one coarse layer for guard-hair clumps and one
fine layer for single strokes whose lighter tips carry the highlights. Colour comes from per-species zones (dorsal, flank,
belly, legs, face, markings) with cool shadows and warm lights; the stroke height also becomes a gentle normal bump.
"""
import numpy as np

from hae import common as c
from hae import hero_paint as hp


def _hash3(i):
    h = np.sin(i @ np.array([127.1, 311.7, 74.7])) * 43758.5453
    return h - np.floor(h)


def vnoise(p):
    """3-D value noise in 0..1 for points p [N,3]."""
    i = np.floor(p)
    f = p - i
    f = f * f * (3 - 2 * f)
    out = 0.0
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                w = (f[:, 0] if dx else 1 - f[:, 0]) * (f[:, 1] if dy else 1 - f[:, 1]) * (f[:, 2] if dz else 1 - f[:, 2])
                out = out + w * _hash3(i + np.array([dx, dy, dz]))
    return out


def sm(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def mix(a, b, t):
    return a + (b - a) * np.asarray(t)[:, None]


def lin(hexcol):
    return np.array(c.rgba(hexcol)[:3])


def strokes(p, wl, scale):
    """Stroke fields at points p: returns (fine, clump); wl blends body strokes (along y) to leg strokes (along z)."""
    warp = (vnoise(p * 6.0 + 3.1) - .5) * .018
    q = p + warp[:, None]
    k = scale
    fb = vnoise(q * np.array([1.0, .17, 1.0]) * 120 * k)
    fl = vnoise(q * np.array([1.0, 1.0, .17]) * 120 * k)
    ff = vnoise(q * np.array([1.0, .2, 1.0]) * 260 * k + 7.7)
    ffl = vnoise(q * np.array([1.0, 1.0, .2]) * 260 * k + 7.7)
    cb = vnoise(q * np.array([1.0, .3, 1.0]) * 26 * k + 1.3)
    cl = vnoise(q * np.array([1.0, 1.0, .3]) * 26 * k + 1.3)
    return (mix(np.stack([fb, ff], 1), np.stack([fl, ffl], 1), wl), mix(cb[:, None], cl[:, None], wl)[:, 0])


def paint_fur(px, P, flat, ao, part, sp, pal, tex):
    """Writes the fur albedo into px (sRGB, [N,4]) for part 0 texels; returns the stroke height image [tex*tex]."""
    height = np.zeros(len(px), np.float32)
    sel = np.nonzero(part == 0)[0]
    p = P[sel].astype(np.float64)
    x, s, z = np.abs(p[:, 0]), -p[:, 1], p[:, 2]
    leg = 1 - sm(z, pal["belly_z"] - .05, pal["belly_z"] + .01)
    leg *= sm(s, pal.get("tail_s", -.5) - .06, pal.get("tail_s", -.5) + .04)
    fine_clump = strokes(p, leg, pal.get("scale", 1.0))
    (fine, clump) = fine_clump
    f1, f2 = fine[:, 0], fine[:, 1]
    ver = np.clip((z - pal["belly_z"]) / (pal["back_z"] - pal["belly_z"]), 0, 1)
    col = np.tile(lin(pal["flank"]), (len(sel), 1))
    col = mix(col, lin(pal["belly"]) + 0 * col, 1 - sm(ver, .12, .42))
    col = mix(col, lin(pal["back"]) + 0 * col, sm(ver, .58, .92))
    col = mix(col, lin(pal["leg"]) + 0 * col, leg)
    col = pal["marks"](col, s, x, z, ver, leg, p, f2, clump, lin) if "marks" in pal else col
    var = 1 + pal.get("var", .34) * (f1 - .5) + .26 * (clump - .5) + .14 * (f2 - .5)
    tip = np.clip((f2 - .62) / .3, 0, 1) * np.clip((f1 - .45) / .4, 0, 1)
    col = col * var[:, None]
    col = col + tip[:, None] * lin(pal["tip"]) * .16
    a = ao[sel]
    shade = np.clip(1 - a, 0, 1)
    col = col * (1 - .42 * shade)[:, None] + shade[:, None] * lin("#2A3550") * .09
    top = sm(z, pal["belly_z"], pal["back_z"] + .05) * np.clip(1 - leg, 0, 1)
    col = col + top[:, None] * lin("#FFD9A0") * .045
    px[sel, :3] = hp.srgb(np.clip(col, 0, 1))
    height[sel] = (.55 * f1 + .3 * f2 + .15 * clump).astype(np.float32)
    return height


def paint_parts(px, P, flat, ao, part):
    """Other parts (ears, jaw, antlers, tusks, eyes): flat colour with a faint brush variation and AO."""
    sel = np.nonzero(part > 0)[0]
    if not len(sel):
        return
    p = P[sel].astype(np.float64)
    v = vnoise(p * np.array([90.0, 30.0, 90.0]))
    col = flat[sel] * (1 + .22 * (v - .5))[:, None]
    shade = np.clip(1 - ao[sel], 0, 1)
    col = col * (1 - .3 * shade)[:, None]
    keep = part[sel] == 2
    out = hp.srgb(np.clip(col, 0, 1))
    out[keep] = hp.srgb(np.clip(flat[sel][keep], 0, 1))
    px[sel, :3] = out


def bump_normal(px, height, size, strength=.9):
    """Adds the stroke height as a gentle tangent-space bump to the baked normal map pixels [N,4]."""
    h = height.reshape(size, size)
    gx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * .5
    gy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * .5
    n = px[:, :3].reshape(size, size, 3) * 2 - 1
    n[..., 0] -= strength * gx
    n[..., 1] -= strength * gy
    n /= np.linalg.norm(n, axis=-1, keepdims=True) + 1e-9
    px[:, :3] = ((n + 1) * .5).reshape(-1, 3)


def paint_orm(px, part):
    px[:, 1] = np.where(part >= 0, .86, px[:, 1])
    px[:, 2] = 0.0
