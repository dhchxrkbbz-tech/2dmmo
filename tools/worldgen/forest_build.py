"""forest_isle, second half: objects (trees, rocks, mushrooms, lanterns, crossings, parts), decks, rasters and output files.

Input is the dict returned by design_forest.generate (terrain, water, roads, crossings); see design_forest.py."""
import hashlib
import json
import math
from pathlib import Path

import numpy as np
from PIL import Image

import forest_decks as fd
from util import blur, dist_to_polyline, fbm, smoothstep

CHUNK_M = 64
SWAMP_ID = "deepwood_bog"
TREE_IDS = ["giant_tree_01", "giant_tree_02", "giant_tree_03", "giant_tree_04"]
TREE_P = [0.30, 0.30, 0.28, 0.12]
TREE_WINDOW = (405, 460)  # candidates + fixed trees before the neighbour rule (D-64: open ridges, 350-420 trees)


def r2(v):
    return round(float(v), 2)


def slope_deg(H, res):
    gz, gx = np.gradient(H, res)
    return np.degrees(np.arctan(np.hypot(gx, gz)))


class Keepout:
    """What objects must stay clear of: roads, site pads / clearings, crossing strips, steep or wet ground."""

    def __init__(self, T, sl, extra_strips):
        self.T, self.g, self.sl = T, T["g"], sl
        self.roads = [(r["pts"], r["width"] / 2) for r in T["roads"]]
        self.strips = np.concatenate([np.asarray(s, float) for s in extra_strips]) if extra_strips else np.zeros((0, 2))
        self.sites = [s for s in T["plan"]["sites"] if s["pad"] > 0]

    def road_clear(self, xs, zs):
        m = np.full(np.shape(xs), 1e3)
        for pts, hw in self.roads:
            m = np.minimum(m, dist_to_polyline(xs, zs, pts) - hw)
        return m

    def strip_clear(self, xs, zs):
        m = np.full(np.shape(xs), 1e3)
        for p in self.strips[::2]:
            m = np.minimum(m, np.hypot(xs - p[0], zs - p[1]))
        return m

    def site_clear(self, xs, zs, key="clear"):
        m = np.full(np.shape(xs), 1e3)
        for s in self.sites:
            m = np.minimum(m, np.hypot(xs - s["pos"][0], zs - s["pos"][1]) - s[key])
        return m

    def ring_ok(self, xs, zs, rad, max_slope):
        """No water and no steep ground at the centre or on a ring of radius `rad` around it."""
        g, ok = self.g, np.ones(np.shape(xs), bool)
        isl = self.T["lake"]["island"]  # the lake island stays free of trees (its landing is too small for a trunk)
        ok &= np.hypot(xs - isl["center"][0], zs - isl["center"][1]) > isl["radius"] + rad + 4.0
        for k in range(9):
            a = 2 * math.pi * k / 8
            rr = 0.0 if k == 8 else rad
            px, pz = xs + rr * math.cos(a), zs + rr * math.sin(a)
            ok &= (g.nearest(self.sl, px, pz) <= max_slope) & (g.nearest(self.T["water"], px, pz) < 0.02)
        return ok


def spacing_field(xs, zs, seed):
    """Local tree spacing 42-75 m: dense groves (42-50) and looser stretches (60-75), blue-noise style."""
    n = fbm(xs, zs, 330.0, 3, seed + 81)
    return 42.0 + 24.0 * smoothstep((n + 0.12) / 0.5)


def open_field(T, sl):
    """0 = closed canopy (valleys), 1 = open (summits, ridge tops, cliff edges, mountain shoulders): thins out the trees there."""
    g, H = T["g"], T["H"]
    high = smoothstep((H - 95.0) / 28.0)
    ridge = smoothstep((H - blur(H, 60.0 / g.res) - 2.0) / 5.0)
    edge = smoothstep(blur((sl > 38).astype(float), 14.0 / g.res) / 0.15)
    return np.clip(np.maximum(high, np.maximum(0.8 * ridge, 0.85 * edge)), 0, 1)


