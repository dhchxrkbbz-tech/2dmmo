"""Painted top-down map of forest_isle (map_2048.png): python tools/worldgen/forest_map.py shared/world/forest_isle

Same frame as haelion's map_2048.png (map_render.py): the whole map square, north up, u = x / size_m, v = z / size_m.
Hillshaded forest floor from the splat, water, a painted canopy (crowns drawn as soft shaded discs, clearings stay open),
roads with a dark casing and site markers (capital, outposts, landmarks; no camps, wildlife, boss or crypt). Reuses map_render's raster helpers."""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, str(Path(__file__).parent))
import map_render as mr  # noqa: E402
from util import blur  # noqa: E402

FOREST_GROUND = np.array([(84, 120, 56), (112, 88, 56), (122, 116, 108), (192, 164, 112), (176, 170, 140), (86, 62, 42)],
                         dtype=np.float32)  # moss, leaf litter, rock, dirt road, wet sand / gravel, root soil
CANOPY = {"giant_tree_01": (34, 84, 40), "giant_tree_02": (52, 104, 46), "giant_tree_03": (40, 92, 52),
          "giant_tree_04": (72, 84, 48)}
CROWN_M = {"giant_tree_01": 50.7, "giant_tree_02": 35.3, "giant_tree_03": 42.8, "giant_tree_04": 8.6}
SEA = np.array((30, 78, 150), dtype=np.float32)


