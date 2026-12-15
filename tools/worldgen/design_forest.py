"""forest_isle world generator (D-53..D-62): the giant-forest starting island, 1536 x 1536 m.

    python tools/worldgen/design_forest.py [--out DIR] [--res M] [--check-only]

Input (read-only): `tools/worldgen/forest_layout.json`, `docs/art_review/forest/forest_kit.json`, optional per-site part
files `tools/worldgen/parts/forest_isle/*.json` (`{"site", "objects", "surfaces", "flatten": {"radius", "blend"}}`, see
forest_decks.py). Output: the files of shared/world/README.md (height/water/slope/splat/grass rasters, objects.json,
features.json, water.json, meta.json) plus `decks.json` (PROTOCOL 3.1). Deterministic. haelion's build.py is not touched.

Splat channels (same order as haelion, reinterpreted): 0 moss / low grass, 1 leaf litter (dominant), 2 rock, 3 dirt road,
4 wet sand / gravel at water, 5 root soil around trunks. `grass.r8` is the undergrowth density (undergrowth is not an object).
"""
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
import forest_decks as fd  # noqa: E402
import forest_relief as fr  # noqa: E402
from util import (bilinear, blur, catmull_rom, dist_to_polyline, fbm, resample, smooth1d, smoothstep,  # noqa: E402
                  stamp_nearest, stamp_blend)

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).parent
SIZE = 1536.0
CENTRE = (768.0, 768.0)
FLOOR = 65.0  # mean forest floor height above the sea (cliff wall 60-70 m)
SEED = 7120450
VERSION = "0.3.0"
ROAD_STEP = 2.0
LANTERN_EVERY = 27.0
MAX_ROAD_GRADE = math.tan(math.radians(10.5))
PAD_BLEND = 24.0
TRAIL_GRADE = math.tan(math.radians(13.5))
# Extra network: loops between the outposts (roads, 4 m) and trails (2.5 m) to every camp. `fork` = which end branches
# off another road (a signpost stands there); a loop's other end joins a road too.
EXTRA_ROADS = [
    {"id": "ravine_rootway", "fork": "both", "ctrl": [[1190, 640], [1205, 710], [1212, 790], [1255, 885], [1200, 940], [1100, 915],
                                                      [1000, 925], [900, 960], [838, 1000]]},
    {"id": "rootway_deepwood", "fork": "start", "ctrl": [[800, 1090], [740, 1130], [640, 1150], [530, 1130], [450, 1060],
                                                         [415, 960], [410, 860], [420, 760], [420, 690], [405, 630], [405, 520],
                                                         [400, 430]]},
    {"id": "trail_goblin_hollow", "type": "trail", "fork": "start", "width": 2.5, "ctrl": [[600, 1148], [582, 1164], [565, 1175], [565, 1189]]},
    {"id": "trail_cave_crystal_1", "type": "trail", "fork": "start", "width": 2.5, "ctrl": [[655, 580], [676, 520], [690, 470], [702, 423]]},
    {"id": "trail_cave_crystal_2", "type": "trail", "fork": "start", "width": 2.5, "ctrl": [[1100, 915], [1140, 936], [1178, 946], [1199, 952], [1202, 976]]},
    {"id": "trail_swamp", "type": "trail", "fork": "start", "width": 2.5, "ctrl": [[410, 860], [360, 846], [312, 838]]},
    {"id": "trail_bone_mound", "type": "trail", "fork": "start", "width": 2.5, "ctrl": [[800, 1090], [900, 1150], [985, 1190]]},
    {"id": "trail_goblin_logworks", "type": "trail", "fork": "start", "width": 2.5, "ctrl": [[748, 1225], [722, 1270], [700, 1290]]},
    {"id": "trail_raider_ford", "type": "trail", "fork": "start", "width": 2.5, "ctrl": [[1190, 640], [1170, 560], [1130, 490], [1120, 450]]},
    {"id": "trail_cutthroat_ledge", "type": "trail", "fork": "start", "width": 2.5, "ctrl": [[1212, 770], [1250, 768], [1290, 770]]},
    {"id": "trail_bandit_treecamp", "type": "trail", "fork": "start", "width": 2.5, "ctrl": [[1120, 450], [1060, 390], [1021, 351]]},
    {"id": "trail_cultist_treecamp", "type": "trail", "fork": "start", "width": 2.5, "ctrl": [[400, 430], [430, 350], [474, 297]]},
    {"id": "trail_brute_stumps", "type": "trail", "fork": "start", "width": 2.5, "ctrl": [[514, 252], [560, 230], [620, 200]]},
    {"id": "trail_cultist_grove", "type": "trail", "fork": "start", "width": 2.5, "ctrl": [[407, 650], [370, 650], [330, 650]]},
]
ROOT_ORDER = ["forest_root_d", "forest_root_b", "forest_root_a", "forest_root_c"]  # gentlest first


# ----------------------------------------------------------------------------------------------------------------- plan

def _site(i, pos, pad, clear, kind, blend=PAD_BLEND, **kw):
    return {"id": i, "pos": [float(pos[0]), float(pos[1])], "pad": pad, "clear": clear, "kind": kind, "blend": blend, **kw}


