"""forest_isle relief and water features (D-64): mountains, hills, ridges with cliff bands, cave rooms, brooks with
waterfalls, ponds and the Deepwood swamp. Imported by design_forest.py; deterministic, no I/O.

Explicit landforms (`MOUNDS`, `RIDGES`) stand in free areas and only fade out towards the coast; the generic hills, ridges and the
rolling relief are multiplied by a protection mask that is zero on the capital, the lake, the ravines, the streams, the roads,
the site pads and the swamp. Yaw convention of caves: direction INTO the hill = (sin yaw, cos yaw) in (x, z)."""
import math

import numpy as np

from util import bilinear, blur, catmull_rom, dist_to_polyline, fbm, resample, smooth1d, smoothstep, stamp_nearest

SEED = 7120450 + 500
FLOOR = 65.0
CAPITAL = (828.0, 648.0)
# (id, centre, height m, radius m, terraces k (0 = smooth dome), ramp angles (rad from the centre; no cliff there))
MOUNDS = [
    ("mount_north", (790.0, 290.0), 92.0, 200.0, 3, (0.95, 4.0)),
    ("mount_southeast", (1210.0, 1100.0), 72.0, 150.0, 3, (3.4, 0.3)),
    ("knoll_goblin", (565.0, 1245.0), 30.0, 80.0, 2, (0.0, math.pi)),
]
# (id, control points, height m, half width m, scarp side +-1: that flank is a stepped cliff, the other one a gentle slope)
RIDGES = [("ridge_ne", [(1060.0, 240.0), (1150.0, 285.0), (1215.0, 360.0)], 48.0, 55.0, 1)]
LOOKOUTS = [("lookout_north_peak", (790.0, 290.0)), ("lookout_southeast_peak", (1210.0, 1100.0)),
            ("lookout_ne_crest", (1150.0, 285.0))]
# mouth centre, yaw (into the hill), floor half width, room length; `ground` of the mouth = mean height of the mouth disc
CAVES = [
    {"id": "cave_goblin", "mouth": (565.0, 1175.0), "dir": (0.0, 1.0), "hw": 13.0, "length": 28.0},
    {"id": "cave_crystal_1", "mouth": (702.0, 423.0), "dir": (0.55, -0.83), "hw": 8.0, "length": 24.0},
    {"id": "cave_crystal_2", "mouth": (1202.0, 976.0), "dir": (0.06, 1.0), "hw": 8.0, "length": 24.0},
]
SWAMP = {"id": "deepwood_bog", "center": (240.0, 830.0), "a": 62.0, "b": 48.0, "yaw": 0.35}
STREAM_CTRL = [[[463, 908], [380, 960], [290, 1000], [200, 1050], [100, 1100], [20, 1140]],
               [[930, 800], [880, 825], [835, 850], [760, 858], [690, 872], [583, 888]]]
LAKE_C, LAKE_R = (553.0, 893.0), 100.0


def yaw_of(d):
    return math.atan2(d[0], d[1])


def window(g, cx, cz, r):
    i0, i1 = max(int((cx - r) / g.res), 0), min(int((cx + r) / g.res) + 2, g.n)
    j0, j1 = max(int((cz - r) / g.res), 0), min(int((cz + r) / g.res) + 2, g.n)
    return (slice(j0, j1), slice(i0, i1))


def mound(g, cx, cz, R, h, k, ramps, seed):
    """Dome of height h; with k >= 1 terraces (about 65-80 deg risers) except in the ramp sectors."""
    out = np.zeros((g.n, g.n))
    sl = window(g, cx, cz, R * 1.35)
    X, Z = g.X[sl], g.Z[sl]
    d = np.hypot(X - cx, Z - cz) / (1 + 0.16 * fbm(X, Z, 95, 2, seed))
    u = np.clip(d / R, 0, 1)
    base = (1 - u ** 2) ** 2
    if not k:
        out[sl] = h * base
        return out
    q = base * k
    stepped = (np.floor(q) + smoothstep((q - np.floor(q) - 0.45) / 0.12)) / k
    ang = np.arctan2(Z - cz, X - cx)
    mask = np.zeros_like(ang)
    for a in ramps:
        da = np.abs((ang - a + math.pi) % (2 * math.pi) - math.pi)
        mask = np.maximum(mask, 1 - smoothstep((da - 0.42) / 0.2))
    out[sl] = h * (stepped * (1 - mask) + base * mask)
    return out


