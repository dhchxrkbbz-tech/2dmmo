"""Hero-only head for characters/humanoid_base.py: sculpted SDF skull and face on a 1.2 mm grid, ringed eyeballs,
painted skin zones (blush, lips, stubble, brows, lash line). The head mesh wraps the body neck from the collar up.

Landmarks (character faces -Y): chin 1.600, mouth 1.640, nose base 1.668, eye line 1.7225, brow 1.745, skull top 1.834.
"""
import math

import bmesh
import bpy
import numpy as np

from hae import common as c
from hae import hero_body as hb
from hae.hero_paint import srgb

LO, HI, VOX = (-0.115, -0.15, 1.54), (0.115, 0.15, 1.895), 0.0012
EYE_X, EYE_Y, EYE_Z, EYE_R = 0.0315, -0.0822, 1.7228, 0.0129
NECK_CUT = 1.552
MOUTH_Z = 1.6425
PART_HEAD, PART_EYE, PART_HAIR, PART_HAND, PART_BOOT = 1, 2, 3, 4, 5
ORGANIC = (PART_HEAD, PART_EYE, PART_HAIR, PART_HAND, PART_BOOT)


LID_W, LID_UP, LID_UP_C, LID_LO, LID_LO_C = 0.0152, 0.0056, 0.0006, -0.0044, -0.0012
TILT = 0.0009  # outer canthus higher than the inner one


def lid_edges(qx, s):
    """Upper and lower lid margin heights (relative to the eye centre) at lateral offset qx of eye side s.
    The upper lid peaks towards the nose and drops over the outer third (a hooded, mature lid); the lower lid
    dips lowest slightly outward."""
    u = np.clip(s * qx / LID_W, -1.2, 1.2)
    ku = 1 - ((u + 0.18) / np.where(u > -0.18, 1.18, 0.82)) ** 2
    kl = 1 - ((u - 0.12) / np.where(u > 0.12, 0.88, 1.12)) ** 2
    up = LID_UP_C + (LID_UP - LID_UP_C) * ku + TILT * u
    lo = LID_LO_C + (LID_LO - LID_LO_C) * kl + TILT * u
    return up, lo


def _opening(cx):
    """Almond-shaped cut in front of the eyeball; its walls become the lid margins."""
    cen = np.array([cx, EYE_Y, EYE_Z])
    s = 1.0 if cx > 0 else -1.0

    def f(p):
        q = p - cen
        up, lo = lid_edges(q[..., 0], s)
        d = np.maximum(q[..., 2] - up, lo - q[..., 2])
        d = np.maximum(d, np.abs(q[..., 0]) - LID_W)
        d = np.maximum(d, q[..., 1] + 0.002)
        return np.maximum(d, np.linalg.norm(q, axis=-1) - (EYE_R + 0.007))
    ext = EYE_R + 0.008
    return f, cen - ext, cen + ext


