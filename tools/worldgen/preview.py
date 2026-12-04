"""Render preview.png (shaded relief + water + roads + objects + labelled zones/POIs) from generated map files.

python tools/worldgen/preview.py shared/world/haelion [max_px] [--no-labels]
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).parent))

KIND = {"tree": (16, 70, 22), "rock": (120, 118, 122), "bush": (80, 140, 55), "decor": (225, 195, 60),
        "building": (210, 40, 40)}
ZONE_COL = {"safe": (80, 220, 255), "pvp": (255, 60, 60), "level": (255, 255, 255), "area": (255, 230, 80)}
POI_COL = {"spawn": (255, 255, 255), "mob_spawn": (255, 140, 40), "dungeon_portal": (190, 70, 255),
           "waypoint": (60, 255, 120), "npc": (255, 255, 120), "poi": (255, 255, 255), "clearing": (255, 140, 40)}
BIOME_TINT = {"meadow": (96, 150, 64), "forest": (46, 96, 44), "hills": (110, 120, 76), "city": (150, 140, 120),
              "mountain": (118, 114, 108), "volcanic": (70, 50, 46), "fields": (150, 160, 70)}


def _load(d, meta):
    w, h = meta["width_px"], meta["height_px"]
    if (d / "height.r16").exists():
        hr = np.fromfile(d / "height.r16", "<u2").reshape(h, w)
        wr = np.fromfile(d / "water.r16", "<u2").reshape(h, w)
    else:
        hr = np.asarray(Image.open(d / "height.png"))
        wr = np.asarray(Image.open(d / "water.png"))
    hgt = hr.astype(np.float32) / 65535 * (meta["height_max"] - meta["height_min"]) + meta["height_min"]
    wd = wr.astype(np.float32) / 65535 * meta["water_depth_max"]
    bi = np.asarray(Image.open(d / "biome.png"))
    return hgt, wd, bi


def _zone_outline(z):
    if z["shape"] == "polygon":
        return z["points"] + z["points"][:1]
    if z["shape"] == "rect":
        cx, cz = z["center"]
        hx, hz = z["size"][0] / 2, z["size"][1] / 2
        return [[cx - hx, cz - hz], [cx + hx, cz - hz], [cx + hx, cz + hz], [cx - hx, cz + hz], [cx - hx, cz - hz]]
    cx, cz = z["center"]
    return [[cx + z["radius"] * np.cos(t), cz + z["radius"] * np.sin(t)] for t in np.linspace(0, 6.2832, 49)]


def render(d, max_px=2048, labels=True):
    d = Path(d)
    meta = json.loads((d / "meta.json").read_text(encoding="utf8"))
    res = meta["resolution_m"]
    h, wd, bi = _load(d, meta)
    names = meta["biomes"]
    gz, gx = np.gradient(h, res, res)
    nrm = np.stack([-gx, np.ones_like(h), -gz])
    nrm /= np.linalg.norm(nrm, axis=0)
    light = np.array([-0.5, 0.75, -0.5], dtype=np.float32)
    light /= np.linalg.norm(light)
    shade = np.clip((nrm * light[:, None, None]).sum(0), 0, 1)
    tint = np.array([BIOME_TINT.get(n, (120, 120, 120)) for n in names], dtype=np.float32)[bi]
    from util import blur
    tint = np.stack([blur(tint[..., c], 7.0 / res) for c in range(3)], axis=-1)
    t = np.clip((h - meta["height_min"]) / max(meta["height_max"] - meta["height_min"], 1e-6), 0, 1)[..., None]
    base = tint * (0.8 + 0.5 * t)
    steep = np.clip((np.hypot(gx, gz) - 0.6) / 0.6, 0, 1)[..., None]
    base = base * (1 - steep) + np.array([118, 112, 106]) * steep
    snow = np.clip((h - 118.0) / 20.0, 0, 1)[..., None] * (1 - 0.6 * steep)
    base = base * (1 - snow) + np.array([240, 244, 250]) * snow
    img = base * (0.3 + 0.85 * shade)[..., None]
    wm = np.clip(wd / 2.2, 0, 1)[..., None]
    img = np.where(wd[..., None] > 0.02, np.array([50, 110, 205], dtype=np.float32) * (1 - 0.45 * wm) + img * 0.1, img)
    scale = max_px / max(img.shape[:2])
    out_w, out_h = int(round(img.shape[1] * scale)), int(round(img.shape[0] * scale))
    im = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).resize((out_w, out_h), Image.LANCZOS)
    ppm = scale / res
    objs = json.loads((d / "objects.json").read_text(encoding="utf8"))["objects"]
    arr = np.asarray(im).copy()
    for o in objs:
        x, z = int(o["pos"][0] * ppm), int(o["pos"][1] * ppm)
        if 0 <= x < out_w and 0 <= z < out_h:
            big = 2 if o["kind"] in ("tree", "building") else 1
            arr[z:z + big, x:x + big] = KIND.get(o["kind"], (255, 0, 255))
    im = Image.fromarray(arr)
    dr = ImageDraw.Draw(im)
    feats = json.loads((d / "features.json").read_text(encoding="utf8"))
    for r in feats["roads"]:
        pts = [(p[0] * ppm, p[1] * ppm) for p in r["samples"][::4]]
        col, wdt = ((205, 160, 90), 2) if r["type"] == "road" else ((190, 150, 100), 1)
        dr.line(pts, fill=col, width=wdt)
    for z in feats["zones"]:
        pts = [(p[0] * ppm, p[1] * ppm) for p in _zone_outline(z)]
        if z["type"] in ("safe", "pvp"):
            dr.line(pts, fill=ZONE_COL[z["type"]], width=2)
        elif z["type"] == "area" and labels:
            dr.line(pts, fill=(255, 230, 80), width=1)
    try:
        font = ImageFont.truetype("arial.ttf", max(10, out_w // 190))
    except OSError:
        font = ImageFont.load_default()
    for p in feats["pois"]:
        x, z = p["pos"][0] * ppm, p["pos"][1] * ppm
        col = POI_COL.get(p["type"], (255, 255, 255))
        r = 3 if p["type"] != "npc" else 2
        dr.ellipse([x - r, z - r, x + r, z + r], fill=col, outline=(0, 0, 0))
        if labels and p["type"] in ("spawn", "poi", "dungeon_portal", "waypoint"):
            dr.text((x + 5, z - 5), p["id"], fill=col, font=font, stroke_width=1, stroke_fill=(0, 0, 0))
    if labels:
        for z in feats["zones"]:
            if z["type"] == "level":
                c = np.mean(np.array(z.get("points") or [z["center"]]), axis=0)
                dr.text((c[0] * ppm - 14, c[1] * ppm), "L%d-%d" % tuple(z["range"]), fill=(255, 255, 255),
                        font=font, stroke_width=1, stroke_fill=(0, 0, 0))
            elif z["type"] == "area":
                c = np.mean(np.array(z.get("points") or [z["center"]]), axis=0)
                dr.text((c[0] * ppm - 20, c[1] * ppm - 6), z["id"], fill=(255, 230, 80), font=font,
                        stroke_width=1, stroke_fill=(0, 0, 0))
    out = d / "preview.png"
    im.save(out, optimize=True)
    if out.stat().st_size > 3_000_000:
        im.quantize(192).save(out, optimize=True)
    print("preview", out, im.size, out.stat().st_size, "bytes")


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    render(args[0], int(args[1]) if len(args) > 1 else 2048, "--no-labels" not in sys.argv)