def ridge(g, ctrl, h, w, scarp, seed):
    pts, s = resample(catmull_rom(np.asarray(ctrl, float)), 4.0)
    L = s[-1]
    t = np.gradient(pts, axis=0)
    t /= np.maximum(np.hypot(t[:, 0], t[:, 1]), 1e-9)[:, None]
    taper = smoothstep(s / 70.0) * smoothstep((L - s) / 70.0)
    crest = h * (0.8 + 0.2 * np.sin(s / 38.0 + seed % 7)) * taper
    d, att = stamp_nearest(g.n, g.n, g.res, pts, w * 1.4, {"h": crest, "px": pts[:, 0], "pz": pts[:, 1], "tx": t[:, 0],
                                                         "tz": t[:, 1]})
    d = d / (1 + 0.12 * fbm(g.X, g.Z, 70, 2, seed))
    u = np.clip(d / w, 0, 1)
    base = (1 - u ** 2) ** 2
    side = ((g.X - att["px"]) * -att["tz"] + (g.Z - att["pz"]) * att["tx"]) * scarp
    k = 2.0
    q = base * k
    stepped = (np.floor(q) + smoothstep((q - np.floor(q) - 0.45) / 0.12)) / k
    sw = smoothstep(side / 6.0)
    return att["h"] * (stepped * sw + base * (1 - sw)) * (d < w * 1.4)


def _coarse(g, res_c=8.0):
    n = int(round(g.n * g.res / res_c))
    c = (np.arange(n) + 0.5) * res_c
    X, Z = np.meshgrid(c, c)
    return n, res_c, X, Z


def protect(g, plan, rim_fade):
    """Protection mask (1 = relief allowed) on the base grid: 0 on the capital, lake, streams, ravines, roads, pads, swamp."""
    n, rc, X, Z = _coarse(g)
    M = smoothstep((np.hypot(X - CAPITAL[0], Z - CAPITAL[1]) - 140.0) / 60.0)
    M *= smoothstep((np.hypot(X - LAKE_C[0], Z - LAKE_C[1]) - 160.0) / 50.0)
    sw = SWAMP
    M *= smoothstep((np.hypot(X - sw["center"][0], Z - sw["center"][1]) - (sw["a"] + 45.0)) / 50.0)
    for ctrl in STREAM_CTRL:
        M *= smoothstep((dist_to_polyline(X, Z, resample(catmull_rom(np.asarray(ctrl, float)), rc)[0]) - 28.0) / 25.0)
    for rv in plan["ravines"]:
        M *= smoothstep((dist_to_polyline(X, Z, resample(catmull_rom(np.asarray(rv, float)), rc)[0]) - 40.0) / 25.0)
    for rd in plan["roads"]:
        pts = resample(catmull_rom(np.asarray(rd["ctrl"], float)), rc)[0]
        near, ramp = (12.0, 28.0) if rd["type"] == "trail" else (18.0, 30.0)
        M *= smoothstep((dist_to_polyline(X, Z, pts) - near) / ramp)
    for s in plan["sites"]:
        if s["kind"] != "capital":
            M *= smoothstep((np.hypot(X - s["pos"][0], Z - s["pos"][1]) - (max(s["pad"], 10.0) + 14.0)) / 30.0)
    return bilinear(M, rc, g.X, g.Z) * rim_fade


