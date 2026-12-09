"""Derived maps (slope, splat, grass, biome) and object placement."""
import math
import numpy as np
from util import BRIDGE_ARCH, smoothstep, fbm, bilinear, circle_sdf, poly_sdf, blur

TREES = ["tree_oak", "tree_oak_02", "tree_birch_01", "tree_birch_02", "tree_pine_01", "tree_pine_02",
         "tree_willow_01", "tree_autumn_01", "tree_autumn_02", "tree_blossom_01", "tree_dead_01", "tree_dead_02"]
# prop id -> (kind, collision radius at scale 1 or None, solid, slow factor, spacing radius at scale 1)
PROPS = {t: ("tree", 0.35, True, 0, 1.6) for t in TREES}
PROPS.update({
    "rock_small": ("rock", 0.4, True, 0, 0.5), "rock_medium": ("rock", 0.8, True, 0, 0.9),
    "rock_large": ("rock", 1.4, True, 0, 1.5), "rock_spire": ("rock", 0.8, True, 0, 1.0),
    "rock_mossy_cluster": ("rock", 1.4, True, 0, 1.5),
    "bush_green": ("bush", 0.8, False, 0.6, 0.9), "bush_green_02": ("bush", 0.8, False, 0.6, 0.9),
    "bush_flowering": ("bush", 0.8, False, 0.6, 0.9), "bush_berry": ("bush", 0.8, False, 0.6, 0.9),
    "boulder_river": ("rock", 0.7, True, 0, 0.8),
    "fern": ("decor", None, False, 0, 0.4), "flowers_yellow": ("decor", None, False, 0, 0.3),
    "flowers_white": ("decor", None, False, 0, 0.3), "flowers_purple": ("decor", None, False, 0, 0.3),
    "mushroom_red": ("decor", None, False, 0, 0.3), "mushroom_brown": ("decor", None, False, 0, 0.3),
})

PROPS.update({
    "tree_pine_snow_01": ("tree", 0.4, True, 0, 1.8), "tree_pine_snow_02": ("tree", 0.4, True, 0, 1.8),
    "tree_burnt_01": ("tree", 0.35, True, 0, 1.4), "tree_burnt_02": ("tree", 0.35, True, 0, 1.4),
    "rock_snow_small": ("rock", 0.5, True, 0, 0.6), "rock_snow_large": ("rock", 1.4, True, 0, 1.5),
    "rock_volcanic_small": ("rock", 0.5, True, 0, 0.6), "rock_volcanic_large": ("rock", 1.2, True, 0, 1.3),
    "rock_volcanic_spire": ("rock", 0.8, True, 0, 1.0),
    "lava_crack_01": ("decor", None, False, 0, 1.2), "lava_crack_02": ("decor", None, False, 0, 1.2),
    "ash_pile": ("decor", None, False, 0, 1.0), "reeds_01": ("decor", None, False, 0, 0.5),
    "reeds_02": ("decor", None, False, 0, 0.5), "haystack": ("decor", 1.2, True, 0, 1.6),
    "field_wheat": ("decor", None, False, 0, 2.2), "field_cabbage": ("decor", None, False, 0, 2.2),
    "scarecrow": ("decor", 0.3, True, 0, 0.8), "lake_shore_rocks": ("rock", 1.0, True, 0, 1.1),
})