def make_plan(lay):
    cap = lay["capital"]
    sites = [_site("capital", cap["center"], 60.0, cap["safe_radius_m"], "capital", 40.0)]
    for o in lay["outposts"]:
        sites.append(_site(o["id"], o["pos"], 24.0, 36.0, "outpost", safe=o["safe_radius_m"], zone=o["zone"]))
    for c in lay["camps"]:
        sites.append(_site(c["id"], c["pos"], c.get("pad_m", round(c["radius_m"] * 0.8, 1)), c["radius_m"] + 10, "camp",
                           zone=c["zone"], deck=c.get("deck_height_m"), room=c.get("room")))
    b = lay["boss_site"]
    sites.append(_site(b["id"], b["pos"], round(b["radius_m"] * 0.8, 1), b["radius_m"] + 12, "boss", zone=b["zone"]))
    sites.append(_site("crypt_entrance", lay["crypt_entrance"]["pos"], 12.0, 22.0, "poi", zone=lay["crypt_entrance"]["zone"]))
    for lk in lay["lookouts"]:
        sites.append(_site(lk["id"], lk["pos"], 0.0, 0.0, "lookout"))
    for lid, pos in fr.LOOKOUTS:  # D-64: open summits and crests, flat top 8 m
        sites.append(_site(lid, pos, 8.0, 16.0, "lookout", 16.0))
    for cv in fr.CAVES:
        sites.append(_site(cv["id"], cv["mouth"], 7.0, 36.0, "cave"))
    widths = {"capital_rootway": 5.0, "capital_ravine": 5.0, "capital_deepwood": 5.0}
    cc = [float(v) for v in cap["center"]]
    pos = {o["id"]: o["pos"] for o in lay["outposts"]}
    roads = []
    for r in lay["roads"]:
        pts = [list(map(float, q)) for q in r["pts"]]
        if r["id"] == "capital_ravine":  # the capital roads fan out from the spawn on the pad (the centre is the trunk)
            pts.insert(0, [float(v) for v in cap["player_spawn"]])
        elif r["id"] == "capital_deepwood":
            # the capital's front wall and satellite trunks close the pad's west side: out south, round to the west, then north
            pts[:1] = [[float(v) for v in cap["player_spawn"]], [826.0, 722.0], [790.0, 724.0], [768.0, 696.0], [762.0, 660.0],
                       [748.0, 632.0]]
        if r["id"] == "rootway_south":
            pts[0] = [float(v) for v in pos["outpost_rootway"]]
        if r["id"] == "capital_ravine":
            pts[-1] = [float(v) for v in pos["outpost_ravine"]]
        elif r["id"] == "capital_rootway":
            pts[-1] = [float(v) for v in pos["outpost_rootway"]]
        elif r["id"] == "capital_deepwood":  # along the hill-2 ramp (3.52 rad): off that line the hill's terrace risers (5-7 m) wall the outpost off
            pts[-1:] = [[470.0, 457.0], [440.0, 444.0], [416.0, 436.0], [float(v) for v in pos["outpost_deepwood"]]]
        if r["id"] in ("deepwood_boss", "deepwood_crypt"):
            pts[0] = [float(v) for v in pos["outpost_deepwood"]]
            roads.append({"id": r["id"], "ctrl": pts, "width": 2.5, "type": "trail", "grade": TRAIL_GRADE, "fork": "start"})
            continue
        roads.append({"id": r["id"], "ctrl": pts, "width": widths.get(r["id"], 4.0), "type": "road", "grade": MAX_ROAD_GRADE})
    roads += [dict(r, ctrl=[list(map(float, q)) for q in r["ctrl"]], width=r.get("width", 4.0), type=r.get("type", "road"),
                   grade=TRAIL_GRADE if r.get("type") == "trail" else MAX_ROAD_GRADE) for r in EXTRA_ROADS]
    rav = [lay["ravines"][0], [[375, 590], [430, 560], [500, 520], [560, 500], [640, 470], [700, 450]]]  # 2nd one longer
    return {"sites": sites, "roads": roads, "ravines": rav, "hills": lay["hills"], "lake": lay["lake"],
            "wildlife": lay["wildlife"], "zones": lay["zones"], "capital": cap, "outposts": lay["outposts"]}


class Rim:
    """Irregular coast radius R(theta) ~ 690 m with 2 bays and 2 headlands (40-90 m), the cliff-wall width W(theta)
    (16-40 m), a cliff-top height variation `lift(theta)` (+-6 m) and two offshore sea stacks."""

    def __init__(self, seed):
        rng = np.random.default_rng(seed)
        self.ph = rng.uniform(0, 2 * math.pi, 9)
        ang = rng.uniform(-math.pi, math.pi, 4)
        self.feat = [(float(ang[i]), float(rng.uniform(0.13, 0.24)), float(rng.uniform(40, 90) if i % 2 else -rng.uniform(40, 90)))
                     for i in range(4)]  # (angle, half width rad, radial offset m): alternating headland / bay

    def R(self, th):
        p = self.ph
        r = 690.0 + 6 * np.sin(2 * th + p[0]) + 4 * np.sin(3 * th + p[1]) + 3 * np.sin(5 * th + p[2]) + 2 * np.sin(8 * th + p[3])
        for a, w, d in self.feat:
            r = r + d * np.exp(-(((th - a + math.pi) % (2 * math.pi) - math.pi) / w) ** 2)
        return r

    def W(self, th):
        return 28.0 + 7 * np.sin(3 * th + self.ph[4]) + 5 * np.sin(7 * th + self.ph[5]) + 3 * np.sin(11 * th + self.ph[6])

    def lift(self, th):
        return 4.0 * np.sin(2 * th + self.ph[7]) + 2.5 * np.sin(5 * th + self.ph[8])

    def stacks(self):
        """Offshore stack positions (x, z, radius): beside the two headlands (positive offsets)."""
        out = []
        for a, w, d in [f for f in self.feat if f[2] > 0][:2]:
            th = a + 0.6 * w
            r = float(self.R(th)) + 34.0
            out.append((768 + r * math.cos(th), 768 + r * math.sin(th), 11.0))
        return out


def pick_rim(sites):
    for k in range(40000):
        rim = Rim(SEED + k)
        ok = True
        for s in sites:
            dx, dz = s["pos"][0] - CENTRE[0], s["pos"][1] - CENTRE[1]
            th = math.atan2(dz, dx)
            ok &= math.hypot(dx, dz) + max(s["pad"], 6.0) + 14.0 <= float(rim.R(th)) - float(rim.W(th))
            if not ok:
                break
        if ok and float(rim.R(np.linspace(-math.pi, math.pi, 720)).min()) > 590:
            return rim
    raise RuntimeError("no rim fits the sites")


# --------------------------------------------------------------------------------------------------------------- helpers

class Grid:
    def __init__(self, res):
        self.res = res
        self.n = int(round(SIZE / res))
        c = (np.arange(self.n) + 0.5) * res
        self.X, self.Z = np.meshgrid(c, c)

    def at(self, a, x, z):
        return bilinear(a, self.res, x, z)

    def nearest(self, a, x, z):
        i = np.clip((np.asarray(x) / self.res).astype(int), 0, self.n - 1)
        j = np.clip((np.asarray(z) / self.res).astype(int), 0, self.n - 1)
        return a[j, i]


def smin(a, b, k):
    return -k * np.log(np.exp(-a / k) + np.exp(-b / k))


def window(g, cx, cz, r):
    i0, i1 = max(int((cx - r) / g.res), 0), min(int((cx + r) / g.res) + 2, g.n)
    j0, j1 = max(int((cz - r) / g.res), 0), min(int((cz + r) / g.res) + 2, g.n)
    return (slice(j0, j1), slice(i0, i1))


