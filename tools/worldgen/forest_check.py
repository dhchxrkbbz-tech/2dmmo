"""Checks on a generated forest_isle map folder: python tools/worldgen/design_forest.py --check-only [--out DIR]

Deck loader (server DeckMap, ramps <= balance.deck.max_slope_deg), no tree in a road or pad, required POIs, and a coarse
walkability search between all sites (slope, water, tree / rock colliders; decks join the two feet of every crossing)."""
import json
import math
import sys
from collections import deque
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "server" / "src"))

CELL_M = 4.0


def load(folder):
    f = Path(folder)
    meta = json.loads((f / "meta.json").read_text(encoding="utf8"))
    n = meta["width_px"]
    h = np.fromfile(f / "height.r16", "<u2").reshape(n, n).astype(float) / 65535 * (meta["height_max"] - meta["height_min"]) + meta["height_min"]
    w = np.fromfile(f / "water.r16", "<u2").reshape(n, n).astype(float) / 65535 * meta["water_depth_max"]
    sl = np.fromfile(f / "slope.r8", "u1").reshape(n, n) / 2.0
    objs = json.loads((f / "objects.json").read_text(encoding="utf8"))["objects"]
    feat = json.loads((f / "features.json").read_text(encoding="utf8"))
    return meta, h, w, sl, objs, feat


def _shapes(o):
    c = o.get("collision")
    return c if isinstance(c, list) else ([c] if c else [])