# density = instances per 100 m^2; edge = thinned toward the zone border (soft forest edge)
BIOMES = {
    "meadow": {"grass": 1.0, "rules": [
        {"props": ["bush_green", "bush_green_02", "bush_flowering"], "density": 0.3, "scale": [0.8, 1.2]},
        {"props": ["tree_oak", "tree_birch_01", "tree_oak_02"], "clusters": 7, "radius": 11, "per_cluster": 16,
         "density": 1, "scale": [0.9, 1.3], "space": 2.1},
        {"props": ["bush_green", "bush_berry"], "clusters": 7, "radius": 13, "per_cluster": 14, "density": 1,
         "scale": [0.8, 1.2]},
        {"props": ["tree_oak", "tree_birch_01"], "density": 0.012, "scale": [0.9, 1.25]},
        {"props": ["flowers_yellow", "flowers_white", "flowers_purple"], "density": 3.0, "scale": [0.8, 1.3]},
        {"props": ["rock_small"], "density": 0.08, "scale": [0.7, 1.4]},
        {"props": ["rock_medium"], "density": 0.02, "scale": [0.8, 1.3]}]},
    "forest": {"grass": 0.5, "rules": [
        {"props": ["tree_oak", "tree_oak_02", "tree_birch_01", "tree_birch_02", "tree_pine_01", "tree_pine_02"],
         "density": 14.0, "scale": [0.85, 1.35], "edge": True, "space": 2.2},
        {"props": ["bush_green", "bush_green_02", "bush_berry"], "density": 2.2, "scale": [0.8, 1.3], "edge": True},
        {"props": ["fern"], "density": 5.0, "scale": [0.8, 1.4]},
        {"props": ["mushroom_red", "mushroom_brown"], "density": 0.4, "scale": [0.8, 1.3]},
        {"props": ["rock_mossy_cluster"], "density": 0.08, "scale": [0.8, 1.3]}]},
    "hills": {"grass": 0.7, "rules": [
        {"props": ["tree_pine_01", "tree_pine_02"], "density": 1.4, "scale": [0.9, 1.4], "fade_y": [17.0, 36.0],
         "space": 2.0},
        {"props": ["rock_medium"], "density": 0.3, "scale": [0.8, 1.4]},
        {"props": ["rock_large"], "density": 0.05, "scale": [0.9, 1.3]},
        {"props": ["rock_medium", "rock_large", "rock_small"], "density": 2.0, "scale": [0.8, 1.5],
         "slope_min": 28, "slope_max": 38},
        {"props": ["bush_green"], "density": 0.15, "scale": [0.8, 1.1]},
        {"props": ["rock_spire", "rock_large"], "density": 0.9, "scale": [0.9, 1.5], "slope_min": 42, "slope_max": 90}]},
    "city": {"grass": 0.0, "rules": []},
}
# World-scale tables (layout "biome_set": "world"); densities tuned to keep ~70k objects on 1536 x 1536 m.
# "clusters_per_km2" = grove centres per km^2 of the biome (placed only inside it).
BIOMES_WORLD = {
    "meadow": {"grass": 1.0, "rules": [
        {"props": ["bush_green", "bush_green_02", "bush_flowering"], "density": 0.12, "scale": [0.8, 1.2]},
        {"props": ["tree_oak", "tree_birch_01", "tree_oak_02"], "clusters_per_km2": 22, "radius": 16,
         "per_cluster": 22, "density": 1, "scale": [0.9, 1.3], "space": 2.4},
        {"props": ["bush_green", "bush_berry"], "clusters_per_km2": 18, "radius": 14, "per_cluster": 12,
         "density": 1, "scale": [0.8, 1.2]},
        {"props": ["tree_oak", "tree_birch_01"], "density": 0.012, "scale": [0.9, 1.25]},
        {"props": ["flowers_yellow", "flowers_white", "flowers_purple"], "density": 0.7, "scale": [0.8, 1.3]},
        {"props": ["rock_small"], "density": 0.03, "scale": [0.7, 1.4]},
        {"props": ["rock_medium"], "density": 0.01, "scale": [0.8, 1.3]}]},
    "fields": {"grass": 0.45, "rules": [
        {"props": ["haystack"], "density": 0.02, "scale": [0.9, 1.2]},
        {"props": ["scarecrow"], "density": 0.004, "scale": [1.0, 1.1]},
        {"props": ["bush_green", "bush_flowering"], "density": 0.05, "scale": [0.8, 1.1]},
        {"props": ["flowers_yellow", "flowers_white"], "density": 0.3, "scale": [0.8, 1.2]},
        {"props": ["field_wheat", "field_cabbage"], "clusters_per_km2": 14, "radius": 14, "per_cluster": 9,
         "density": 1, "scale": [1.0, 1.0], "space": 2.2},
        {"props": ["tree_oak", "tree_birch_01"], "density": 0.008, "scale": [0.9, 1.2]}]},
    "forest": {"grass": 0.5, "rules": [
        {"props": ["tree_oak", "tree_oak_02", "tree_birch_01", "tree_birch_02", "tree_pine_01", "tree_pine_02"],
         "density": 3.4, "scale": [0.85, 1.35], "edge": True, "space": 1.5},
        {"props": ["bush_green", "bush_green_02", "bush_berry"], "density": 0.7, "scale": [0.8, 1.3], "edge": True},
        {"props": ["fern"], "density": 1.0, "scale": [0.8, 1.4]},
        {"props": ["mushroom_red", "mushroom_brown"], "density": 0.15, "scale": [0.8, 1.3]},
        {"props": ["rock_mossy_cluster"], "density": 0.05, "scale": [0.8, 1.3]},
        {"props": ["rock_medium", "rock_small"], "density": 0.05, "scale": [0.8, 1.3]}]},
    "hills": {"grass": 0.7, "rules": [
        {"props": ["tree_pine_01", "tree_pine_02"], "density": 0.9, "scale": [0.9, 1.4], "fade_y": [45.0, 90.0],
         "space": 1.6},
        {"props": ["tree_oak", "tree_birch_02", "tree_autumn_01"], "density": 0.3, "scale": [0.9, 1.3],
         "fade_y": [30.0, 60.0]},
        {"props": ["rock_medium", "rock_large"], "density": 0.25, "scale": [0.8, 1.4]},
        {"props": ["rock_medium", "rock_large", "rock_small"], "density": 1.5, "scale": [0.8, 1.5],
         "slope_min": 28, "slope_max": 38},
        {"props": ["bush_green"], "density": 0.1, "scale": [0.8, 1.1]},
        {"props": ["rock_spire", "rock_large"], "density": 0.8, "scale": [0.9, 1.5], "slope_min": 42, "slope_max": 90}]},
    "mountain": {"grass": 0.35, "rules": [
        {"props": ["tree_pine_01", "tree_pine_02"], "density": 0.85, "scale": [0.9, 1.5], "fade_y": [60.0, 125.0],
         "space": 1.6},
        {"props": ["tree_pine_snow_01", "tree_pine_snow_02"], "density": 0.7, "scale": [0.9, 1.4], "snow_rel": True, "min_y": -2.0, "fade_y": [-2.0, 57.0],
         "space": 1.6},
        {"props": ["rock_medium", "rock_large"], "density": 0.35, "scale": [0.8, 1.5], "snow_rel": True, "max_y": -2.0},
        {"props": ["rock_snow_small", "rock_snow_large"], "density": 0.35, "scale": [0.8, 1.5], "snow_rel": True, "min_y": -2.0},
        {"props": ["rock_medium", "rock_large", "rock_small"], "density": 1.4, "scale": [0.8, 1.6],
         "slope_min": 28, "slope_max": 38},
        {"props": ["rock_spire"], "density": 0.5, "scale": [0.9, 1.6], "slope_min": 38, "slope_max": 90},
        {"props": ["bush_green"], "density": 0.05, "scale": [0.8, 1.1], "max_y": 70.0}]},
    "volcanic": {"grass": 0.0, "rules": [
        {"props": ["rock_volcanic_small", "rock_volcanic_large", "rock_large"], "density": 0.55, "scale": [0.8, 1.6]},
        {"props": ["rock_volcanic_spire", "rock_spire"], "density": 0.3, "scale": [0.9, 1.7]},
        {"props": ["rock_volcanic_large"], "density": 0.08, "scale": [0.8, 1.4]},
        {"props": ["tree_burnt_01", "tree_burnt_02", "tree_dead_01", "tree_dead_02"], "density": 0.3, "scale": [0.8, 1.3], "space": 2.5},
        {"props": ["lava_crack_01", "lava_crack_02"], "density": 0.35, "scale": [0.8, 1.6]},
        {"props": ["ash_pile"], "density": 0.06, "scale": [0.8, 1.4]},
        {"props": ["rock_volcanic_small", "rock_volcanic_spire", "rock_volcanic_large"], "density": 1.2, "scale": [0.8, 1.5],
         "slope_min": 28, "slope_max": 38}]},
    "city": {"grass": 0.0, "rules": []},
}
BOULDERS = {"props": ["boulder_river"], "density": 0.5, "scale": [0.8, 1.4], "near_water": [1.2, 3.0]}
REEDS = {"props": ["fern", "flowers_white"], "density": 4.0, "scale": [0.9, 1.5], "near_water": [0.8, 5.0]}
REEDS_WORLD = {"props": ["reeds_01", "reeds_02", "fern"], "density": 3.0, "scale": [0.9, 1.5], "near_water": [0.8, 4.0]}
RIVERBANK = {"props": ["tree_willow_01"], "density": 0.5, "scale": [0.9, 1.2], "near_water": [1.5, 10.0]}


