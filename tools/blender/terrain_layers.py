"""Terrain layer textures (grass, dirt, rock, path, sand, snow): seamless 1024 px albedo / normal / ORM PNGs.
Pure numpy (use Blender's bundled Python): blender -b --python tools/blender/terrain_layers.py -- client/assets/generated/terrain
ORM: R=AO, G=rough, B=height (used by terrain.gdshader height blend).
Writes layers_{albedo,normal,orm}.png: 6 slices side by side (6144x1024), imported by Godot as Texture2DArray."""
import struct
import sys
import zlib
from pathlib import Path

import numpy as np

SIZE = 1024
S = SIZE / 512
LAYERS = ["grass", "dirt", "rock", "path", "sand", "snow"]
YS, XS = np.mgrid[0:SIZE, 0:SIZE] / SIZE


def noise(rng, octaves, waves=10):
    out = np.zeros((SIZE, SIZE))
    for freq, amp in octaves:
        for _ in range(waves):
            fx, fy = rng.integers(1, freq + 1, 2) * rng.choice([-1, 1], 2)
            out += amp * np.cos(2 * np.pi * (fx * XS + fy * YS) + rng.uniform(0, 6.28))
    return out / (1e-6 + sum(waves * a for _, a in octaves) / 2)


def hexc(h):
    return np.array([int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)])


def ramp(t, colors):
    cols = np.stack([hexc(k) for k in colors])
    t = np.clip(t, 0, 1) * (len(cols) - 1)
    i = np.clip(t.astype(int), 0, len(cols) - 2)
    f = (t - i)[..., None]
    return cols[i] * (1 - f) + cols[i + 1] * f


def dabs(img, rng, count, radius, strength):
    count = int(count * S * S)
    radius = radius * S
    r2 = int(radius * 2)
    ax = np.arange(-r2, r2 + 1)
    kern = np.exp(-(ax[None, :] ** 2 + ax[:, None] ** 2) / (2.0 * radius ** 2))
    for _ in range(count):
        px, py = rng.integers(0, SIZE, 2)
        sign = rng.choice([-1.0, 1.0])
        ys, xs = (py + ax) % SIZE, (px + ax) % SIZE
        img[np.ix_(ys, xs)] *= (1.0 + sign * strength * rng.uniform(0.5, 1.0) * kern)[..., None]
    return img


def voronoi(rng, n):
    pts = (np.stack(np.meshgrid(np.arange(n), np.arange(n)), -1) + rng.uniform(0.15, 0.85, (n, n, 2))) / n
    d1 = np.full(XS.shape, 9.0)
    d2 = np.full(XS.shape, 9.0)
    cell = np.zeros(XS.shape)
    for gy in range(n):
        for gx in range(n):
            px, py = pts[gy, gx]
            dx = np.abs(XS - px)
            dy = np.abs(YS - py)
            d = np.hypot(np.minimum(dx, 1 - dx), np.minimum(dy, 1 - dy)) * n
            closer = d < d1
            d2 = np.where(closer, d1, np.minimum(d2, d))
            cell = np.where(closer, rng.uniform(), cell)
            d1 = np.where(closer, d, d1)
    return d2 - d1, cell