def sculpt(variant=None):
    """variant (creatures_living.HeadVariant): optional .lo/.hi grid bounds and .apply(F, E, C, S) extra face edits."""
    lo, hi = (variant.lo, variant.hi) if variant is not None else (LO, HI)
    F = hb.Field(VOX, lo, hi)
    E = lambda cen, r, rot=None, k=0.02: F.add(hb.ellipsoid(cen, r, rot), k)
    C = lambda a, b, r1, r2, k=0.02: F.add(hb.rcone(a, b, r1, r2), k)
    S = lambda cen, r, rot=None, k=0.004: F.sub(hb.ellipsoid(cen, r, rot), k)

    # Neck wrapping the body neck (1.5 mm proud), larynx, sternocleidomastoids.
    C(hb.NECK_A, hb.NECK_B, hb.NECK_R[0] + 0.0045, hb.NECK_R[1] + 0.0045, k=0.03)
    E((0, -0.051, 1.592), (0.009, 0.008, 0.013), k=0.01)
    for s in (1, -1):
        C((s * 0.034, -0.038, 1.505), (s * 0.024, 0.006, 1.66), 0.0205, 0.0185, k=0.02)

    # Skull and face masses.
    E((0, 0.008, 1.742), (0.074, 0.098, 0.092), k=0.03)
    E((0, -0.035, 1.765), (0.066, 0.06, 0.06), k=0.03)
    E((0, -0.04, 1.69), (0.062, 0.062, 0.07), k=0.03)
    E((0, -0.035, 1.638), (0.06, 0.06, 0.036), k=0.025)
    for s in (1, -1):
        E((s * 0.05, -0.062, 1.708), (0.025, 0.026, 0.016), k=0.02)
        E((s * 0.041, -0.07, 1.675), (0.025, 0.022, 0.027), k=0.025)
        E((s * 0.058, 0.0, 1.648), (0.015, 0.03, 0.03), k=0.02)
        C((s * 0.057, 0.012, 1.632), (s * 0.017, -0.088, 1.607), 0.0125, 0.014, k=0.018)
    E((0, -0.089, 1.612), (0.022, 0.016, 0.016), k=0.015)

    # Brow ridge, glabella, eye sockets.
    E((0, -0.097, 1.742), (0.012, 0.008, 0.01), k=0.01)
    for s in (1, -1):
        C((s * 0.01, -0.0965, 1.747), (s * 0.052, -0.084, 1.751), 0.0095, 0.0085, k=0.012)
    for s in (1, -1):
        # Eyeball bulge under the lids, orbital hollow below the brow.
        F.add(hb.ellipsoid((s * EYE_X, EYE_Y, EYE_Z), (EYE_R + 0.0024,) * 3), 0.006)
        S((s * EYE_X, -0.1, EYE_Z + 0.0115), (0.016, 0.006, 0.0055), k=0.007)
        # Upper lid fold: a soft roll above the margin that casts the crease shadow.
        E((s * (EYE_X - 0.002), EYE_Y - 0.0118, EYE_Z + 0.0072), (0.0135, 0.0042, 0.0033), k=0.004)
        # Lower lid roll and a hint of tear trough.
        E((s * (EYE_X + 0.001), EYE_Y - 0.0122, EYE_Z - 0.0062), (0.0125, 0.0035, 0.0024), k=0.004)

    # Nose: bridge, nasal bones, tip, alae, nostrils, nasolabial folds.
    C((0, -0.096, 1.742), (0, -0.124, 1.678), 0.0072, 0.0102, k=0.01)
    E((0, -0.1, 1.72), (0.0105, 0.008, 0.02), k=0.01)
    E((0, -0.1265, 1.672), (0.0112, 0.0108, 0.0102), k=0.008)
    E((0, -0.104, 1.682), (0.015, 0.013, 0.011), k=0.01)  # webbing between nose and cheeks: no see-through gap
    for s in (1, -1):
        E((s * 0.0125, -0.1145, 1.6668), (0.0084, 0.009, 0.0074), k=0.006)
        S((s * 0.0068, -0.1195, 1.6622), (0.0034, 0.0058, 0.0026), k=0.002)
        F.sub(hb.rcone((s * 0.0175, -0.108, 1.668), (s * 0.027, -0.095, 1.637), 0.0028, 0.0022), 0.008)

    # Mouth: muzzle, lips with a cupid's bow, mouth line, corners, philtrum.
    m = MOUTH_Z
    E((0, -0.088, m + 0.0035), (0.033, 0.026, 0.026), k=0.02)
    E((0, -0.1035, m + 0.005), (0.0225, 0.0074, 0.0058), k=0.006)
    for s in (1, -1):
        E((s * 0.0064, -0.105, m + 0.0067), (0.009, 0.0058, 0.0044), k=0.004)
    E((0, -0.101, m - 0.006), (0.0195, 0.0085, 0.0066), k=0.006)
    S((0, -0.11, m), (0.024, 0.012, 0.00105), k=0.0018)
    for s in (1, -1):
        F.sub(hb.ellipsoid((s * 0.023, -0.097, m), (0.0028, 0.0035, 0.0028)), 0.003)
    S((0, -0.1065, m + 0.0145), (0.0035, 0.0028, 0.006), k=0.003)

    # Ears: shell, carved concha, lobe.
    for s in (1, -1):
        ear = hb.frame((0, 0.28, 1.0), (s, 0, 0))
        E((s * 0.0755, 0.014, 1.705), (0.022, 0.0095, 0.032), ear, k=0.008)
        E((s * 0.0745, 0.007, 1.678), (0.009, 0.0075, 0.0095), k=0.006)
        F.sub(hb.ellipsoid((s * 0.0835, 0.011, 1.699), (0.012, 0.0055, 0.017), ear), 0.004)

    if variant is not None:
        variant.apply(F, E, C, S)
    F.blur(1)

    # Eye openings last, unblurred: crisp lid margins over the eyeballs.
    for s in (1, -1):
        F.sub(_opening(s * EYE_X), 0.0012)

    F.clip(lambda p: NECK_CUT - p[..., 2], lo, (hi[0], hi[1], NECK_CUT + 0.02))
    return F


