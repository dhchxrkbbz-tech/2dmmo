"""Island coastline: polygon generation (design time) and terrain shaping (build time).

layout.json `island`: {level, beach_m, cliff_m, coast, walk_bounds}. `level` = sea surface y; `coast` = closed polygon
(about 720 [x, z] vertices, metres) of the shoreline; land is inside, sea outside. Outside the coast the terrain falls
to a sea floor (cliffs where the land is high, a sand beach of `beach_m` where it is low); the sea is wherever the
signed distance to the coast is > 0 and the ground is below `level`, written into the water raster (water.png / .r16:
surface y = terrain y + depth = level) and water.json `sea` {level, coast}.

features.json `walk_bounds`: closed polygon [[x, z], ...] (metres, ~120 vertices, not repeating the first vertex), the
coast pushed 25 m seaward and clipped to the map rectangle. The server forbids movement outside it.
"""
import math
import numpy as np
from PIL import Image
from util import smoothstep, fbm, poly_sdf

BINS = 720


def _ring_filter(a, k, fn):
    n = len(a)
    idx = (np.arange(n)[:, None] + np.arange(-k, k + 1)[None, :]) % n
    return fn(a[idx], axis=1)


def _ring_smooth(a, sigma):
    r = int(sigma * 4)
    w = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma) ** 2)
    w /= w.sum()
    n = len(a)
    idx = (np.arange(n)[:, None] + np.arange(-r, r + 1)[None, :]) % n
    return (a[idx] * w).sum(axis=1)


def _edge_radius(c, th, W, D):
    dx, dz = np.cos(th), np.sin(th)
    with np.errstate(divide="ignore"):
        tx = np.where(dx > 0, (W - c[0]) / dx, np.where(dx < 0, -c[0] / dx, np.inf))
        tz = np.where(dz > 0, (D - c[1]) / dz, np.where(dz < 0, -c[1] / dz, np.inf))
    return np.minimum(tx, tz)


def content_points(items, step=10.0):
    """Densified (x, z) samples of polylines / points; each item is a list of [x, z] (a single point is a 1-list)."""
    out = []
    for it in items:
        p = np.asarray(it, float)
        if len(p) == 1:
            out.append(p[0])
            continue
        for a, b in zip(p[:-1], p[1:]):
            n = max(int(np.hypot(*(b - a)) / step), 1)
            out.extend(a + (b - a) * k / n for k in range(n))
        out.append(p[-1])
    return np.array(out)


def make_coast(size, content, seed, margin=30.0, edge_min=12.0):
    """Radial (star-shaped about the map centre) irregular coastline that keeps `margin` m around all content points.
    Returns (coast polygon [[x, z]...] (BINS vertices), radii, centre)."""
    W, D = size
    c = np.array([W / 2, D / 2])
    th = (np.arange(BINS) + 0.5) / BINS * math.tau
    r_edge = _edge_radius(c, th, W, D)
    rng = np.random.default_rng(seed)
    wob = np.zeros(BINS)
    for f, amp in [(3, 24.0), (5, 22.0), (8, 16.0), (13, 11.0), (21, 7.0), (34, 4.5), (55, 3.0)]:
        wob += amp * np.sin(f * th + rng.uniform(0, math.tau))
    ex, ez = c[0] + r_edge * np.cos(th), c[1] + r_edge * np.sin(th)
    dcorner = np.minimum(np.hypot(ex, ez), np.minimum(np.hypot(W - ex, ez), np.minimum(np.hypot(ex, D - ez), np.hypot(W - ex, D - ez))))
    base = 62.0 + wob * 0.9 + 190.0 * np.exp(-(dcorner / 210.0) ** 2)
    r = r_edge - np.maximum(base, 26.0)
    d = content - c
    ang = np.mod(np.arctan2(d[:, 1], d[:, 0]), math.tau)
    rc = np.full(BINS, -np.inf)
    bi = np.minimum((ang / math.tau * BINS).astype(int), BINS - 1)
    np.maximum.at(rc, bi, np.hypot(d[:, 0], d[:, 1]) + margin)
    rc = np.where(np.isfinite(rc), rc, 0.0)
    rcf = _ring_filter(rc, 5, np.max)
    cap = r_edge - edge_min
    for _ in range(3):
        r = np.minimum(np.maximum(r, rcf), cap)
        r = _ring_smooth(r, 2.5)
    r = np.maximum(r, _ring_filter(rc, 1, np.max))
    r = np.minimum(r, np.maximum(cap, _ring_filter(rc, 1, np.max)))
    poly = np.stack([c[0] + r * np.cos(th), c[1] + r * np.sin(th)], axis=1)
    return poly, r, c


def offset_polygon(r, c, off, size, every=6):
    """walk_bounds: the coast pushed `off` m seaward, clipped to the map rectangle, every `every` bins."""
    th = (np.arange(BINS) + 0.5) / BINS * math.tau
    rr = _ring_smooth(r + off, 3.0)[::every]
    t = th[::every]
    x = np.clip(c[0] + rr * np.cos(t), 1.0, size[0] - 1.0)
    z = np.clip(c[1] + rr * np.sin(t), 1.0, size[1] - 1.0)
    return [[round(float(a), 1), round(float(b), 1)] for a, b in zip(x, z)]


def sea_sdf(layout, X, Z, res, seed):
    """Signed distance to the coast (m, positive offshore) on the (X, Z) grid, with a small warp for a natural shoreline."""
    isl = layout["island"]
    k = 4
    nz, nx = X.shape
    cx = (np.arange(nx // k) + 0.5) * res * k
    cz = (np.arange(nz // k) + 0.5) * res * k
    CX, CZ = np.meshgrid(cx, cz)
    s = poly_sdf(CX, CZ, isl["coast"]).astype(np.float32)
    s = np.asarray(Image.fromarray(s, "F").resize((nx, nz), Image.BILINEAR), dtype=np.float64)
    return s + 5.0 * fbm(X, Z, 38.0, 3, seed + 4100) + 3.0 * fbm(X, Z, 11.0, 2, seed + 4200)


def apply_island(layout, X, Z, H, res, river_edge, seed):
    """Reshape the terrain into an island. Returns (H, t, sea_edge, level): t = signed distance to the coast
    (positive offshore); sea water is wherever t > 0 and H < level."""
    isl = layout["island"]
    level, bm, cl = isl["level"], isl.get("beach_m", 14.0), isl.get("cliff_m", 9.0)
    t = sea_sdf(layout, X, Z, res, seed)
    hi = smoothstep((H - level - 2.0) / 6.0)
    rv = smoothstep(np.minimum(river_edge, 1e3) / 8.0)
    tin = np.maximum(-t, 0.0)
    beach = level + 0.3 + 0.075 * tin
    bw = smoothstep(tin / bm)
    low = beach * (1 - bw) + np.maximum(H, level + 0.3) * bw
    low = H + (low - H) * rv
    h_in = low + (H - low) * hi
    h0 = (level + 0.3) + (H - (level + 0.3)) * hi
    to = np.maximum(t, 0.0)
    floor = level - 0.3 - 0.07 * to - 6.5 * smoothstep(to / 150.0) - 0.8 * (fbm(X, Z, 70.0, 2, seed + 4300) * 0.5 + 0.5)
    w = 1 - smoothstep(to / (3.0 + cl * hi))
    h_off = floor + (h0 - floor) * w
    H = np.where(t <= 0, h_in, h_off)
    sea_edge = np.where(t > 0, 0.0, tin + 1.6)
    return H, t, sea_edge, level
