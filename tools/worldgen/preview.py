"""Render preview.png (shaded relief + water + roads + objects) from generated map files."""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

KIND = {"tree": (20, 80, 25), "rock": (110, 110, 115), "bush": (90, 150, 60), "decor": (230, 200, 60),
        "building": (200, 40, 40)}


def render(d, max_px=1024):
    d = Path(d)
    meta = json.loads((d / "meta.json").read_text(encoding="utf8"))
    res = meta["resolution_m"]
    h = (np.asarray(Image.open(d / "height.png"), dtype=np.float64) / 65535
         * (meta["height_max"] - meta["height_min"]) + meta["height_min"])
    wd = np.asarray(Image.open(d / "water.png"), dtype=np.float64) / 65535 * meta["water_depth_max"]
    sp = np.asarray(Image.open(d / "splat.png"), dtype=np.float64) / 255
    k = meta.get("splat_scale", 1)
    sp = sp[k // 2::k, k // 2::k]
    gz, gx = np.gradient(h, res, res)
    nrm = np.stack([-gx, np.ones_like(h), -gz])
    nrm /= np.linalg.norm(nrm, axis=0)
    light = np.array([-0.5, 0.7, -0.5])
    light /= np.linalg.norm(light)
    shade = np.clip((nrm * light[:, None, None]).sum(0), 0, 1)
    t = (h - meta["height_min"]) / max(meta["height_max"] - meta["height_min"], 1e-6)
    base = np.stack([60 + 90 * t, 120 + 40 * t, 50 + 60 * t], -1)
    base = base * (1 - sp[..., 2:3]) + np.array([120, 115, 110]) * sp[..., 2:3]
    base = base * (1 - sp[..., 3:4]) + np.array([170, 140, 100]) * sp[..., 3:4]
    img = base * (0.35 + 0.8 * shade)[..., None]
    wm = np.clip(wd / 1.2, 0, 1)[..., None]
    img = np.where(wd[..., None] > 0, np.array([40, 90, 190]) * (1 - 0.5 * wm) + img * 0.15, img)
    scale = max(1, min(max_px // max(img.shape[:2]), 4))
    im = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).resize(
        (img.shape[1] * scale, img.shape[0] * scale), Image.BILINEAR)
    px = im.load()
    ppm = scale / res

    def dot(x, z, c, r):
        x, z = int(x * ppm), int(z * ppm)
        for dx in range(-r + 1, r):
            for dz in range(-r + 1, r):
                if 0 <= x + dx < im.width and 0 <= z + dz < im.height:
                    px[x + dx, z + dz] = c

    for o in json.loads((d / "objects.json").read_text(encoding="utf8"))["objects"]:
        dot(o["pos"][0], o["pos"][1], KIND.get(o["kind"], (255, 0, 255)), 2 if o["kind"] in ("tree", "building") else 1)
    for p in json.loads((d / "features.json").read_text(encoding="utf8"))["pois"]:
        dot(p["pos"][0], p["pos"][1], (255, 255, 255), 4)
    out = d / "preview.png"
    im.save(out, optimize=True)
    if out.stat().st_size > 1_000_000:
        im.quantize(128).save(out, optimize=True)
    print("preview", out, out.stat().st_size, "bytes")


if __name__ == "__main__":
    render(sys.argv[1])