def _mix(a, b, k):
    k = max(0.0, min(1.0, k))
    return tuple(x + (y - x) * k for x, y in zip(a, b))


def _g(d2, s):
    return math.exp(-d2 / (2 * s * s))


def skin_color(p, skin, hair, lip):
    """Painted skin zones; returns linear RGBA."""
    x, y, z = p
    ax = abs(x)
    col = c.rgba(skin)[:3]
    warm, cool = c.rgba("#BC6F5E")[:3], c.rgba("#8C7468")[:3]
    col = _mix(col, warm, 0.15 * _g((ax - 0.045) ** 2 + (z - 1.688) ** 2, 0.014))
    col = _mix(col, warm, 0.14 * _g(x * x + (y + 0.127) ** 2 + (z - 1.672) ** 2, 0.008))
    col = _mix(col, warm, 0.16 * (ax > 0.068) * _g((z - 1.69) ** 2 + (y - 0.012) ** 2, 0.025))
    col = _mix(col, cool, 0.2 * _g((ax - EYE_X) ** 2 + (z - 1.709) ** 2, 0.006))
    # Stubble: jaw, chin and upper lip, fading up the cheeks.
    stub = (1 - hb._sstep(z, 1.655, 1.672)) * (y < 0.025) * hb._sstep(z, 1.585, 1.6) * (1 - hb._sstep(ax, 0.06, 0.07))
    stub = max(stub, (abs(z - 1.652) < 0.006) * (ax < 0.02) * (y < -0.095))
    col = _mix(col, c.rgba("#5A473C")[:3], 0.34 * stub)
    # Lips (base tone; the texel painter adds the crisp lip line).
    lipm = 1 - hb._sstep((x / 0.0235) ** 2 + ((z - MOUTH_Z) / 0.0098) ** 2, 0.75, 1.05)
    col = _mix(col, c.rgba(lip)[:3], 0.8 * lipm * (y < -0.093))
    return (*col, 1.0)


def base_skin(px, P, flat, ao, part):
    """Rebuild head albedo from the flat painted colour and baked AO: the base bake's per-island tint shifts and
    brush strokes read as blotches and seams on a face. Soft position noise gives the skin its tonal variation."""
    sel = part == PART_HEAD
    p = P[sel]
    n = (np.sin(p @ np.array([310.0, 170.0, 230.0])) + np.sin(p @ np.array([-190.0, 260.0, 140.0]))
         + 0.5 * np.sin(p @ np.array([720.0, -540.0, 610.0]))) / 2.5
    x, y, z = p[:, 0], p[:, 1], p[:, 2]
    fore = np.exp(-((x / 0.05) ** 2 + ((z - 1.742) / 0.022) ** 2)) * (y < -0.06)
    cheek = np.exp(-(((np.abs(x) - 0.05) / 0.018) ** 2 + ((z - 1.703) / 0.014) ** 2)) * (y < -0.07)
    lift = 1.0 + 0.05 * fore + 0.04 * cheek
    px[sel, :3] = srgb(skin_shade(flat[sel], ao[sel]) * ((1.0 + 0.03 * n) * lift)[:, None])


