"""World generator entry point: python tools/worldgen/build.py <map> [--out DIR] [--no-preview]"""
import argparse
import hashlib
import json
import math
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).parent))
from terrain import build_terrain  # noqa: E402
from scatter import BIOMES, compute_slope, biome_field, build_splat, build_grass, scatter  # noqa: E402

VERSION = "0.1.0"
ROOT = Path(__file__).resolve().parents[2]


def _save(path, arr):
    Image.fromarray(arr).save(path)


def _dump(path, obj):
    path.write_text(json.dumps(obj, separators=(",", ":")), encoding="utf8")


def generate(layout, out):
    res = layout["resolution_m"]
    seed = layout["seed"]
    T = build_terrain(layout, res)
    H = T["H"]
    hmin, hmax = float(H.min()), float(H.max())
    slope = compute_slope(H, res)
    names = list(BIOMES)
    bidx, edge = biome_field(layout, T["X"], T["Z"], seed, BIOMES)
    splat = build_splat(layout, T, slope, bidx, names, seed)
    grass = build_grass(T, slope, splat, bidx, names, edge, seed, BIOMES)
    objs = scatter(layout, T, slope, bidx, edge, names, BIOMES, seed)
    ss = int(layout.get("splat_scale", 1))
    if ss > 1:
        splat = build_splat(layout, T, slope, bidx, names, seed, scale=ss)

    out.mkdir(parents=True, exist_ok=True)
    h16 = np.clip(np.round((H - hmin) / (hmax - hmin) * 65535), 0, 65535).astype("<u2")
    dmax = max(math.ceil(float(T["water_depth"].max()) * 10) / 10, 0.1)
    w16 = np.clip(np.round(T["water_depth"] / dmax * 65535), 0, 65535).astype("<u2")
    alpha = np.full(splat[0].shape, 255, np.uint8)
    _save(out / "height.png", h16)
    _save(out / "slope.png", np.clip(np.round(slope * 2), 0, 255).astype(np.uint8))
    _save(out / "water.png", w16)
    _save(out / "splat.png", np.dstack([splat[0], splat[1], splat[2], splat[3]]))
    _save(out / "splat2.png", np.dstack([splat[4], splat[5], np.zeros_like(alpha), alpha]))
    _save(out / "grass.png", grass)
    _save(out / "biome.png", bidx.astype(np.uint8))

    _dump(out / "objects.json", {"version": 1, "count": len(objs), "objects": objs})
    rivers = []
    for r in T["rivers"]:
        pts = [[round(float(p[0]), 2), round(float(p[1]), 2), round(float(s), 3), round(float(w), 2)]
               for p, s, w in zip(r["pts"][::4], r["S"][::4], r["width"][::4])]
        rivers.append({"id": r["id"], "point_fields": ["x", "z", "surface_y", "width"], "points": pts,
                       "depth": r["depth"]})
    bridges = [{"id": o["bridge"], "pos": o["pos"], "y": o["y"], "yaw": o["yaw"], "scale": o["scale"]}
               for o in objs if o.get("bridge")]
    _dump(out / "water.json", {"version": 1, "flow": "river points run downstream (first = upstream)",
                               "rivers": rivers, "lakes": T["lakes"], "fords": T["fords"], "bridges": bridges})
    roads = [{"id": r["id"], "type": r["type"], "width": r["width"], "max_grade": r["max_grade"],
              "step_m": round(r["step"], 3),
              "samples": [[round(float(p[0]), 2), round(float(p[1]), 2), round(float(y), 3)]
                          for p, y in zip(r["pts"], r["y"])],
              "spans": r["spans"]} for r in T["roads"]]
    _dump(out / "features.json", {"version": 1, "zones": layout.get("zones", []), "pois": layout.get("pois", []),
                                  "pads": T["pads"], "roads": roads})

    files = {}
    for f in ["height.png", "slope.png", "water.png", "splat.png", "splat2.png", "grass.png", "biome.png",
              "objects.json", "water.json", "features.json"]:
        files[f] = hashlib.sha256((out / f).read_bytes()).hexdigest()
    levels = sorted({round(float(r["S"].max()), 2) for r in T["rivers"]} | {round(l["level"], 2) for l in T["lakes"]})
    meta = {"format_version": 1, "generator_version": VERSION, "map": layout["name"], "seed": seed,
            "size_m": layout["size_m"], "resolution_m": res, "width_px": T["nx"], "height_px": T["nz"],
            "origin_m": [0.0, 0.0], "splat_scale": ss, "splat_width_px": int(splat[0].shape[1]),
            "splat_height_px": int(splat[0].shape[0]),
            "sampling": "pixel centre: world x = (col + 0.5) * resolution, world z = (row + 0.5) * resolution",
            "height_min": round(hmin, 4), "height_max": round(hmax, 4),
            "height_encoding": "y = height_min + v / 65535 * (height_max - height_min)",
            "slope_encoding": "8-bit, degrees * 2 (clamped at 127.5 deg)",
            "water_depth_max": dmax,
            "water_encoding": "16-bit depth: depth_m = v / 65535 * water_depth_max; 0 = dry; surface y = terrain y + depth",
            "water_levels": levels,
            "splat_encoding": "splat.png RGBA = grass, dirt, rock, path; splat2.png R = sand/bank, G = snow; "
                              "the six weights sum to 255",
            "grass_encoding": "8-bit grass density 0..255",
            "biomes": names, "biome_encoding": "biome.png 8-bit index into biomes",
            "height_sha256": hashlib.sha256(h16.tobytes()).hexdigest(), "files_sha256": files}
    _dump(out / "meta.json", meta)
    return meta


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("map")
    ap.add_argument("--out", help="output dir (default: shared/world/<map>)")
    ap.add_argument("--no-preview", action="store_true")
    a = ap.parse_args()
    src = ROOT / "shared" / "world" / a.map
    layout = json.loads((src / "layout.json").read_text(encoding="utf8"))
    out = Path(a.out) if a.out else src
    t0 = time.time()
    generate(layout, out)
    print(f"generated {a.map} in {time.time() - t0:.1f}s -> {out}")
    if not a.no_preview:
        from preview import render
        render(out)


if __name__ == "__main__":
    main()