def run(folder, log=print, debug=None):
    from haelion_server.world.decks import DeckMap
    meta, H, W, SL, objs, feat = load(folder)
    res = meta["resolution_m"]
    ok_all = True

    def rep(name, ok, detail=""):
        nonlocal ok_all
        ok_all &= bool(ok)
        log(f"[{'ok' if ok else 'FAIL'}] {name} {detail}")

    lay = json.loads((Path(__file__).parent / "forest_layout.json").read_text(encoding="utf8"))
    bal = json.loads((ROOT / "shared" / "data" / "balance.json").read_text(encoding="utf8"))
    dm = DeckMap.load(Path(folder) / "decks.json")
    steep = dm.steepest_deg()
    rep("deck loader + ramp slope", steep <= bal["deck"]["max_slope_deg"], f"steepest {steep:.1f} deg, {len(dm.surfaces)} surfaces")

    entry = []  # deck ends that meet the ground (crossing feet, tree-camp ramp foot) must be within 0.4 m of it and dry
    for sf in json.loads((Path(folder) / "decks.json").read_text(encoding="utf8"))["surfaces"]:
        if sf["kind"] != "strip":
            continue
        ends = sf["pts"][:1] + sf["pts"][-1:] if sf["id"].startswith("forest_") else sf["pts"][:1]
        for e in ends:
            j, i = int(e[2] / res), int(e[0] / res)
            gy = H[min(max(j, 0), H.shape[0] - 1), min(max(i, 0), H.shape[1] - 1)]
            wet = W[min(max(j, 0), H.shape[0] - 1), min(max(i, 0), H.shape[1] - 1)]
            if abs(e[1] - gy) > 0.4 or wet > 0.05:
                entry.append((sf["id"], round(e[1] - gy, 2), round(wet, 2)))
    rep("deck ends meet dry ground (<= 0.4 m)", not entry, str(entry) if entry else f"{len(dm.surfaces)} surfaces")

    pois = {p["id"]: p["pos"] for p in feat["pois"]}
    miss = [i for i in lay["required_poi_ids"] if i not in pois]
    rep("required POI ids", not miss, f"missing {miss}" if miss else f"{len(lay['required_poi_ids'])} present")

    trees = [o for o in objs if o["kind"] == "tree"]
    bad = []
    for t in trees:
        r = t["collision"]["r"]
        for rd in feat["roads"]:
            p = np.array([s[:2] for s in rd["samples"]])
            if np.hypot(p[:, 0] - t["pos"][0], p[:, 1] - t["pos"][1]).min() < rd["width"] / 2 + r:
                bad.append(("road", rd["id"], t["pos"]))
        for pd in feat["pads"]:
            if math.hypot(t["pos"][0] - pd["center"][0], t["pos"][1] - pd["center"][1]) < pd["radius"] + r and t.get("src") == "proc":
                bad.append(("pad", pd["id"], t["pos"]))
    cap = pois["capital"]
    near = [t["pos"] for t in trees if math.hypot(t["pos"][0] - cap[0], t["pos"][1] - cap[1]) < 130]
    rep("no tree in a road / pad", not bad, f"{len(trees)} trees, {bad[:3]}")
    rep("no tree within 130 m of the capital", not near, f"{near[:3]}")

    # walkability on a coarse grid
    n = int(1536 / CELL_M)
    step = max(1, int(round(CELL_M / res)))
    sub = lambda a: a[step // 2::step, step // 2::step][:n, :n]
    h, wt, s = sub(H), sub(W), sub(SL)
    free = (s <= 40) & (wt <= 1.8)
    cx = (np.arange(n) + 0.5) * CELL_M
    gx, gz = np.meshgrid(cx, cx)
    for o in objs:
        for sh in _shapes(o):
            if sh["shape"] != "circle" or not sh.get("solid", True):
                continue
            g0 = o["y"]
            r = sh["r"]
            if "profile" in sh:
                prof = sh["profile"]
                r = max(rr for yy, rr in prof if yy <= g0 + 2.0) if any(yy <= g0 + 2.0 for yy, _ in prof) else prof[0][1]
            if "y0" in sh and sh["y0"] > g0 + 1.8:
                continue
            i0, i1 = max(int((o["pos"][0] - r - 1) / CELL_M), 0), min(int((o["pos"][0] + r + 1) / CELL_M) + 1, n)
            j0, j1 = max(int((o["pos"][1] - r - 1) / CELL_M), 0), min(int((o["pos"][1] + r + 1) / CELL_M) + 1, n)
            d = np.hypot(gx[j0:j1, i0:i1] - o["pos"][0], gz[j0:j1, i0:i1] - o["pos"][1])
            free[j0:j1, i0:i1] &= d > r + 0.6
    cell = lambda p: (min(max(int(p[1] / CELL_M), 0), n - 1), min(max(int(p[0] / CELL_M), 0), n - 1))
    links = {}
    for c in json.loads((Path(folder) / "meta.json").read_text(encoding="utf8")).get("decks", []):
        if c["kind"] in ("root", "log"):
            a, b = cell(c["feet"][0]), cell(c["feet"][1])
            links.setdefault(a, []).append(b)
            links.setdefault(b, []).append(a)
            free[a] = free[b] = True
    start = cell(pois["player_spawn"])
    seen = np.zeros((n, n), bool)
    seen[start] = True
    q = deque([start])
    while q:
        j, i = q.popleft()
        nb = [(j + dj, i + di) for dj in (-1, 0, 1) for di in (-1, 0, 1) if (dj or di)] + links.get((j, i), [])
        for b in nb:
            if 0 <= b[0] < n and 0 <= b[1] < n and not seen[b] and free[b]:
                if abs(b[0] - j) <= 1 and abs(b[1] - i) <= 1 and (j, i) not in links.get(b, []):
                    dh = abs(h[b] - h[j, i])
                    if math.degrees(math.atan2(dh, CELL_M * math.hypot(b[0] - j, b[1] - i))) > 40:
                        continue
                seen[b] = True
                q.append(b)
    if debug:
        from PIL import Image
        Image.fromarray(np.where(seen, 255, np.where(free, 90, 0)).astype(np.uint8)).save(debug)
    sites = [i for i in lay["required_poi_ids"] if i in pois]
    def reached(p):
        j, i = cell(p)
        k = int(16 / CELL_M)
        return bool(seen[max(j - k, 0):j + k + 1, max(i - k, 0):i + k + 1].any())

    unreach = [i for i in sites if not reached(pois[i])]
    rep("walkability from player_spawn to all required sites", not unreach, f"unreachable {unreach}")
    return ok_all