def make(layer, rng):
    """Returns albedo (HxWx3), height (HxW 0..1), roughness (HxW)."""
    if layer == "grass":
        tone = 0.5 + 0.55 * noise(rng, [(2, 0.3), (5, 0.45), (12, 0.45), (28, 0.3), (64, 0.2)])
        img = dabs(ramp(tone, ["#5C8A33", "#6E9A3D", "#86A745", "#A7B54A"]), rng, 3500, 2.5, 0.07)
        return dabs(img, rng, 500, 7.0, 0.05), 0.5 + 0.3 * noise(rng, [(20, 1.0)]), 0.9
    if layer == "dirt":
        tone = 0.5 + 0.6 * noise(rng, [(3, 0.6), (8, 0.5), (24, 0.4), (64, 0.25)])
        img = dabs(ramp(tone, ["#5E4E3A", "#7C6A50", "#8F7E62", "#A39379", "#7F7A55"]), rng, 3000, 2.0, 0.14)
        return dabs(img, rng, 700, 5.0, 0.08), 0.5 + 0.35 * noise(rng, [(16, 0.7), (40, 0.5)]), 0.95
    if layer == "rock":
        edge, cell = voronoi(rng, 5)
        tone = 0.5 + 0.4 * noise(rng, [(4, 0.4), (14, 0.5), (36, 0.3)]) + 0.15 * (cell - 0.5)
        img = ramp(tone, ["#4F4C4A", "#6E6A66", "#8A857E", "#A39E94"])
        crack = np.clip(1 - edge / 0.12, 0, 1)
        img = dabs(img * (1 - 0.45 * crack[..., None]), rng, 2500, 2.0, 0.1)
        return img, np.clip(0.6 + 0.3 * noise(rng, [(10, 1.0)]) - 0.5 * crack, 0, 1), 0.85
    if layer == "path":
        edge, cell = voronoi(rng, 9)
        tone = 0.45 + 0.35 * (cell - 0.5) + 0.25 * noise(rng, [(6, 0.5), (24, 0.5)])
        img = ramp(tone, ["#76695A", "#8E8070", "#A29582", "#B7A98F"])
        gap = np.clip(1 - edge / 0.22, 0, 1)
        img = dabs(img * (1 - 0.5 * gap[..., None]), rng, 2500, 1.8, 0.09)
        return img, np.clip(0.65 - 0.5 * gap + 0.1 * noise(rng, [(20, 1.0)]), 0, 1), 0.88
    if layer == "sand":
        ripple = np.sin(2 * np.pi * (3 * XS + 2 * YS) + 2.5 * noise(rng, [(2, 1.0)]))
        tone = 0.55 + 0.25 * noise(rng, [(3, 0.4), (10, 0.5), (30, 0.3)]) + 0.06 * ripple
        img = dabs(ramp(tone, ["#B79B63", "#CDB278", "#DDC48C", "#E8D4A0"]), rng, 2500, 1.6, 0.06)
        return img, 0.5 + 0.15 * ripple + 0.1 * noise(rng, [(24, 1.0)]), 0.97
    tone = 0.6 + 0.3 * noise(rng, [(3, 0.4), (9, 0.5), (26, 0.3)])
    img = dabs(ramp(tone, ["#C4D2E0", "#DCE6F0", "#EEF3F8", "#FAFCFF"]), rng, 2000, 2.5, 0.04)
    return img, 0.5 + 0.3 * noise(rng, [(8, 0.6), (24, 0.5)]), 0.7


def normal_map(h, strength):
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * 0.5 * SIZE / 64 * strength
    dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * 0.5 * SIZE / 64 * strength
    n = np.dstack([-dx, dy, np.ones_like(h)])  # OpenGL +Y up (image y grows down)
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    return n * 0.5 + 0.5


def write_png(path, rgb):
    a = (np.clip(rgb, 0, 1) * 255 + 0.5).astype(np.uint8)
    h, w = a.shape[:2]
    raw = b"".join(bytes(1) + a[y].tobytes() for y in range(h))
    def chunk(t, d):
        c = struct.pack(">I", len(d)) + t + d
        return c + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) \
        + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b"")
    Path(path).write_bytes(png)


def main():
    out = Path(sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else "terrain_layers_out")
    out.mkdir(parents=True, exist_ok=True)
    maps = {"albedo": [], "normal": [], "orm": []}
    for i, layer in enumerate(LAYERS):
        rng = np.random.default_rng(100 + i)
        img, h, rough = make(layer, rng)
        h = np.clip(h, 0, 1)
        maps["albedo"].append(img)
        maps["normal"].append(normal_map(h, 1.0 if layer in ("rock", "path") else 0.6))
        maps["orm"].append(np.dstack([0.55 + 0.45 * h, np.clip(rough, 0, 1) * np.ones_like(h), h]))
    for kind, slices in maps.items():
        write_png(out / f"layers_{kind}.png", np.concatenate(slices, axis=1))
        print("[terrain_layers]", kind)


main()