def axis_points(ctrl, step=ROAD_STEP):
    pts, s = resample(catmull_rom(np.asarray(ctrl, float)), step)
    return pts, s


def seg_intersections(pts, axis):
    """Points where polyline `pts` crosses polyline `axis`: [(x, z, index in pts)]."""
    out = []
    for i in range(len(pts) - 1):
        p, q = pts[i], pts[i + 1]
        for a, b in zip(axis[:-1], axis[1:]):
            d1, d2 = q - p, b - a
            den = d1[0] * d2[1] - d1[1] * d2[0]
            if abs(den) < 1e-9:
                continue
            t = ((a[0] - p[0]) * d2[1] - (a[1] - p[1]) * d2[0]) / den
            u = ((a[0] - p[0]) * d1[1] - (a[1] - p[1]) * d1[0]) / den
            if 0 <= t < 1 and 0 <= u < 1:
                out.append((p[0] + t * d1[0], p[1] + t * d1[1], i))
    return out


# -------------------------------------------------------------------------------------------------------------- terrain

def hill_add(g, h, seed, idx):
    """Hill with cliff bands (3 terraces, risers about 65 deg) and two ramp sectors without risers."""
    cx, cz = h["pos"]
    d = np.hypot(g.X - cx, g.Z - cz) / (1 + 0.16 * fbm(g.X, g.Z, 95, 2, seed + 11 + idx))
    u = np.clip(d / h["radius_m"], 0, 1)
    base = (1 - u ** 2) ** 2
    k = 3.0
    q = base * k
    stepped = (np.floor(q) + smoothstep((q - np.floor(q) - 0.45) / 0.12)) / k
    ang = np.arctan2(g.Z - cz, g.X - cx)
    mask = np.zeros_like(ang)
    for a in h["ramps"]:
        da = np.abs((ang - a + math.pi) % (2 * math.pi) - math.pi)
        mask = np.maximum(mask, 1 - smoothstep((da - 0.42) / 0.2))
    return h["height_m"] * (stepped * (1 - mask) + base * mask)


def ravine_cut(g, H, rv, seed, idx):
    """Carve a ravine along `rv['axis']`; returns (H, depth field, stream water depth, info)."""
    pts, s = rv["axis"], rv["s"]
    L = s[-1]
    Fa = smooth1d(g.at(H, pts[:, 0], pts[:, 1]), 15)
    tap = smoothstep(s / 75.0) * smoothstep((L - s) / 75.0)
    bell = np.sin(math.pi * s / L) ** 2
    B = np.minimum.accumulate(smooth1d(Fa, 12)) - (20.0 + 5.0 * bell) * tap  # deeper in the middle
    rad = 45.0
    d, att = stamp_nearest(g.n, g.n, g.res, pts, rad, {"B": B, "tap": tap, "s": s, "bell": bell})
    kk = 1.65 - 0.08 * att["bell"] + 0.15 * fbm(g.X, g.Z, 70, 2, seed + 21 + idx)  # wider in the middle
    w0 = kk * np.maximum(d - 2.5, 0.0)
    u = w0 / 3.4
    fl = np.floor(u)
    wall = 3.4 * 0.88 * (fl + smoothstep((u - fl - 0.5) / 0.2)) + 0.12 * w0  # rock wall: ledges and ~80 deg risers
    floor = att["B"] + wall
    floor = np.where(d <= rad, floor, 1e9)
    Hn = smin(H, floor, 1.4)
    depth = np.clip(H - Hn, 0, None)
    water = np.zeros_like(H)
    if rv.get("stream"):
        wet = 0.55 * (1 - smoothstep((d - 1.6) / 1.3)) * smoothstep((att["tap"] - 0.3) / 0.2) * (d <= rad)
        water = wet
    return Hn, depth, water, {"B": B, "tap": tap}


def carve_stream(g, H, pts, lake_level, mode, gullies=(), depth_max=0.6, hw=3.0):
    """Channel along `pts` (flow direction = point order); `gullies` = [(f0, f1, depth_m)] stretches (fractions of the
    length) cut into a small gully with ~55 deg banks. Returns (H, water depth, surface y per point, gully depth)."""
    hax = smooth1d(g.at(H, pts[:, 0], pts[:, 1]), 20) - 0.4
    S = np.minimum.accumulate(hax)
    S = np.maximum(S, lake_level + 0.2) if mode == "inflow" else np.minimum(S, lake_level - 0.1)
    f = np.arange(len(pts)) / (len(pts) - 1)
    gd = np.zeros(len(pts))
    for f0, f1, dep in gullies:
        gd = np.maximum(gd, dep * smoothstep((f - f0) / 0.05) * smoothstep((f1 - f) / 0.05))
    S = np.minimum.accumulate(S - gd)
    if mode == "inflow":
        S = np.maximum(S, lake_level + 0.2)
    rad = hw + 9.0
    d, att = stamp_nearest(g.n, g.n, g.res, pts, rad, {"S": S, "gd": gd})
    bed = np.where(d < hw, att["S"] - depth_max * (1 - (d / hw) ** 2), att["S"])
    w = np.where(d <= rad, 1 - smoothstep((d - hw) / 5.0), 0.0)
    Hn = H * (1 - w) + bed * w
    wg = smoothstep(att["gd"] / 1.5)
    floor = att["S"] - depth_max + 1.4 * np.maximum(d - hw * 0.7, 0.0)
    Hn = np.where(d <= rad, np.minimum(Hn, floor + (1 - wg) * 60.0), Hn)
    depth = np.where(d < hw + 0.2, np.clip(att["S"] - Hn, 0, None), 0.0)
    gdepth = np.where(wg > 0.3, np.clip(H - Hn, 0, None), 0.0)
    return Hn, depth, S, gdepth


def apply_pad(g, H, cx, cz, r, blend, r_mean=None):
    """Flatten a disc of radius r to the mean height of the disc of radius `r_mean` (default r), blended over `blend`."""
    sl = window(g, cx, cz, r + blend)
    d = np.hypot(g.X[sl] - cx, g.Z[sl] - cz)
    m = d <= (r_mean or r)
    h = float(H[sl][m].mean()) if m.any() else float(g.at(H, cx, cz))
    w = 1 - smoothstep((d - r) / blend)
    H[sl] = H[sl] * (1 - w) + h * w
    return h


