"""Capital kit textures (C-071). Pure numpy + PIL, system python: python tools/blender/hae/capital_tex.py [wood plaster roof metal]
Seamless 2 m x 2 m tiles (1024 px = 512 px/m) with mean albedo ~0.5: the shader multiplies them by 2 x the vertex colour, so the
concept colours stay the base tint. Writes client/assets/generated/props/capital_<name>_{albedo,normal,orm}.webp
(ORM: R AO, G roughness, B height)."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import forest_tex as ft  # noqa: E402

S = 1024


def rnd(seed, n=1):
    return np.random.default_rng(seed).random(n)


def wood():
    """Four planks across (grain along x), dark seams, per-plank tone and grain phase."""
    yy = (np.arange(S)[:, None] + 0.5) / S * np.ones((1, S), np.float32)
    strip = np.floor(yy * 4).astype(int)
    fy = yy * 4 - strip
    tone = (0.82 + 0.36 * rnd(5, 4))[strip]
    grain = ft.pnoise(S, 2.5, 70, 11, beta=1.6)
    rings = 0.5 + 0.5 * np.sin((grain * 9.0 + ft.pnoise(S, 3, 40, 12) * 3.0) * np.pi)
    fine = ft.pnoise(S, 6, 220, 13, beta=1.0, mn=30)
    shift = np.zeros((S, S), np.float32)
    h = 0.5 * grain + 0.3 * rings + 0.2 * fine
    seam = 1 - ft.sstep(np.minimum(fy, 1 - fy), 0.0, 0.05)
    knot = ft.pnoise(S, 5, 9, 14, beta=2.5)
    knot = ft.sstep(knot, 0.95, 0.985) * 0.25
    lum = (0.62 + 0.5 * (h - 0.5)) * tone * (1 - 0.65 * seam) * (1 - knot)
    col = np.stack([lum * 1.04, lum, lum * 0.94], -1)
    hh = np.clip(h * 0.7 + 0.3 - seam * 0.55 - knot, 0, 1)
    return np.clip(col * (0.5 / 0.62), 0, 1), hh.astype(np.float32) + shift


def plaster():
    big = ft.pnoise(S, 5, 5, 21)
    mid = ft.pnoise(S, 40, 40, 22, beta=1.4, mn=10)
    fine = ft.pnoise(S, 220, 220, 23, beta=0.9, mn=80)
    crack = ft.pnoise(S, 7, 7, 24, beta=2.5)
    crack = 1 - ft.sstep(np.abs(crack - 0.5), 0.0, 0.012)
    h = 0.35 * big + 0.3 * mid + 0.35 * fine
    lum = 0.5 + 0.28 * (big - 0.5) + 0.2 * (mid - 0.5) + 0.12 * (fine - 0.5) - 0.12 * crack
    col = np.stack([lum * 1.02, lum, lum * 0.95], -1)
    return np.clip(col, 0, 1), np.clip(h - 0.25 * crack, 0, 1).astype(np.float32)


def roof():
    """Eight rows of eight overlapping shingles, odd rows offset by half a shingle."""
    ys = (np.arange(S)[:, None] + 0.5) / S
    xs = (np.arange(S)[None, :] + 0.5) / S
    row = np.floor(ys * 8).astype(int) * np.ones((1, S), int)
    fy = (ys * 8 - np.floor(ys * 8)) * np.ones((1, S))
    cx = xs * 8 + 0.5 * (row % 2)
    colid = np.floor(cx).astype(int) % 8
    fx = cx - np.floor(cx)
    ids = rnd(31, 64).reshape(8, 8)
    tone = 0.72 + 0.56 * ids[row, colid]
    wob = ft.pnoise(S, 30, 30, 32, beta=1.4, mn=8)
    gap = 1 - ft.sstep(np.minimum(fx, 1 - fx), 0.0, 0.06)
    under = 1 - ft.sstep(fy, 0.0, 0.18)
    h = np.clip(0.2 + 0.75 * fy ** 1.3 - 0.35 * gap + 0.12 * (wob - 0.5), 0, 1)
    fine = ft.pnoise(S, 160, 160, 33, beta=1.0, mn=60)
    lum = tone * (0.55 + 0.4 * fy) * (1 - 0.5 * gap) * (1 - 0.35 * under) * (0.9 + 0.2 * wob) * (0.93 + 0.14 * fine)
    col = np.stack([lum, lum, lum], -1)
    return np.clip(col * 0.62, 0, 1), h.astype(np.float32)


def metal():
    brushed = ft.pnoise(S, 3, 200, 41, beta=1.2, mn=20)
    blot = ft.pnoise(S, 6, 6, 42)
    scratch = ft.sstep(ft.pnoise(S, 4, 90, 43, beta=2.0), 0.8, 0.9)
    h = 0.5 * brushed + 0.3 * blot + 0.2 * scratch
    lum = 0.5 + 0.2 * (brushed - 0.5) + 0.25 * (blot - 0.5) + 0.12 * scratch
    col = np.stack([lum, lum, lum * 1.03], -1)
    return np.clip(col, 0, 1), h.astype(np.float32)


KINDS = {"wood": (wood, 4.0, (0.95, 0.65)), "plaster": (plaster, 3.0, (0.97, 0.85)), "roof": (roof, 6.0, (0.95, 0.7)),
         "metal": (metal, 2.0, (0.75, 0.35))}


def main():
    for name in set(sys.argv[1:]) or set(KINDS):
        fn, nstr, rough = KINDS[name]
        col, h = fn()
        ft.pack_surface("capital_" + name, col, h, nstr, rough=rough)


if __name__ == "__main__":
    main()