BRIDGE_MODELS = {k: (v["length"], v["width"]) for k, v in BRIDGE_ARCH.items()}   # model length, width (long axis = local X)


def compute_slope(H, res):
    p = np.pad(H, 1, mode="edge")
    gx = (p[1:-1, 2:] - p[1:-1, :-2]) / (2 * res)
    gz = (p[2:, 1:-1] - p[:-2, 1:-1]) / (2 * res)
    return np.degrees(np.arctan(np.hypot(gx, gz)))


def _warp(X, Z, seed):
    return X + 6 * fbm(X, Z, 40, 2, seed + 11), Z + 6 * fbm(X, Z, 40, 2, seed + 12)


def biome_field(layout, X, Z, seed, biomes, H=None):
    """Biome index + edge weight. layout "biome_warp" {amp, wavelength} domain-warps the zone shapes (organic borders);
    a zone key "height_bias" [ref_y, gain] shifts its border with elevation (borders follow contour lines)."""
    names = list(biomes)
    idx = np.full(np.shape(X), names.index(layout.get("default_biome", "meadow")), dtype=np.int32)
    edge = np.ones(np.shape(X))
    wc = layout.get("biome_warp")
    if wc:
        a, wl = wc["amp"], wc["wavelength"]
        dX = a * fbm(X, Z, wl, 3, seed + 21) + 0.5 * a * fbm(X, Z, wl / 4, 2, seed + 23) + 0.2 * a * fbm(X, Z, wl / 12, 2, seed + 25)
        dZ = a * fbm(X, Z, wl, 3, seed + 22) + 0.5 * a * fbm(X, Z, wl / 4, 2, seed + 24) + 0.2 * a * fbm(X, Z, wl / 12, 2, seed + 26)
        Xw, Zw = X + dX, Z + dZ
    else:
        Xw, Zw = _warp(X, Z, seed)
    for z in layout.get("biome_zones", []):
        Xz, Zz = Xw, Zw
        if wc and "warp" in z:   # per-zone warp factor (man-made zones keep their shape)
            Xz, Zz = X + dX * z["warp"], Z + dZ * z["warp"]
        sdf = circle_sdf(Xz, Zz, z["center"], z["radius"]) if z["shape"] == "circle" else poly_sdf(Xz, Zz, z["points"])
        if z.get("height_bias") and H is not None:
            sdf = sdf - z["height_bias"][1] * (H - z["height_bias"][0])
        m = sdf < 0
        idx[m] = names.index(z["biome"])
        edge[m] = smoothstep(-sdf[m] / z.get("edge_blend", 10.0))
    return idx, edge