def choose_cross(g, H, ax, k0, reach, off=22.0):
    """Crossing point of a ravine axis near sample k0 (within +-reach samples): the one whose two rims are the closest in
    height. Returns (axis sample index, unit normal)."""
    a = ax["axis"]
    best = None
    for k in range(max(k0 - reach, 38), min(k0 + reach, len(a) - 38) + 1):
        t = a[k + 2] - a[k - 2]
        t = t / np.hypot(*t)
        n = np.array([-t[1], t[0]])
        sc = abs(float(g.at(H, *(a[k] + n * off))) - float(g.at(H, *(a[k] - n * off)))) + 0.04 * abs(k - k0)
        if best is None or sc < best[0]:
            best = (sc, k, n)
    return best[1], (float(best[2][0]), float(best[2][1]))


def build_roads(g, H, plan, rav_axes, rav_depth, kit, seed):
    """Roads: ravine crossings are straightened and spanned by a root deck; the rest is carved with a grade limit."""
    roads, crossings = [], []
    road_edge = np.full(H.shape, 1e3)
    reach = {k: fd.strip_reach(kit[k]) for k in ROOT_ORDER}
    for ri, rd in enumerate(plan["roads"]):
        ctrl = np.asarray(rd["ctrl"], float)
        for ax in rav_axes:
            pts0, _ = axis_points(ctrl)
            hits = seg_intersections(pts0, ax["axis"])
            if not hits:
                continue
            px, pz, i = hits[0]
            tx, tz = pts0[min(i + 1, len(pts0) - 1)] - pts0[i]
            k0 = int(np.argmin(np.hypot(ax["axis"][:, 0] - px, ax["axis"][:, 1] - pz)))
            k, (nx, nz) = choose_cross(g, H, ax, k0, 40)
            if nx * tx + nz * tz < 0:
                nx, nz = -nx, -nz
            px, pz = ax["axis"][k]
            prog = [int(np.argmin(np.hypot(pts0[:, 0] - c[0], pts0[:, 1] - c[1]))) for c in ctrl]
            far = [math.hypot(c[0] - px, c[1] - pz) > 60.0 for c in ctrl]
            before = [c for c, q, f in zip(ctrl, prog, far) if q < i and f]
            after = [c for c, q, f in zip(ctrl, prog, far) if q >= i and f]
            ctrl = np.asarray(before + [[px - nx * 38, pz - nz * 38], [px, pz], [px + nx * 38, pz + nz * 38]] + after, float)
        pts, s = axis_points(ctrl)
        L = s[-1]
        # meander, damped at the ends and near ravine crossings
        damp = smoothstep(s / 60.0) * smoothstep((L - s) / 60.0)
        for ax in rav_axes:
            dd = dist_to_polyline(pts[:, 0], pts[:, 1], ax["axis"])
            damp = damp * smoothstep((dd - 28.0) / 25.0)
        tang = np.gradient(pts, axis=0)
        tang /= np.maximum(np.hypot(tang[:, 0], tang[:, 1]), 1e-9)[:, None]
        off = 24.0 * fbm(s, np.full_like(s, ri * 17.0), 75, 2, seed + 51) * damp  # D-64: roads wind between the hills
        pts = pts + np.stack([-tang[:, 1], tang[:, 0]], axis=1) * off[:, None]
        pts, s = resample(pts, ROAD_STEP)
        L = s[-1]
        ground = g.at(H, pts[:, 0], pts[:, 1])
        # ravine spans: where the ground is deep below the local floor level
        deep = (smooth1d(g.nearest(rav_depth, pts[:, 0], pts[:, 1]), 1.0) > 1.2)
        spans, pins = [], {}
        i = 0
        while i < len(pts):
            if not deep[i]:
                i += 1
                continue
            j = i
            while j + 1 < len(pts) and deep[j + 1]:
                j += 1
            a_i, b_i = max(i - 1, 0), min(j + 1, len(pts) - 1)
            need = 0.5 * (s[b_i] - s[a_i]) + 4.5
            key = next((k for k in ROOT_ORDER if (reach[k][1] - reach[k][0]) / 2 >= need), ROOT_ORDER[-1])
            item = kit[key]
            lo, hi = reach[key]
            mid = 0.5 * (pts[a_i] + pts[b_i])
            u = pts[b_i] - pts[a_i]
            u /= np.hypot(*u)
            yaw = math.atan2(-u[1], u[0])
            cxm = 0.5 * (lo + hi)
            pos = (mid[0] - cxm * math.cos(yaw), mid[1] + cxm * math.sin(yaw))
            foot = [(pos[0] + lx * math.cos(yaw), pos[1] - lx * math.sin(yaw)) for lx in (lo, hi)]
            st = item["strip"]
            lyA, lyB = float(st[np.argmin(st[:, 0]), 1]), float(st[np.argmax(st[:, 0]), 1])
            gA, gB = (float(g.at(H, f[0], f[1])) for f in foot)
            y_obj = ((gA - lyA) + (gB - lyB)) / 2 + 0.1
            ia = int(np.argmin(np.hypot(pts[:, 0] - foot[0][0], pts[:, 1] - foot[0][1])))
            ib = int(np.argmin(np.hypot(pts[:, 0] - foot[1][0], pts[:, 1] - foot[1][1])))
            pins[ia], pins[ib] = y_obj + lyA - 0.1, y_obj + lyB - 0.1
            spans.append([ia, ib])
            crossings.append({"kind": "root", "item": key, "pos": pos, "yaw": yaw, "y_obj": y_obj, "road": rd["id"],
                              "feet": foot, "span_m": float(s[b_i] - s[a_i]),
                              "stamps": [((foot[0][0], foot[0][1], 4.5, 9.0), y_obj + lyA - 0.1),
                                         ((foot[1][0], foot[1][1], 4.5, 9.0), y_obj + lyB - 0.1)]})
            i = j + 1
        ends = [i for i in (0, len(pts) - 1) for st in plan["sites"]
                if st["kind"] != "capital" and st["pad"] > 0 and math.dist(pts[i], st["pos"]) < 1.5]
        for i in ends:  # a road that ends at a site meets its pad exactly (it cuts into the hillside instead of ending on a bank)
            pins[i] = next(st["ground"] for st in plan["sites"] if st["pad"] > 0 and math.dist(pts[i], st["pos"]) < 1.5)
        h = smooth1d(ground, 5.0)
        # span interiors are decks: straight between the pinned feet
        for ia, ib in spans:
            h[ia:ib + 1] = np.linspace(pins[ia], pins[ib], ib - ia + 1)
        for idx, val in pins.items():
            w = 1 - smoothstep(np.abs(np.arange(len(h)) - idx) * ROAD_STEP / 26.0)
            h = h + (val - h[idx]) * w
        fixed = np.zeros(len(h), bool)
        for ia, ib in spans:
            fixed[ia:ib + 1] = True
        fixed[ends] = True
        gstep = rd["grade"] * ROAD_STEP
        for _ in range(10):
            for i in range(1, len(h)):
                if not fixed[i]:
                    h[i] = min(max(h[i], h[i - 1] - gstep), h[i - 1] + gstep)
            for i in range(len(h) - 2, -1, -1):
                if not fixed[i]:
                    h[i] = min(max(h[i], h[i + 1] - gstep), h[i + 1] + gstep)
        inspan = np.zeros(len(pts), bool)
        for ia, ib in spans:
            inspan[ia + 1:ib] = True
        hw = rd["width"] / 2
        ok = ~inspan
        infl, hroad, _, best = stamp_blend(g.n, g.n, g.res, pts[ok], hw, 7.0, h[ok], np.zeros(ok.sum()))
        H[:] = H * (1 - infl) + np.where(infl > 0, hroad, H) * infl
        road_edge = np.minimum(road_edge, best - hw)
        roads.append({"id": rd["id"], "type": rd["type"], "width": rd["width"], "max_grade": round(rd["grade"], 3),
                      "fork": rd.get("fork"),
                      "step_m": ROAD_STEP, "pts": pts, "y": h, "spans": spans, "inspan": inspan})
    return roads, crossings, road_edge


