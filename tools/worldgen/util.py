"""Numeric helpers: deterministic noise, filters, signed distance fields, splines."""
import math
import numpy as np

_M = 0xFFFFFFFF


def smoothstep(t):
    t = np.clip(t, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _hash01(ix, iz, seed):
    h = ((ix & _M) * 374761393 + (iz & _M) * 668265263 + (seed & _M) * 2246822519) & _M
    h = ((h ^ (h >> 13)) * 1274126177) & _M
    h = h ^ (h >> 16)
    return h / 4294967296.0


def value_noise(X, Z, wavelength, seed):
    """Smooth value noise in [0, 1]; coordinates in metres, independent of map size."""
    x = np.asarray(X, dtype=np.float64) / wavelength
    z = np.asarray(Z, dtype=np.float64) / wavelength
    ix = np.floor(x).astype(np.int64)
    iz = np.floor(z).astype(np.int64)
    fx = x - ix
    fz = z - iz
    ux = fx * fx * fx * (fx * (fx * 6 - 15) + 10)
    uz = fz * fz * fz * (fz * (fz * 6 - 15) + 10)
    a = _hash01(ix, iz, seed)
    b = _hash01(ix + 1, iz, seed)
    c = _hash01(ix, iz + 1, seed)
    d = _hash01(ix + 1, iz + 1, seed)
    return (a + (b - a) * ux) + ((c + (d - c) * ux) - (a + (b - a) * ux)) * uz


def fbm(X, Z, wavelength, octaves, seed, persistence=0.5, lacunarity=2.0):
    """Fractal noise normalised to roughly [-1, 1]."""
    total = np.zeros(np.shape(X))
    amp, norm, wl = 1.0, 0.0, wavelength
    for o in range(octaves):
        total += amp * (value_noise(X, Z, wl, seed + o * 101) * 2 - 1)
        norm += amp
        amp *= persistence
        wl /= lacunarity
    return total / norm


def ridged(X, Z, wavelength, octaves, seed, persistence=0.5, lacunarity=2.0):
    """Ridged multifractal in [0, 1]; sharp crests."""
    total = np.zeros(np.shape(X))
    amp, norm, wl = 1.0, 0.0, wavelength
    for o in range(octaves):
        n = 1.0 - np.abs(value_noise(X, Z, wl, seed + o * 131) * 2 - 1)
        total += amp * n * n
        norm += amp
        amp *= persistence
        wl /= lacunarity
    return total / norm


def gauss_kernel(sigma):
    r = max(1, int(math.ceil(sigma * 3)))
    k = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma) ** 2)
    return k / k.sum(), r


def blur(a, sigma_px):
    """Separable gaussian blur with edge replication."""
    if sigma_px <= 0.05:
        return a
    k, r = gauss_kernel(sigma_px)
    out = np.pad(a, ((0, 0), (r, r)), mode="edge")
    acc = np.zeros_like(a)
    for i, w in enumerate(k):
        acc += w * out[:, i:i + a.shape[1]]
    out = np.pad(acc, ((r, r), (0, 0)), mode="edge")
    acc2 = np.zeros_like(a)
    for i, w in enumerate(k):
        acc2 += w * out[i:i + a.shape[0], :]
    return acc2


def smooth1d(a, sigma):
    if sigma <= 0.05:
        return a.copy()
    k, r = gauss_kernel(sigma)
    p = np.pad(a, (r, r), mode="edge")
    return np.convolve(p, k, mode="valid")


def bilinear(grid, res, x, z):
    """Sample a pixel-centre grid (row = z) at world coordinates."""
    nz, nx = grid.shape
    u = np.clip(np.asarray(x) / res - 0.5, 0, nx - 1.0001)
    v = np.clip(np.asarray(z) / res - 0.5, 0, nz - 1.0001)
    i = np.floor(u).astype(int)
    j = np.floor(v).astype(int)
    fu, fv = u - i, v - j
    return ((grid[j, i] * (1 - fu) + grid[j, i + 1] * fu) * (1 - fv)
            + (grid[j + 1, i] * (1 - fu) + grid[j + 1, i + 1] * fu) * fv)


def catmull_rom(points, closed=False, per_seg=24):
    p = np.asarray(points, dtype=np.float64)
    if len(p) < 3:
        return p
    ext = np.vstack([p[0] * 2 - p[1], p, p[-1] * 2 - p[-2]])
    out = []
    t = np.linspace(0, 1, per_seg, endpoint=False)[:, None]
    for i in range(1, len(ext) - 2):
        p0, p1, p2, p3 = ext[i - 1], ext[i], ext[i + 1], ext[i + 2]
        out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t ** 2
                          + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    out.append(p[-1][None, :])
    return np.vstack(out)


def resample(points, step):
    """Uniform arclength resampling of a polyline. Returns (pts, s)."""
    p = np.asarray(points, dtype=np.float64)
    seg = np.hypot(*(np.diff(p, axis=0).T))
    s = np.concatenate([[0], np.cumsum(seg)])
    n = max(2, int(round(s[-1] / step)) + 1)
    si = np.linspace(0, s[-1], n)
    return np.stack([np.interp(si, s, p[:, 0]), np.interp(si, s, p[:, 1])], axis=1), si


def smooth_path(points, step, sigma_m=0.0):
    dense = catmull_rom(points)
    pts, s = resample(dense, step)
    return pts, s


