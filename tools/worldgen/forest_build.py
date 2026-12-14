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
TREE_IDS = ["giant_tree_01", "giant_tree_02", "giant_tree_03", "giant_tree_04"]
TREE_P = [0.30, 0.30, 0.28, 0.12]
PITCH_M = 56.0  # tree grid pitch; jitter +-8 m keeps 40 m <= spacing <= 80 m, crowns (35-50 m radius) just close
JITTER_M = 8.0
ROCKS = {"rock_large": (1.4, 3.0), "rock_medium": (0.76, 1.8), "rock_small": (0.55, 1.0), "rock_mossy_cluster": (1.73, 2.2)}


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
        for k in range(9):
            a = 2 * math.pi * k / 8
            rr = 0.0 if k == 8 else rad
            px, pz = xs + rr * math.cos(a), zs + rr * math.sin(a)
            ok &= (g.nearest(self.sl, px, pz) <= max_slope) & (g.nearest(self.T["water"], px, pz) < 0.02)
        return ok


def scatter_trees(T, kit, kp, rng):
    g, H = T["g"], T["H"]
    cap = T["sites"]["capital"]
    n = int(math.ceil(1536 / PITCH_M))
    gx, gz = np.meshgrid((np.arange(n) + 0.5) * PITCH_M, (np.arange(n) + 0.5) * PITCH_M)
    xs = (gx + rng.uniform(-JITTER_M, JITTER_M, gx.shape)).ravel()
    zs = (gz + rng.uniform(-JITTER_M, JITTER_M, gz.shape)).ravel()
    kinds = rng.choice(4, size=xs.shape, p=TREE_P)
    scale = rng.uniform(0.9, 1.1, xs.shape)
    yaw = rng.uniform(0, 2 * math.pi, xs.shape)
    r0 = np.array([kit[TREE_IDS[k]]["profile"][0][1] for k in kinds]) * scale
    th = np.arctan2(zs - 768.0, xs - 768.0)
    s_in = T["rim"].R(th) - np.hypot(xs - 768.0, zs - 768.0) - T["rim"].W(th)
    ok = s_in > 14 + r0
    ok &= np.hypot(xs - cap["pos"][0], zs - cap["pos"][1]) >= cap["clear"] + r0
    ok &= kp.site_clear(xs, zs) > r0
    ok &= kp.road_clear(xs, zs) > r0 + 3.0
    ok &= kp.strip_clear(xs, zs) > r0 + 5.0
    ok &= kp.ring_ok(xs, zs, r0, 38.0)
    objs = []
    for i in np.flatnonzero(ok):
        objs.append(fd.tree_object(kit, TREE_IDS[kinds[i]], xs[i], zs[i], float(g.at(H, xs[i], zs[i])), yaw[i], scale[i]))
    return objs


def tree_arrays(objs):
    a = np.array([[o["pos"][0], o["pos"][1], o["collision"]["r"]] for o in objs if o["kind"] == "tree"]).reshape(-1, 3)
    return a


def scatter_rocks(T, kp, trees, rng):
    g, H = T["g"], T["H"]
    out, taken = [], []

    def add(x, z):
        if any(math.hypot(x - a, z - b) < 9.0 for a, b in taken[-400:]):
            return
        name = str(rng.choice(list(ROCKS), p=[.25, .35, .3, .1]))
        rad, top = ROCKS[name]
        sc = float(rng.uniform(0.9, 1.3))
        gy = float(g.at(H, x, z))
        out.append({"id": name, "kind": "rock", "pos": [r2(x), r2(z)], "y": r2(gy), "yaw": r2(rng.uniform(0, 6.28)),
                    "scale": r2(sc), "collision": {"shape": "circle", "r": r2(rad * sc), "solid": True,
                                                   "y0": r2(gy - 1.0), "y1": r2(gy + top * sc)}, "src": "proc"})
        taken.append((x, z))

    cand = []
    for ax in T["rav"]:
        a = ax["axis"]
        for k in range(30, len(a) - 30, 6):
            t = a[k + 2] - a[k - 2]
            t = t / np.hypot(*t)
            nrm = np.array([-t[1], t[0]])
            for sd in (-1, 1):
                d = rng.uniform(14.5, 19.0)
                cand.append(a[k] + nrm * sd * d)
    for st in T["streams"]:
        for p in st["pts"][10:-4:14]:
            cand.append(p + rng.uniform(-6, 6, 2))
    cand = np.array(cand)
    rim_ok = lambda xs, zs: (T["rim"].R(np.arctan2(zs - 768.0, xs - 768.0)) - np.hypot(xs - 768.0, zs - 768.0)
                             - T["rim"].W(np.arctan2(zs - 768.0, xs - 768.0))) > 12
    rnd = rng.uniform(40, 1500, (5000, 2))
    sl_r = g.nearest(kp.sl, rnd[:, 0], rnd[:, 1])
    rnd = rnd[(sl_r > 14) & (sl_r < 42)][:260]
    allc = np.vstack([cand, rnd])
    xs, zs = allc[:, 0], allc[:, 1]
    ok = rim_ok(xs, zs) & (kp.road_clear(xs, zs) > 3.0) & (kp.site_clear(xs, zs, "pad") > 3.0) & (kp.strip_clear(xs, zs) > 8.0)
    ok &= g.nearest(T["water"], xs, zs) < 0.02
    ok &= g.nearest(kp.sl, xs, zs) < 45
    if len(trees):
        for x_, z_, r_ in trees:
            ok &= np.hypot(xs - x_, zs - z_) > r_ + 2.5
    for i in np.flatnonzero(ok):
        add(float(xs[i]), float(zs[i]))
    return out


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