# ----------------------------------------------------------------------------------------------------------- generation

def generate(lay, kit, out, res, parts):
    t0 = time.time()
    tm = {}
    plan = make_plan(lay)
    rim = pick_rim(plan["sites"])
    seed = SEED
    g = Grid(res)
    X, Z, n = g.X, g.Z, g.n
    dx, dz = X - CENTRE[0], Z - CENTRE[1]
    r = np.hypot(dx, dz)
    th = np.arctan2(dz, dx)
    Rth, Wth = rim.R(th), rim.W(th)
    sites = {s["id"]: s for s in plan["sites"]}
    flat = {p["site"]: p["flatten"] for p in parts if "flatten" in p}

    H = FLOOR + 5.5 * fbm(X, Z, 190, 3, seed + 1) + 1.2 * fbm(X, Z, 48, 2, seed + 2)
    hill_ramps = [[3.72, 1.91], [0.65, 3.52]]  # radians from each hill centre: towards the lookout / camp, the road in / out
    for i, h in enumerate(plan["hills"]):
        h["ramps"] = hill_ramps[i]
        H = H + hill_add(g, h, seed, i)
    rim_fade = smoothstep((Rth - r - Wth - 5.0) / 90.0)  # relief fades out before the cliff top: the coast stays as it was
    dH, relief_info, prot = fr.relief(g, plan, rim_fade)
    H = H + dH
    base_before_ravines = H.copy()

    rav_axes = []
    for i, ctrl in enumerate(plan["ravines"]):
        pts, s = axis_points(ctrl, 2.0)
        rav_axes.append({"axis": pts, "s": s, "stream": i == 0})
    rav_depth = np.zeros_like(H)
    stream_b = None
    for i, rv in enumerate(rav_axes):
        H, dep, wet, info = ravine_cut(g, H, rv, seed, i)
        rav_depth = np.maximum(rav_depth, dep)
        rv["info"] = info
        if rv["stream"]:
            stream_b = wet
    tm["ravines"] = round(time.time() - t0, 1)

    # lake level, then the streams (carved first so the lake bowl overrides their inner ends)
    lk = plan["lake"]
    lc = np.array(lk["center"], float)
    L_lvl = float(g.at(H, lc[0], lc[1])) - 0.7
    streams = []
    ptsA, _ = axis_points([[lc[0] - 90, lc[1] + 15], [380, 960], [290, 1000], [200, 1050], [100, 1100], [20, 1140]])
    rr = np.hypot(ptsA[:, 0] - CENTRE[0], ptsA[:, 1] - CENTRE[1])
    thA = np.arctan2(ptsA[:, 1] - CENTRE[1], ptsA[:, 0] - CENTRE[0])
    cut = int(np.argmax(rr > rim.R(thA) - rim.W(thA) - 8)) or len(ptsA)
    ptsA = ptsA[:cut]
    ptsC, _ = axis_points([[930, 800], [880, 825], [835, 850], [760, 858], [690, 872], [lc[0] + 30, lc[1] - 5]])
    water_streams = np.zeros_like(H)
    for sid, pts, mode, gul in (("lake_outflow", ptsA, "outflow", [(0.12, 0.40, 3.5), (0.55, 0.80, 3.0)]),
                                ("lake_inflow", ptsC, "inflow", [(0.05, 0.70, 3.0)])):
        H, wdep, S, gdep = carve_stream(g, H, pts, L_lvl, mode, gul)
        water_streams = np.maximum(water_streams, wdep)
        rav_depth = np.maximum(rav_depth, gdep)
        streams.append({"id": sid, "pts": pts, "S": S})
    cross_axes = rav_axes + [{"axis": st["pts"], "s": np.concatenate([[0], np.cumsum(np.hypot(*np.diff(st["pts"], axis=0).T))])}
                             for st in streams]
    chan = blur((water_streams > 0).astype(float), 3.0 / res) > 0.05
    def lake_rn(x, z):
        a_ = np.arctan2(z - lc[1], x - lc[0])
        return lk["radius_m"] * (1 + 0.28 * fbm(x, z, 110, 3, seed + 31) + 0.10 * np.sin(3 * a_ + 1.3) + 0.07 * np.sin(5 * a_ + 0.4))

    dl = np.hypot(X - lc[0], Z - lc[1])
    ang = np.arctan2(Z - lc[1], X - lc[0])
    Rn = lake_rn(X, Z)
    depth_k = 6.0 * (0.16 + 0.84 * np.clip(0.5 - 0.5 * np.cos(ang), 0, 1))  # east side shallow (wadeable), west deep
    bowl = L_lvl - depth_k * np.clip(1 - (dl / Rn) ** 2, 0, 1) ** 0.7
    isl_c = (lc[0] - 20.0, lc[1] + 25.0)
    di = np.hypot(X - isl_c[0], Z - isl_c[1])
    isl = L_lvl - 2.5 + 4.5 * np.clip(1 - (di / 22.0) ** 2, 0, 1) ** 0.5  # small island: top 2 m above the water
    bowl = np.where(di < 24.0, np.maximum(bowl, isl), bowl)
    wsh = 1 - smoothstep((dl - Rn) / 35.0)
    shore = L_lvl + 0.35 * wsh + (H - L_lvl) * (1 - wsh)
    H = np.where(dl < Rn, bowl, np.where(chan, H, shore))
    lake_depth = np.where(dl < Rn + 1.0, np.clip(L_lvl - H, 0, None), 0.0)
    water = np.maximum(np.maximum(lake_depth, water_streams), stream_b)
    # D-64 water: the Deepwood swamp (its water raster is derived at the end), valley ponds, brooks that fall over risers
    H, sw_level = fr.carve_swamp(g, H)
    slope0 = np.degrees(np.arctan(np.hypot(*np.gradient(H, res)[::-1])))
    rng_w = np.random.default_rng(fr.SEED + 7)
    ponds = []
    for px, pz, pr_ in fr.pick_ponds(g, H, prot, water, slope0, rng_w):
        H, dep, lvl = fr.carve_pond(g, H, px, pz, pr_)
        water = np.maximum(water, dep)
        ponds.append({"id": f"pond_{len(ponds) + 1}", "pos": [round(px, 1), round(pz, 1)], "radius": round(pr_, 1), "level": lvl})
    falls = []
    avoid = [(cv["mouth"][0], cv["mouth"][1], 70.0) for cv in fr.CAVES] + [(p["pos"][0], p["pos"][1], p["radius"] + 30) for p in ponds]
    for (lx, lz), (fx, fz) in fr.find_falls(g, H, slope0, prot, avoid, rng_w):
        pts, _ = axis_points([[lx - 48 * fx, lz - 48 * fz], [lx - 22 * fx, lz - 22 * fz], [lx, lz], [lx + 22 * fx, lz + 22 * fz],
                              [lx + 48 * fx, lz + 48 * fz]])
        H, dep, S = fr.carve_brook(g, H, pts)
        water = np.maximum(water, dep)
        falls.append({"id": f"brook_{len(falls) + 1}", "pts": pts, "S": S, "dir": (fx, fz)})
    tm["water"] = round(time.time() - t0, 1)

    # caves: open cuts into hillsides, carved before the pads and roads (a trail ends at each mouth)
    cave_ground = {cv["id"]: fr.carve_cave(g, H, cv) for cv in fr.CAVES}
    # pads (site parts may widen them)
    pads = []
    for s in plan["sites"]:
        if s["pad"] <= 0:
            continue
        fl = flat.get(s["id"], {})
        pr, bl = fl.get("radius", s["pad"]), fl.get("blend", s["blend"])
        ref, s["pad"], s["blend"] = s["pad"], pr, bl  # a part may widen the pad; the height stays that of the layout pad
        if s["kind"] == "cave" or s.get("room"):  # the room floor is already flat
            h = cave_ground[s["id"] if s["kind"] == "cave" else s["room"]]
        else:
            h = apply_pad(g, H, s["pos"][0], s["pos"][1], pr, bl, ref)
        s["ground"] = h
        pads.append({"id": s["id"], "center": s["pos"], "radius": pr, "height": round(h, 2), "blend": bl})
    for s in plan["sites"]:
        if "ground" not in s:
            s["ground"] = float(g.at(H, *s["pos"]))
    tm["pads"] = round(time.time() - t0, 1)

    roads, crossings, road_edge = build_roads(g, H, plan, cross_axes, rav_depth, kit, seed)
    tm["roads"] = round(time.time() - t0, 1)

    # extra crossings: ravines (roots) and streams (logs), feet flattened into the ground
    extra = extra_crossings(g, H, cross_axes, rav_depth, streams, kit)
    sw = fr.SWAMP
    maj = np.array([math.cos(sw["yaw"]), math.sin(sw["yaw"])])
    mnr = np.array([-maj[1], maj[0]])
    for item, ma, mi in (("forest_log_a", 0.0, -20.0), ("forest_log_c", 8.0, 18.0), ("forest_log_b", -14.0, 2.0)):
        extra.append(log_crossing(g, H, kit, item, np.array(sw["center"]) + maj * ma + mnr * mi, maj, sw_level + 0.3))
    kept = []
    for c in extra:  # a second deck beside an existing one would fight over the same ground: skip it
        if not any(math.dist(f, o) < 20.0 for k in crossings + kept for f in c["feet"] for o in k["feet"]):
            kept.append(c)
    extra = kept
    for c in crossings + extra:  # every deck end that meets the ground sits 0.1 m above it (step limit 0.5 m)
        for f, gy in c["stamps"]:
            sl = window(g, f[0], f[1], f[2] + f[3])
            d = np.hypot(X[sl] - f[0], Z[sl] - f[1])
            w = 1 - smoothstep((d - f[2]) / f[3])
            H[sl] = H[sl] * (1 - w) + gy * w
    crossings += extra

    for cv in fr.CAVES:  # the trails ending at the mouths must not dent the room floors
        fr.carve_cave(g, H, cv, cave_ground[cv["id"]])

    # the capital ground is one constant height within its pad radius (roads and stamps must not dent it)
    cap = sites["capital"]
    sl_ = window(g, cap["pos"][0], cap["pos"][1], cap["pad"] + cap["blend"])
    d_ = np.hypot(X[sl_] - cap["pos"][0], Z[sl_] - cap["pos"][1])
    w_ = 1 - smoothstep((d_ - cap["pad"]) / cap["blend"])
    H[sl_] = H[sl_] * (1 - w_) + cap["ground"] * w_
    for rd in roads:
        inside = np.hypot(rd["pts"][:, 0] - cap["pos"][0], rd["pts"][:, 1] - cap["pos"][1]) < cap["pad"]
        rd["y"] = np.where(inside, cap["ground"], rd["y"])

    # cliff wall: steep irregular face from the sea floor to the forest floor
    s_in = Rth - r
    H = H + rim.lift(th) * (1 - smoothstep((s_in - Wth) / 120.0))  # cliff-top height varies along the coast
    u = np.clip(s_in / Wth, 0, 1)
    face = 0.55 * u + 0.45 * smoothstep(u) + 0.035 * np.sin(6 * math.pi * u + 3 * fbm(X, Z, 60, 1, seed + 41))
    lumps = fbm(X, Z, 15, 3, seed + 42) * 2.2 * np.sin(math.pi * u)
    cliff = -4.0 + (H + 4.0) * np.clip(face, 0, 1) + lumps
    sea = -4.0 - 0.03 * np.clip(-s_in, 0, 300) - 0.5 * (fbm(X, Z, 70, 2, seed + 43) * 0.5 + 0.5)
    H = np.where(s_in >= Wth, H, np.where(s_in >= 0, cliff, sea))
    for sx, sz, sr in rim.stacks():  # sea stacks: terrain spires offshore
        dd = np.hypot(X - sx, Z - sz)
        H = np.maximum(H, -4.0 + 46.0 * np.clip(1 - (dd / sr) ** 2, 0, 1) ** 0.45 + 2.0 * fbm(X, Z, 9, 2, seed + 47) * (dd < sr))
    sea_depth = np.clip(-H, 0, None) * (s_in < 0.5)
    water = np.maximum(water, sea_depth)
    water = np.maximum(water, fr.swamp_water(g, H, sw_level))
    tm["terrain"] = round(time.time() - t0, 1)
    return {"plan": plan, "g": g, "H": H, "water": water, "rim": rim, "R": Rth, "W": Wth, "r": r, "streams": streams,
            "roads": roads, "crossings": crossings, "road_edge": road_edge, "pads": pads, "lake": {
                "center": lk["center"], "radius": lk["radius_m"], "level": L_lvl, "rn_at": lake_rn,
                "island": {"center": [round(isl_c[0], 1), round(isl_c[1], 1)], "radius": 22.0}},
            "rav": rav_axes, "rav_depth": rav_depth, "cross_axes": cross_axes, "sites": sites, "tm": tm, "t0": t0,
            "ponds": ponds, "brooks": falls, "swamp": {"level": sw_level, "poly": fr.swamp_polygon()}, "prot": prot,
            "relief": relief_info, "caves": [fr.cave_info(cv, cave_ground[cv["id"]]) for cv in fr.CAVES]}


