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
    feat["_water"] = json.loads((f / "water.json").read_text(encoding="utf8"))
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
        ends = [p for p, k in zip((sf["pts"][0], sf["pts"][-1]), sf["ends"]) if k == "open"]  # a linked end meets a deck, not the ground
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
        r = max((c.get("r", 0.0) for c in _shapes(t)), default=0.0)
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
    caves = [p for p in feat["pois"] if p.get("kind") == "cave"]
    sites = [i for i in lay["required_poi_ids"] if i in pois] + [c["id"] for c in caves]
    def reached(p):
        j, i = cell(p)
        k = int(16 / CELL_M)
        return bool(seen[max(j - k, 0):j + k + 1, max(i - k, 0):i + k + 1].any())

    unreach = [i for i in sites if not reached(pois[i])]
    rep("walkability from player_spawn to all required sites and cave mouths", not unreach, f"unreachable {unreach}")
    relief_checks(rep, meta, H, W, SL, objs, feat, pois, lay, res)
    return ok_all


def relief_checks(rep, meta, H, W, SL, objs, feat, pois, lay, res):
    """D-64: relief, lookouts, caves, water features, tree window, road grades, decoration."""
    import forest_relief as fr
    n = H.shape[0]
    gx, gz = (np.arange(n) + 0.5) * res, (np.arange(n) + 0.5) * res
    X, Z = np.meshgrid(gx, gz)
    inner = np.hypot(X - 768, Z - 768) < 560
    peaks = sorted(float(H[int(p["pos"][1] / res), int(p["pos"][0] / res)]) - fr.FLOOR for p in feat["pois"]
                   if p["id"] in ("lookout_north_peak", "lookout_southeast_peak"))
    rep("two mountains 60-100 m above the forest floor", len(peaks) == 2 and 60 <= peaks[0] and peaks[1] <= 100,
        f"{[round(v) for v in peaks]} m")
    rep("broken relief (inland height std >= 12 m, steep risers >= 52 deg exist)", float(H[inner].std()) >= 12 and (SL[inner] >= 52).sum() > 500,
        f"std {H[inner].std():.1f} m")
    look = [p for p in feat["pois"] if p["type"] == "lookout"]
    rep("lookouts: the 2 old ones plus 2-4 new (type lookout)", 4 <= len(look) <= 6, f"{len(look)}: {[p['id'] for p in look]}")
    for p in feat["pois"]:
        if p.get("kind") != "cave":
            continue
        d = np.array([math.sin(p["yaw"]), math.cos(p["yaw"])])
        m = np.array(p["pos"])
        nv = np.array([-d[1], d[0]])
        L, hw = p["room"]["length_m"], p["room"]["width_m"] / 2
        h = lambda q: float(H[int(q[1] / res), int(q[0] / res)])
        floor = max(abs(h(m + d * u + nv * v) - p["ground_y"]) for u in np.linspace(1, L - 1, 6) for v in np.linspace(-hw + 1, hw - 1, 5))
        back = min(h(m + d * (L + 3) + nv * v) - p["ground_y"] for v in (-hw / 2, 0, hw / 2))
        rep(f"{p['id']}: flat room, notch >= 8 m wide and >= 6 m deep", floor <= 0.35 and back >= 6.0 and 2 * hw >= 8,
            f"floor dev {floor:.2f} m, back wall {back:.1f} m, room {2 * hw:.0f} x {L:.0f} m, yaw {p['yaw']}")
    hol = pois["goblin_hollow"]
    g = next(p for p in feat["pois"] if p["id"] == "cave_goblin")
    dg = np.array([math.sin(g["yaw"]), math.cos(g["yaw"])])
    u = (hol[0] - g["pos"][0]) * dg[0] + (hol[1] - g["pos"][1]) * dg[1]
    v = -(hol[0] - g["pos"][0]) * dg[1] + (hol[1] - g["pos"][1]) * dg[0]
    rep("goblin_hollow stands inside the goblin cave room", 0 < u < g["room"]["length_m"] and abs(v) < g["room"]["width_m"] / 2,
        f"u {u:.1f}, v {v:.1f}")
    wj = feat["_water"]
    nf = [w for w in wj["waterfalls"] if w["id"].startswith("brook_")]
    npnd = [l for l in wj["lakes"] if l["id"].startswith("pond_")]
    rep("3-5 waterfalls on risers and 3-4 ponds", 3 <= len(nf) <= 5 and 3 <= len(npnd) <= 4, f"{len(nf)} falls, {len(npnd)} ponds")
    e = fr.swamp_e(X, Z)
    inn = e <= 0.95
    wet = float((W[inn] > 0.02).mean())
    size = (2 * fr.SWAMP["a"], 2 * fr.SWAMP["b"])
    rep("swamp: wadeable (<= 0.6 m), 0.15-0.6 wet, 80-140 m, no required site inside", float(W[inn].max()) <= 0.6 and 0.15 <= wet <= 0.6
        and 80 <= size[1] and size[0] <= 140 and not [i for i in lay["required_poi_ids"] if i in pois and float(fr.swamp_e(np.array([pois[i][0]]), np.array([pois[i][1]]))[0]) < 1.6],
        f"max depth {W[inn].max():.2f}, wet {wet:.2f}, {size[0]:.0f} x {size[1]:.0f} m at {fr.SWAMP['center']}")
    rep("bog zone in features.json", any(b["id"] == "deepwood_bog" and len(b["poly"]) >= 8 for b in feat.get("bogs", [])))
    trees = [o for o in objs if o["kind"] == "tree"]
    rep("tree count 350-430", 350 <= len(trees) <= 430, f"{len(trees)}")
    bad = []
    for r in feat["roads"]:
        s_ = np.array(r["samples"])
        d_ = np.hypot(*np.diff(s_[:, :2], axis=0).T)
        sp = {i for a, b in r["spans"] for i in range(a, b)}
        gmax = max((abs(np.diff(s_[:, 2])[i]) / d_[i] for i in range(len(d_)) if i not in sp and d_[i] > 0), default=0.0)
        lim = 15.0 if r["type"] == "trail" else 12.0
        if math.degrees(math.atan(gmax)) > lim:
            bad.append((r["id"], round(math.degrees(math.atan(gmax)), 1)))
    rep("road grade <= 12 deg, trail <= 15 deg", not bad, str(bad))
    cnt = {}
    for o in objs:
        cnt[o["id"]] = cnt.get(o["id"], 0) + 1
    grp = lambda *pre: sum(v for k, v in cnt.items() if k.startswith(pre))
    rep("decoration present (rocks, bushes, plants, crystals, cliffs, swamp props)",
        grp("rock_", "boulder", "lake_shore") >= 250 and grp("bush_") >= 300 and grp("fern", "reeds") >= 500 and grp("crystal_") >= 30
        and grp("cliff_") >= 150 and cnt.get("rock_spire", 0) >= 30 and all(cnt.get(k, 0) for k in
                                                                            ("cattail_clump_a", "lily_pads_a", "snag_stump_a", "bog_log_a")),
        f"rocks {grp('rock_', 'boulder', 'lake_shore')}, bushes {grp('bush_')}, plants {grp('fern', 'reeds')}, crystals {grp('crystal_')}, "
        f"cliff {grp('cliff_')}, objects {len(objs)}")
    clash = []
    for o in objs:
        if o["kind"] not in ("rock", "bush") or o.get("src") in ("cliff", "part"):
            continue
        for c in _shapes(o):  # every collider form: one shape, a list of shapes, none
            if c.get("shape") != "circle" or not c.get("solid", True):
                continue
            for rd in feat["roads"]:
                p = np.array([q[:2] for q in rd["samples"]])
                if np.hypot(p[:, 0] - o["pos"][0], p[:, 1] - o["pos"][1]).min() < rd["width"] / 2 + c["r"]:
                    clash.append((o["id"], o["pos"]))
                    break
    rep("no solid rock on a road or trail", not clash, str(clash[:3]))