def generic(g, M, rng, taken):
    """Generic hills and ridges where the mask allows them. Returns (height field, [(kind, centre, radius, terraced)])."""
    n, rc, X, Z = _coarse(g)
    Mc = np.clip(np.hypot(X - 768.0, Z - 768.0) < 560, 0, 1) * bilinear(M, g.res, X, Z)
    at = lambda x, z: float(Mc[min(int(z / rc), n - 1), min(int(x / rc), n - 1)])
    dH = np.zeros_like(g.X)
    placed = list(taken)
    info = []
    for _ in range(3000):
        if sum(1 for p in info if p[0] == "ridge") >= 5:
            break
        c = rng.uniform(150, 1386, 2)
        a, L = float(rng.uniform(0, math.pi)), float(rng.uniform(150, 230))
        d = np.array([math.cos(a), math.sin(a)])
        bend = np.array([-d[1], d[0]]) * float(rng.uniform(-22, 22))
        ctrl = [c - d * L / 2, c + bend, c + d * L / 2]
        w, h = float(rng.uniform(38, 52)), float(rng.uniform(16, 30))
        samples = [ctrl[0] + (ctrl[2] - ctrl[0]) * t + (bend * (1 - abs(2 * t - 1))) for t in np.linspace(0, 1, 9)]
        if min(at(*p) for p in samples) < 0.7 or min(at(*(p + np.array([-d[1], d[0]]) * w * s_)) for p in samples for s_ in (-1, 1)) < 0.3:
            continue
        if any(math.hypot(p[0] - px, p[1] - pz) < 0.45 * (w + pr) for p in samples for px, pz, pr in placed):
            continue
        dH += ridge(g, ctrl, h, w, int(rng.choice([-1, 1])), SEED + 50 + len(info))
        placed += [(p[0], p[1], w) for p in samples[::2]]
        info.append(("ridge", tuple(c), L / 2, True))
    for _ in range(4000):
        if sum(1 for p in info if p[0] == "hill") >= 24:
            break
        x, z = rng.uniform(60, 1476, 2)
        R = float(rng.uniform(50, 110))
        h = float(min(rng.uniform(14, 38), 0.38 * R))
        if any(math.hypot(x - px, z - pz) < 0.62 * (R + pr) for px, pz, pr in placed):
            continue
        if min(at(x + 0.6 * R * math.cos(a), z + 0.6 * R * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 9)) < 0.35 or at(x, z) < 0.8:
            continue
        terr = R >= 55 and rng.random() < 0.6
        ramps = (float(rng.uniform(0, 6.28)), float(rng.uniform(0, 6.28)))
        dH += mound(g, x, z, R, h, 2 if terr else 0, ramps, SEED + len(info))
        placed.append((x, z, R))
        info.append(("hill", (x, z), R, terr))
    return dH, info


def relief(g, plan, rim_fade, extra_taken=()):
    """Relief added to the base terrain: (dH, info, protection mask). Explicit landforms first, then the masked generic ones."""
    rng = np.random.default_rng(SEED)
    dH = np.zeros_like(g.X)
    taken = []
    for i, (mid, c, h, R, k, ramps) in enumerate(MOUNDS):
        dH += mound(g, c[0], c[1], R, h, k, ramps, SEED + 100 + i) * rim_fade
        taken.append((c[0], c[1], R))
    for i, (rid, ctrl, h, w, sc) in enumerate(RIDGES):
        dH += ridge(g, ctrl, h, w, sc, SEED + 200 + i) * rim_fade
        taken += [(p[0], p[1], w) for p in ctrl]
    M = protect(g, plan, rim_fade)
    gen, info = generic(g, M, rng, taken)
    dH += gen * M
    dH += 10.0 * fbm(g.X, g.Z, 110, 3, SEED + 300) * M  # rolling relief
    return dH, info, M


# ---------------------------------------------------------------------------------------------------------------- caves

def _room_frame(c):
    d = np.array(c["dir"], float)
    d /= np.hypot(*d)
    return d, np.array([-d[1], d[0]])


def room_sdf(c, X, Z):
    """Signed distance to the cave room rectangle (u along the yaw, 0 at the mouth line .. length) and the coordinates."""
    d, nv = _room_frame(c)
    u = (X - c["mouth"][0]) * d[0] + (Z - c["mouth"][1]) * d[1]
    v = (X - c["mouth"][0]) * nv[0] + (Z - c["mouth"][1]) * nv[1]
    du = np.abs(u - c["length"] / 2) - c["length"] / 2
    dv = np.abs(v) - c["hw"]
    return np.hypot(np.maximum(du, 0), np.maximum(dv, 0)) + np.minimum(np.maximum(du, dv), 0), u, v