def log_crossing(g, H, kit, item, p, n, min_foot=None):
    """A log across the line through `p` with unit normal `n`: low foot on one side, plateau end on the other (both stamped into
    the ground afterwards). `min_foot` lifts the foot ground (swamp hummock above the water)."""
    st = kit[item]["strip"]
    yaw = math.atan2(-n[1], n[0])
    xs = st[:, 0]
    mid_x = float(xs[st[:, 1] > st[:, 1].max() - 0.5].mean())
    pos = (p[0] - mid_x * math.cos(yaw), p[1] + mid_x * math.sin(yaw))
    ia, ib = int(np.argmin(xs)), int(np.argmax(xs))
    low_i = ia if st[ia, 1] < st[ib, 1] else ib
    hi_i = ib if low_i == ia else ia

    def w_(lx, lz):
        return (pos[0] + lx * math.cos(yaw) + lz * math.sin(yaw), pos[1] - lx * math.sin(yaw) + lz * math.cos(yaw))

    foot = w_(st[low_i, 0], st[low_i, 2])
    end = w_(st[hi_i, 0], st[hi_i, 2])
    foot_y = float(g.at(H, foot[0], foot[1]))
    if min_foot is not None:
        foot_y = max(foot_y, min_foot)
    y_obj = foot_y - st[low_i, 1] + 0.1
    return {"kind": "log", "item": item, "pos": pos, "yaw": yaw, "y_obj": y_obj, "road": None, "feet": [foot, end],
            "span_m": 0.0, "stamps": [((foot[0], foot[1], 3.5, 8.0), y_obj + st[low_i, 1] - 0.1),
                                      ((end[0], end[1], 3.5, 10.0), y_obj + st[hi_i, 1] - 0.1)]}