def assemble_decks(T, kit, parts):
    """(objects, surfaces, strip point lists for keep-outs, tree-camp info) of crossings, tree-camp placeholders and parts."""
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
    for s in T["plan"]["sites"]:
        if not s.get("deck"):
            continue
        sx, sz = s["pos"]
        d = np.hypot(roadpts[:, 0] - sx, roadpts[:, 1] - sz)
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
        notes.append({"id": part["site"], "kind": "part", "file": part["_file"], "objects": len(o), "surfaces": len(sf)})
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


def splat_and_grass(T, sl, trees, seed, scale=2):
    """Six layer weights (summing to 255) at `scale` times the height resolution and the undergrowth density (base grid)."""
    g = T["g"]
    n2 = g.n * scale
    c = (np.arange(n2) + 0.5) * (g.res / scale)
    X, Z = np.meshgrid(c, c)
    up = lambda a: upsample(a, n2)
    wet_base = blur((T["water"] > 0.02).astype(float), 2.5 / g.res)
    wet = np.maximum(smoothstep((up(wet_base) - 0.04) / 0.4), (up(T["water"]) > 0.02))
    wet = wet * (up(sl) < 40)
    n1 = fbm(X, Z, 22, 3, seed + 61)
    n2_ = fbm(X, Z, 9, 2, seed + 62)
    clear = up(clearing_field(T))
    moss = np.clip(0.22 + 0.45 * n1 + 0.15 * n2_ + 0.45 * clear, 0, 0.85)
    base = np.stack([moss, 1 - moss])
    jit = 0.5 * n2_
    rock = smoothstep((up(sl) + 3.0 * jit - 33) / 10)
    road = 1 - smoothstep((up(np.minimum(T["road_edge"], 50.0)) + 0.1 * jit + 0.3) / 1.2)
    root = up(trunk_field(T, trees))
    w = np.zeros((6, n2, n2))
    w[:2] = base
    for ch, a in ((5, root), (4, wet), (3, road), (2, rock)):
        a = np.clip(a, 0, 1)
        w *= 1 - a
        w[ch] = a
    q = np.floor(w * 255).astype(np.int32)
    q[1] += 255 - q.sum(axis=0)
    dens = np.clip(0.55 + 0.35 * fbm(g.X, g.Z, 30, 2, seed + 71), 0, 1)
    dens *= 1 - smoothstep((sl - 28) / 10)
    dens *= 1 - np.clip(1.4 * np.minimum(trunk_field(T, trees), 1), 0, 0.85)
    dens *= 1 - 0.6 * clearing_field(T)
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
        if s["kind"] in ("outpost", "camp", "boss", "poi", "lookout"):
            pois.append({"id": s["id"], "type": "poi", "pos": s["pos"], "radius": s["pad"] or 4})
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
    return {"version": 1, "zones": zones, "pois": pois, "pads": pads, "roads": roads, "walk_bounds": walk}


def make_water(T):
    rivers = []
    for st in T["streams"]:
        pts = [[r2(p[0]), r2(p[1]), r2(s), 4.5] for p, s in zip(st["pts"][::4], st["S"][::4])]
        rivers.append({"id": st["id"], "point_fields": ["x", "z", "surface_y", "width"], "points": pts, "depth": 0.6})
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
    for a in np.linspace(0, 2 * math.pi, 49)[:-1]:
        x, z = lk["center"][0] + lk["radius"] * math.cos(a), lk["center"][1] + lk["radius"] * math.sin(a)
        poly.append([r2(x), r2(z)])
    end = T["streams"][0]["pts"][-1]
    fall = {"id": "rim_waterfall", "pos": [r2(end[0]), r2(end[1])], "surface_y": r2(T["streams"][0]["S"][-1]),
            "stream": "lake_outflow"}
    return {"version": 1, "flow": "river points run downstream (first = upstream)", "rivers": rivers,
            "lakes": [{"id": "forest_lake", "polygon": poly, "level": r2(lk["level"]), "depth": 6.0}], "fords": [],
            "bridges": [], "waterfalls": [fall], "sea": {"level": 0.0, "coast": coast[::4]}}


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
            "decks": notes, "timing_s": T["tm"]}
    _dump(out / "meta.json", meta)
    return meta