def skin_shade(flat, ao):
    """Skin from the flat painted colour: slightly desaturated, with the baked AO darkening and cooling the shadows."""
    lum = (flat @ np.array([0.2126, 0.7152, 0.0722]))[:, None]
    col = lum + (flat - lum) * 0.86
    t = (1 - ao)[:, None]
    cool = np.array([0.84, 0.88, 1.0])
    return col * ((0.6 + 0.4 * ao) ** 1.15)[:, None] * (1 - t * (1 - cool))


def paint_face(px, P, part, hair):
    """Texel-resolution face detail on the baked albedo (rows px, positions P): brows, lash line, stubble grain."""
    sel = part == PART_HEAD
    x, y, z = P[sel, 0], P[sel, 1], P[sel, 2]
    ax = np.abs(x)
    a = px[sel, :3]
    hc = srgb(c.rgba(hair)[:3])

    def lay(color, w):
        w = np.clip(w, 0, 1)[:, None]
        a[:] = a * (1 - w) + np.asarray(color) * w

    # Brows: arc from the bridge to the temple, thinning outward, with hair-direction grain.
    t = np.clip((ax - 0.009) / 0.048, 0, 1.1)
    zc = 1.7545 + 0.0048 * np.sin(np.clip(t, 0, 1) * math.pi * 0.8) - 0.004 * t
    half = 0.0058 - 0.0032 * t
    cell = np.floor(P[sel] * 900.0)
    rnd = np.modf(np.abs(np.sin(cell @ np.array([12.9898, 78.233, 37.719])) * 43758.5453))[0]
    grain = 0.7 + 0.3 * rnd
    brow = (1 - hb._sstep(np.abs(z - zc), half * 0.5, half)) * (y < -0.07) * (ax > 0.007) * (t < 1.0) * grain
    lay(hc * 0.85, 0.95 * brow)
    for s in (1, -1):
        qx, qy, qz = x - s * EYE_X, y - EYE_Y, z - EYE_Z
        u = s * qx / LID_W
        up, lo = lid_edges(qx, s)
        front = qy < 0.003
        # Socket depth: cool shadow on the upper lid and in the crease, lighter below the brow.
        lid = (qz > up) * (qz < up + 0.009) * (np.abs(u) < 1.15) * front
        lay(np.array(c.rgba("#6E5048")[:3]) ** (1 / 2.2), 0.28 * lid * (1 - hb._sstep(qz - up, 0.002, 0.009)))
        crease = np.exp(-((qz - up - 0.0068) / 0.0018) ** 2) * (1 - hb._sstep(np.abs(u), 0.8, 1.1)) * front
        lay(np.array(c.rgba("#4A332B")[:3]) ** (1 / 2.2), 0.3 * crease)
        # Lash lines follow the real lid margin: skin texels hugging the eyeball surface.
        gap = np.sqrt(qx * qx + qy * qy + qz * qz) - EYE_R
        rim = (1 - hb._sstep(gap, 0.0016, 0.0032)) * (qy < -0.002) * (np.abs(u) < 1.08)
        upper = hb._sstep(qz, -0.0005, 0.0012)
        lay(hc * 0.32, 0.97 * rim * upper * (0.75 + 0.25 * np.clip(u + 0.3, 0, 1)))
        lay(hc * 0.62, 0.45 * rim * (1 - upper) * np.clip(0.5 + u, 0, 1))
    # Stubble grain: dense dark specks over the beard zone.
    zone = (1 - hb._sstep(z, 1.656, 1.672)) * (y < 0.025) * hb._sstep(z, 1.585, 1.6) * (1 - hb._sstep(ax, 0.058, 0.07))
    zone = np.maximum(zone, (np.abs(z - (MOUTH_Z + 0.0125)) < 0.0055) * (ax < 0.021) * (y < -0.095))
    lips = (ax / 0.0235) ** 2 + ((z - MOUTH_Z) / 0.0098) ** 2 < 1.0
    lay(hc, 0.16 * zone * ~lips)
    lay(hc * 0.75, 0.3 * zone * (rnd > 0.6) * ~lips)
    # Contact shadow where the neck enters the collar (hides the bake's edge highlight on the intersection).
    a[:] = a * (1 - 0.45 * (1 - hb._sstep(z, NECK_CUT + 0.012, NECK_CUT + 0.026)))[:, None]
    # Lip line.
    lay(srgb(c.rgba("#5E2E26")[:3]), 0.6 * (np.abs(z - MOUTH_Z) < 0.0007) * (ax < 0.022) * (y < -0.095))
    px[sel, :3] = a