def carve_cave(g, H, c, h0=None):
    """Open cut into the hillside: a flat room at the mouth height with ~3 m walls (a shell GLB roofs it later) and a 12 m ramp at
    the mouth. `h0` re-applies a known floor (after the roads). Returns the floor height."""
    sl = window(g, c["mouth"][0], c["mouth"][1], c["length"] + c["hw"] + 30.0)
    X, Z = g.X[sl], g.Z[sl]
    sd, u, v = room_sdf(c, X, Z)
    if h0 is None:
        h0 = float(H[sl][np.hypot(X - c["mouth"][0], Z - c["mouth"][1]) <= 7.0].mean())
    band = 3.0 + 9.0 * smoothstep(-u / 6.0)
    w = 1 - smoothstep(np.maximum(sd, 0) / band)
    H[sl] = H[sl] * (1 - w) + h0 * w
    return h0


def cave_info(c, ground):
    d, _ = _room_frame(c)
    return {"id": c["id"], "pos": [round(c["mouth"][0], 2), round(c["mouth"][1], 2)], "yaw": round(yaw_of(d), 3),
            "ground_y": round(ground, 2), "hw": c["hw"], "length": c["length"], "dir": [float(d[0]), float(d[1])]}


# ------------------------------------------------------------------------------------------------------------ brooks, ponds

def carve_brook(g, H, pts, hw=1.5, depth=0.4):
    """Narrow channel along `pts` whose water surface follows the (hardly smoothed) ground, never rising: it falls over risers.
    Returns (H, water depth, surface y per point)."""
    ha = g.at(H, pts[:, 0], pts[:, 1])
    S = np.minimum.accumulate(smooth1d(ha, 1.0) - 0.35)
    d, att = stamp_nearest(g.n, g.n, g.res, pts, hw + 6.0, {"S": S})
    inner = d <= hw + 6.0
    bed = att["S"] - depth * (1 - np.clip(d / hw, 0, 1) ** 2)
    w = np.where(inner, 1 - smoothstep((d - hw) / 6.0), 0.0)
    Hn = np.minimum(H, H * (1 - w) + bed * w)
    dep = np.where(d < hw + 0.2, np.clip(att["S"] - Hn, 0, None), 0.0)
    return Hn, dep, S


def find_falls(g, H, sl, M, avoid, rng, want=4, spacing=170.0):
    """Risers (slope >= 48 deg) with a 5-16 m drop along the fall line, away from roads and sites: [(lip, fall dir unit)]."""
    gz, gx = np.gradient(H, g.res)
    step = 3
    ii, jj = np.meshgrid(np.arange(step, g.n - step, step), np.arange(step, g.n - step, step))
    x, z = (ii.ravel() + 0.5) * g.res, (jj.ravel() + 0.5) * g.res
    sel = (sl[jj.ravel(), ii.ravel()] >= 48) & (M[jj.ravel(), ii.ravel()] > 0.9)
    x, z = x[sel], z[sel]
    gx_, gz_ = gx[(z / g.res).astype(int), (x / g.res).astype(int)], gz[(z / g.res).astype(int), (x / g.res).astype(int)]
    nrm = np.maximum(np.hypot(gx_, gz_), 1e-9)
    dx, dz = -gx_ / nrm, -gz_ / nrm
    drop = g.at(H, x - dx * 14, z - dz * 14) - g.at(H, x + dx * 14, z + dz * 14)
    ok = (drop >= 5.0) & (drop <= 16.0) & (g.at(H, x - dx * 45, z - dz * 45) - g.at(H, x + dx * 45, z + dz * 45) <= 26.0)
    for ax, az, r in avoid:
        ok &= np.hypot(x - ax, z - az) > r
    idx = np.flatnonzero(ok)
    out = []
    for i in rng.permutation(idx):
        if all(math.hypot(x[i] - o[0][0], z[i] - o[0][1]) > spacing for o in out):
            out.append(((float(x[i]), float(z[i])), (float(dx[i]), float(dz[i]))))
        if len(out) >= want:
            break
    return out