def extra_crossings(g, H, rav_axes, rav_depth, streams, kit):
    """Roots over the ravines (not on a road) and logs over the two land streams. Feet are stamped flat afterwards."""
    out = []
    reach = {k: fd.strip_reach(kit[k]) for k in ROOT_ORDER}
    spots = [(0, 45), (0, 182), (1, 75), (2, 45), (3, 125)]  # axis index, sample index hint (2 m samples)
    for ai, sv in spots:
        ax = rav_axes[ai]
        k, n = choose_cross(g, H, ax, sv, 25)
        p = ax["axis"][k]
        n = np.array(n)
        offs = np.arange(-40, 40.5, 1.0)
        pr = p[None, :] + offs[:, None] * n[None, :]
        dep = g.at(rav_depth, pr[:, 0], pr[:, 1])
        wet = offs[dep > 1.2]
        half = max(abs(wet.min()), abs(wet.max())) if len(wet) else 18.0
        need = half + 4.5
        key = next((c for c in ROOT_ORDER if (reach[c][1] - reach[c][0]) / 2 >= need), ROOT_ORDER[-1])
        lo, hi = reach[key]
        yaw = math.atan2(-n[1], n[0])
        cxm = 0.5 * (lo + hi)
        pos = (p[0] - cxm * math.cos(yaw), p[1] + cxm * math.sin(yaw))
        foot = [(pos[0] + lx * math.cos(yaw), pos[1] - lx * math.sin(yaw)) for lx in (lo, hi)]
        st = kit[key]["strip"]
        lyA, lyB = float(st[np.argmin(st[:, 0]), 1]), float(st[np.argmax(st[:, 0]), 1])
        gA, gB = (float(g.at(H, f[0], f[1])) for f in foot)
        y_obj = ((gA - lyA) + (gB - lyB)) / 2 + 0.1
        out.append({"kind": "root", "item": key, "pos": pos, "yaw": yaw, "y_obj": y_obj, "road": None, "feet": foot,
                    "span_m": 2 * half, "stamps": [((foot[0][0], foot[0][1], 4.5, 9.0), y_obj + lyA - 0.1),
                                                   ((foot[1][0], foot[1][1], 4.5, 9.0), y_obj + lyB - 0.1)]})
    # logs over streams: ramp foot on one bank, plateau over the water, earth mound under the plateau end
    for si, frac, item in ((0, 0.28, "forest_log_b"), (0, 0.68, "forest_log_a"), (1, 0.45, "forest_log_c")):
        st_ = streams[si]["pts"]
        k = int(len(st_) * frac)
        t = st_[min(k + 2, len(st_) - 1)] - st_[max(k - 2, 0)]
        t = t / np.hypot(*t)
        out.append(log_crossing(g, H, kit, item, st_[k], np.array([-t[1], t[0]])))
    return out