def paint_eyes(px, P, part):
    """Eyes painted per texel from the angle to the view axis (the base bake reads the sclera as steel):
    hazel iris with an amber inner ring and radial fibres, dark limbal ring, pupil, warm sclera that darkens
    toward the corners and under the upper lid."""
    sel = part == PART_EYE
    p = P[sel]
    s = np.where(p[:, 0] > 0, 1.0, -1.0)
    q = p - np.stack([s * EYE_X, np.full_like(s, EYE_Y), np.full_like(s, EYE_Z)], 1)
    r = np.linalg.norm(q, axis=1)
    th = np.arccos(np.clip(-q[:, 1] / r, -1, 1))
    az = np.arctan2(q[:, 2], q[:, 0] * s)
    L = lambda hx: np.array(c.rgba(hx)[:3])
    sclera = L("#D8C9B4") * (1 - 0.35 * hb._sstep(th, 0.7, 1.3))[:, None]
    up, _ = lid_edges(q[:, 0], s)
    sclera = sclera * (1 - 0.35 * hb._sstep(q[:, 2], up - 0.003, up))[:, None]
    fib = 0.82 + 0.18 * np.sin(az * 31 + 2.5 * np.sin(az * 7)) * np.sin(th * 40)
    inner = 1 - hb._sstep(th, 0.24, 0.36)
    iris = (L("#9C6C2C") * inner[:, None] + L("#56542C") * (1 - inner)[:, None]) * fib[:, None]
    iris = iris * (1 - 0.6 * hb._sstep(th, 0.44, 0.52))[:, None]
    col = np.where((th < 0.53)[:, None], iris, sclera)
    col = np.where((th < 0.2)[:, None], L("#120D0A"), col)
    px[sel, :3] = srgb(col)


def paint_normal(px, part, keep=0.0, radius=10, cloth_keep=0.5):
    """The base bake's procedural surface noise reads as lumps on skin; keep only a trace of it on head and eyes.
    On clothing the bake's cavity term follows the interpolated per-vertex pointiness, which steps at every quad
    and lights as rectangular patches: keep only the texel-scale grain (high-pass over each island), halved."""
    sel = np.isin(part, ORGANIC)
    flat = np.array([0.5, 0.5, 1.0])
    px[sel, :3] = flat + (px[sel, :3] - flat) * keep
    size = int(round(len(px) ** 0.5))
    inside = (part == 0).astype(np.float32).reshape(size, size)
    weight = np.maximum(c._blur(inside, radius), 1e-4)
    for ch in (0, 1):
        dev = (px[:, ch] - 0.5).reshape(size, size) * inside
        grain = (dev - c._blur(dev, radius) / weight * inside).reshape(-1)
        px[:, ch] = np.where(part == 0, 0.5 + grain * cloth_keep, px[:, ch])