def poisson(T, kp, rng, fixed, k, seed, r_min):
    """Variable-radius dart throwing: a candidate is kept when it is at least spacing(x, z) * k from every kept point."""
    cell = 80.0
    grid, pts = {}, []

    def put(x, z, sp):
        pts.append((x, z, sp))
        grid.setdefault((int(x // cell), int(z // cell)), []).append(len(pts) - 1)

    for f in fixed:
        put(f["pos"][0], f["pos"][1], 0.0)
    cand = rng.uniform(0, 1536, (90000, 2))
    xs, zs = cand[:, 0], cand[:, 1]
    cap = T["sites"]["capital"]
    th = np.arctan2(zs - 768.0, xs - 768.0)
    ok = (T["rim"].R(th) - np.hypot(xs - 768.0, zs - 768.0) - T["rim"].W(th)) > 14 + r_min
    ok &= np.hypot(xs - cap["pos"][0], zs - cap["pos"][1]) >= cap["clear"] + r_min
    ok &= kp.site_clear(xs, zs) > r_min
    ok &= kp.road_clear(xs, zs) > r_min + 1.0
    ok &= kp.strip_clear(xs, zs) > r_min + 4.0
    ok &= kp.ring_ok(xs, zs, r_min, 38.0)
    sp = spacing_field(xs, zs, seed) * k * (1.0 + 1.3 * T["g"].nearest(T["open"], xs, zs))
    out = []
    for i in np.flatnonzero(ok):
        x, z, d = float(xs[i]), float(zs[i]), float(sp[i])
        cx, cz = int(x // cell), int(z // cell)
        if any(math.hypot(x - pts[j][0], z - pts[j][1]) < max(d, pts[j][2]) for a in (-1, 0, 1) for b in (-1, 0, 1)
               for j in grid.get((cx + a, cz + b), ())):
            continue
        put(x, z, d)
        out.append((x, z))
    return out


def nearest_idx(P):
    P = np.asarray(P)
    d = np.hypot(P[:, None, 0] - P[None, :, 0], P[:, None, 1] - P[None, :, 1])
    np.fill_diagonal(d, 1e9)
    return d.argmin(1), d


def scatter_trees(T, kit, kp, rng, fixed, seed=7120450):
    """Organic layout: Poisson-disc with a varying spacing, then variants so that no tree shares its id with its nearest
    neighbour and trunks keep >= 7 m between them. `fixed` = [{"pos", "id", "r"}] (landmarks, tree-camp trees) are kept as is.
    Returns (new tree objects, all tree positions with ids)."""
    g, H = T["g"], T["H"]
    cap = T["sites"]["capital"]
    base_r = [kit[t]["profile"][0][1] for t in TREE_IDS]
    k = 1.0
    for _ in range(6):
        pos = poisson(T, kp, np.random.default_rng(seed + 3), fixed, k, seed, min(base_r) * 0.85)
        total = len(pos) + len(fixed)
        if TREE_WINDOW[0] <= total <= TREE_WINDOW[1]:
            break
        k *= math.sqrt(total / (0.5 * sum(TREE_WINDOW)))
    P = np.array(pos).reshape(-1, 2)
    nf = len(fixed)
    allp = np.vstack([np.array([f["pos"] for f in fixed]).reshape(-1, 2), P]) if nf else P
    n = len(allp)
    scale = np.concatenate([np.ones(nf), rng.uniform(0.85, 1.1, len(P))])
    xs, zs = allp[:, 0], allp[:, 1]
    th = np.arctan2(zs - 768.0, xs - 768.0)
    s_in = T["rim"].R(th) - np.hypot(xs - 768.0, zs - 768.0) - T["rim"].W(th)
    allow = np.ones((n, 4), bool)
    r0 = np.zeros((n, 4))
    for v in range(4):
        r = base_r[v] * scale
        r0[:, v] = r
        a = (s_in > 14 + r) & (np.hypot(xs - cap["pos"][0], zs - cap["pos"][1]) >= cap["clear"] + r)
        a &= (kp.site_clear(xs, zs) > r) & (kp.road_clear(xs, zs) > r + 1.0) & (kp.strip_clear(xs, zs) > r + 4.0)
        a &= kp.ring_ok(xs, zs, r, 38.0)
        allow[:, v] = a
    var = np.full(n, -1)
    for i, f in enumerate(fixed):
        var[i] = TREE_IDS.index(f["id"])
        r0[i, var[i]] = f["r"]
    alive = np.ones(n, bool)
    D = np.hypot(xs[:, None] - xs[None, :], zs[:, None] - zs[None, :])
    np.fill_diagonal(D, 1e9)

    def pick(i):
        idx = np.flatnonzero(alive)
        nn = idx[D[i, idx].argmin()]
        near = idx[(D[i, idx] < 90) & (var[idx] >= 0)]
        okv = []
        for v in range(4):
            if not allow[i, v] or (var[nn] == v) or any(var[j] == v and nn_of(j) == i for j in near):
                continue
            if any(D[i, j] < r0[i, v] + r0[j, var[j]] + 7.0 for j in near):
                continue
            okv.append(v)
        if not okv:
            return -1
        w = np.array([TREE_P[v] for v in okv])
        return int(rng.choice(okv, p=w / w.sum()))

    def nn_of(j):
        idx = np.flatnonzero(alive)
        return idx[D[j, idx].argmin()]

    for i in rng.permutation(np.arange(nf, n)):
        var[i] = pick(i)
        if var[i] < 0:
            alive[i] = False
    for _ in range(12):
        bad = False
        for i in range(nf, n):
            if not alive[i]:
                continue
            idx = np.flatnonzero(alive)
            nn = idx[D[i, idx].argmin()]
            if var[nn] == var[i]:
                var[i] = -1
                var[i] = pick(i)
                if var[i] < 0:
                    alive[i] = False
                bad = True
        if not bad:
            break
    for _ in range(300):  # last resort: drop a free tree whose nearest neighbour still shares its id
        idx = np.flatnonzero(alive)
        bad = []
        for i in idx:
            j = idx[D[i, idx].argmin()]
            if var[j] == var[i]:
                bad += [x for x in (i, j) if x >= nf][:1]
        if not bad:
            break
        alive[bad[0]] = False
    objs = []
    for i in range(nf, n):
        if alive[i]:
            objs.append(fd.tree_object(kit, TREE_IDS[var[i]], xs[i], zs[i], float(g.at(H, xs[i], zs[i])),
                                       float(rng.uniform(0, 2 * math.pi)), float(scale[i])))
    return objs


LANDMARKS = [  # (id, name, road id, fraction along the road, side, tree id)
    ("landmark_elder_oak", "Elder Oak", "capital_rootway", 0.30, 1, "giant_tree_01"),
    ("landmark_split_cedar", "Split Cedar", "capital_rootway", 0.82, -1, "giant_tree_03"),
    ("landmark_lantern_fir", "Lantern Fir", "capital_ravine", 0.30, 1, "giant_tree_02"),
    ("landmark_crow_pine", "Crow Pine", "capital_deepwood", 0.25, -1, "giant_tree_03"),
    ("landmark_old_sentinel", "Old Sentinel", "capital_deepwood", 0.80, 1, "giant_tree_01"),
    ("landmark_moss_giant", "Moss Giant", "deepwood_boss", 0.55, -1, "giant_tree_02"),
    ("landmark_twin_trunk", "Twin Trunk", "rootway_south", 0.50, 1, "giant_tree_01"),
]


def landmarks(T, kit, kp):
    """Named big trees (scale 1.1) beside the roads, with a `landmark` POI each. Returns (objects, pois, fixed records)."""
    g, H = T["g"], T["H"]
    objs, pois, fixed = [], [], []
    roads = {r["id"]: r for r in T["roads"]}
    for lid, name, rid, frac, side, tid in LANDMARKS:
        r = roads[rid]
        k = int(len(r["pts"]) * frac)
        t = r["pts"][min(k + 2, len(r["pts"]) - 1)] - r["pts"][max(k - 2, 0)]
        t = t / np.hypot(*t)
        nrm = np.array([-t[1], t[0]]) * side
        r0 = kit[tid]["profile"][0][1] * 1.1
        for off in np.arange(r0 + r["width"] / 2 + 2.0, r0 + 40.0, 2.0):
            p = r["pts"][k] + nrm * off
            if (kp.road_clear(np.array([p[0]]), np.array([p[1]]))[0] > r0 + 1.0
                    and kp.ring_ok(np.array([p[0]]), np.array([p[1]]), r0, 38.0)[0]
                    and kp.site_clear(np.array([p[0]]), np.array([p[1]]))[0] > r0
                    and kp.strip_clear(np.array([p[0]]), np.array([p[1]]))[0] > r0 + 4.0):
                break
        else:
            continue
        o = fd.tree_object(kit, tid, p[0], p[1], float(g.at(H, p[0], p[1])), 0.0, 1.1, "layout")
        o["landmark"] = lid
        objs.append(o)
        pois.append({"id": lid, "type": "landmark", "name": name, "pos": [r2(p[0]), r2(p[1])], "radius": 8})
        fixed.append({"pos": (float(p[0]), float(p[1])), "id": tid, "r": o["collision"]["r"]})
    return objs, pois, fixed


def tree_stats(trees):
    P = np.array([o["pos"] for o in trees])
    ids = [o["id"] for o in trees]
    D = np.hypot(P[:, None, 0] - P[None, :, 0], P[:, None, 1] - P[None, :, 1])
    np.fill_diagonal(D, 1e9)
    nn = D.argmin(1)
    d = D[np.arange(len(P)), nn]
    same = sum(ids[i] == ids[nn[i]] for i in range(len(P)))
    return {"count": len(P), "nearest_m": {"min": r2(d.min()), "p10": r2(np.percentile(d, 10)), "mean": r2(d.mean()),
                                           "p90": r2(np.percentile(d, 90)), "max": r2(d.max())},
            "same_id_nearest_pairs": int(same)}


def tree_arrays(objs):
    a = np.array([[o["pos"][0], o["pos"][1], o["collision"]["r"]] for o in objs if o["kind"] == "tree"]).reshape(-1, 3)
    return a


def scatter_shrooms(T, kit, kp, trees, rng, count=60):
    g, H = T["g"], T["H"]
    pts = rng.uniform(60, 1480, (4000, 2))
    xs, zs = pts[:, 0], pts[:, 1]
    th = np.arctan2(zs - 768.0, xs - 768.0)
    ok = (T["rim"].R(th) - np.hypot(xs - 768.0, zs - 768.0) - T["rim"].W(th)) > 20
    ok &= (kp.road_clear(xs, zs) > 5.0) & (kp.site_clear(xs, zs, "pad") > 4.0) & (kp.strip_clear(xs, zs) > 8.0)
    ok &= kp.ring_ok(xs, zs, 1.5, 18.0)
    for x_, z_, r_ in trees:
        ok &= np.hypot(xs - x_, zs - z_) > r_ + 5.0
    out, taken = [], []
    for i in np.flatnonzero(ok):
        if len(out) >= count:
            break
        x, z = float(xs[i]), float(zs[i])
        if any(math.hypot(x - a, z - b) < 30.0 for a, b in taken):
            continue
        taken.append((x, z))
        k = "forest_shroom_giant_a" if rng.random() < 0.5 else "forest_shroom_giant_b"
        item = kit[k]
        sc = float(rng.uniform(0.9, 1.3))
        gy = float(g.at(H, x, z))
        prof = [[r2(gy + y * sc), r2(r * sc)] for y, r in item["collision"]["profile"]]
        out.append({"id": k, "kind": "decor", "pos": [r2(x), r2(z)], "y": r2(gy), "yaw": r2(rng.uniform(0, 6.28)),
                    "scale": r2(sc), "collision": {"shape": "circle", "r": prof[0][1], "solid": True, "profile": prof,
                                                   "y0": r2(gy), "y1": r2(gy + item["height"] * sc)}, "src": "proc"})
    return out


def lanterns(T, rng):
    g, H = T["g"], T["H"]
    cap = T["sites"]["capital"]
    out = []
    for r in T["roads"]:
        if r["type"] != "road":
            continue
        pts, hw, ins = r["pts"], r["width"] / 2, r["inspan"]
        acc, nxt, side = 0.0, float(rng.uniform(12.0, 25.0)), 1
        for i in range(1, len(pts)):
            acc += math.hypot(*(pts[i] - pts[i - 1]))
            if acc < nxt:
                continue
            nxt = acc + float(rng.uniform(25.0, 30.0))
            if ins[i] or math.hypot(pts[i][0] - cap["pos"][0], pts[i][1] - cap["pos"][1]) < cap["pad"] + 3:
                continue
            t = pts[min(i + 1, len(pts) - 1)] - pts[i - 1]
            t = t / np.hypot(*t)
            p = pts[i] + np.array([-t[1], t[0]]) * side * (hw + 1.4)
            side = -side
            gy = float(g.at(H, p[0], p[1]))
            out.append({"id": "lantern_post", "kind": "decor", "pos": [r2(p[0]), r2(p[1])], "y": r2(gy), "yaw": 0.0,
                        "scale": 1.0, "collision": {"shape": "circle", "r": 0.3, "solid": True, "y0": r2(gy - 0.3),
                                                    "y1": r2(gy + 3.5)}, "src": "layout"})
    return out


def signposts(T):
    """One `signpost` (existing client prop `prop_signpost.glb`) beside each fork: where a road or trail branches off another
    one. Forks inside a camp or boss clearing are skipped."""
    g, H = T["g"], T["H"]
    camps = [s for s in T["plan"]["sites"] if s["kind"] in ("camp", "boss")]
    out = []
    for r in T["roads"]:
        pts, hw = r["pts"], r["width"] / 2
        for end, i0, i1 in (("start", 0, 3), ("end", len(pts) - 1, len(pts) - 4)):
            if r.get("fork") not in (end, "both"):
                continue
            a, b = pts[i0], pts[i1]
            if any(math.hypot(a[0] - c["pos"][0], a[1] - c["pos"][1]) < c["clear"] for c in camps):
                continue
            t = (b - a) / math.hypot(*(b - a))
            p = a + t * 5.0 + np.array([t[1], -t[0]]) * (hw + 1.8)
            gy = float(g.at(H, p[0], p[1]))
            out.append({"id": "signpost", "kind": "decor", "pos": [r2(p[0]), r2(p[1])], "y": r2(gy), "yaw": r2(math.atan2(t[0], t[1])),
                        "scale": 1.0, "collision": {"shape": "circle", "r": 0.3, "solid": True, "y0": r2(gy - 0.3),
                                                    "y1": r2(gy + 2.5)}, "src": "layout"})
    return out


def assemble_decks(T, kit, parts):
    """(objects, surfaces, strip point lists for keep-outs, tree-camp info) of crossings, tree-camp placeholders (sites without a part) and parts."""
    g, H = T["g"], T["H"]
    objs, surfs, strips, notes = [], [], [], []
    count = {}
    for c in T["crossings"]:
        k = c["item"]
        count[k] = count.get(k, 0) + 1
        o, sf = fd.place_strip(kit[k], k, f"{k}_{count[k]}", c["pos"], c["yaw"], c["y_obj"])
        objs += fd.flatten_colliders(o)
        surfs.append(sf)
        strips.append([[p[0], p[2]] for p in sf["pts"]])
        notes.append({"id": sf["id"], "kind": c["kind"], "road": c["road"], "feet": [[r2(v) for v in f] for f in c["feet"]],
                      "span_m": r2(c["span_m"])})
    ground_fn = lambda x, z: float(g.at(H, x, z))
    roadpts = np.concatenate([r["pts"] for r in T["roads"]])
    part_sites = {p["site"] for p in parts}
    for s in T["plan"]["sites"]:
        if not s.get("deck") or s["id"] in part_sites:  # a part file replaces the placeholder platform of its site
            continue
        sx, sz = s["pos"]
        d = np.hypot(roadpts[:, 0] - sx, roadpts[:, 1] - sz)
        d = np.where(d < 30.0, 1e9, d)  # a trail that ends at the camp centre does not count
        tgt = roadpts[int(np.argmin(d))] if d.min() < 400 else np.array([768.0, 768.0])
        v = np.array(tgt) - np.array([sx, sz])
        v = v / np.hypot(*v)
        tree_xz, sf, foot = fd.treecamp(kit, (sx, sz), s["ground"], s["deck"], (float(v[0]), float(v[1])), ground_fn, s["id"])
        objs.append(fd.tree_object(kit, "giant_tree_02", tree_xz[0], tree_xz[1], float(g.at(H, *tree_xz)), 0.0, 1.0, "layout"))
        surfs += sf
        strips.append([[p[0], p[2]] for p in sf[1]["pts"]])
        notes.append({"id": s["id"], "kind": "treecamp", "foot": [r2(foot[0]), r2(foot[1])]})
    for part in parts:
        s = T["sites"].get(part["site"])
        if s is None:
            raise ValueError(f"{part['_file']}: unknown site '{part['site']}'")
        o, sf = fd.merge_part(part, s["pos"], s["ground"])
        objs += o
        surfs += sf
        if part.get("keepout", True):  # ground ramps; a part may opt out (`"keepout": false`) so the tree / decor scatter stays as it was
            strips += [[[p[0], p[2]] for p in x["pts"]] for x in sf if x["kind"] == "strip" and "open" in x["ends"]]
        notes.append({"id": part["site"], "kind": "part", "file": part["_file"], "objects": len(o), "surfaces": len(sf)})
    removed = 0
    for part in parts:  # a part may drop earlier parts' objects: {"remove": [{"id", "pos": [x, z] site-local, "r": m}]}
        s = T["sites"][part["site"]]
        for rm in part.get("remove", ()):
            cx, cz = s["pos"][0] + rm["pos"][0], s["pos"][1] + rm["pos"][1]
            keep = [o for o in objs if not (o.get("src") == "part" and o["id"] == rm["id"]
                                            and math.hypot(o["pos"][0] - cx, o["pos"][1] - cz) <= rm.get("r", 0.5))]
            removed += len(objs) - len(keep)
            objs[:] = keep
    if removed:
        notes.append({"id": "parts", "kind": "removed", "objects": removed})
    return objs, surfs, strips, notes


# ----------------------------------------------------------------------------------------------------------------- rasters

def upsample(a, n2):
    return np.asarray(Image.fromarray(np.asarray(a, np.float32), mode="F").resize((n2, n2), Image.BILINEAR), np.float64)


def trunk_field(T, trees):
    g = T["g"]
    f = np.zeros_like(T["H"])
    for x, z, r in trees:
        rad = r + 9.0
        i0, i1 = max(int((x - rad) / g.res), 0), min(int((x + rad) / g.res) + 2, g.n)
        j0, j1 = max(int((z - rad) / g.res), 0), min(int((z + rad) / g.res) + 2, g.n)
        d = np.hypot(g.X[j0:j1, i0:i1] - x, g.Z[j0:j1, i0:i1] - z)
        f[j0:j1, i0:i1] = np.maximum(f[j0:j1, i0:i1], 1 - smoothstep((d - r * 0.9) / 9.0))
    return f


def pick_glades(T, kp, trees, want=4, min_gap=48.0):
    """Deliberate forest glades (35-50 m across): the biggest tree-free gaps outside sites, roads, water and the rim; their
    undergrowth density peaks in `grass.r8`. Returns [{"id", "pos", "radius"}]."""
    xs = np.arange(0.0, 1536.0, 10.0) + 5.0
    X, Z = np.meshgrid(xs, xs)
    x, z = X.ravel(), Z.ravel()
    P = np.asarray(trees, float).reshape(-1, 3)
    dd = np.full(len(x), 1e9)
    for q in P:
        dd = np.minimum(dd, np.hypot(x - q[0], z - q[1]) - q[2])
    cap = T["sites"]["capital"]
    th = np.arctan2(z - 768.0, x - 768.0)
    ok = (T["rim"].R(th) - np.hypot(x - 768.0, z - 768.0) - T["rim"].W(th)) > 60
    ok &= np.hypot(x - cap["pos"][0], z - cap["pos"][1]) > cap["clear"] + 25
    ok &= (kp.site_clear(x, z) > 25) & (kp.road_clear(x, z) > 18) & (kp.strip_clear(x, z) > 30)
    ok &= kp.ring_ok(x, z, 22.0, 20.0)
    dd = np.where(ok, dd, -1.0)
    out = []
    for i in np.argsort(-dd):
        if dd[i] < min_gap - 8 or len(out) >= want:
            break
        if all(math.hypot(x[i] - o["pos"][0], z[i] - o["pos"][1]) > 140 for o in out):
            out.append({"id": f"glade_{len(out) + 1}", "pos": [r2(x[i]), r2(z[i])], "radius": 21.0})
    return out


def clearing_field(T):
    g = T["g"]
    f = np.zeros_like(T["H"])
    for s in T["plan"]["sites"]:
        if s["pad"] <= 0:
            continue
        rad = s["pad"] + 10
        i0, i1 = max(int((s["pos"][0] - rad) / g.res), 0), min(int((s["pos"][0] + rad) / g.res) + 2, g.n)
        j0, j1 = max(int((s["pos"][1] - rad) / g.res), 0), min(int((s["pos"][1] + rad) / g.res) + 2, g.n)
        d = np.hypot(g.X[j0:j1, i0:i1] - s["pos"][0], g.Z[j0:j1, i0:i1] - s["pos"][1])
        f[j0:j1, i0:i1] = np.maximum(f[j0:j1, i0:i1], 1 - smoothstep((d - s["pad"]) / 10.0))
    return f


def meadow_field(T):
    """1 on the open ground between a site's pad edge and its clearing edge (capital, outposts, boss), feathered 4 m inside and 12 m outside;
    0 on the pad itself (so the fight disc and camp centres keep their density), roads are cut afterwards."""
    g = T["g"]
    f = np.zeros_like(T["H"])
    for s in T["plan"]["sites"]:
        if s["kind"] not in ("capital", "outpost", "boss"):
            continue
        rad = s["clear"] + 14
        i0, i1 = max(int((s["pos"][0] - rad) / g.res), 0), min(int((s["pos"][0] + rad) / g.res) + 2, g.n)
        j0, j1 = max(int((s["pos"][1] - rad) / g.res), 0), min(int((s["pos"][1] + rad) / g.res) + 2, g.n)
        d = np.hypot(g.X[j0:j1, i0:i1] - s["pos"][0], g.Z[j0:j1, i0:i1] - s["pos"][1])
        ring = smoothstep((d - s["pad"]) / 4.0) * (1 - smoothstep((d - s["clear"]) / 12.0))
        f[j0:j1, i0:i1] = np.maximum(f[j0:j1, i0:i1], ring)
    return f


def splat_and_grass(T, sl, trees, seed, scale=2):
    """Six layer weights (summing to 255) at `scale` times the height resolution and the undergrowth density (base grid)."""
    g = T["g"]
    n2 = g.n * scale
    c = (np.arange(n2) + 0.5) * (g.res / scale)
    X, Z = np.meshgrid(c, c)
    up = lambda a: upsample(a, n2)
    wet_base = blur((T["water"] > 0.02).astype(float), 2.5 / g.res)
    wet = np.maximum(smoothstep((up(wet_base) - 0.04) / 0.4), (up(T["water"]) > 0.02))
    bog = up(T["bog"])
    wet = np.maximum(wet, 0.8 * bog) * (up(sl) < 40)
    n1 = fbm(X, Z, 22, 3, seed + 61)
    n2_ = fbm(X, Z, 9, 2, seed + 62)
    clear = up(clearing_field(T))
    for gl in T.get("glades", []):
        clear = np.maximum(clear, 1 - smoothstep((np.hypot(X - gl["pos"][0], Z - gl["pos"][1]) - gl["radius"]) / 8.0))
    moss = np.clip(0.22 + 0.45 * n1 + 0.15 * n2_ + 0.45 * clear, 0, 0.85)
    base = np.stack([moss, 1 - moss])
    jit = 0.5 * n2_
    slu = up(sl)
    ledge = smoothstep((up(blur(sl, 5.0 / g.res)) - slu) / 10.0)  # flatter than the surroundings: ledges and upper lips
    nr, streak = fbm(X, Z, 7, 3, seed + 63), fbm(X, Z, 3.5, 2, seed + 64)
    steep = smoothstep((slu - 45.0) / 15.0)
    # rock only on the steepest faces; patches of moss / litter (the base mix) elsewhere, more on ledges
    rock = smoothstep((slu + 3.0 * jit - 33) / 10) * np.clip(0.35 + 0.65 * steep + 0.35 * nr + 0.15 * streak - 0.55 * ledge, 0, 1)
    road = 1 - smoothstep((up(np.minimum(T["road_edge"], 50.0)) + 0.1 * jit + 0.3) / 1.2)
    root = up(trunk_field(T, trees))
    w = np.zeros((6, n2, n2))
    w[:2] = base
    rock_rav = 0.85 * smoothstep((up(T["rav_depth"]) - 3.0) / 5.0) * np.clip(0.75 + 0.35 * nr - 0.4 * ledge, 0, 1)  # ravine walls, broken up
    for ch, a in ((5, root), (2, rock_rav), (4, wet), (5, 0.45 * bog), (3, road), (2, rock)):
        a = np.clip(a, 0, 1)
        w *= 1 - a
        w[ch] = a
    q = np.floor(w * 255).astype(np.int32)
    q[1] += 255 - q.sum(axis=0)
    dens = np.clip(0.55 + 0.35 * fbm(g.X, g.Z, 30, 2, seed + 71), 0, 1)
    dens *= 1 - smoothstep((sl - 28) / 10)
    dens *= 1 - np.clip(1.4 * np.minimum(trunk_field(T, trees), 1), 0, 0.85)
    dens *= 1 - 0.6 * clearing_field(T)
    dens = np.maximum(dens, 0.9 * meadow_field(T) * (1 - smoothstep((sl - 28) / 10)) * (1 - np.clip(1.4 * np.minimum(trunk_field(T, trees), 1), 0, 0.85)))  # the open meadows around pads (outside the pads) carry full undergrowth
    for gl in T.get("glades", []):
        peak = 1 - smoothstep((np.hypot(g.X - gl["pos"][0], g.Z - gl["pos"][1]) - gl["radius"]) / 8.0)
        dens = np.maximum(dens, 0.95 * peak * (T["water"] < 0.02))
    dens *= 1 - smoothstep((1.0 - np.minimum(T["road_edge"], 50.0)) / 1.5) * (T["road_edge"] < 1.0)
    dens *= (T["water"] < 0.02)
    return q.astype(np.uint8), np.clip(np.round(dens * 255), 0, 255).astype(np.uint8)


# ------------------------------------------------------------------------------------------------------------------ output

def _dump(path, obj):
    Path(path).write_text(json.dumps(obj, separators=(",", ":")), encoding="utf8")


def _save(path, arr):
    Image.fromarray(arr).save(path)


def chunks(objs):
    cols = rows = int(math.ceil(1536 / CHUNK_M))
    ch = {}
    for i, o in enumerate(objs):
        ch.setdefault(f"{min(int(o['pos'][0] // CHUNK_M), cols - 1)},{min(int(o['pos'][1] // CHUNK_M), rows - 1)}", []).append(i)
    return {"version": 1, "chunk_m": CHUNK_M, "cols": cols, "rows": rows, "key": "cx,cz",
            "note": "values are indices into objects.json 'objects'", "chunks": ch}


def make_features(T, lay):
    plan = T["plan"]
    zones = []
    for z in plan["zones"]:
        shape = {"shape": "polygon", "points": z["poly"]}
        zones += [{"type": "level", "range": z["levels"], **shape}, {"type": "area", "id": z["id"], **shape}]
    cap = plan["capital"]
    zones.append({"type": "safe", "shape": "circle", "id": "capital", "center": cap["center"], "radius": cap["safe_radius_m"]})
    zones += [{"type": "safe", "shape": "circle", "id": o["id"], "center": o["pos"], "radius": o["safe_radius_m"]}
              for o in plan["outposts"]]
    sites = T["sites"]
    pois = [{"id": "player_spawn", "type": "spawn", "pos": cap["player_spawn"], "radius": 4},
            {"id": "respawn_capital", "type": "respawn", "pos": cap["respawn"], "radius": 4},
            {"id": "capital", "type": "poi", "pos": cap["center"], "radius": cap["safe_radius_m"]}]
    for s in plan["sites"]:
        if s["kind"] == "cave":  # mouth centre, yaw INTO the hill (direction (sin yaw, cos yaw)), floor height at the mouth
            ci = next(c for c in T["caves"] if c["id"] == s["id"])
            pois.append({"id": s["id"], "type": "poi", "kind": "cave", "pos": ci["pos"], "radius": s["pad"], "yaw": ci["yaw"],
                         "ground_y": ci["ground_y"], "room": {"width_m": 2 * ci["hw"], "length_m": ci["length"]}})
        elif s["kind"] in ("outpost", "camp", "boss", "poi", "lookout"):
            pois.append({"id": s["id"], "type": "lookout" if s["kind"] == "lookout" else "poi", "pos": s["pos"],
                         "radius": s["pad"] or 4})
    pois += T.get("landmarks", [])
    pois += [{"id": w["id"], "type": "poi", "pos": w["pos"], "radius": w["radius_m"], "kinds": w["kinds"]}
             for w in plan["wildlife"]]
    pads = []
    for p in T["pads"]:
        pts = [[r2(p["center"][0] + p["radius"] * math.cos(a)), r2(p["center"][1] + p["radius"] * math.sin(a))]
               for a in np.linspace(0, 2 * math.pi, 25)[:-1]]
        pads.append({"id": p["id"], "points": pts, "center": p["center"], "radius": p["radius"], "height": p["height"],
                     "blend": p["blend"]})
    roads = [{"id": r["id"], "type": r["type"], "width": r["width"], "max_grade": r["max_grade"], "step_m": r["step_m"],
              "samples": [[r2(p[0]), r2(p[1]), round(float(y), 3)] for p, y in zip(r["pts"], r["y"])],
              "spans": r["spans"]} for r in T["roads"]]
    th = np.linspace(-math.pi, math.pi, 121)[:-1]
    ring = T["rim"].R(th) - T["rim"].W(th) - 4.0
    walk = [[r2(768 + rr * math.cos(a)), r2(768 + rr * math.sin(a))] for rr, a in zip(ring, th)]
    return {"version": 1, "capital_ground_y": r2(T["sites"]["capital"]["ground"]), "zones": zones, "pois": pois,
            "pads": pads, "roads": roads, "walk_bounds": walk, "glades": T.get("glades", []),
            "bogs": [{"id": SWAMP_ID, "poly": T["swamp"]["poly"]}]}


def make_water(T):
    rivers = []
    for st in T["streams"]:
        pts = [[r2(p[0]), r2(p[1]), r2(s), 4.5] for p, s in zip(st["pts"][::4], st["S"][::4])]
        rivers.append({"id": st["id"], "point_fields": ["x", "z", "surface_y", "width"], "points": pts, "depth": 0.6})
    for b in T["brooks"]:
        pts = [[r2(p[0]), r2(p[1]), r2(y), 2.5] for p, y in zip(b["pts"][::4], b["S"][::4])]
        rivers.append({"id": b["id"], "point_fields": ["x", "z", "surface_y", "width"], "points": pts, "depth": 0.4})
    extra_lakes = []
    for pd in T["ponds"]:
        poly = [[r2(pd["pos"][0] + pd["radius"] * math.cos(a)), r2(pd["pos"][1] + pd["radius"] * math.sin(a))]
                for a in np.linspace(0, 2 * math.pi, 25)[:-1]]
        extra_lakes.append({"id": pd["id"], "polygon": poly, "level": r2(pd["level"]), "depth": 1.1, "islands": []})
    extra_lakes.append({"id": SWAMP_ID, "polygon": T["swamp"]["poly"], "level": r2(T["swamp"]["level"]), "depth": 0.55, "islands": [],
                        "wet": "bog: shallow patches (<= 0.55 m) between hummocks, wadeable"})
    rb = T["rav"][0]
    sel = np.flatnonzero(rb["info"]["tap"] > 0.35)
    if len(sel):
        a, inf = rb["axis"], rb["info"]
        pts = [[r2(a[i][0]), r2(a[i][1]), r2(inf["B"][i] + 0.55), 4.0] for i in sel[::3]]
        rivers.append({"id": "ravine_stream", "point_fields": ["x", "z", "surface_y", "width"], "points": pts, "depth": 0.55})
    th = np.linspace(-math.pi, math.pi, 361)[:-1]
    coast = [[r2(768 + rr * math.cos(a)), r2(768 + rr * math.sin(a))] for rr, a in zip(T["rim"].R(th), th)]
    lk = T["lake"]
    poly = []
    for a in np.linspace(0, 2 * math.pi, 73)[:-1]:
        dx, dz = math.cos(a), math.sin(a)
        rr = float(lk["rn_at"](np.array([lk["center"][0] + 0.0]), np.array([lk["center"][1] + 0.0]))[0])
        for _ in range(4):  # radius of the shoreline in this direction (fixed-point iteration)
            rr = float(lk["rn_at"](np.array([lk["center"][0] + rr * dx]), np.array([lk["center"][1] + rr * dz]))[0])
        poly.append([r2(lk["center"][0] + rr * dx), r2(lk["center"][1] + rr * dz)])
    end = T["streams"][0]["pts"][-1]
    fall = {"id": "rim_waterfall", "pos": [r2(end[0]), r2(end[1])], "surface_y": r2(T["streams"][0]["S"][-1]),
            "stream": "lake_outflow"}
    return {"version": 1, "flow": "river points run downstream (first = upstream)", "rivers": rivers,
            "lakes": [{"id": "forest_lake", "polygon": poly, "level": r2(lk["level"]), "depth": 6.0, "islands": [lk["island"]],
                       "shallow_side": "east"}] + extra_lakes,
            "fords": T["fords"], "bridges": [], "waterfalls": [fall] + T["falls"], "sea": {"level": 0.0, "coast": coast[::4]}}


def write_all(out, T, lay, objs, surfs, notes, sl, splat, dens, version, seed):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    H, res = T["H"], T["g"].res
    hmin, hmax = float(H.min()), float(H.max())
    h16 = np.clip(np.round((H - hmin) / (hmax - hmin) * 65535), 0, 65535).astype("<u2")
    dmax = max(math.ceil(float(T["water"].max()) * 10) / 10, 0.1)
    w16 = np.clip(np.round(T["water"] / dmax * 65535), 0, 65535).astype("<u2")
    s8 = np.clip(np.round(sl * 2), 0, 255).astype(np.uint8)
    _save(out / "height.png", h16)
    _save(out / "slope.png", s8)
    _save(out / "water.png", w16)
    alpha = np.full(splat[0].shape, 255, np.uint8)
    _save(out / "splat.png", np.dstack([splat[0], splat[1], splat[2], splat[3]]))
    _save(out / "splat2.png", np.dstack([splat[4], splat[5], np.zeros_like(alpha), alpha]))
    h16.tofile(out / "height.r16")
    w16.tofile(out / "water.r16")
    s8.tofile(out / "slope.r8")
    np.ascontiguousarray(dens).tofile(out / "grass.r8")
    _save(out / "grass.png", dens)
    _save(out / "biome.png", np.zeros(H.shape, np.uint8))
    _dump(out / "objects_chunks.json", chunks(objs))
    _dump(out / "objects.json", {"version": 1, "count": len(objs), "objects": objs})
    _dump(out / "water.json", make_water(T))
    _dump(out / "features.json", make_features(T, lay))
    _dump(out / "decks.json", {"version": 1, "surfaces": surfs})
    names = ["height.png", "slope.png", "water.png", "splat.png", "splat2.png", "grass.png", "biome.png", "height.r16",
            "water.r16", "slope.r8", "grass.r8", "objects.json", "objects_chunks.json", "water.json", "features.json", "decks.json"]
    files = {f: hashlib.sha256((out / f).read_bytes()).hexdigest() for f in names}
    cnt = {}
    for o in objs:
        cnt[o["id"]] = cnt.get(o["id"], 0) + 1
    per = {}
    for o in objs:
        key = (int(o["pos"][0] // CHUNK_M), int(o["pos"][1] // CHUNK_M))
        per[key] = per.get(key, 0) + 1
    meta = {"format_version": 1, "generator_version": version, "map": "forest_isle", "seed": seed, "size_m": [1536, 1536],
            "resolution_m": res, "width_px": T["g"].n, "height_px": T["g"].n, "origin_m": [0.0, 0.0],
            "splat_scale": splat.shape[1] // T["g"].n, "splat_width_px": int(splat.shape[2]),
            "splat_height_px": int(splat.shape[1]),
            "sampling": "pixel centre: world x = (col + 0.5) * resolution, world z = (row + 0.5) * resolution",
            "height_min": round(hmin, 4), "height_max": round(hmax, 4),
            "height_encoding": "y = height_min + v / 65535 * (height_max - height_min)",
            "slope_encoding": "8-bit, degrees * 2 (clamped at 127.5 deg)", "water_depth_max": dmax,
            "water_encoding": "16-bit depth: depth_m = v / 65535 * water_depth_max; 0 = dry; surface y = terrain y + depth",
            "water_levels": sorted({0.0, round(T["lake"]["level"], 2)}),
            "splat_encoding": "splat.png RGBA = moss/low grass, leaf litter, rock, dirt road; splat2.png R = wet sand/gravel, "
                              "G = root soil around trunks; the six weights sum to 255",
            "grass_encoding": "8-bit undergrowth density 0..255 (undergrowth is not an object)",
            "binary_encoding": "height.r16 / water.r16: raw little-endian uint16, row-major (row = z), same values as "
                               "height.png / water.png; slope.r8 / grass.r8: raw uint8, same values as the PNGs",
            "object_chunk_m": CHUNK_M, "object_count": len(objs), "biomes": ["forest"],
            "biome_encoding": "biome.png 8-bit index into biomes",
            "height_sha256": hashlib.sha256(h16.tobytes()).hexdigest(), "files_sha256": files,
            "object_stats": {"by_id": dict(sorted(cnt.items(), key=lambda kv: -kv[1])),
                             "max_per_chunk": max(per.values()) if per else 0, "chunks_used": len(per)},
            "capital_ground_y": r2(T["sites"]["capital"]["ground"]), "tree_stats": T.get("tree_stats"),
            "decks": notes, "timing_s": T["tm"]}
    _dump(out / "meta.json", meta)
    return meta