def pick_ponds(g, H, M, water, sl, rng, want=4, spacing=190.0):
    """Valley spots (local lows, flat, clear of roads and sites): [(x, z, radius)]."""
    low = H - blur(H, 55.0 / g.res)
    xs = np.arange(80.0, 1456.0, 16.0) + 8.0
    X, Z = np.meshgrid(xs, xs)
    ix, iz = (X / g.res).astype(int), (Z / g.res).astype(int)
    score = low[iz, ix]
    ok = (M[iz, ix] > 0.97) & (sl[iz, ix] < 7) & (water[iz, ix] < 0.02) & (np.hypot(X - 768, Z - 768) < 520)
    out = []
    for i in np.argsort(np.where(ok, score, 1e9).ravel()):
        if not ok.ravel()[i]:
            break
        x, z = float(X.ravel()[i]), float(Z.ravel()[i])
        if all(math.hypot(x - o[0], z - o[1]) > spacing for o in out):
            out.append((x, z, float(rng.uniform(9.0, 14.0))))
        if len(out) >= want:
            break
    return out


def carve_pond(g, H, x, z, r, depth=1.1):
    """Round pond: level = the lowest ground on its rim - 0.1 (so the bank closes everywhere). Returns (H, depth field, level)."""
    sl = window(g, x, z, r + 14.0)
    X, Z = g.X[sl], g.Z[sl]
    ang = np.arctan2(Z - z, X - x)
    rr = r * (1 + 0.18 * np.sin(3 * ang + x) + 0.08 * np.sin(5 * ang + z))
    d = np.hypot(X - x, Z - z)
    ring = np.linspace(0, 2 * math.pi, 24, endpoint=False)
    level = float(min(g.at(H, x + 1.15 * r * math.cos(a), z + 1.15 * r * math.sin(a)) for a in ring)) - 0.1
    bowl = level - depth * np.clip(1 - (d / rr) ** 2, 0, 1) ** 0.7
    wsh = 1 - smoothstep((d - rr) / 9.0)
    Hs = H[sl]
    new = np.where(d < rr, bowl, Hs * (1 - wsh) + np.maximum(Hs, level + 0.3) * wsh)
    dep = np.where(d < rr + 0.8, np.clip(level - new, 0, None), 0.0)
    H[sl] = new
    full = np.zeros_like(H)
    full[sl] = dep
    return H, full, level


# ------------------------------------------------------------------------------------------------------------------ swamp

def swamp_e(X, Z):
    """Elliptical radius (1 = the swamp outline)."""
    sw = SWAMP
    c, s = math.cos(sw["yaw"]), math.sin(sw["yaw"])
    dx, dz = X - sw["center"][0], Z - sw["center"][1]
    return np.hypot((dx * c + dz * s) / sw["a"], (-dx * s + dz * c) / sw["b"])


def carve_swamp(g, H):
    """Low flat ground with hummocks: the water level sits 0.55 m above the lowest ground, so patches are <= 0.55 m deep.
    Returns (H, level); the water raster comes from `swamp_water` after the last stamp."""
    e = swamp_e(g.X, g.Z)
    inside = e <= 0.95
    level = float(np.percentile(H[inside], 40)) - 0.1
    micro = fbm(g.X, g.Z, 15, 3, SEED + 400)
    ground = level + 0.55 * np.clip(micro * 1.6, -1.0, 1.0)
    w = 1 - smoothstep((e - 0.9) / 0.55)
    return H * (1 - w) + ground * w, level


def swamp_water(g, H, level):
    e = swamp_e(g.X, g.Z)
    return np.where(e <= 0.95, np.clip(level - H, 0, 0.6), 0.0)


def swamp_polygon():
    sw = SWAMP
    c, s = math.cos(sw["yaw"]), math.sin(sw["yaw"])
    out = []
    for a in np.linspace(0, 2 * math.pi, 41)[:-1]:
        lx, lz = sw["a"] * math.cos(a), sw["b"] * math.sin(a)
        out.append([round(sw["center"][0] + lx * c - lz * s, 1), round(sw["center"][1] + lx * s + lz * c, 1)])
    return out
