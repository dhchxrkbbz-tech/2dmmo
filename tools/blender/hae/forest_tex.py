"""Forest kit textures (C-071a). Pure numpy + PIL, run with the system python (not Blender):
    python tools/blender/hae/forest_tex.py [bark|moss|leaf|plants|floor ...]
Writes client/assets/generated/props/forest_*.webp. Bark / moss / floor are seamless tiles (albedo sRGB, normal
OpenGL +Y, ORM = R AO, G roughness, B height); leaf and plant atlases are RGBA (alpha = leaf mask)."""
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

OUT = Path(__file__).resolve().parents[3] / "client" / "assets" / "generated" / "props"
RNG = np.random.default_rng


def hexc(h):
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)], np.float32)


def sstep(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def pnoise(size, sx, sy, seed, beta=2.0, mn=0.0):
    """Seamless band-limited noise in 0..1. sx, sy: cycles across the tile of the dominant feature (anisotropic)."""
    r = RNG(seed)
    w = r.standard_normal((size, size)).astype(np.float32)
    f = np.fft.fft2(w)
    fy = np.fft.fftfreq(size)[:, None] * size
    fx = np.fft.fftfreq(size)[None, :] * size
    amp = 1.0 / (1.0 + (fx / sx) ** 2 + (fy / sy) ** 2) ** (beta / 2)
    amp[0, 0] = 0
    if mn:
        amp *= 1 - np.exp(-((fx / max(mn, 1)) ** 2 + (fy / max(mn, 1)) ** 2))
    n = np.fft.ifft2(f * amp).real
    n -= n.mean()
    n /= max(np.percentile(np.abs(n), 97), 1e-6)
    return np.clip(n * 0.5 + 0.5, 0, 1).astype(np.float32)


def warp(img, dx, dy):
    """Seamless domain warp of a 2D (or HxWxC) array by pixel offsets."""
    s = img.shape[0]
    yy, xx = np.mgrid[0:s, 0:s].astype(np.float32)
    x = xx + dx
    y = yy + dy
    x0 = np.floor(x).astype(np.int64)
    y0 = np.floor(y).astype(np.int64)
    fx = x - x0
    fy = y - y0
    x0 %= s
    y0 %= s
    x1 = (x0 + 1) % s
    y1 = (y0 + 1) % s
    if img.ndim == 3:
        fx = fx[..., None]
        fy = fy[..., None]
    a = img[y0, x0] * (1 - fx) + img[y0, x1] * fx
    b = img[y1, x0] * (1 - fx) + img[y1, x1] * fx
    return a * (1 - fy) + b * fy


def voronoi(size, nx, ny, seed, jitter=0.9):
    """Seamless Voronoi: returns F1, F2 (in cell widths of the x axis) and the id of the nearest cell."""
    r = RNG(seed)
    px = (np.arange(nx)[None, :] + 0.5 + (r.random((ny, nx)) - 0.5) * jitter) / nx
    py = (np.arange(ny)[:, None] + 0.5 + (r.random((ny, nx)) - 0.5) * jitter) / ny
    uu = (np.arange(size, dtype=np.float32) + 0.5) / size
    X, Y = np.meshgrid(uu, uu)
    f1 = np.full((size, size), 9.0, np.float32)
    f2 = np.full((size, size), 9.0, np.float32)
    cid = np.zeros((size, size), np.int32)
    cx = np.floor(X * nx).astype(np.int32)
    cy = np.floor(Y * ny).astype(np.int32)
    for oy in (-1, 0, 1):
        for ox in (-1, 0, 1):
            gx = cx + ox
            gy = cy + oy
            wx = (gx // nx)
            wy = (gy // ny)
            ix = gx % nx
            iy = gy % ny
            qx = px[iy, ix] + wx
            qy = py[iy, ix] + wy
            d = np.sqrt(((X - qx) * nx) ** 2 + ((Y - qy) * ny) ** 2)
            closer = d < f1
            f2 = np.where(closer, f1, np.minimum(f2, d))
            cid = np.where(closer, iy * nx + ix, cid)
            f1 = np.where(closer, d, f1)
    return f1, f2, cid


def blur(a, s):
    from numpy.fft import fft2, ifft2
    n = a.shape[0]
    fy = np.fft.fftfreq(n)[:, None]
    fx = np.fft.fftfreq(n)[None, :]
    g = np.exp(-2 * (math.pi * s) ** 2 * (fx ** 2 + fy ** 2))
    if a.ndim == 3:
        return np.stack([ifft2(fft2(a[..., i]) * g).real for i in range(a.shape[2])], -1).astype(np.float32)
    return ifft2(fft2(a) * g).real.astype(np.float32)


def normal_from_height(h, strength):
    gx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * 0.5
    gy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * 0.5
    n = np.stack([-gx * strength, gy * strength, np.ones_like(h)], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    return n * 0.5 + 0.5


def cavity(h, r=6):
    return np.clip((blur(h, r) - h) * 4.0 + 0.5, 0, 1)


def save(arr, name, lossless=False, q=90):
    arr = np.clip(arr, 0, 1)
    a = (arr * 255 + 0.5).astype(np.uint8)
    mode = "RGBA" if a.shape[-1] == 4 else "RGB"
    p = OUT / name
    Image.fromarray(a, mode).save(p, "WEBP", quality=q, lossless=lossless, method=4)
    print("wrote", name, p.stat().st_size // 1024, "KB")


def to_linear_pack(rgb):
    return np.clip(rgb, 0, 1)


def ramp(t, stops):
    """stops: list of (pos, hex). t array -> rgb."""
    t = np.clip(t, 0, 1)
    out = np.zeros(t.shape + (3,), np.float32)
    cols = [hexc(c) for _, c in stops]
    pos = [p for p, _ in stops]
    for i in range(len(stops) - 1):
        m = (t >= pos[i]) & (t <= pos[i + 1])
        u = ((t - pos[i]) / (pos[i + 1] - pos[i]))[..., None]
        out = np.where(m[..., None], cols[i] * (1 - u) + cols[i + 1] * u, out)
    return out


# ------------------------------------------------------------------ bark


def bark_furrow(size=2048):
    """Long continuous vertical furrows that fork and pinch, rounded ridges, grey lichen flecks."""
    wx = (pnoise(size, 2.5, 1.2, 12) - 0.5) * size * 0.035
    wy = (pnoise(size, 6, 3, 11) - 0.5) * size * 0.05
    n = pnoise(size, 13, 0.8, 13, beta=3.2, mn=5)
    n = warp(n, wx, wy)
    s = (n - 0.5) * 2
    gw = 0.22 + 0.16 * pnoise(size, 3, 2, 14)
    groove = sstep(np.abs(s), 0.0, gw)
    groove = 1 - (1 - groove) ** 2.2
    n2 = pnoise(size, 14, 0.7, 15, beta=3.0, mn=5)
    n2 = warp(n2, wx * 1.5, wy)
    s2 = (n2 - 0.5) * 2
    groove2 = sstep(np.abs(s2), 0.0, 0.16) * 0.7 + 0.3
    pinch = sstep(pnoise(size, 8, 5, 16), 0.5, 0.75)
    groove = groove * (1 - pinch * 0.7 * (1 - groove2))
    ridge = pnoise(size, 60, 5, 17, beta=1.6, mn=14)
    cross = sstep(np.abs(pnoise(size, 6, 40, 18, beta=2.0, mn=12) - 0.5) * 2, 0.0, 0.06)
    h = groove ** 0.9 * (0.55 + 0.45 * ridge) * (0.8 + 0.2 * cross)
    f1, f2, cid = voronoi(size, 11, 2, 51, 1.0)
    wob = (pnoise(size, 16, 3, 52, mn=3) - 0.5) * 0.5
    cells = sstep(f2 - f1 + wob, 0.04, 0.55) ** 0.8
    h = 0.45 * h + 0.55 * cells * (0.7 + 0.3 * ridge)
    h = blur(h, 0.35)
    h = np.clip(h + (h - blur(h, 2.2)) * 1.6, 0, 1.4)
    h += (pnoise(size, 500, 120, 19, beta=0.7, mn=120) - 0.5) * 0.08
    h = (h - h.min()) / (h.max() - h.min())
    tone = pnoise(size, 2.0, 1.5, 20)
    lich = sstep(pnoise(size, 9, 5, 21, beta=2.4), 0.68, 0.76) * sstep(h, 0.5, 0.85)
    col = ramp(h ** 0.85, [(0.0, "#0c0807"), (0.3, "#21150f"), (0.65, "#4a3326"), (1.0, "#6b5040")])
    col *= (0.86 + 0.28 * tone)[..., None]
    col = col * (1 - lich[..., None] * 0.5) + hexc("#6f7664") * (lich[..., None] * 0.5) * (0.5 + 0.5 * h[..., None])
    return col, h


def bark_plate(size=2048):
    """Deep irregular oak-like fissures that run along the trunk, branch and merge; broad rounded ridges, rare cross cracks."""
    wx = (pnoise(size, 3, 1.5, 61) - 0.5) * size * 0.07
    wy = (pnoise(size, 5, 2.5, 62) - 0.5) * size * 0.10
    sa = (warp(pnoise(size, 6.5, 0.8, 63, beta=3.0, mn=2), wx, wy) - 0.5) * 2
    sb = (warp(pnoise(size, 12, 1.2, 64, beta=3.0, mn=4), wx * 1.4, wy * 1.2) - 0.5) * 2
    sc = (warp(pnoise(size, 4, 0.6, 65, beta=3.0, mn=1.5), wx * 0.7, wy * 0.8) - 0.5) * 2
    ha = sstep(np.abs(sa), 0.0, 0.2) ** 0.6
    mb = sstep(pnoise(size, 3, 2, 66), 0.4, 0.6)
    hb = 1 - (1 - sstep(np.abs(sb), 0.0, 0.2) ** 0.7) * mb
    mc = sstep(pnoise(size, 2, 2, 67), 0.45, 0.65)
    hc = 1 - (1 - sstep(np.abs(sc), 0.0, 0.26) ** 0.7) * mc
    h = np.minimum(np.minimum(ha, hb), hc)
    crk = sstep(np.abs(pnoise(size, 3, 30, 68, beta=2.0, mn=12) - 0.5) * 2, 0.0, 0.05)
    crk = 1 - (1 - crk) * sstep(pnoise(size, 5, 5, 69), 0.66, 0.8)
    h = np.minimum(h, 0.35 + 0.65 * crk)
    lump = 0.8 + 0.2 * pnoise(size, 6, 3, 70)
    fiber = pnoise(size, 140, 6, 71, beta=1.4, mn=40)
    flake = pnoise(size, 40, 10, 74, beta=1.6, mn=14)
    h = h * lump * (0.78 + 0.12 * fiber + 0.2 * flake)
    h = np.clip(h + (h - blur(h, 3.0)) * 0.8, 0, 1.4)
    h = (h - h.min()) / (h.max() - h.min())
    tone = pnoise(size, 2.0, 1.5, 72)
    lich = sstep(pnoise(size, 8, 6, 73, beta=2.4), 0.7, 0.78) * sstep(h, 0.6, 0.9)
    col = ramp(h ** 0.9, [(0.0, "#0c0907"), (0.2, "#261b15"), (0.55, "#54433a"), (1.0, "#8a7459")])
    col *= (0.84 + 0.32 * tone)[..., None] * (0.93 + 0.14 * fiber[..., None])
    col = col * (1 - lich[..., None] * 0.4) + hexc("#6c7260") * (lich[..., None] * 0.4) * (0.5 + 0.5 * h[..., None])
    return col, h


def pack_surface(prefix, col, h, nstr, rough=(0.92, 0.7), orm_size=1024):
    size = h.shape[0]
    save(col, f"{prefix}_albedo.webp", q=92)
    save(normal_from_height(h, nstr), f"{prefix}_normal.webp", q=92)
    cav = cavity(h, 7)
    ao = np.clip(0.35 + 0.65 * (0.55 * h + 0.45 * cav), 0, 1)
    g = rough[0] + (rough[1] - rough[0]) * h
    orm = np.stack([ao, g, h], -1)
    if orm_size != size:
        k = size // orm_size
        orm = orm.reshape(orm_size, k, orm_size, k, 3).mean((1, 3))
    save(orm, f"{prefix}_orm.webp", q=92)


# ------------------------------------------------------------------ moss and floor


def moss_tile(size=1024):
    big = pnoise(size, 6, 6, 31)
    clump = pnoise(size, 26, 26, 32, beta=1.8, mn=8)
    fine = pnoise(size, 180, 180, 33, beta=1.0, mn=60)
    f1, f2, cid = voronoi(size, 34, 34, 34, 1.0)
    dome = 1 - np.clip(f1 / 0.9, 0, 1)
    h = 0.45 * dome ** 0.8 + 0.35 * clump + 0.2 * fine
    h = (h - h.min()) / (h.max() - h.min())
    col = ramp(h, [(0.0, "#121a0e"), (0.4, "#26371b"), (0.75, "#3f5527"), (1.0, "#62743a")])
    dead = sstep(pnoise(size, 9, 9, 35), 0.62, 0.74)[..., None]
    col = col * (1 - dead * 0.6) + hexc("#4b4326") * dead * 0.6 * (0.6 + 0.6 * h[..., None])
    col *= (0.75 + 0.5 * big)[..., None]
    col = np.where((big > 0.6)[..., None], col * np.array([0.92, 1.0, 1.1], np.float32), col)
    return col, h


def floor_tile(size=1024):
    r = RNG(41)
    base = pnoise(size, 5, 5, 42)
    fine = pnoise(size, 200, 200, 43, beta=1.1, mn=50)
    img = Image.new("RGB", (size * 2, size * 2), "#2a1d12")
    hh = Image.new("L", (size * 2, size * 2))
    d = ImageDraw.Draw(img)
    dh = ImageDraw.Draw(hh)
    pal = ["#3b2a1b", "#4c3620", "#5a4326", "#33301a", "#2a3318", "#5f3d20", "#6c5530"]
    for i in range(1100):
        x, y = r.random() * size, r.random() * size
        L = r.uniform(18, 52)
        W = L * r.uniform(0.32, 0.55)
        a = r.uniform(0, math.tau)
        col = pal[r.integers(len(pal))]
        pts = []
        for k in range(14):
            t = k / 13
            w = W * math.sin(math.pi * t ** 0.85) / 2
            pts.append((t * L, -w))
        for k in range(13, -1, -1):
            t = k / 13
            w = W * math.sin(math.pi * t ** 0.85) / 2
            pts.append((t * L, w))
        ca, sa = math.cos(a), math.sin(a)
        for ox in (-size, 0, size):
            for oy in (-size, 0, size):
                P = [((x + ox + px * ca - py * sa) * 2 + 0, (y + oy + px * sa + py * ca) * 2) for px, py in pts]
                d.polygon(P, fill=col)
                dh.polygon(P, fill=int(60 + 190 * r.random()))
                P0 = (P[0], P[len(P) // 2 - 1])
                d.line(P0, fill="#241a10", width=2)
    twig = ImageDraw.Draw(img)
    for i in range(70):
        x, y = r.random() * size, r.random() * size
        a = r.uniform(0, math.tau)
        L = r.uniform(30, 120)
        for ox in (-size, 0, size):
            for oy in (-size, 0, size):
                P = ((x + ox) * 2, (y + oy) * 2), ((x + ox + math.cos(a) * L) * 2, (y + oy + math.sin(a) * L) * 2)
                twig.line(P, fill="#2a1d12", width=int(r.uniform(3, 7)))
                dh.line(P, fill=230, width=int(r.uniform(3, 7)))
    img = img.resize((size * 2 // 2, size * 2 // 2), Image.LANCZOS).crop((0, 0, size, size)) if False else img.resize((size, size), Image.LANCZOS)
    hh = hh.resize((size, size), Image.LANCZOS)
    col = np.asarray(img, np.float32) / 255
    h = np.asarray(hh, np.float32) / 255
    h = blur(h, 0.8) * 0.8 + fine * 0.1 + base * 0.1
    moss = sstep(pnoise(size, 7, 7, 44), 0.6, 0.72)[..., None]
    col = col * (1 - moss * 0.6) + hexc("#2c4018") * moss * 0.6 * (0.7 + 0.5 * fine[..., None])
    col *= (0.75 + 0.5 * base)[..., None]
    return col, h


# ------------------------------------------------------------------ painted sprites (leaf / plants atlases)


class Cell:
    """RGB + alpha painting surface with 3x supersampling."""
    SS = 3

    def __init__(self, w, h, bg):
        self.w, self.h = w, h
        self.rgb = Image.new("RGB", (w * self.SS, h * self.SS), bg)
        self.a = Image.new("L", (w * self.SS, h * self.SS), 0)
        self.d = ImageDraw.Draw(self.rgb)
        self.da = ImageDraw.Draw(self.a)

    def poly(self, pts, col, edge=None):
        P = [(x * self.SS, y * self.SS) for x, y in pts]
        self.d.polygon(P, fill=col)
        self.da.polygon(P, fill=255)
        if edge:
            self.d.line(P + [P[0]], fill=edge, width=max(1, int(self.SS * 0.9)))

    def line(self, pts, col, width, alpha=False):
        P = [(x * self.SS, y * self.SS) for x, y in pts]
        self.d.line(P, fill=col, width=max(1, int(width * self.SS)))
        if alpha:
            self.da.line(P, fill=255, width=max(1, int(width * self.SS)))

    def out(self):
        rgb = np.asarray(self.rgb.resize((self.w, self.h), Image.LANCZOS), np.float32) / 255
        a = np.asarray(self.a.resize((self.w, self.h), Image.LANCZOS), np.float32) / 255
        return rgb, a


def shade(col, k):
    c = np.array(col, np.float32) * k
    return tuple(int(v) for v in np.clip(c, 0, 255))


def leaf_pts(L, W, curl=0.0, n=14, tip=0.8):
    """Ovate leaf outline from (0,0) along +x."""
    up, dn = [], []
    for k in range(n + 1):
        t = k / n
        w = W * (math.sin(math.pi * t ** tip) ** 0.9) * (1 - 0.25 * t)
        bend = curl * t * t * L
        up.append((t * L, bend + w / 2))
        dn.append((t * L, bend - w / 2))
    return up + dn[::-1]


def paint_leaf(cell, x, y, ang, L, W, base, rng, curl=0.0, veins=True, depth=1.0, edge_k=0.55, rib_k=1.35):
    ca, sa = math.cos(ang), math.sin(ang)
    pts = leaf_pts(L, W, curl)
    P = [(x + px * ca - py * sa, y + px * sa + py * ca) for px, py in pts]
    k = depth * rng.uniform(0.85, 1.15)
    col = shade(base, k)
    cell.poly(P, col, edge=shade(base, k * edge_k) if edge_k else None)
    mid = [(x + t * L * ca - (curl * t * t * L) * sa, y + t * L * sa + (curl * t * t * L) * ca) for t in np.linspace(0, 0.95, 6)]
    cell.line(mid, shade(base, k * rib_k), max(0.6, W * 0.06))
    if veins and L > 14:
        for t in (0.25, 0.42, 0.6, 0.78):
            for s in (-1, 1):
                bx = x + t * L * ca - (curl * t * t * L) * sa
                by = y + t * L * sa + (curl * t * t * L) * ca
                w = W * 0.4 * math.sin(math.pi * t ** 0.8)
                ex = bx + (0.16 * L * ca) - s * w * sa
                ey = by + (0.16 * L * sa) + s * w * ca
                cell.line([(bx, by), (ex, ey)], shade(base, k * 1.12), max(0.5, W * 0.03))


LEAF_BASES = [(44, 72, 36), (38, 66, 40), (54, 78, 34), (34, 62, 42), (62, 82, 38), (48, 68, 30)]


def leaf_cluster(seed, S=512, dense=False, n=None):
    """A twig spray: leaves radiate from a branchlet. The background is the mean leaf colour to avoid halos."""
    rng = RNG(seed)
    bg = (40, 66, 34)
    cell = Cell(S, S, bg)
    pal = LEAF_BASES
    cx, cy = S * 0.5, S * 0.5
    n = n or (130 if dense else 70)
    twigs = []
    nt = 7 if dense else 4
    for i in range(nt):
        a = rng.uniform(0, math.tau)
        L = S * rng.uniform(0.25, 0.46)
        twigs.append((a, L))
        pts = [(cx + math.cos(a) * L * t + math.sin(t * 5 + i) * 3, cy + math.sin(a) * L * t + math.cos(t * 4 + i) * 3) for t in np.linspace(0, 1, 8)]
        cell.line(pts, (50, 36, 24), 3.0, alpha=True)
    items = []
    for i in range(n):
        a, L = twigs[rng.integers(len(twigs))]
        t = rng.uniform(0.25, 1.0)
        px = cx + math.cos(a) * L * t
        py = cy + math.sin(a) * L * t
        rot = a + rng.uniform(-1.1, 1.1)
        items.append((rng.random(), px, py, rot))
    items.sort()
    for depth, px, py, rot in items:
        ll = S * rng.uniform(0.11, 0.17)
        paint_leaf(cell, px, py, rot, ll, ll * rng.uniform(0.42, 0.58), pal[rng.integers(len(pal))], rng,
                   curl=rng.uniform(-0.12, 0.12), depth=0.62 + 0.55 * depth)
    rgb, a = cell.out()
    return rgb, a


def leaf_fine(seed, S=512):
    """Opaque fine leaf texture for the inner canopy shell: many small, low-contrast leaves, no outlines."""
    rng = RNG(seed)
    cell = Cell(S, S, (30, 50, 28))
    items = []
    for i in range(1100):
        items.append((rng.random(), rng.uniform(-20, S + 20), rng.uniform(-20, S + 20), rng.uniform(0, math.tau)))
    items.sort()
    for depth, x, y, rot in items:
        ll = S * rng.uniform(0.035, 0.06)
        paint_leaf(cell, x, y, rot, ll, ll * 0.55, LEAF_BASES[rng.integers(len(LEAF_BASES))], rng, veins=False,
                   depth=0.7 + 0.45 * depth, edge_k=0.0, rib_k=1.1)
    return cell.out()


def leaf_fringe(seed, S=512):
    """Ragged leafy mass card: several sub-clumps of small leaves pointing outwards, gaps near the rim,
    inner leaves darker so the card reads as a volume."""
    rng = RNG(seed)
    cell = Cell(S, S, (38, 62, 32))
    nc = int(rng.integers(5, 8))
    clumps = []
    for i in range(nc):
        a = rng.uniform(0, math.tau)
        r = S * rng.uniform(0.08, 0.27) if i else 0.0
        clumps.append((S * 0.5 + math.cos(a) * r, S * 0.5 + math.sin(a) * r * 0.85, S * rng.uniform(0.15, 0.22)))
    items = []
    for cx, cy, cr in clumps:
        for j in range(95):
            ang = rng.uniform(0, math.tau)
            rr = cr * math.sqrt(rng.random())
            x, y = cx + math.cos(ang) * rr, cy + math.sin(ang) * rr
            d = rr / cr
            items.append((d + rng.uniform(-0.15, 0.15), x, y, ang + rng.uniform(-0.5, 0.5), d))
    items.sort(key=lambda t: t[0])
    for _, x, y, rot, d in items:
        ll = S * rng.uniform(0.05, 0.085)
        paint_leaf(cell, x, y, rot, ll, ll * rng.uniform(0.45, 0.6), LEAF_BASES[rng.integers(len(LEAF_BASES))], rng, veins=False,
                   depth=0.62 + 0.5 * d, edge_k=0.8, rib_k=1.15)
    return cell.out()


def strand_cell(seed, w=256, h=512):
    """Hanging ivy / moss strand: thin stem with small leaves and bead-like moss tufts."""
    rng = RNG(seed)
    cell = Cell(w, h, (44, 72, 34))
    x0 = w / 2
    pts = [(x0 + math.sin(t * 7) * 8 + math.sin(t * 17 + seed) * 3, t * h) for t in np.linspace(0.0, 1.0, 40)]
    cell.line(pts, (46, 40, 26), 3.0, alpha=True)
    for i in range(60):
        t = rng.uniform(0.02, 0.98)
        px = x0 + math.sin(t * 7) * 8 + math.sin(t * 17 + seed) * 3
        py = t * h
        side = rng.choice((-1, 1))
        ang = (math.pi / 2) + side * rng.uniform(0.7, 1.5)
        ll = rng.uniform(18, 34) * (1.1 - 0.5 * t)
        paint_leaf(cell, px, py, ang, ll, ll * 0.7, LEAF_BASES[rng.integers(len(LEAF_BASES))], rng, veins=False, depth=rng.uniform(0.7, 1.2))
    return cell.out()


def fern_frond(kind, seed, w=512, h=1024):
    rng = RNG(seed)
    cell = Cell(w, h, (34, 70, 32))
    cx = w / 2
    base = (40, 84, 36)
    if kind == "sword":
        top = h * 0.03
        stem = [(cx + math.sin(t * 2.0) * 10, h * 0.99 - t * (h * 0.96)) for t in np.linspace(0, 1, 30)]
        cell.line(stem, (36, 56, 28), 5.0, alpha=True)
        for i in range(24):
            t = 0.1 + 0.88 * i / 23
            sx, sy = stem[int(t * 29)]
            L = w * 0.46 * math.sin(math.pi * (0.08 + 0.92 * t) ** 0.7) * (1.0 - 0.08 * t) + 14
            for s in (-1, 1):
                up = 0.95 - 0.35 * t
                ang = math.atan2(-math.sin(up), s * math.cos(up))
                paint_leaf(cell, sx, sy, ang, L, L * 0.15, base, rng, curl=0.09 * s,
                           veins=False, depth=0.78 + 0.4 * t)
    elif kind == "bracken":
        stem = [(cx + math.sin(t * 1.5) * 8, h * 0.99 - t * h * 0.97) for t in np.linspace(0, 1, 30)]
        cell.line(stem, (54, 52, 26), 5.0, alpha=True)
        for i in range(9):
            t = 0.28 + 0.66 * i / 8
            sx, sy = stem[int(t * 29)]
            L = w * 0.47 * (1 - abs(t - 0.5) * 1.1) + 20
            for s in (-1, 1):
                up = 0.9 - 0.3 * t
                ang = math.atan2(-math.sin(up), s * math.cos(up))
                cell.line([(sx, sy), (sx + math.cos(ang) * L, sy + math.sin(ang) * L)], (54, 52, 26), 2.4, alpha=True)
                for j in range(9):
                    u = 0.12 + 0.88 * j / 8
                    px = sx + math.cos(ang) * L * u
                    py = sy + math.sin(ang) * L * u
                    ll = L * 0.3 * (1 - 0.5 * u) + 8
                    paint_leaf(cell, px, py, ang - 0.9, ll, ll * 0.45, (58, 92, 34), rng, veins=False, depth=0.8 + 0.3 * u)
                    paint_leaf(cell, px, py, ang + 0.9, ll * 0.8, ll * 0.4, (52, 86, 32), rng, veins=False, depth=0.7 + 0.3 * u)
        paint_leaf(cell, stem[-1][0], stem[-1][1], -math.pi / 2, w * 0.2, w * 0.1, (58, 92, 34), rng, veins=False)
    elif kind == "strap":
        for i in range(3):
            ox = (i - 1) * w * 0.12
            ang = -math.pi / 2 + (i - 1) * 0.16
            pts = []
            up, dn = [], []
            for k in range(26):
                t = k / 25
                px = cx + ox + (i - 1) * t * w * 0.14 + math.sin(t * 2.6 + i) * w * 0.04
                py = h * 0.99 - t * h * (0.96 - 0.12 * abs(i - 1))
                wd = w * 0.12 * (math.sin(math.pi * min(1, t * 1.05) ** 0.55) ** 0.7)
                up.append((px - wd, py))
                dn.append((px + wd, py))
            col = (36 + 6 * i, 86 + 4 * i, 40)
            cell.poly(up + dn[::-1], col, edge=(22, 52, 24))
            cell.line([((a[0] + b[0]) / 2, a[1]) for a, b in zip(up, dn)], (74, 122, 58), 2.0)
    elif kind == "broad":
        for i, (bx, ang, R) in enumerate([(0.5, -1.57, 0.62), (0.38, -2.25, 0.5), (0.62, -0.9, 0.5)]):
            sx, sy = w * 0.5, h * 0.99
            ex, ey = sx + math.cos(ang) * h * 0.5 * R, sy + math.sin(ang) * h * 0.5 * R
            cell.line([(sx, sy), (ex, ey)], (60, 50, 34), 3.5, alpha=True)
            ll = w * 0.46 * R / 0.62
            paint_leaf(cell, ex, ey, ang, ll, ll * 0.95, (44 + 8 * i, 84, 42), rng, curl=0.05, veins=True, depth=0.9 + 0.1 * i)
    rgb, a = cell.out()
    return rgb, a


def flower_cell(seed, w=512, h=1024):
    """Glowing bell flowers on a thin stalk; the albedo is also the emission map (bright pale blue / violet)."""
    rng = RNG(seed)
    cell = Cell(w, h, (24, 40, 30))
    for i in range(5):
        x0 = w * (0.18 + 0.16 * i + rng.uniform(-0.03, 0.03))
        top = h * rng.uniform(0.22, 0.55)
        pts = [(x0 + math.sin(t * 3 + i) * 10, h * 0.99 - t * (h * 0.99 - top)) for t in np.linspace(0, 1, 18)]
        cell.line(pts, (40, 66, 32), 3.2, alpha=True)
        for j in range(2):
            t = rng.uniform(0.15, 0.5)
            px, py = pts[int(t * 17)]
            paint_leaf(cell, px, py, -math.pi / 2 + rng.choice((-1, 1)) * 0.9, 70, 26, (44, 84, 40), rng, veins=False)
        px, py = pts[-1]
        for k in range(5):
            a = -math.pi / 2 + (k - 2) * 0.5
            cell.poly([(px, py), (px + math.cos(a - 0.3) * 40, py + math.sin(a - 0.3) * 40 + 8),
                       (px + math.cos(a) * 52, py + math.sin(a) * 52), (px + math.cos(a + 0.3) * 40, py + math.sin(a + 0.3) * 40 + 8)],
                      (170, 220, 255) if i % 2 == 0 else (210, 170, 255), edge=(110, 170, 235))
        cell.d.ellipse([(px - 9) * 3, (py - 9) * 3, (px + 9) * 3, (py + 9) * 3], fill=(255, 250, 220))
    return cell.out()


def litter_cell(seed, S=512):
    rng = RNG(seed)
    cell = Cell(S, S, (60, 42, 24))
    pal = [(110, 64, 28), (140, 92, 34), (90, 52, 28), (120, 104, 40), (70, 78, 34), (150, 70, 30)]
    for i in range(70):
        x, y = rng.uniform(40, S - 40), rng.uniform(40, S - 40)
        a = rng.uniform(0, math.tau)
        L = rng.uniform(34, 60)
        paint_leaf(cell, x, y, a, L, L * rng.uniform(0.4, 0.6), pal[rng.integers(len(pal))], rng, curl=rng.uniform(-0.15, 0.15), depth=rng.uniform(0.7, 1.1))
    return cell.out()


def clover_cell(seed, S=512):
    """Dense low cover: clover-like trifoliate leaves on short stalks, plus a few round leaves."""
    rng = RNG(seed)
    cell = Cell(S, S, (30, 54, 28))
    pal = [(40, 78, 38), (34, 70, 40), (48, 86, 36), (30, 62, 36), (56, 88, 40)]
    items = sorted((rng.random(), rng.uniform(30, S - 30), rng.uniform(30, S - 30), rng.uniform(0, math.tau)) for _ in range(46))
    for depth, x, y, rot in items:
        L = rng.uniform(26, 40)
        base = pal[rng.integers(len(pal))]
        for k in range(3):
            a = rot + k * math.tau / 3
            paint_leaf(cell, x, y, a, L, L * 0.95, base, rng, veins=False, depth=0.65 + 0.5 * depth, edge_k=0.7, rib_k=1.25)
    return cell.out()


def dilate_fill(rgb, a, passes=6):
    """Smear opaque colour into the transparent area (mipmap / filter halos stay leaf coloured)."""
    out = rgb.copy()
    m = a > 0.5
    for _ in range(passes):
        acc = np.zeros_like(out)
        cnt = np.zeros(a.shape, np.float32)
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                mm = np.roll(np.roll(m, dy, 0), dx, 1)
                acc += np.where(mm[..., None], np.roll(np.roll(out, dy, 0), dx, 1), 0)
                cnt += mm
        fill = (~m) & (cnt > 0)
        out = np.where(fill[..., None], acc / np.maximum(cnt, 1)[..., None], out)
        m = m | fill
    return out


def place(atlas, cell_rgb, cell_a, x, y):
    h, w = cell_a.shape
    atlas[y:y + h, x:x + w, :3] = dilate_fill(cell_rgb, cell_a)
    atlas[y:y + h, x:x + w, 3] = cell_a


def build_leaf_atlas():
    """2048x2048: row 0 four leaf clusters, row 1 two dense masses + strands, row 2 two fine opaque shell cells,
    row 3 dense mass + three ragged fringe cards."""
    A = np.zeros((2048, 2048, 4), np.float32)
    for i in range(4):
        rgb, a = leaf_cluster(100 + i, 512, dense=False)
        place(A, rgb, a, i * 512, 0)
    for i in range(2):
        rgb, a = leaf_cluster(120 + i, 512, dense=True, n=140)
        place(A, rgb, a, i * 512, 512)
    for i in range(2):
        rgb, a = leaf_fine(130 + i, 512)
        a = np.ones_like(a)
        place(A, rgb, a, i * 512, 1024)
    for i in range(3):
        rgb, a = leaf_fringe(160 + i, 512)
        place(A, rgb, a, 512 + i * 512, 1536)
    for i in range(8):
        rgb, a = strand_cell(140 + i, 256, 512)
        place(A, rgb, a, 1024 + (i % 4) * 256, 512 + (i // 4) * 512)
    rgb, a = leaf_cluster(150, 512, dense=True, n=170)
    place(A, rgb, a, 0, 1536)
    return A


def build_plants_atlas():
    """2048x2048: 4 columns x 2 rows of 512x1024 cells. 0 sword fern, 1 bracken, 2 strap, 3 broad leaf,
    4 small fern, 5 glowing flowers (albedo = emission), 6 litter (top half 512x512), 7 ivy leaf strand."""
    A = np.zeros((2048, 2048, 4), np.float32)
    kinds = ["sword", "bracken", "strap", "broad", "sword"]
    for i, k in enumerate(kinds):
        rgb, a = fern_frond(k, 200 + i)
        if i == 4:
            rgb = rgb * np.array([0.9, 1.0, 0.85], np.float32)
        place(A, rgb, a, (i % 4) * 512, (i // 4) * 1024)
    rgb, a = flower_cell(210)
    place(A, rgb, a, 1 * 512, 1024)
    rgb, a = litter_cell(211)
    place(A, rgb, a, 2 * 512, 1024)
    rgb, a = strand_cell(212, 512, 1024)
    place(A, rgb, a, 3 * 512, 1024)
    rgb, a = clover_cell(213, 512)
    place(A, rgb, a, 2 * 512, 1536)
    return A


def build_cattail_atlas():
    """1024x1024, four 256x1024 cells (image top = blade tip): 0 and 1 cattail blades (alpha-cut, midrib, parallel veins),
    2 solid brown seed head, 3 solid green stalk."""
    A = np.zeros((1024, 1024, 4), np.float32)
    H, W = 1024, 256
    ys, xs = np.mgrid[0:H, 0:W].astype(np.float32)
    s = ys / (H - 1)
    u = xs / (W - 1)
    for i in range(2):
        r = RNG(300 + i)
        hw = 0.47 * np.clip(s * 2.6, 0, 1) ** 0.6 * (1.0 - 0.1 * s * np.sin(s * 9 + i))
        d = np.abs(u - 0.5)
        a = np.clip((hw - d) * W * 0.5, 0, 1)
        base = np.array([0.20, 0.34, 0.12], np.float32)
        mid = np.array([0.30, 0.46, 0.17], np.float32)
        tipc = np.array([0.50, 0.50, 0.24], np.float32)
        foot = np.array([0.66, 0.72, 0.46], np.float32)
        t = s[..., None]
        col = np.where(t < 0.2, tipc + (mid - tipc) * (t / 0.2), np.where(t < 0.85, mid + (base - mid) * ((t - 0.2) / 0.65), base + (foot - base) * ((t - 0.85) / 0.15)))
        veins = 0.88 + 0.12 * np.sin(u * 70 + np.sin(s * 6 + i) * 1.5)
        rib = 1.0 + 0.45 * np.exp(-((u - 0.5) / 0.018) ** 2)
        streak = 0.9 + 0.2 * r.random((1, W)).astype(np.float32)
        streak = np.repeat(streak, H, 0)
        col = col * (veins * rib * streak)[..., None]
        place(A, col, a.astype(np.float32), i * W, 0)
    r = RNG(320)
    noise = r.random((H, W)).astype(np.float32)
    fine = (noise + np.roll(noise, 1, 0) + np.roll(noise, 1, 1) + np.roll(noise, (1, 1), (0, 1))) * 0.25
    head = np.array([0.20, 0.11, 0.065], np.float32)
    head_col = head * (0.7 + 0.8 * fine[..., None]) * (0.85 + 0.3 * np.sin(u * 40)[..., None] ** 2)
    place(A, head_col, np.ones((H, W), np.float32), 2 * W, 0)
    stalk = np.array([0.30, 0.42, 0.18], np.float32)
    stalk_col = stalk * (0.85 + 0.3 * np.sin(u * 20 + s * 3)[..., None])
    place(A, stalk_col, np.ones((H, W), np.float32), 3 * W, 0)
    return A


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    which = set(sys.argv[1:]) or {"bark", "moss", "leaf", "plants", "floor", "cattail"}
    if "bark" in which:
        col, h = bark_furrow()
        pack_surface("forest_bark_furrow", col, h, 5.0)
        col, h = bark_plate()
        pack_surface("forest_bark_plate", col, h, 5.0)
    if "moss" in which:
        col, h = moss_tile()
        pack_surface("forest_moss", col, h, 3.0, rough=(0.95, 0.85), orm_size=1024)
    if "floor" in which:
        col, h = floor_tile()
        pack_surface("forest_floor", col, h, 3.5, rough=(0.95, 0.8), orm_size=1024)
    if "leaf" in which:
        save(build_leaf_atlas(), "forest_leaf_atlas.webp", q=88)
    if "plants" in which:
        save(build_plants_atlas(), "forest_plants_atlas.webp", q=88)
    if "cattail" in which:
        save(build_cattail_atlas(), "forest_cattail_atlas.webp", q=88)


if __name__ == "__main__":
    main()