def paint_orm(px, part):
    """Skin and eyes are never metallic; skin is soft-satin, eyes wet."""
    for p, rough in ((PART_HEAD, None), (PART_EYE, 0.18), (PART_HAIR, 0.82), (PART_HAND, None), (PART_BOOT, 0.62)):
        sel = part == p
        px[sel, 2] = 0.0
        px[sel, 1] = rough if rough is not None else np.clip(px[sel, 1], 0.5, 0.7)


def _tag(obj, part):
    attr = obj.data.attributes.new("hero_part", "INT", "FACE")
    attr.data.foreach_set("value", [part] * len(obj.data.polygons))


def face_detail(p):
    """0..1: where the decimation should keep density (eyes and lids most, then nose, mouth, ears)."""
    ax = np.abs(p[:, 0])
    eye = np.exp(-(((ax - EYE_X) / 0.02) ** 2 + ((p[:, 2] - EYE_Z) / 0.014) ** 2)) * (p[:, 1] < -0.06)
    nose = np.exp(-((p[:, 0] / 0.034) ** 2 + ((p[:, 2] - 1.68) / 0.034) ** 2)) * (p[:, 1] < -0.085)
    mouth = np.exp(-((p[:, 0] / 0.03) ** 2 + ((p[:, 2] - MOUTH_Z) / 0.014) ** 2)) * (p[:, 1] < -0.08)
    ear = np.exp(-(((ax - 0.077) / 0.012) ** 2 + ((p[:, 2] - 1.705) / 0.03) ** 2)) * (np.abs(p[:, 1] - 0.012) < 0.03)
    return np.clip(np.maximum.reduce([eye, 0.9 * nose, 0.7 * mouth, 0.6 * ear]), 0, 1)


def _field_at(F, pts):
    """Trilinear field value (outside the grid: +1)."""
    g = (np.asarray(pts, float) - F.lo) / F.vox
    i0 = np.floor(g).astype(int)
    f = g - i0
    out = np.zeros(len(g))
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                i = i0 + (dx, dy, dz)
                ok = np.all((i >= 0) & (i < F.n), axis=1)
                v = np.ones(len(g))
                v[ok] = F.d[i[ok, 0], i[ok, 1], i[ok, 2]]
                out += v * np.where(dx, f[:, 0], 1 - f[:, 0]) * np.where(dy, f[:, 1], 1 - f[:, 1])                     * np.where(dz, f[:, 2], 1 - f[:, 2])
    return out


def refine_long_edges(obj, F, max_len=0.022, passes=2):
    """The decimation leaves cheek and temple triangles 3-4 cm wide. Their flat normals disagree with the smooth
    vertex normals, and the renderer shadows each such triangle as a dark patch under a grazing key light: split
    long edges and snap the new vertices back onto the sculpted surface."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    h = F.vox
    for _ in range(passes):
        long_edges = [e for e in bm.edges if e.calc_length() > max_len]
        if not long_edges:
            break
        old = set(bm.verts)
        bmesh.ops.subdivide_edges(bm, edges=long_edges, cuts=1, use_grid_fill=False)
        bmesh.ops.triangulate(bm, faces=bm.faces)
        new = [v for v in bm.verts if v not in old]
        p = np.array([v.co for v in new])
        for _ in range(3):
            d = _field_at(F, p)
            grad = np.stack([_field_at(F, p + h * e) - _field_at(F, p - h * e) for e in np.eye(3)], 1) / (2 * h)
            p = p - grad * (d / np.maximum((grad * grad).sum(1), 1e-9))[:, None]
        for v, q in zip(new, p):
            v.co = q
    bm.to_mesh(obj.data)
    bm.free()


def relax_to_field(obj, F, passes=3, k=0.5):
    """Laplacian-relax a decimated mesh (also along its open boundary) and project it back onto the sculpted
    surface: removes the sliver triangles and spikes the collapse decimation leaves at lids, lips and hairlines."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    h = F.vox
    for _ in range(passes):
        pos = np.array([v.co for v in bm.verts])
        new = pos.copy()
        for v in bm.verts:
            if v.is_boundary:
                nb = [e.other_vert(v) for e in v.link_edges if e.is_boundary]
            else:
                nb = [e.other_vert(v) for e in v.link_edges]
            if nb:
                new[v.index] = pos[v.index] + k * (np.mean([w.co for w in nb], 0) - pos[v.index])
        for _ in range(3):
            d = _field_at(F, new)
            grad = np.stack([_field_at(F, new + h * e) - _field_at(F, new - h * e) for e in np.eye(3)], 1) / (2 * h)
            new = new - grad * (d / np.maximum((grad * grad).sum(1), 1e-9))[:, None]
        for v, q in zip(bm.verts, new):
            v.co = q
    bm.to_mesh(obj.data)
    bm.free()