def dist_to_polyline(X, Z, pts):
    best = np.full(np.shape(X), np.inf)
    for a, b in zip(pts[:-1], pts[1:]):
        ab = b - a
        l2 = float(ab @ ab) or 1e-9
        t = np.clip(((X - a[0]) * ab[0] + (Z - a[1]) * ab[1]) / l2, 0, 1)
        d = np.hypot(X - (a[0] + t * ab[0]), Z - (a[1] + t * ab[1]))
        best = np.minimum(best, d)
    return best


def poly_sdf(X, Z, poly):
    """Signed distance to a polygon: negative inside."""
    p = np.asarray(poly, dtype=np.float64)
    q = np.vstack([p, p[:1]])
    d = dist_to_polyline(X, Z, q)
    inside = np.zeros(np.shape(X), dtype=bool)
    for a, b in zip(q[:-1], q[1:]):
        cond = (a[1] > Z) != (b[1] > Z)
        xint = a[0] + (Z - a[1]) * (b[0] - a[0]) / (b[1] - a[1] + 1e-12)
        inside ^= cond & (X < xint)
    return np.where(inside, -d, d)


def circle_sdf(X, Z, c, r):
    return np.hypot(X - c[0], Z - c[1]) - r


def rect_sdf(X, Z, c, size, yaw_deg=0.0):
    """Signed distance to an oriented rectangle (size = [x-extent, z-extent]); negative inside."""
    yaw = math.radians(yaw_deg)
    dx, dz = X - c[0], Z - c[1]
    u = dx * math.cos(yaw) - dz * math.sin(yaw)
    v = dx * math.sin(yaw) + dz * math.cos(yaw)
    qx = np.abs(u) - size[0] / 2
    qz = np.abs(v) - size[1] / 2
    return np.hypot(np.maximum(qx, 0), np.maximum(qz, 0)) + np.minimum(np.maximum(qx, qz), 0)


def stamp_nearest(nz, nx, res, pts, rad, attrs):
    """For every pixel, the nearest sample point within its radius and that sample's attributes."""
    rad = np.broadcast_to(np.asarray(rad, dtype=float), (len(pts),))
    best = np.full((nz, nx), np.inf)
    out = {k: np.zeros((nz, nx)) for k in attrs}
    for i in range(len(pts)):
        x, z = pts[i]
        r = rad[i]
        i0, i1 = max(int((x - r) / res), 0), min(int((x + r) / res) + 1, nx)
        j0, j1 = max(int((z - r) / res), 0), min(int((z + r) / res) + 1, nz)
        if i0 >= i1 or j0 >= j1:
            continue
        xs = (np.arange(i0, i1) + 0.5) * res
        zs = (np.arange(j0, j1) + 0.5) * res
        d = np.hypot(xs[None, :] - x, zs[:, None] - z)
        sl = (slice(j0, j1), slice(i0, i1))
        m = (d < best[sl]) & (d <= r)
        best[sl] = np.where(m, d, best[sl])
        for k, v in attrs.items():
            out[k][sl] = np.where(m, v[i], out[k][sl])
    return best, out


def stamp_blend(nz, nx, res, pts, hw, shoulder, h, dl):
    """Smooth road influence: returns (influence 0..1, flat road height, cut/fill offset, nearest distance).
    Overlapping stretches of road (hairpins) are averaged instead of switching at a Voronoi seam."""
    r = hw + shoulder
    infl = np.zeros((nz, nx))
    sw = np.zeros((nz, nx))
    swh = np.zeros((nz, nx))
    swd = np.zeros((nz, nx))
    best = np.full((nz, nx), np.inf)
    for i in range(len(pts)):
        x, z = pts[i]
        i0, i1 = max(int((x - r) / res), 0), min(int((x + r) / res) + 1, nx)
        j0, j1 = max(int((z - r) / res), 0), min(int((z + r) / res) + 1, nz)
        if i0 >= i1 or j0 >= j1:
            continue
        xs = (np.arange(i0, i1) + 0.5) * res
        zs = (np.arange(j0, j1) + 0.5) * res
        d = np.hypot(xs[None, :] - x, zs[:, None] - z)
        sl = (slice(j0, j1), slice(i0, i1))
        w = np.where(d <= r, 1 - smoothstep((d - hw) / shoulder), 0.0)
        infl[sl] = np.maximum(infl[sl], w)
        a = w ** 4
        sw[sl] += a
        swh[sl] += a * h[i]
        swd[sl] += a * dl[i]
        best[sl] = np.minimum(best[sl], d)
    den = np.maximum(sw, 1e-12)
    return infl, swh / den, swd / den, best


# bridge_stone_large (client kit): 24 m abutment to abutment, deck flat +2.0 m over the middle 16 m, 4 m ramps at both ends
BRIDGE_ARCH = {"bridge_wood": {"length": 8.0, "width": 2.4, "rise": 0.8, "flat": 4.0, "ramp": 2.0, "sx": (0.6, 2.0)},
               "bridge_stone": {"length": 12.0, "width": 3.0, "rise": 1.2, "flat": 6.0, "ramp": 3.0, "sx": (0.6, 2.0)},
               "bridge_stone_large": {"length": 24.0, "width": 6.0, "rise": 2.0, "flat": 16.0, "ramp": 4.0,
                                      "sx": (0.75, 1.5)}}
