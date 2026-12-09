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
from util import blur  # noqa: E402
from scatter import BIOMES, BIOMES_WORLD, compute_slope, biome_field, build_splat, build_grass, scatter, parcel_dirt  # noqa: E402

VERSION = "0.2.0"
CHUNK_M = 64
BIOME_SETS = {"sample": BIOMES, "world": BIOMES_WORLD}
ROOT = Path(__file__).resolve().parents[2]


def _save(path, arr):
    Image.fromarray(arr).save(path)


def _dump(path, obj):
    path.write_text(json.dumps(obj, separators=(",", ":")), encoding="utf8")


def _chunks(objs, W, D):
    cols, rows = int(math.ceil(W / CHUNK_M)), int(math.ceil(D / CHUNK_M))
    ch = {}
    for i, o in enumerate(objs):
        ch.setdefault(f"{min(int(o['pos'][0] // CHUNK_M), cols - 1)},{min(int(o['pos'][1] // CHUNK_M), rows - 1)}",
                      []).append(i)
    return {"version": 1, "chunk_m": CHUNK_M, "cols": cols, "rows": rows, "key": "cx,cz",
            "note": "values are indices into objects.json 'objects'", "chunks": ch}


def generate(layout, out):
    res = layout["resolution_m"]
    seed = layout["seed"]
    biomes = BIOME_SETS[layout.get("biome_set", "sample")]
    tm = {}
    t0 = time.time()

    def lap(name):
        tm[name] = round(time.time() - t0, 1)

    T = build_terrain(layout, res)
    lap("terrain")
    H = T["H"]
    hmin, hmax = float(H.min()), float(H.max())
    slope = compute_slope(H, res)
    names = list(biomes)
    bidx, edge = biome_field(layout, T["X"], T["Z"], seed, biomes, H)
    if layout.get("soft_forest_splat") and "forest" in names:
        T["forest_w"] = blur((bidx == names.index("forest")).astype(np.float64), layout["soft_forest_splat"] / res)
    fd = parcel_dirt(layout, T)
    if fd is not None:
        T["field_dirt"] = fd
    splat = build_splat(layout, T, slope, bidx, names, seed)
    grass = build_grass(T, slope, splat, bidx, names, edge, seed, biomes)
    lap("base maps")
    objs = scatter(layout, T, slope, bidx, edge, names, biomes, seed)
    lap("objects")
    ss = int(layout.get("splat_scale", 1))
    if ss > 1:
        splat = build_splat(layout, T, slope, bidx, names, seed, scale=ss)
    lap("splat")

    out.mkdir(parents=True, exist_ok=True)
    h16 = np.clip(np.round((H - hmin) / (hmax - hmin) * 65535), 0, 65535).astype("<u2")
    dmax = max(math.ceil(float(T["water_depth"].max()) * 10) / 10, 0.1)
    w16 = np.clip(np.round(T["water_depth"] / dmax * 65535), 0, 65535).astype("<u2")
    _save(out / "height.png", h16)
    _save(out / "slope.png", np.clip(np.round(slope * 2), 0, 255).astype(np.uint8))
    _save(out / "water.png", w16)
    alpha = np.full(splat[0].shape, 255, np.uint8)
    _save(out / "splat.png", np.dstack([splat[0], splat[1], splat[2], splat[3]]))
    _save(out / "splat2.png", np.dstack([splat[4], splat[5], np.zeros_like(alpha), alpha]))
    s8 = np.clip(np.round(slope * 2), 0, 255).astype(np.uint8)
    g8 = np.ascontiguousarray(grass)
    h16.tofile(out / "height.r16")
    w16.tofile(out / "water.r16")
    s8.tofile(out / "slope.r8")
    g8.tofile(out / "grass.r8")
    W, D = layout["size_m"]
    _dump(out / "objects_chunks.json", _chunks(objs, W, D))
    _save(out / "grass.png", grass)
    _save(out / "biome.png", bidx.astype(np.uint8))

    _dump(out / "objects.json", {"version": 1, "count": len(objs), "objects": objs})
    isl = layout.get("island")
    rivers = []
    for r in T["rivers"]:
        pts = [[round(float(p[0]), 2), round(float(p[1]), 2), round(float(s), 3), round(float(w), 2)]
               for p, s, w in zip(r["pts"][::4], r["S"][::4], r["width"][::4])]
        rivers.append({"id": r["id"], "point_fields": ["x", "z", "surface_y", "width"], "points": pts,
                       "depth": r["depth"]})
    info = {b["id"]: b for b in T["bridges"]}
    bridges = [{"id": o["bridge"], "pos": o["pos"], "y": o["y"], "yaw": o["yaw"], "scale": o["scale"],
                "deck_y": info[o["bridge"]]["deck_y"], "a": info[o["bridge"]]["a"], "b": info[o["bridge"]]["b"],
                "width": info[o["bridge"]]["width"], "prop": o["id"],
                **{k: info[o["bridge"]][k] for k in ("base_y", "flat_m", "ramp_m") if k in info[o["bridge"]]}}
               for o in objs if o.get("bridge")]
    _dump(out / "water.json", {"version": 1, "flow": "river points run downstream (first = upstream)",
                               "rivers": rivers, "lakes": T["lakes"], "fords": T["fords"], "bridges": bridges,
                               **({"sea": {"level": isl["level"], "coast": isl["coast"][::4]}} if isl else {})})
    roads = [{"id": r["id"], "type": r["type"], "width": r["width"], "max_grade": r["max_grade"],
              "step_m": round(r["step"], 3),
              "samples": [[round(float(p[0]), 2), round(float(p[1]), 2), round(float(y), 3)]
                          for p, y in zip(r["pts"], r["y"])],
              "spans": r["spans"]} for r in T["roads"]]
    _dump(out / "features.json", {"version": 1, "zones": layout.get("zones", []), "pois": layout.get("pois", []),
                                  "pads": T["pads"], "roads": roads,
                                  **({"walk_bounds": isl["walk_bounds"]} if isl and isl.get("walk_bounds") else {})})

    needs = layout.get("needs_assets")
    if needs is not None:
        have = {f.name[5:-4] for f in (ROOT / "client" / "assets" / "generated" / "props").glob("prop_*.glb")}
        used = {}
        for o in objs:
            used[o["id"]] = used.get(o["id"], 0) + 1
        kit = set(layout.get("kit_assets", []))
        missing = sorted(set(used) - have - kit)
        unknown = [m for m in missing if m not in needs]
        assert not unknown, f"props without a needs_assets entry: {unknown}"
        _dump(out / "needs_assets.json", {
            "version": 1, "note": "Props used by objects.json that have no client/assets/generated/props/prop_<id>.glb "
            "yet. footprint = collision shape at scale 1 (null = none); size_m = approximate [x, y, z] metres.",
            "kit_promised": sorted(kit & set(used) - have),
            "assets": {m: {"description": needs[m][0], "footprint": needs[m][1], "size_m": needs[m][2],
                           "count": used[m]} for m in missing}})
    files = {}
    for f in ["height.png", "slope.png", "water.png", "splat.png", "splat2.png", "grass.png", "biome.png",
              "height.r16", "water.r16", "slope.r8", "grass.r8",
              "objects.json", "objects_chunks.json", "water.json", "features.json"] + (
            ["needs_assets.json"] if layout.get("needs_assets") is not None else []):
        files[f] = hashlib.sha256((out / f).read_bytes()).hexdigest()
    levels = sorted({round(float(r["S"].max()), 2) for r in T["rivers"]} | {round(l["level"], 2) for l in T["lakes"]} | (
        {round(layout["island"]["level"], 2)} if layout.get("island") else set()))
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
            "binary_encoding": "height.r16 / water.r16: raw little-endian uint16, row-major (row = z), same values as "
                               "height.png / water.png; slope.r8 / grass.r8: raw uint8, same values as the PNGs",
            "object_chunk_m": CHUNK_M, "object_count": len(objs),
            "biomes": names, "biome_encoding": "biome.png 8-bit index into biomes",
            "height_sha256": hashlib.sha256(h16.tobytes()).hexdigest(), "files_sha256": files}
    cnt = {}
    for o in objs:
        cnt[o["id"]] = cnt.get(o["id"], 0) + 1
    per = {}
    for o in objs:
        key = (int(o["pos"][0] // CHUNK_M), int(o["pos"][1] // CHUNK_M))
        per[key] = per.get(key, 0) + 1
    meta["object_stats"] = {"by_id": dict(sorted(cnt.items(), key=lambda kv: -kv[1])),
                            "max_per_chunk": max(per.values()) if per else 0, "chunks_used": len(per)}
    meta["timing_s"] = tm
    _dump(out / "meta.json", meta)
    return meta


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("map")
    ap.add_argument("--out", help="output dir (default: shared/world/<map>)")
    ap.add_argument("--no-preview", action="store_true")
    ap.add_argument("--res", type=float, help="override resolution_m (fast layout iteration, use with --out)")
    a = ap.parse_args()
    src = ROOT / "shared" / "world" / a.map
    layout = json.loads((src / "layout.json").read_text(encoding="utf8"))
    if a.res:
        layout["resolution_m"] = a.res
        layout["splat_scale"] = 1
    out = Path(a.out) if a.out else src
    t0 = time.time()
    meta = generate(layout, out)
    print("timing", meta["timing_s"], "objects", meta["object_count"], "max/chunk", meta["object_stats"]["max_per_chunk"])
    print(f"generated {a.map} in {time.time() - t0:.1f}s -> {out}")
    if not a.no_preview:
        from preview import render
        render(out, 2048 if layout["size_m"][0] > 600 else 1024)


if __name__ == "__main__":
    main()