def render_to(folder, size=2048):
    d = Path(folder)
    meta = json.loads((d / "meta.json").read_text(encoding="utf8"))
    n = size
    ppm = n / float(meta["size_m"][0])
    h, wd = mr._heights(d, meta, n)

    def chans(name):
        a = np.asarray(Image.open(d / name).convert("RGBA"))
        return [mr._resize(np.ascontiguousarray(a[..., c]), n).astype(np.float32) for c in range(4)]

    s1, s2 = chans("splat.png"), chans("splat2.png")
    w = np.stack([s1[0], s1[1], s1[2], s1[3], s2[0], s2[1]], -1)
    w /= np.maximum(w.sum(-1, keepdims=True), 1.0)
    img = w @ FOREST_GROUND
    del w, s1, s2
    gz, gx = np.gradient(blur(h, 1.2), 1536.0 / n, 1536.0 / n)
    steep = np.clip((np.hypot(gx, gz) - 1.8) / 1.2, 0, 1)  # real cliff faces only
    gz, gx = np.gradient(blur(h, 14.0), 1536.0 / n, 1536.0 / n)  # smooth shading: terrace steps do not show as rings
    gx, gz = gx * 4.0, gz * 4.0
    nrm = np.stack([-gx, np.ones_like(h), -gz])
    nrm /= np.linalg.norm(nrm, axis=0)
    light = np.array([-0.55, 0.7, -0.45], dtype=np.float32)
    light /= np.linalg.norm(light)
    img *= (0.42 + 0.85 * np.clip((nrm * light[:, None, None]).sum(0), 0, 1))[..., None]
    img = img * (1 - 0.2 * steep[..., None]) + np.array((150, 146, 138), np.float32) * 0.2 * steep[..., None]
    hatch = (steep > 0.6) & (((np.arange(n)[:, None] + np.arange(n)[None, :]) % 6) < 1)  # faint hatching on real cliff bands only
    img[hatch] *= 0.9
    wet = blur((wd > 0.02).astype(np.float32), 0.8)
    deep = np.clip(wd / 3.0, 0, 1)[..., None]
    wcol = mr.WATER_SHALLOW * (1 - deep) + SEA * deep
    edge = np.clip(1 - np.abs(wet - 0.5) * 2, 0, 1)[..., None] * 0.5
    wcol = wcol * (1 - edge) + mr.SHORE * edge
    wa = np.clip((wet - 0.15) / 0.5, 0, 1)[..., None]
    img = img * (1 - wa) + wcol * wa

    feats = json.loads((d / "features.json").read_text(encoding="utf8"))
    objs = json.loads((d / "objects.json").read_text(encoding="utf8"))["objects"]
    rng = np.random.default_rng(5)
    shadow = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    can = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    sd, cd = ImageDraw.Draw(shadow), ImageDraw.Draw(can)
    trees = sorted((o for o in objs if o["kind"] == "tree"), key=lambda o: o["pos"][1])
    for o in trees:
        x, z = o["pos"][0] * ppm, o["pos"][1] * ppm
        r = CROWN_M.get(o["id"], 30.0) * 0.8 * o["scale"] * ppm
        col = np.array(CANOPY.get(o["id"], (44, 96, 48)), float) * rng.uniform(0.9, 1.12)
        sd.ellipse([x - r + 5, z - r + 7, x + r + 5, z + r + 7], fill=(10, 24, 12, 120))
        for k, (f, dx, dz, lift) in enumerate(((1.0, 0, 0, 0.82), (0.8, -0.1, -0.1, 1.0), (0.5, -0.18, -0.2, 1.16))):
            c = tuple(int(min(255, v * lift)) for v in col) + (235,)
            cd.ellipse([x + dx * r - f * r, z + dz * r - f * r, x + dx * r + f * r, z + dz * r + f * r], fill=c)
        rr = max(2.0, 0.012 * n * 0.1)
        cd.ellipse([x - rr, z - rr, x + rr, z + rr], fill=(24, 40, 24, 255))
    can = can.filter(ImageFilter.GaussianBlur(1.6))
    shadow = shadow.filter(ImageFilter.GaussianBlur(4))
    base = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).convert("RGBA")
    base.alpha_composite(shadow)
    base.alpha_composite(can)

    ov = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    od = ImageDraw.Draw(ov)
    for r in feats["roads"]:
        pts = [(p[0] * ppm, p[1] * ppm) for p in r["samples"]]
        wpx = 2.0 if r["type"] == "trail" else max(r["width"] * ppm * 1.0, 3.0)
        od.line(pts, fill=mr.ROAD_EDGE + (210,), width=int(round(wpx + (2 if r["type"] == "trail" else 3))), joint="curve")
    for r in feats["roads"]:
        pts = [(p[0] * ppm, p[1] * ppm) for p in r["samples"]]
        od.line(pts, fill=mr.ROAD + (240,), width=2 if r["type"] == "trail" else int(round(max(r["width"] * ppm, 3.0))),
                joint="curve")
        for a, b in r["spans"]:
            od.line(pts[a:b + 1], fill=(120, 84, 52, 255), width=int(round(max(r["width"] * ppm * 0.6, 2.0))))
    for s in feats["pois"]:
        x, z = s["pos"][0] * ppm, s["pos"][1] * ppm
        if s["id"] == "capital":
            r = 7
            od.ellipse([x - r - 3, z - r - 3, x + r + 3, z + r + 3], fill=(40, 28, 10, 255))
            od.ellipse([x - r, z - r, x + r, z + r], fill=(236, 196, 74, 255))
        elif s["id"].startswith("outpost"):
            od.rectangle([x - 6, z - 6, x + 6, z + 6], fill=(60, 120, 210, 255), outline=(20, 30, 60, 255))
        elif s["type"] == "landmark":
            od.polygon([(x, z - 8), (x + 6, z + 5), (x - 6, z + 5)], fill=(250, 226, 120, 255), outline=(60, 44, 10, 255))
    for b in feats.get("bogs", []):  # swamp: olive tint over the ground, under the markers
        od.polygon([(p[0] * ppm, p[1] * ppm) for p in b["poly"]], fill=(86, 100, 40, 90), outline=(70, 84, 30, 170))
    for w in json.loads((d / "water.json").read_text(encoding="utf8"))["waterfalls"]:
        if w["id"].startswith("brook_"):
            x, z = w["pos"][0] * ppm, w["pos"][1] * ppm
            od.ellipse([x - 5, z - 5, x + 5, z + 5], fill=(235, 246, 255, 255), outline=(30, 90, 170, 255), width=2)
    for s in feats["pois"]:
        x, z = s["pos"][0] * ppm, s["pos"][1] * ppm
        if s.get("kind") == "cave":  # cave mouth: dark arch
            od.ellipse([x - 6, z - 6, x + 6, z + 6], fill=(28, 20, 16, 255), outline=(214, 196, 150, 255), width=2)
        elif s["type"] == "lookout":
            od.polygon([(x, z - 7), (x + 6, z), (x, z + 7), (x - 6, z)], fill=(255, 255, 255, 255), outline=(60, 60, 70, 255))
    base.alpha_composite(ov)
    out = base.convert("RGB")
    path = d / f"map_{size}.png"
    out.save(path, optimize=True)
    print("map", path, out.size, path.stat().st_size, "bytes")


if __name__ == "__main__":
    render_to(sys.argv[1])