def orient_outward(obj, F):
    """Consistent outward winding after decimation: a collapse can leave a patch wound the wrong way, which the
    renderer culls as a hole (nasal alae)."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()
    h = F.vox
    cen = np.array([f.calc_center_median() for f in bm.faces])
    nrm = np.array([f.normal for f in bm.faces])
    grad = np.stack([_field_at(F, cen + h * e) - _field_at(F, cen - h * e) for e in np.eye(3)], 1)
    inward = np.einsum("ij,ij->i", nrm, grad) < 0
    if inward.mean() > 0.5:
        bmesh.ops.reverse_faces(bm, faces=list(bm.faces))
    bad = [f for f, b in zip(bm.faces, inward) if b]
    if bad:
        # Fold-overs (two sheets crossing): drop them and close the gap with a clean fill.
        bmesh.ops.delete(bm, geom=bad, context="FACES")
        edges = [e for e in bm.edges if e.is_boundary]
        filled = bmesh.ops.holes_fill(bm, edges=edges, sides=12)["faces"]
        bmesh.ops.triangulate(bm, faces=filled)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    print(f"[hae] orient_outward: folded={len(bad)}/{len(inward)} boundary_edges={sum(e.is_boundary for e in bm.edges)}")
    bm.to_mesh(obj.data)
    bm.free()


def build_head(rig, skin, hair, lip="#A35E50", target_tris=2540, variant=None):
    F = sculpt(variant)
    obj = hb.field_to_mesh(F, "HeroHead", target_tris, mode="tri", detail=face_detail)
    refine_long_edges(obj, F)
    relax_to_field(obj, F, passes=5)
    orient_outward(obj, F)
    me = obj.data
    attr = me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER")
    vc = [skin_color(tuple(v.co), skin, hair, lip) for v in me.vertices]
    for li, loop in enumerate(me.loops):
        attr.data[li].color = vc[loop.vertex_index]
    hb.heat_weights(obj, rig, bones={"Head", "Neck", "UpperChest"})
    _tag(obj, PART_HEAD)
    return obj, F


def build_eyes(iris="#6B4E2A"):
    """Two eyeballs whose rings follow the view axis, so pupil, iris and limbal ring stay crisp."""
    me = bpy.data.meshes.new("HeroEyes")
    bm = bmesh.new()
    # Front cap only (to 100 deg): the back of the eyeball is always inside the socket.
    rings = [0.0, 0.1, 0.2, 0.3, 0.42, 0.53, 0.64, 0.85, 1.15, 1.45, 1.75]
    seg = 12
    pupil, iris_c = c.rgba("#17110D"), c.rgba(iris)
    limbal, sclera = c.rgba("#3A2A1A"), c.rgba("#DCCFBC")
    colors = {}
    for s in (1, -1):
        cen = np.array([s * EYE_X, EYE_Y, EYE_Z])
        verts = []
        for th in rings:
            r = EYE_R * (1 + 0.045 * max(0.0, 1 - (th / 0.62) ** 2))  # cornea bulge
            ring = []
            for j in range(1 if th in (0.0, math.pi) else seg):
                ph = 2 * math.pi * j / seg
                d = np.array([math.sin(th) * math.cos(ph), -math.cos(th), math.sin(th) * math.sin(ph)])
                ring.append(bm.verts.new(tuple(cen + d * r)))
            verts.append(ring)
        for i in range(len(rings) - 1):
            a, b = verts[i], verts[i + 1]
            col = pupil if i == 0 else iris_c if i == 1 else limbal if i == 2 else sclera
            for j in range(seg):
                if len(a) == 1:
                    f = bm.faces.new((a[0], b[(j + 1) % seg], b[j]))
                elif len(b) == 1:
                    f = bm.faces.new((a[j], a[(j + 1) % seg], b[0]))
                else:
                    f = bm.faces.new((a[j], a[(j + 1) % seg], b[(j + 1) % seg], b[j]))
                colors[f] = col
    # Open cap: orient by hand so normals face out of the eye centre.
    for f in bm.faces:
        cen = np.array([np.sign(f.calc_center_median().x) * EYE_X, EYE_Y, EYE_Z])
        f.normal_update()
        if np.dot(np.array(f.normal), np.array(f.calc_center_median()) - cen) < 0:
            f.normal_flip()
    col_layer = bm.loops.layers.float_color.new("Col")
    for f in bm.faces:
        for loop in f.loops:
            loop[col_layer] = colors[f]
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new("HeroEyes", me)
    bpy.context.scene.collection.objects.link(obj)
    obj.vertex_groups.new(name="Head").add(list(range(len(me.vertices))), 1.0, "REPLACE")
    for p in me.polygons:
        p.use_smooth = True
    _tag(obj, PART_EYE)
    return obj


def smooth_organic(obj):
    """Head, eyes and hair are decimated organic surfaces: no angle-based hard edges on them."""
    me = obj.data
    part = me.attributes["hero_part"].data
    sharp = me.attributes.get("sharp_edge")
    if sharp is None:
        return
    organic = {p.index for p in me.polygons if part[p.index].value in ORGANIC}
    edge_faces = {}
    for p in me.polygons:
        for k in p.edge_keys:
            edge_faces.setdefault(k, []).append(p.index)
    keys = {e.key: e.index for e in me.edges}
    for k, fs in edge_faces.items():
        if all(f in organic for f in fs):
            sharp.data[keys[k]].value = False


def boost_texels(obj, scale=None):
    """Give head and eye UV islands more texture space than the body (scale is linear per hero_part)."""
    scale = scale or {PART_HEAD: 3.0, PART_EYE: 10.0, PART_HAIR: 2.0, PART_HAND: 2.2, PART_BOOT: 3.2}
    me = obj.data
    part = me.attributes["hero_part"].data
    uv = me.uv_layers.active.data
    # Body texel density (UV length per metre) as the reference for the planar eye projection.
    uv_area = geo_area = 0.0
    for poly in me.polygons:
        if part[poly.index].value == 0:
            pts = [uv[li].uv for li in poly.loop_indices]
            uv_area += abs(sum(a.x * b.y - b.x * a.y for a, b in zip(pts, pts[1:] + pts[:1]))) / 2
            geo_area += poly.area
    dens = math.sqrt(uv_area / geo_area)
    for poly in me.polygons:
        p = part[poly.index].value
        k = scale.get(p)
        if p == PART_EYE:
            # Eyes: front-facing planar projection, so the pupil and iris stay round and undistorted.
            for li in poly.loop_indices:
                co = me.vertices[me.loops[li].vertex_index].co
                s = 1.0 if co.x > 0 else -1.0
                uv[li].uv = ((s * (co.x - s * EYE_X) + (3 * EYE_R if s > 0 else 0)) * dens * k,
                             (co.z - EYE_Z) * dens * k)
        elif k:
            for li in poly.loop_indices:
                uv[li].uv = uv[li].uv * k
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.pack_islands(margin=0.004, rotate=True, margin_method="FRACTION", shape_method="CONCAVE")
    bpy.ops.object.mode_set(mode="OBJECT")
