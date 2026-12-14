"""Terrain layer arrays from CC0 photo-scanned materials (ambientCG), graded to the nature_v2 palette.

    python tools/blender/terrain_layers_cc0.py <src_dir> [out_dir] [set]

<src_dir> holds the ambientCG 2K-JPG maps named <Asset>_2K-JPG_{Color,NormalGL,Roughness,AmbientOcclusion,Displacement}.jpg
(download + unzip outside the repo; sources and licence: docs/art_review/terrain/SOURCES.md). Needs numpy + Pillow
(system Python, not Blender). Writes layers_{albedo,normal,orm}.webp (6 slices side by side, 12288 x 2048) for
client/shaders/terrain_layers.gd, plus terrain_macro.png (tileable noise, macro_tex); order 0 grass, 1 dirt, 2 rock, 3 path, 4 sand, 5 snow. A set other than the default ("forest") writes
<set>_layers_*.webp and no macro texture; forest order: 0 moss, 1 leaf litter, 2 rock, 3 dirt road, 4 wet gravel, 5 root soil. ORM: R = AO, G = roughness,
B = height (terrain.gdshader height blend). Albedo: per-channel gain to the layer's target mean (nature_v2 tones),
mild desaturation, low-frequency flattening (removes the photo's large light gradients so the tile repeats calmly).
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image

SIZE = 2048
ROOT = Path(__file__).resolve().parents[2]
# layer -> (ambientCG asset, target mean sRGB, saturation, height contrast, height bias, roughness range)
FOREST_LAYERS = [
    ("moss", "Moss001", "#40592C", 0.9, 1.0, 0.0, (0.85, 0.98)),
    ("litter", "ScatteredLeaves009", "#5E4430", 0.95, 1.0, 0.0, (0.82, 0.98)),
    ("rock", "Rock051", "#625F5C", 0.75, 1.2, 0.05, (0.65, 0.92)),
    ("road", "Ground086", "#5C4A3A", 0.85, 1.0, 0.0, (0.8, 0.96)),
    ("gravel", "Ground078", "#5A554A", 0.8, 0.9, 0.0, (0.5, 0.8)),
    ("roots", "Ground076", "#463628", 0.9, 1.0, 0.0, (0.82, 0.97)),
]
LAYERS = [
    ("grass", "Grass004", "#4F6634", 0.88, 1.0, 0.0, (0.82, 0.98)),
    ("dirt", "Ground112", "#5E4C3A", 0.85, 1.0, 0.0, (0.8, 0.97)),
    ("rock", "Rock051", "#6A6660", 0.8, 1.2, 0.05, (0.65, 0.92)),
    ("path", "Ground079S", "#7E6A52", 0.85, 1.0, 0.0, (0.78, 0.96)),
    ("sand", "Ground054", "#A8916C", 0.85, 0.9, 0.0, (0.8, 0.95)),
    ("snow", "Snow014", "#DCE0E2", 0.7, 1.0, 0.0, (0.55, 0.8)),
]


def load(src, asset, kind, mode="RGB"):
    im = Image.open(src / f"{asset}_2K-JPG_{kind}.jpg").convert(mode)
    if im.size != (SIZE, SIZE):
        im = im.resize((SIZE, SIZE), Image.LANCZOS)
    return np.asarray(im, np.float32) / 255.0


def to_lin(c):
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def to_srgb(c):
    c = np.clip(c, 0, 1)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055)


def blur_wrap(a, r):
    """Box blur with wrap-around (tileable), separable, via cumulative sums."""
    out = a
    for ax in (0, 1):
        pad = np.concatenate([out.take(range(-r - 1, 0), axis=ax), out, out.take(range(0, r), axis=ax)], axis=ax)
        cs = np.cumsum(pad, axis=ax)
        n = out.shape[ax]
        hi = cs.take(range(2 * r + 1, 2 * r + 1 + n), axis=ax)
        lo = cs.take(range(0, n), axis=ax)
        out = (hi - lo) / (2 * r + 1)
    return out


def grade(col, target, sat):
    lin = to_lin(col)
    low = blur_wrap(blur_wrap(lin, 96), 96)
    lum_low = low.mean(-1, keepdims=True)
    lin = lin / np.maximum(lum_low, 1e-3) * lum_low.mean()
    t = to_lin(np.array([int(target[i:i + 2], 16) / 255 for i in (1, 3, 5)], np.float32))
    lin = lin * (t / np.maximum(lin.reshape(-1, 3).mean(0), 1e-4))
    lum = (lin * np.array([0.2126, 0.7152, 0.0722], np.float32)).sum(-1, keepdims=True)
    lin = lum + (lin - lum) * sat
    return to_srgb(lin)


def macro(size=1024, seed=7):
    """Tileable greyscale fBm (integer-frequency cosines), mean 0.5: terrain.gdshader macro_tex (anti-tiling mask and
    large-scale tone variation)."""
    rng = np.random.default_rng(seed)
    ys, xs = np.mgrid[0:size, 0:size] / size
    out = np.zeros((size, size), np.float32)
    for freq, amp in ((2, 1.0), (4, .55), (8, .3), (16, .16), (32, .08)):
        for _ in range(8):
            fx, fy = rng.integers(1, freq + 1, 2) * rng.choice([-1, 1], 2)
            out += amp * np.cos(2 * np.pi * (fx * xs + fy * ys) + rng.uniform(0, 6.28))
    out = (out - out.mean()) / (out.std() * 4.0) + 0.5
    return np.clip(out, 0, 1)


def build(src, out, set_name="default"):
    alb, nrm, orm = [], [], []
    for name, asset, target, sat, hc, hb, rm in FOREST_LAYERS if set_name == "forest" else LAYERS:
        a = grade(load(src, asset, "Color"), target, sat)
        n = load(src, asset, "NormalGL")
        r = load(src, asset, "Roughness", "L")
        ao = load(src, asset, "AmbientOcclusion", "L")
        h = load(src, asset, "Displacement", "L")
        h = h - blur_wrap(blur_wrap(h[..., None], 128), 128)[..., 0] * 0.6
        h = (h - np.percentile(h, 2)) / max(np.percentile(h, 98) - np.percentile(h, 2), 1e-4)
        h = np.clip(0.5 + (h - 0.5) * hc + hb, 0, 1)
        alb.append(a)
        nrm.append(n)
        r = (r - np.percentile(r, 2)) / max(np.percentile(r, 98) - np.percentile(r, 2), 1e-4)
        orm.append(np.stack([0.35 + 0.65 * ao, rm[0] + (rm[1] - rm[0]) * np.clip(r, 0, 1), h], -1))
        print(f"[terrain] {name:6s} {asset:11s} mean {np.round(a.reshape(-1, 3).mean(0) * 255).astype(int)}")
    out.mkdir(parents=True, exist_ok=True)
    for key, arrs, q in (("albedo", alb, 90), ("normal", nrm, 94), ("orm", orm, 92)):
        img = Image.fromarray((np.clip(np.concatenate(arrs, axis=1), 0, 1) * 255 + 0.5).astype(np.uint8), "RGB")
        path = out / (f"layers_{key}.webp" if set_name == "default" else f"{set_name}_layers_{key}.webp")
        img.save(path, "WEBP", quality=q, method=6)
        print(f"[terrain] {path.name} {img.size} {path.stat().st_size // 1024} KiB")
    if set_name == "default":
        Image.fromarray((macro() * 255 + 0.5).astype(np.uint8), "L").save(out / "terrain_macro.png", optimize=True)


if __name__ == "__main__":
    build(Path(sys.argv[1]), Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "client/assets/generated/terrain", sys.argv[3] if len(sys.argv) > 3 else "default")