def _up(a, res, X, Z):
    return bilinear(a, res, X, Z)


def build_splat(layout, T, slope, biome_idx, biome_names, seed, scale=1):
    if scale == 1:
        return _splat(layout, T, slope, biome_idx, biome_names, seed, 1, None)
    n = T["H"].shape[0] * scale
    band = 256
    return np.concatenate([_splat(layout, T, slope, biome_idx, biome_names, seed, scale, (r, min(r + band, n)))
                           for r in range(0, n, band)], axis=1)


def _splat(layout, T, slope, biome_idx, biome_names, seed, scale, rows):
    """Layer weights; scale > 1 evaluates on a scale-times finer grid (inputs upsampled bilinearly, boundaries
    broken up by small-scale noise, path edges narrowed so they stay crisp)."""
    res = T["res"]
    if scale == 1:
        X, Z, H = T["X"], T["Z"], T["H"]
        wd, wdepth, re, pp = T["water_edge"], T["water_depth"], T["road_edge"], T["pad_path"]
        if "sea_edge" in T:
            wd = np.minimum(wd, T["sea_edge"] / 4.0)
        rock_in = slope
        bidx = biome_idx
        jit = 0.0
        path_a, path_w = 0.6, 1.0
    else:
        nz, nx = T["H"].shape
        r2 = res / scale
        X, Z = np.meshgrid((np.arange(nx * scale) + 0.5) * r2, (np.arange(*rows) + 0.5) * r2)
        H = _up(T["H"], res, X, Z)
        wd = np.minimum(T["water_edge"], 1e3)
        if "sea_edge" in T:
            wd = np.minimum(wd, T["sea_edge"] / 4.0)
        wd = _up(wd, res, X, Z)
        wdepth = _up(T["water_depth"], res, X, Z)
        re = _up(np.minimum(T["road_edge"], 1e3), res, X, Z)
        pp = _up(np.minimum(T["pad_path"], 1e3), res, X, Z)
        sl = _up(slope, res, X, Z)
        d1 = fbm(X, Z, 3.0, 3, seed + 41)
        d2 = fbm(X, Z, 1.2, 2, seed + 42)
        rock_in = sl + 4.0 * d1
        bidx = biome_idx[(np.arange(*rows) // scale)[:, None], (np.arange(nx * scale) // scale)[None, :]]
        jit = 0.5 * d1 + 0.5 * d2
        path_a, path_w = 0.4, 0.6
        re = re + 0.12 * d2
        pp = pp + 0.12 * d1
    rock = smoothstep((rock_in - 37) / 11)
    sand = smoothstep((2.0 - wd + 0.5 * jit) / 2.0) * (wdepth < 1e-3 if scale > 1 else wdepth == 0)
    snow_h = layout.get("snow_height")
    snow = smoothstep((H - snow_h + 2.0 * jit) / 10) * (1 - 0.7 * rock) if snow_h is not None else np.zeros(H.shape)
    patch = fbm(X, Z, 14, 3 if scale == 1 else 5, seed + 31)
    dirt = np.clip(0.15 + 0.45 * patch + 0.12 * jit, 0, 1) * 0.6
    if "forest_w" in T:   # soft forest floor tint instead of the hard biome edge
        forest = T["forest_w"] if scale == 1 else _up(T["forest_w"], res, X, Z)
    else:
        forest = np.array([n == "forest" for n in biome_names])[bidx]
    dirt = dirt + 0.25 * forest
    if "field_dirt" in T:
        dirt = np.maximum(dirt, T["field_dirt"] if scale == 1 else _up(T["field_dirt"], res, X, Z))
    path = np.maximum(1 - smoothstep((re + path_a) / path_w), 1 - smoothstep((pp + path_a - 0.1) / path_w))
    dirt = np.maximum(dirt, 0.8 * (1 - smoothstep((re - 0.3) / 3.0)))
    grass = np.clip(1 - dirt, 0.05, 1)
    stack = np.stack([grass * (1 - rock), dirt * (1 - rock), rock, np.zeros(H.shape), sand, snow])
    stack[:3] *= (1 - np.clip(sand + snow, 0, 1))
    stack *= (1 - path)
    stack[3] = path
    tot = stack.sum(axis=0) + 1e-6
    w = stack / tot
    q = np.floor(w * 255 + 0.5).astype(np.int32)
    diff = 255 - q.sum(axis=0)
    am = np.argmax(q, axis=0)
    jj, ii = np.indices(am.shape)
    q[am, jj, ii] += diff
    q = np.clip(q, 0, 255).astype(np.uint8)
    return q  # channels: grass, dirt, rock, path, sand, snow


def build_grass(T, slope, splat, biome_idx, biome_names, edge, seed, biomes):
    g = np.array([biomes[n]["grass"] for n in biome_names])[biome_idx]
    d = g * (splat[0] / 255.0) * (1 - smoothstep((slope - 30) / 10)) * (0.75 + 0.25 * (fbm(T["X"], T["Z"], 7, 2, seed + 77) * 0.5 + 0.5))
    d = d * (0.6 + 0.4 * edge)
    d[T["water_depth"] > 0] = 0
    return np.clip(d * 255 + 0.5, 0, 255).astype(np.uint8)


def _box(c, size, off=(0, 0)):
    return {"shape": "box", "size": [round(size[0], 2), round(size[1], 2)], "offset": [round(off[0], 2), round(off[1], 2)],
            "solid": True}


def structures(layout, T):
    """Explicit objects from layout: wall lines, single props, bridges."""
    H, res = T["H"], T["res"]
    out = []
    towers = set()

    def y_at(x, z):
        return float(bilinear(H, res, x, z))

    for st in layout.get("structures", []):
        if st["type"] == "prop":
            x, z = st["pos"]
            sc = st.get("scale", 1.0)
            y = y_at(x, z) + (float(bilinear(T["water_depth"], res, x, z)) if st.get("on_water") else 0.0)
            if st.get("surface"):
                y = float(bilinear(T["water_surface"], res, x, z))
            out.append({"id": st["id"], "kind": st.get("kind", "building"), "pos": [x, z], "y": round(y, 3),
                        "yaw": round(math.radians(st.get("yaw_deg", 0.0)), 4), "scale": sc,
                        "collision": st.get("collision"), "src": "layout"})
        elif st["type"] == "house":
            x, z = st["pos"]
            yw = math.radians(st.get("yaw_deg", 0.0))
            c, sn = math.cos(yw), math.sin(yw)
            y0 = round(y_at(x, z), 3)
            # unit: gable walls at +-4 (local x), roofs at +-2, footprint 8 x 4.4; local x axis after yaw = (cos, -sin)
            for k, (pid, off, yo) in enumerate([("wall_gable", -4, -math.pi / 2), ("wall_gable", 4, math.pi / 2),
                                                ("roof_gable", -2, math.pi), ("roof_gable", 2, math.pi)]):
                col = None
                if k == 2:
                    col = _box(None, [8.4, 4.6], (2, 0))
                out.append({"id": pid, "kind": "building",
                            "pos": [round(x + off * c, 2), round(z - off * sn, 2)], "y": y0,
                            "yaw": round(yw + yo, 4), "scale": 1.0, "collision": col, "src": "layout"})
        elif st["type"] == "fill":
            # props on a grid inside a polygon (field tiles); rows aligned with the first polygon edge
            P = np.array(st["polygon"], float)
            e = P[1] - P[0]
            ang = math.atan2(e[1], e[0])
            ca, sa = math.cos(ang), math.sin(ang)
            R = np.array([[ca, sa], [-sa, ca]])
            Q = P @ R.T
            step = st.get("step", 4.0)
            gx, gz = np.meshgrid(np.arange(Q[:, 0].min() + step / 2, Q[:, 0].max(), step),
                                 np.arange(Q[:, 1].min() + step / 2, Q[:, 1].max(), step))
            pts = np.stack([gx.ravel(), gz.ravel()], axis=1)
            keep = poly_sdf(pts[:, 0], pts[:, 1], Q) < -st.get("margin", 2.0)
            for q in pts[keep] @ R:
                out.append({"id": st["id"], "kind": "decor", "pos": [round(float(q[0]), 2), round(float(q[1]), 2)],
                            "y": round(y_at(*q), 3), "yaw": round(-ang, 4), "scale": 1.0, "collision": None,
                            "src": "layout"})
        elif st["type"] == "terrace_wall":
            # retaining wall pieces (kit: 4 x 1 x 3 m, earth on -Z, face +Z) along a terrace polygon, faces outward;
            # "skip" = [x, z, r] circles left open (ramps), "stairs" = [x, z] nearest tile becomes the stairs piece
            P = np.array(st["polygon"], float)
            cen = P.mean(axis=0)
            for i in range(len(P)):
                a0, b0 = P[i], P[(i + 1) % len(P)]
                t = (b0 - a0) / float(np.hypot(*(b0 - a0)))
                nrm = np.array([-t[1], t[0]])
                if float(nrm @ ((a0 + b0) / 2 - cen)) < 0:
                    a0, b0, t, nrm = b0, a0, -t, -nrm
                L = float(np.hypot(*(b0 - a0)))
                n = max(1, int(round(L / 4.0)))
                sx = L / n / 4.0
                for k in range(n):
                    pc = a0 + t * (k + 0.5) * L / n
                    if any(math.hypot(pc[0] - g[0], pc[1] - g[1]) < g[2] for g in st.get("skip", [])):
                        continue
                    pid = st["id"]
                    if any(math.hypot(pc[0] - g[0], pc[1] - g[1]) < 2.2 for g in st.get("stairs", [])):
                        pid = st["stairs_id"]
                    pos = pc - nrm * (0.5 if pid == st["id"] else -0.5)   # stairs piece: pivot is the footprint centre, wall 1.0 behind it
                    foot = pc + nrm * 2.5
                    out.append({"id": pid, "kind": "building", "pos": [round(float(pos[0]), 2), round(float(pos[1]), 2)],
                                "y": round(y_at(*foot), 3), "yaw": round(math.atan2(-t[1], t[0]), 4),
                                "scale": [round(sx, 4), 1.0, 1.0],
                                "collision": _box(pos, [4.0 * sx, 3.0 if pid != st["id"] else 1.0]), "src": "layout"})
        elif st["type"] == "row":
            a, b = np.array(st["from"], float), np.array(st["to"], float)
            L = float(np.hypot(*(b - a)))
            t = (b - a) / L
            chain = st.get("chain")   # pieces of length "spacing" scaled to tile the line exactly, centred in their slots
            n = max(1, int(round(L / st["spacing"]))) if chain else max(1, int(L // st["spacing"]))
            for i in range(n if chain else n + 1):
                p = a + t * (L * (i + 0.5) / n if chain else L * i / n)
                yv = y_at(*p)
                if st.get("surface"):
                    yv = float(bilinear(T["water_surface"], res, *p))
                sc = [round(L / n / st["spacing"], 4), 1.0, 1.0] if chain else st.get("scale", 1.0)
                col = st.get("collision")
                if chain and col and col.get("shape") == "box":
                    col = {**col, "size": [round(col["size"][0] * sc[0], 3), col["size"][1]]}
                out.append({"id": st["id"], "kind": st.get("kind", "decor"), "pos": [round(p[0], 2), round(p[1], 2)],
                            "y": round(yv, 3), "yaw": round(math.radians(st.get("yaw_deg", 0.0)) + (math.atan2(-t[1], t[0]) if st.get("along") else 0.0), 4),
                            "scale": sc, "collision": col, "src": "layout"})
        elif st["type"] == "wall":
            # nodes carry a tower each; wall pieces run from tower edge to tower edge, tiled to the exact length;
            # "gaps" lists node indices i where no wall runs between node i and i + 1 (a gate stands there)
            nodes = [np.array(n, float) for n in st["nodes"]]
            rt, seg, tid = st.get("tower_r", 1.8), st.get("segment", 4.0), st.get("tower", "tower_round")
            for n in nodes:
                key = (round(float(n[0]), 1), round(float(n[1]), 1))
                if key not in towers:
                    towers.add(key)
                    out.append({"id": tid, "kind": "building", "pos": [round(float(n[0]), 2), round(float(n[1]), 2)],
                                "y": round(y_at(*n), 3), "yaw": 0.0, "scale": 1.0,
                                "collision": {"shape": "circle", "r": rt, "solid": True}, "src": "layout"})
            for i in range(len(nodes) - 1):
                if i in st.get("gaps", []):
                    continue
                a0, b0 = nodes[i], nodes[i + 1]
                t = (b0 - a0) / float(np.hypot(*(b0 - a0)))
                a1, b1 = a0 + t * rt, b0 - t * rt
                L = float(np.hypot(*(b1 - a1)))
                n = max(1, int(round(L / seg)))
                sx = L / n / seg
                yaw = math.atan2(-t[1], t[0])
                for k in range(n):
                    c = a1 + t * (k + 0.5) * L / n
                    out.append({"id": st["prop"], "kind": "building", "pos": [round(float(c[0]), 2), round(float(c[1]), 2)],
                                "y": round(y_at(*c), 3), "yaw": round(yaw, 4), "scale": [round(sx, 4), 1.0, 1.0],
                                "collision": _box(c, [seg * sx, 1.4]), "src": "layout"})
    for fd in T["fords"]:
        rv = next(r for r in T["rivers"] if r["id"] == fd["river"])
        k = int(np.argmin(np.hypot(*(rv["pts"] - np.array(fd["pos"])).T)))
        t = rv["pts"][min(k + 1, len(rv["pts"]) - 1)] - rv["pts"][max(k - 1, 0)]
        t = t / np.hypot(*t)
        n = np.array([-t[1], t[0]])
        span = float(rv["width"][k]) + 5.0
        out.append({"id": "ford_stones", "kind": "decor", "pos": [round(fd["pos"][0], 2), round(fd["pos"][1], 2)],
                    "y": round(fd["surface"] - fd["depth"], 3), "yaw": round(math.atan2(-n[1], n[0]), 4),
                    "scale": [round(span / 4.53, 3), 1.0, 1.0], "collision": None, "src": "layout", "ford": fd["id"]})
    for br in layout.get("bridges", []):
        info = next(x for x in T["bridges"] if x["id"] == br["id"])
        pa, pb = np.array(info["a"]), np.array(info["b"])
        d = pb - pa
        span = float(np.hypot(*d))
        d = d / span
        c = (pa + pb) / 2
        pid = br.get("prop", "bridge_stone")
        model_len, model_w = BRIDGE_MODELS[pid]
        if pid in BRIDGE_ARCH:   # kit bridge: pivot at end-ground height, abutment to abutment = model length * sx
            L, Wd, yv = span, br["width"], info["base_y"]
            sc = [round(span / model_len, 4), 1.0, round(Wd / model_w, 4)]
        else:
            L, Wd, yv = span + 1.0, br["width"], info["deck_y"]   # ~0.5 m overlap onto land at each end
            sc = [round(L / model_len, 4), 1.0, round(Wd / model_w, 4)]
        rail = [_box(c, [L, 0.3], (0, sg * (Wd / 2 - 0.2))) for sg in (-1, 1)]
        out.append({"id": pid, "kind": "building", "pos": [round(float(c[0]), 2), round(float(c[1]), 2)], "y": yv,
                    "yaw": round(math.atan2(-d[1], d[0]), 4), "scale": sc, "collision": rail,
                    "src": "layout", "bridge": br["id"]})
    return out


def _blockers(o):
    c = o.get("collision")
    sc = o["scale"] if isinstance(o["scale"], (int, float)) else max(o["scale"])
    r = 2.0 * sc
    if isinstance(c, dict) and c["shape"] == "circle":
        r = c["r"]
    elif isinstance(c, dict):
        r = math.hypot(*c["size"]) / 2
    elif isinstance(c, list):
        r = max(math.hypot(*s["size"]) / 2 + math.hypot(*s["offset"]) for s in c)
    return (o["pos"][0], o["pos"][1], min(r, 8.0))


CLIFF_BOX = [7.0, 3.0]   # longer than the 5.2 m minimum spacing of the walls (free radius 2.6), so rows overlap


def scatter(layout, T, slope, biome_idx, edge, biome_names, biomes, seed):
    res, H = T["res"], T["H"]
    nz, nx = H.shape
    W, D = layout["size_m"]
    objs = structures(layout, T)
    spawn_c = [(p["pos"], p.get("radius", 10.0)) for p in layout.get("pois", []) if p["type"] in ("spawn", "mob_spawn", "clearing")]
    # waypoints, NPC spots, respawns and portals stay free of procedural solids (>= 6 m)
    spawn_c += [(p["pos"], max(p.get("radius", 6.0), 6.0)) for p in layout.get("pois", [])
                if p["type"] in ("respawn", "waypoint", "npc", "dungeon_portal")]
    placed = {}

    def add(x, z, r):
        placed.setdefault((int(x // 4), int(z // 4)), []).append((x, z, r))

    def free(x, z, r):
        cx, cz = int(x // 4), int(z // 4)
        for i in range(cx - 2, cx + 3):
            for j in range(cz - 2, cz + 3):
                for (px, pz, pr) in placed.get((i, j), ()):
                    if (px - x) ** 2 + (pz - z) ** 2 < (pr + r) ** 2:
                        return False
        return True

    for o in objs:
        add(*_blockers(o))
        if o.get("bridge"):
            hl = BRIDGE_MODELS[o["id"]][0] * o["scale"][0] / 2
            ux, uz = math.cos(o["yaw"]), -math.sin(o["yaw"])
            for t in np.arange(-hl - 2.5, hl + 2.5 + 0.1, 2.5):
                add(o["pos"][0] + ux * t, o["pos"][1] + uz * t, 3.5)
    rules = []
    for bn in biome_names:
        for r in biomes[bn]["rules"]:
            rules.append((bn, r))
        if biomes[bn]["rules"]:
            rules.append((bn, RIVERBANK))
            rules.append((bn, BOULDERS))
            rules.append((bn, REEDS_WORLD if layout.get("biome_set") == "world" else REEDS))
    gz, gx = np.gradient(H, res)
    rngc = np.random.default_rng(seed * 1000 + 999)
    zz, xx = np.nonzero(slope >= 45)
    for i in rngc.permutation(len(xx))[:layout.get("cliff_cap", 6000)]:
        ix, iz = int(xx[i]), int(zz[i])
        x, z = (ix + 0.5) * res, (iz + 0.5) * res
        if T["road_edge"][iz, ix] < 3 or T["water_edge"][iz, ix] < 3 or T["pad_dist"][iz, ix] < 4 or T["water_depth"][iz, ix] > 0 or not free(x, z, 2.6):
            continue
        if any((cx - x) ** 2 + (cz - z) ** 2 < (cr + 2.5) ** 2 for (cx, cz), cr in spawn_c if cr <= 6.5):
            continue
        add(x, z, 2.6)
        objs.append({"id": "cliff_wall" if rngc.uniform() < 0.5 else "cliff_wall_b", "kind": "rock",
                     "pos": [round(x, 2), round(z, 2)], "y": round(float(H[iz, ix]) - 0.4, 3),
                     "yaw": round(math.atan2(-gx[iz, ix], -gz[iz, ix]), 4), "scale": 1.0,
                     "collision": _box(None, CLIFF_BOX), "src": "cliff"})
    area = W * D
    spawn_arr = np.array([c for c, _ in spawn_c]) if spawn_c else np.zeros((0, 2))
    for k, (bn, rule) in enumerate(rules):
        rng = np.random.default_rng(seed * 1000 + k)
        if "clusters_per_km2" in rule:
            bmask = np.nonzero((biome_idx == biome_names.index(bn)).ravel())[0]
            nc, per = int(round(rule["clusters_per_km2"] * len(bmask) * res * res / 1e6)), rule["per_cluster"]
            pick = rng.choice(bmask, nc) if len(bmask) else np.zeros(0, int)
            cx = (pick % nx + rng.uniform(0, 1, nc)) * res
            cz = (pick // nx + rng.uniform(0, 1, nc)) * res
        if "clusters" in rule or "clusters_per_km2" in rule:
            if "clusters" in rule:
                nc, per = rule["clusters"], rule["per_cluster"]
                cx, cz = rng.uniform(0, W, nc), rng.uniform(0, D, nc)
            xs = np.clip((cx[:, None] + rng.normal(0, rule["radius"] / 2, (nc, per))).ravel(), 0, W - 0.01)
            zs = np.clip((cz[:, None] + rng.normal(0, rule["radius"] / 2, (nc, per))).ravel(), 0, D - 0.01)
            n = len(xs)
        else:
            n = int(rule["density"] / 100.0 * area)
            xs, zs = rng.uniform(0, W, n), rng.uniform(0, D, n)
        pi = np.minimum((xs / res).astype(int), nx - 1), np.minimum((zs / res).astype(int), nz - 1)
        bi = biome_idx[pi[1], pi[0]]
        ok = bi == biome_names.index(bn)
        if rule.get("edge"):
            ok &= rng.uniform(size=n) < edge[pi[1], pi[0]]
        sl = slope[pi[1], pi[0]]
        ok &= (sl >= rule.get("slope_min", 0)) & (sl <= rule.get("slope_max", 38))
        wde = T["water_edge"][pi[1], pi[0]]
        nw = rule.get("near_water")
        if nw:
            ok &= (wde >= nw[0]) & (wde <= nw[1])
        y_off = float(layout.get("snow_height", 118.0)) if rule.get("snow_rel") else 0.0
        if "min_y" in rule:
            ok &= H[pi[1], pi[0]] >= rule["min_y"] + y_off
        if "max_y" in rule:
            ok &= H[pi[1], pi[0]] <= rule["max_y"] + y_off
        if rule.get("fade_y"):
            y0, y1 = (v + y_off for v in rule["fade_y"])
            ok &= rng.uniform(size=n) < 1 - smoothstep((H[pi[1], pi[0]] - y0) / (y1 - y0))
        names = rng.choice(rule["props"], n)
        scales = rng.uniform(rule["scale"][0], rule["scale"][1], n)
        yaws = rng.uniform(0, 2 * math.pi, n)
        for i in np.nonzero(ok)[0]:
            pid = str(names[i])
            kind, cr, solid, slow, space = PROPS[pid]
            sc = float(scales[i])
            r = (cr or 0.2) * sc
            x, z = float(xs[i]), float(zs[i])
            ix, iz = pi[0][i], pi[1][i]
            margin = r + (0.8 if kind == "tree" else 0.4)
            if "sea_edge" in T and T["sea_edge"][iz, ix] < 8.0:
                continue
            if T["road_edge"][iz, ix] < margin or T["water_edge"][iz, ix] < margin or T["water_depth"][iz, ix] > 0:
                continue
            if T["pad_dist"][iz, ix] < margin + 1.0:
                continue
            if len(spawn_arr) and (np.hypot(*(spawn_arr - [x, z]).T) < np.array([rr for _, rr in spawn_c]) + r).any():
                continue
            sp = rule.get("space", space) * sc
            if not free(x, z, sp):
                continue
            add(x, z, sp)
            col = None
            if cr:
                col = {"shape": "circle", "r": round(r, 2), "solid": solid}
                if slow:
                    col["slow"] = slow
            objs.append({"id": pid, "kind": kind, "pos": [round(x, 2), round(z, 2)],
                         "y": round(float(bilinear(H, res, x, z)), 3), "yaw": round(float(yaws[i]), 3),
                         "scale": round(sc, 3), "collision": col, "src": "proc"})
    return objs


def parcel_dirt(layout, T):
    """Per-pixel tilled-soil weight from layout "parcels" [{points, dirt}] (soft 1.5 m edge); None if there are none."""
    parcels = layout.get("parcels")
    if not parcels:
        return None
    res, nx, nz = T["res"], T["nx"], T["nz"]
    out = np.zeros((nz, nx), dtype=np.float32)
    for pc in parcels:
        P = np.array(pc["points"], float)
        i0, i1 = max(int(P[:, 0].min() / res) - 3, 0), min(int(P[:, 0].max() / res) + 4, nx)
        j0, j1 = max(int(P[:, 1].min() / res) - 3, 0), min(int(P[:, 1].max() / res) + 4, nz)
        sdf = poly_sdf(T["X"][j0:j1, i0:i1], T["Z"][j0:j1, i0:i1], P)
        w = (pc["dirt"] * (1 - smoothstep(sdf / 1.5))).astype(np.float32)
        out[j0:j1, i0:i1] = np.maximum(out[j0:j1, i0:i1], w)
    return out