def brook_falls(T):
    """`waterfall` + `waterfall_pool` objects where each brook drops over its riser (the model drops about 5.7 m at scale 1),
    and the water.json waterfall records."""
    objs, rec = [], []
    for b in T["brooks"]:
        S, pts = b["S"], b["pts"]
        lip = int(np.argmax(S[:-6] - S[6:]))  # the steepest 12 m of the brook
        base = lip + 6
        if S[lip] - S[base] < 3.0:
            continue
        drop = float(S[lip] - S[base])
        yaw = round(math.atan2(*b["dir"]), 3)
        sc = round(float(np.clip(drop / 5.7, 0.8, 3.0)), 2)
        for name, k in (("waterfall", lip), ("waterfall_pool", base)):
            objs.append({"id": name, "kind": "decor", "pos": [round(float(pts[k][0]), 2), round(float(pts[k][1]), 2)],
                         "y": round(float(S[k]), 2), "yaw": yaw, "scale": sc, "collision": None, "src": "layout"})
        rec.append({"id": f"{b['id']}_fall", "pos": [round(float(pts[lip][0]), 2), round(float(pts[lip][1]), 2)],
                    "surface_y": round(float(S[lip]), 2), "stream": b["id"], "drop_m": round(drop, 1)})
    return objs, rec


# -------------------------------------------------------------------------------------------------------------------- CLI

def build(out, res, parts_dir, kit_path=ROOT / "docs" / "art_review" / "forest" / "forest_kit.json", log=print):
    import forest_build as fb
    import forest_decor as fdc
    lay = json.loads((HERE / "forest_layout.json").read_text(encoding="utf8"))
    kit = fd.load_kit(kit_path)
    parts = fd.load_parts(parts_dir)
    T = generate(lay, kit, out, res, parts)
    log(f"terrain {T['tm']}")
    sl = fb.slope_deg(T["H"], res)
    T["open"] = fb.open_field(T, sl)
    decks_o, surfs, strips, notes = fb.assemble_decks(T, kit, parts)
    kp = fb.Keepout(T, sl, strips)
    rng = np.random.default_rng(SEED + 9)
    lm_objs, lm_pois, fixed = fb.landmarks(T, kit, kp)
    for o in decks_o:
        if o["kind"] == "tree":
            fixed.append({"pos": tuple(o["pos"]), "id": o["id"], "r": o["collision"]["r"]})
    trees = fb.scatter_trees(T, kit, kp, rng, fixed, SEED) + lm_objs
    camp_trees = [o for o in decks_o if o["kind"] == "tree"]
    while True:  # no tree shares its id with its nearest neighbour (drops a free tree when one does)
        allt = trees + camp_trees
        P = np.array([o["pos"] for o in allt])
        D = np.hypot(P[:, None, 0] - P[None, :, 0], P[:, None, 1] - P[None, :, 1])
        np.fill_diagonal(D, 1e9)
        nn = D.argmin(1)
        bad = [i for i in range(len(trees)) if allt[i]["id"] == allt[nn[i]]["id"] and "landmark" not in allt[i]]
        if not bad:
            break
        trees.pop(bad[0])
    all_trees = trees + [o for o in decks_o if o["kind"] == "tree"]
    stats = fb.tree_stats(all_trees)
    log(f"trees {stats}")
    T["landmarks"] = lm_pois
    ta = fb.tree_arrays(all_trees)
    decor, fords = fdc.scatter(T, kp, ta, sl, rng, [o for o in decks_o if o.get("src") == "part"], log)
    T["fords"] = fords
    shrooms = fb.scatter_shrooms(T, kit, kp, ta, rng)
    lamps = fb.lanterns(T, rng)
    falls_o, T["falls"] = brook_falls(T)
    end, prev = T["streams"][0]["pts"][-1], T["streams"][0]["pts"][-3]
    fall = {"id": "waterfall", "kind": "decor", "pos": [fb.r2(end[0]), fb.r2(end[1])], "y": fb.r2(T["streams"][0]["S"][-1]),
            "yaw": fb.r2(math.atan2(end[0] - prev[0], end[1] - prev[1])), "scale": 1.0, "collision": None, "src": "layout"}
    objs = trees + decks_o + decor + shrooms + lamps + fb.signposts(T) + [fall] + falls_o
    objs = [o for o in objs if o.get("src") not in ("layout", "proc") or o["kind"] == "tree"
            or all(math.hypot(o["pos"][0] - c["mouth"][0], o["pos"][1] - c["mouth"][1]) >= 30.0 for c in fr.CAVES)]  # cave parts own 30 m
    T["tree_stats"] = stats
    T["bog"] = 1 - smoothstep((fr.swamp_e(T["g"].X, T["g"].Z) - 0.8) / 0.3)
    T["glades"] = fb.pick_glades(T, kp, ta)
    splat, dens = fb.splat_and_grass(T, sl, ta, SEED)
    cnt = {k: sum(1 for o in decor if o["id"].startswith(k)) for k in ("rock", "boulder", "lake_shore", "cliff", "bush", "fern", "reeds", "crystal")}
    log(f"objects {len(objs)} (trees {len(trees)}, decor {len(decor)} {cnt}, mushrooms {len(shrooms)}, lanterns {len(lamps)})")
    T["tm"]["total"] = round(time.time() - T["t0"], 1)
    meta = fb.write_all(out, T, lay, objs, surfs, notes, sl, splat, dens, VERSION, SEED)
    import forest_map
    forest_map.render_to(Path(out))
    return meta


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", default=str(ROOT / "shared" / "world" / "forest_isle"))
    ap.add_argument("--res", type=float, default=1.0, help="height resolution m/px (default 1.0; 4 = fast layout iteration)")
    ap.add_argument("--parts", default=str(HERE / "parts" / "forest_isle"))
    ap.add_argument("--check", action="store_true", help="run the map checks (forest_check.py) after generating")
    ap.add_argument("--check-only", action="store_true", help="only check the files already in --out")
    a = ap.parse_args()
    if not a.check_only:
        meta = build(Path(a.out), a.res, a.parts)
        print(f"generated forest_isle -> {a.out}: {meta['object_count']} objects, timing {meta['timing_s']}")
    if a.check or a.check_only:
        import forest_check
        sys.exit(0 if forest_check.run(Path(a.out)) else 1)


if __name__ == "__main__":
    main()
