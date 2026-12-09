"""Authoring script for shared/world/haelion/layout.json (W-007a). Run: python tools/worldgen/design_haelion.py

The layout is data (D-42); this script only generates the repetitive parts (wall lines, house rows, mob branch paths)
so the numbers stay in one readable place. The generated layout.json is what build.py consumes and what is committed.
World: 1536 x 1536 m, x east, z south. South-centre river valley + capital, wooded hill country (Greenvale) north of
it, mountains + lake in the north, Ember Wastes in the north-east corner.
"""
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
OUT = Path(__file__).resolve().parents[2] / "shared" / "world" / "haelion" / "layout.json"
W = D = 1536

L = {"name": "haelion", "seed": 7120411, "size_m": [W, D], "resolution_m": 1.0, "splat_scale": 2,
     "biome_set": "world", "cliff_cap": 7000, "snow_height": 118.0, "default_biome": "meadow",
     "noise": {"base_level": 10.0, "amplitude": 4.2, "wavelength": 150, "detail_amp": 0.25},
     "erosion": {"droplets_per_cell": 0.25, "thermal_iters": 6, "talus_deg": 50}}


def poly(*pts):
    return [list(p) for p in pts]


# ------------------------------------------------------------------ terrain
L["hills"] = [
    # broad rise to the north + the lake plateau
    {"pos": [760, 180], "height": 58, "radius": 760},
    {"pos": [880, 270], "height": 34, "radius": 230},
    # rolling hill country (Greenvale)
    {"pos": [560, 930], "height": 30, "radius": 190},
    {"pos": [330, 820], "height": 28, "radius": 220},
    {"pos": [820, 700], "height": 22, "radius": 190},
    {"pos": [520, 640], "height": 36, "radius": 200},
    {"pos": [1140, 900], "height": 16, "radius": 200},
    {"pos": [150, 1020], "height": 14, "radius": 160},
    # the capital hill
    {"pos": [612, 1330], "height": 17, "radius": 90},
    # Ember Wastes: raised ash plain, cones
    {"pos": [1340, 300], "height": 34, "radius": 360},
    {"pos": [1410, 190], "height": 80, "radius": 180, "roughness": 3.0},
    {"pos": [1250, 330], "height": 36, "radius": 110, "roughness": 3.0},
    {"pos": [1470, 400], "height": 34, "radius": 105, "roughness": 3.0},
]
L["ridges"] = [
    {"points": poly((0, 110), (300, 80), (600, 60), (880, 50), (1130, 90)), "width": 230, "height": 105, "wavelength": 150},
    {"points": poly((0, 120), (50, 400), (130, 680)), "width": 160, "height": 65, "wavelength": 120},
    {"points": poly((190, 250), (420, 300), (640, 340)), "width": 150, "height": 66, "wavelength": 110},
    {"points": poly((1010, 170), (1070, 340)), "width": 120, "height": 60, "wavelength": 100},
    # border of the Wastes (visible rim); the gap at x 1290..1370 is the pass
    {"points": poly((1105, 120), (1125, 330), (1190, 470), (1292, 524)), "width": 34, "height": 30, "wavelength": 60},
    {"points": poly((1368, 526), (1470, 546), (1560, 552)), "width": 34, "height": 30, "wavelength": 60},
]
L["rivers"] = [
    {"id": "main", "depth": 2.2, "bank": 3.0, "valley": 20, "smooth_m": 40, "points": [
        [872, 326, 7], [905, 400, 7], [965, 470, 8], [945, 560, 9], [890, 650, 10], [905, 770, 11], [985, 870, 12],
        [1005, 970, 13], [940, 1070, 15], [870, 1150, 16], [850, 1235, 18], [852, 1335, 18], [880, 1420, 20],
        [1000, 1468, 22], [1200, 1488, 22], [1370, 1478, 24], [1560, 1470, 24]]},
    {"id": "west_brook", "depth": 0.8, "bank": 2.0, "valley": 8, "points": [
        [330, 720, 4], [400, 790, 4], [470, 800, 4], [520, 860, 5], [590, 880, 5], [640, 960, 5], [720, 1000, 6], [770, 1060, 6], [800, 1120, 6], [856, 1150, 7]]},
    {"id": "east_brook", "depth": 0.8, "bank": 2.0, "valley": 8, "points": [
        [1170, 600, 4], [1120, 700, 5], [1085, 820, 5], [1020, 930, 6], [1004, 968, 8]]},
    {"id": "south_creek", "depth": 1.5, "bank": 2.5, "valley": 10, "points": [
        [60, 1150, 5], [140, 1230, 6], [200, 1262, 6], [290, 1330, 7], [350, 1355, 7], [430, 1420, 8], [500, 1455, 8], [600, 1480, 9], [700, 1470, 9], [800, 1452, 10], [880, 1424, 12]]},
]
def _lake_poly(cx, cz, rx, rz, n=40):
    out = []
    for k in range(n):
        th = 2 * math.pi * k / n
        r = 1 + 0.16 * math.sin(2 * th + 0.5) + 0.10 * math.sin(3 * th + 1.7) + 0.07 * math.sin(5 * th + 0.3) \
            + 0.04 * math.sin(8 * th)
        out.append([round(cx + rx * r * math.cos(th), 1), round(cz + rz * r * math.sin(th), 1)])
    return out


L["lakes"] = [{"id": "mirror_lake", "depth": 6.0, "bank": 14, "valley": 30, "shore_m": 16, "level": 100.0,
               "polygon": _lake_poly(885, 250, 100, 76)}]


# ------------------------------------------------------------------ helpers
def rd(v):
    return round(v, 1)


def box(w, d, ox=0.0, oz=0.0):
    return {"shape": "box", "size": [w, d], "offset": [ox, oz], "solid": True}


def circ(r, solid=True):
    return {"shape": "circle", "r": r, "solid": solid}


S = []  # structures
PADS = []
ROADS = []
POIS = []
ZONES = []
BIOMES = []
FORDS = []
BRIDGES = []


def prop(pid, x, z, yaw=0.0, col=None, kind="building", scale=1.0, **kw):
    d = {"type": "prop", "id": pid, "pos": [rd(x), rd(z)], "yaw_deg": yaw, "kind": kind, "collision": col}
    if scale != 1.0:
        d["scale"] = scale
    d.update(kw)
    S.append(d)


def wall(a, b, gate=None, max_seg=80.0):
    """Wall from a to b with a tower at every node: corners, <= max_seg apart, and both sides of the gate."""
    import numpy as _np
    a, b = _np.array(a, float), _np.array(b, float)
    t = (b - a) / _np.hypot(*(b - a))
    runs = [(a, b)] if gate is None else None
    gap = None
    if gate is not None:
        g = _np.array(gate, float)
        runs = [(a, g - t * 5.8), (g + t * 5.8, b)]
    nodes = []
    for i, (p, q) in enumerate(runs):
        n = max(1, int(_np.ceil(_np.hypot(*(q - p)) / max_seg)))
        pts = [p + (q - p) * k / n for k in range(n + 1)]
        if i == 1:
            gap = len(nodes) - 1
        nodes += pts
    st = {"type": "wall", "prop": "city_wall", "segment": 4.0, "tower_r": 1.8,
          "nodes": [[rd(float(n[0])), rd(float(n[1]))] for n in nodes]}
    if gap is not None:
        st["gaps"] = [gap]
    S.append(st)


def pad(pid, c, size, height="auto", blend=8.0, ground="paved", late=False):
    PADS.append({"id": pid, "center": [rd(c[0]), rd(c[1])], "size": list(size), "ground": ground, "height": height,
                 "blend": blend, **({"late": True} if late else {})})


def road(rid, pts, width=4.0, kind="road", grade=0.2, shoulder=None, **kw):
    r = {"id": rid, "type": kind, "width": width, "max_grade": grade,
         "shoulder": shoulder if shoulder is not None else (14.0 if kind == "road" else 5.0), "points": pts}
    r.update(kw)
    ROADS.append(r)


def poi(pid, typ, x, z, radius=5, **kw):
    d = {"id": pid, "type": typ, "pos": [rd(x), rd(z)], "radius": radius}
    d.update(kw)
    POIS.append(d)


def zone(typ, shape, **kw):
    ZONES.append({"type": typ, "shape": shape, **kw})


# ------------------------------------------------------------------ organic shapes
import random as _random

import numpy as np
from util import dist_to_polyline, poly_sdf


def blob(cx, cz, rx, rz, seed, wob=0.1, n=30):
    """Irregular closed outline (an ellipse with low-order radial noise); same seed = same shape at another scale."""
    pts = []
    for k in range(n):
        th = 2 * math.pi * k / n
        r = 1 + wob * (0.6 * math.sin(3 * th + seed) + 0.3 * math.sin(5 * th + 2 * seed) + 0.1 * math.sin(7 * th + 3 * seed))
        pts.append([rd(cx + rx * r * math.cos(th)), rd(cz + rz * r * math.sin(th))])
    return pts


def pad_poly(pid, pts, height="auto", blend=8.0, ground="paved", late=False):
    PADS.append({"id": pid, "points": pts, "ground": ground, "height": height, "blend": blend,
                 **({"late": True} if late else {})})


def sdf_at(pts, x, z):
    return float(poly_sdf(np.array([float(x)]), np.array([float(z)]), np.array(pts, float))[0])


def line_dist(lines, x, z):
    return min(float(dist_to_polyline(np.array([float(x)]), np.array([float(z)]), l)[0]) for l in lines)


def vertex_at(pts, c, deg):
    """The polygon vertex whose direction from c is closest to deg (0 = east, 90 = south)."""
    best = min(pts, key=lambda p: abs((math.degrees(math.atan2(p[1] - c[1], p[0] - c[0])) - deg + 180) % 360 - 180))
    return best


def radial(pts, c, deg, a, b):
    """Points on the radial through the vertex at deg: vertex + out * a (a < 0 = inside) ... + out * b."""
    v = vertex_at(pts, c, deg)
    d = math.hypot(v[0] - c[0], v[1] - c[1])
    o = ((v[0] - c[0]) / d, (v[1] - c[1]) / d)
    return v, o


def lattice(inside, avoid_in, lines, spacing, seed, step=6.0, edge=7.0, line_min=7.0, out_min=8.0):
    """Greedy poisson-ish lattice picks: inside `inside` by >= edge, outside every `avoid_in` polygon by >= out_min,
    farther than line_min from `lines`, at least `spacing` apart. Returns [(x, z)]."""
    P = np.array(inside, float)
    gx, gz = np.meshgrid(np.arange(P[:, 0].min(), P[:, 0].max(), step), np.arange(P[:, 1].min(), P[:, 1].max(), step))
    pts = np.stack([gx.ravel(), gz.ravel()], axis=1)
    ok = poly_sdf(pts[:, 0], pts[:, 1], P) < -edge
    for q in avoid_in:
        ok &= poly_sdf(pts[:, 0], pts[:, 1], np.array(q, float)) > out_min
    cand = [tuple(p) for p in pts[ok]]
    rng = _random.Random(seed)
    rng.shuffle(cand)
    got = []
    for x, z in cand:
        if line_dist(lines, x, z) < line_min:
            continue
        if any(math.hypot(x - a, z - b) < spacing for a, b in got):
            continue
        got.append((x, z))
    return got


# ------------------------------------------------------------------ the capital (D-37): a hill town
from terrain import sample_path  # noqa: E402

CC = (650.0, 1335.0)                      # centre of the wall loop
HC = (612.0, 1330.0)                      # hill centre (upper town)


def lp(th):
    r = 128 + 16 * math.sin(2 * th + 0.8) + 9 * math.sin(3 * th + 2.1) + 6 * math.sin(5 * th) \
        + 24 * max(0.0, math.cos(th)) ** 2
    return (CC[0] + r * math.cos(th), CC[1] + 0.72 * r * math.sin(th))


_TH = np.radians(np.arange(0, 360, 0.25))
_LOOP = np.array([lp(t) for t in _TH])
_SEG = np.hypot(*np.diff(np.vstack([_LOOP, _LOOP[:1]]), axis=0).T)
_SARC = np.concatenate([[0.0], np.cumsum(_SEG)])
_TOTAL = float(_SARC[-1])


def at_s(s):
    s = s % _TOTAL
    i = int(np.searchsorted(_SARC, s, side="right")) - 1
    f = (s - _SARC[i]) / max(_SEG[i % len(_SEG)], 1e-9)
    a, b = _LOOP[i % len(_LOOP)], _LOOP[(i + 1) % len(_LOOP)]
    return a + (b - a) * f


def tang(s):
    t = at_s(s + 0.5) - at_s(s - 0.5)
    return t / float(np.hypot(*t))


def _s_of(deg):
    return float(_SARC[int(np.argmin(np.abs(_TH - math.radians(deg % 360))))])


SE, SS, SN = _s_of(0), _s_of(68), _s_of(295)
GE, GS, GN = (tuple(float(v) for v in at_s(x)) for x in (SE, SS, SN))
GOUT = {}
for _k, _s in (("E", SE), ("S", SS), ("N", SN)):
    _t = tang(_s)
    GOUT[_k] = (float(_t[1]), float(-_t[0]))   # outward normal of the gate (the loop runs clockwise on the map)

HALF = 5.8   # gate_lower is 8.0 m wide, joins at x = +-4.0; tower effective radius 1.8 -> tower centres at +-5.8


def _run(s0, s1, max_seg=36.0):
    n = max(1, int(math.ceil((s1 - s0) / max_seg)))
    return [at_s(s0 + (s1 - s0) * k / n) for k in range(n + 1)]


_r1, _r2, _r3 = _run(SE + HALF, SS - HALF), _run(SS + HALF, SN - HALF), _run(SN + HALF, _TOTAL + SE - HALF)
S.append({"type": "wall", "prop": "city_wall", "segment": 4.0, "tower_r": 1.8,
          "nodes": [[rd(float(p[0])), rd(float(p[1]))] for p in _r1 + _r2 + _r3],
          "gaps": [len(_r1) - 1, len(_r1) + len(_r2) - 1]})
for _k, _s, _g in (("E", SE, GE), ("S", SS, GS), ("N", SN, GN)):
    _t = tang(_s)
    prop("gate_lower", _g[0], _g[1], math.degrees(math.atan2(_t[1], -_t[0])),
         col=[box(2.0, 4.0, -3.0, 0), box(2.0, 4.0, 3.0, 0)])
LOOP_POLY = [list(at_s(_SARC[-1] * k / 36)) for k in range(36)]
LOOP_SAFE = [[rd(p[0] + (p[0] - CC[0]) / math.hypot(p[0] - CC[0], p[1] - CC[1]) * 8),
              rd(p[1] + (p[1] - CC[1]) / math.hypot(p[0] - CC[0], p[1] - CC[1]) * 8)] for p in LOOP_POLY]
LOOP_POLY = [[rd(p[0]), rd(p[1])] for p in LOOP_POLY]

PLAZA = (748.0, 1335.0)
LOWER = blob(765, 1335, 58, 66, 2.0, 0.06)
QUAY = poly((824, 1264), (831, 1287), (828, 1315), (832, 1345), (829, 1375), (833, 1405), (822, 1411), (817, 1380),
            (820, 1350), (816, 1320), (819, 1290), (815, 1267))
PLAZA_P = blob(748, 1335, 20, 16, 3.0, 0.1, 20)
T1 = blob(612, 1330, 52, 50, 5.0, 0.09)
T2 = blob(608, 1330, 38, 37, 5.0, 0.09)
T3 = blob(604, 1330, 27, 26, 5.0, 0.09)
T4 = blob(601, 1329, 16, 15, 5.0, 0.09)
pad_poly("lower_town", LOWER, blend=10, ground="dirt")
pad_poly("quay", QUAY, blend=3)
pad_poly("market_plaza", PLAZA_P, blend=3)
pad_poly("upper_terrace", T1, blend=12)
pad_poly("keep_terrace", T2, height="auto+3", blend=2.5)    # 3 m steps = retaining wall height
pad_poly("high_terrace", T3, height="auto+3", blend=2.5)
pad_poly("keep_yard", T4, height="auto+3", blend=2.5)

# ramps: radial roads through the terrace walls (3 m rise each) from ring to ring; links run along the ring between
# two terraces; the main ramp climbs from the plaza to the upper terrace
def _ring(inner, outer, d0, d1, n=5):
    """Mid-line of the ring between two terrace outlines from angle d0 to d1 (the short way round)."""
    dd = (d1 - d0 + 180) % 360 - 180
    out = []
    for k in range(n + 1):
        dg = d0 + dd * k / n
        vi, vo = vertex_at(inner, HC, dg), vertex_at(outer, HC, dg)
        out.append([rd((vi[0] + vo[0]) / 2), rd((vi[1] + vo[1]) / 2)])
    return out


def _cross(pts, deg, a, b):
    v = vertex_at(pts, HC, deg)
    d = math.hypot(v[0] - HC[0], v[1] - HC[1])
    o = ((v[0] - HC[0]) / d, (v[1] - HC[1]) / d)
    return v, [rd(v[0] + o[0] * a), rd(v[1] + o[1] * a)], [rd(v[0] + o[0] * b), rd(v[1] + o[1] * b)]


A1, A2, A3, A4 = 15, 300, 90, 180
_v1, _a1, _b1 = _cross(T1, A1, 28, -9)
_v2, _a2, _b2 = _cross(T2, A2, 6, -5)
_v3, _a3, _b3 = _cross(T3, A3, 6, -5)
_v4, _a4, _b4 = _cross(T4, A4, 5, -8)
road("ramp_t1", [list(PLAZA), [725, 1338], [700, 1344], _a1, _b1], width=4.0, grade=0.35, shoulder=4.0)
road("ramp_t2", [_a2, _b2], width=3.0, kind="path", grade=0.45, shoulder=2.5)
road("ramp_t3", [_a3, _b3], width=3.0, kind="path", grade=0.45, shoulder=2.5)
road("ramp_t4", [_a4, _b4], width=3.0, kind="path", grade=0.45, shoulder=2.5)
road("link_t1", _ring(T2, T1, A1, A2)[:-1] + [_a2], width=2.6, kind="path", grade=0.2, shoulder=2.0)
road("link_t2", [_b2] + _ring(T3, T2, A2, A3)[1:-1] + [_a3], width=2.6, kind="path", grade=0.2, shoulder=2.0)
road("link_t3", [_b3] + _ring(T4, T3, A3, A4)[1:-1] + [_a4], width=2.6, kind="path", grade=0.2, shoulder=2.0)
for _pts, _sk, _st in ((T2, _v2, vertex_at(T2, HC, 215)), (T3, _v3, vertex_at(T3, HC, 300)),
                       (T4, _v4, vertex_at(T4, HC, 60))):
    S.append({"type": "terrace_wall", "polygon": _pts, "id": "retaining_wall_straight",
              "stairs_id": "retaining_wall_stairs", "skip": [[_sk[0], _sk[1], 5.5]], "stairs": [list(_st)]})
_go = (_v1[0] - HC[0], _v1[1] - HC[1])
_gl = math.hypot(*_go)
prop("gate_upper", _v1[0], _v1[1], math.degrees(math.atan2(_go[0] / _gl, _go[1] / _gl)), scale=[1.4, 1.0, 1.0],
     col=[box(1.96, 3.0, -3.2, 0), box(1.96, 3.0, 3.2, 0)])
prop("stairs_stone_wide", PLAZA[0] - 22, PLAZA[1] + 2, 90, kind="decor")

road("high_street", [[900, 1335], [870, 1335], [836, 1335], [rd(GE[0]), rd(GE[1])], [790, 1335], list(PLAZA)],
     width=5.0, grade=0.25, shoulder=4.0)
road("north_street", [[rd(GN[0]), rd(GN[1])], [rd(GN[0] - GOUT["N"][0] * 20), rd(GN[1] - GOUT["N"][1] * 20)],
                      [728, 1306], list(PLAZA)], width=5.0, grade=0.25, shoulder=4.0)
road("south_street", [list(PLAZA), [734, 1364], [rd(GS[0] - GOUT["S"][0] * 20), rd(GS[1] - GOUT["S"][1] * 20)],
                      [rd(GS[0]), rd(GS[1])]], width=5.0, grade=0.25, shoulder=4.0)
road("quay_north", [[825, 1268], [827, 1335]], width=4.0, kind="path", grade=0.25, shoulder=3.0)
road("quay_south", [[827, 1335], [828, 1408]], width=4.0, kind="path", grade=0.25, shoulder=3.0)

_streets = [sample_path(r["points"], 3.0)[0] for r in ROADS if r["id"] in
            ("high_street", "north_street", "south_street", "ramp_t1", "ramp_t2", "ramp_t3", "ramp_t4", "link_t1", "link_t2", "link_t3")]
# lower town: houses (8 x 4.6, wall_gable + roof_gable pairs) facing the nearest street
for (hx, hz) in lattice(LOWER, [PLAZA_P, T1], _streets, 11.5, 11, step=5.0, edge=7.0, line_min=7.5, out_min=7.0):
    if sdf_at(LOOP_POLY, hx, hz) > -6:
        continue
    best, bd = None, 1e9
    for l in _streets:
        d = np.hypot(l[:, 0] - hx, l[:, 1] - hz)
        i = int(np.argmin(d))
        if d[i] < bd:
            j = min(i + 1, len(l) - 1)
            best, bd = math.atan2(l[j][1] - l[max(j - 1, 0)][1], l[j][0] - l[max(j - 1, 0)][0]), d[i]
    S.append({"type": "house", "pos": [rd(hx), rd(hz)], "yaw_deg": round(-math.degrees(best), 1)})
# upper town: house_hill_a/b/c on the terraces (door and the stepped foundation face +Z = downhill)
_hh = 0
for _rg, _avoid, _m in ((T1, T2, 9.0), (T2, T3, 8.5)):
    for (hx, hz) in lattice(_rg, [_avoid], _streets, 12.0, 31 + _hh, step=4.0, edge=_m, line_min=7.5, out_min=_m):
        ox, oz = hx - HC[0], hz - HC[1]
        prop("house_hill_" + "abc"[_hh % 3], hx, hz, math.degrees(math.atan2(ox, oz)), col=box(8.4, 6.0))
        _hh += 1
prop("castle_keep", HC[0] - 11, HC[1] - 1, 0, col=box(15, 15))
for dz in (-9, 9):
    prop("market_stall", PLAZA[0] + 18, PLAZA[1] + dz, 90 if dz < 0 else 270, col=box(3.3, 2.3))
    prop("market_stall", PLAZA[0] - 18, PLAZA[1] + dz, 270 if dz < 0 else 90, col=box(3.3, 2.3))
prop("well", PLAZA[0] + 4, PLAZA[1] + 6, col=circ(1.3))
prop("statue_fountain", PLAZA[0], PLAZA[1], col=circ(2.6))
for (x, z, sg) in ((PLAZA[0] - 17, PLAZA[1] - 9, -1), (PLAZA[0] + 17, PLAZA[1] + 10, 1)):
    prop("crate", x, z, kind="decor", col=circ(0.5))
    prop("barrel", x + 1.4 * sg, z + 0.6 * sg, kind="decor", col=circ(0.5))
S.append({"type": "row", "id": "lantern_post", "from": [790, 1331.5], "to": [834, 1331.5], "spacing": 11,
          "kind": "decor", "collision": circ(0.3)})
for _k, _g in (("E", GE), ("S", GS), ("N", GN)):
    for sgn in (-4.5, 4.5):
        t = tang({"E": SE, "S": SS, "N": SN}[_k])
        prop("lantern_post", _g[0] + t[0] * sgn - GOUT[_k][0] * 3.5, _g[1] + t[1] * sgn - GOUT[_k][1] * 3.5, kind="decor",
             col=circ(0.3))
# quay (kit pieces pivot at the water level), piers and boats on the river
for (z0, z1) in ((1268, 1280), (1284, 1318), (1352, 1388), (1392, 1408)):
    S.append({"type": "row", "id": "quay_straight", "from": [839.5, z0], "to": [839.5, z1], "spacing": 4.0, "chain": True,
              "yaw_deg": 90, "kind": "building", "surface": True, "collision": box(4.0, 3.0)})
for z in (1282, 1390):
    prop("quay_stairs", 839.5, z, 90, kind="decor", surface=True)
prop("quay_corner", 837.5, 1266, 90, kind="building", surface=True, col=box(4.0, 4.0))
prop("quay_corner", 837.5, 1410, 0, kind="building", surface=True, col=box(4.0, 4.0))
for z in (1292, 1380):
    prop("dock_pier", 843.5, z, 0, kind="decor", on_water=False)
for (bx, bz, by) in ((850, 1288, 70), (850, 1377, 100), (851, 1304, 80)):
    prop("boat_rowing", bx, bz, by, kind="decor", on_water=True)
for z in (1272, 1288, 1304, 1356, 1372, 1388, 1404):
    prop("bollard", 838.2, z, kind="decor", col=circ(0.25))
BRIDGES.append({"id": "great_bridge", "road": "high_street", "at": [852, 1335], "width": 6,
                "prop": "bridge_stone_large", "land_margin": 1.5})

poi("player_spawn", "spawn", PLAZA[0], PLAZA[1] - 8, 4)
poi("respawn_haelion", "respawn", PLAZA[0] - 10, PLAZA[1] + 10, 4)
poi("haelion_plaza", "waypoint", PLAZA[0] + 10, PLAZA[1] + 10, 6)
poi("north_gate", "poi", GN[0], GN[1], 6)
poi("south_gate", "poi", GS[0], GS[1], 6)
poi("bridge_gate", "poi", GE[0], GE[1], 6)
poi("great_bridge", "poi", 852, 1335, 8)
poi("quay", "poi", 828, 1300, 6)
poi("quay_north", "poi", 825, 1268, 4)
poi("quay_south", "poi", 828, 1408, 4)
poi("upper_town", "poi", _b1[0], _b1[1], 6)
poi("keep", "poi", _b4[0], _b4[1], 6)
poi("east_bank", "waypoint", 884, 1335, 5)
poi("npc_merchant_brenna", "npc", PLAZA[0] + 8, PLAZA[1] - 8, 2, npc="merchant_brenna")
poi("npc_blacksmith_doran", "npc", PLAZA[0] - 10, PLAZA[1] - 8, 2, npc="blacksmith_doran")
poi("npc_trainer_selene", "npc", PLAZA[0], PLAZA[1] - 12, 2, npc="trainer_selene")
poi("npc_elder_maren", "npc", *_ring(T2, T1, A1, A2)[3], 2, npc="elder_maren")

# ------------------------------------------------------------------ outside: roads
def gv(gx, gz):
    """Greenvale region coordinates -> world."""
    return 700 + 3.0 * gx, 900 + 3.0 * gz


def ew(rx, rz):
    """Ember Wastes region coordinates -> world."""
    return 1330 + 3.2 * rx, 300 - 3.4 * rz


road("main_road", [[rd(GN[0]), rd(GN[1])], [rd(GN[0] + GOUT["N"][0] * 16), rd(GN[1] + GOUT["N"][1] * 16)], [702, 1190], [700, 1134], [698, 1080], [704, 1000], [700, 940], [700, 900],
                   [702, 840], [698, 790], [700, 735], [704, 690], [708, 650], [715, 618]], width=4.0, grade=0.2)
road("south_road", [[rd(GS[0]), rd(GS[1])], [rd(GS[0] + GOUT["S"][0] * 16), rd(GS[1] + GOUT["S"][1] * 16)], [700, 1445], [700, 1470], [695, 1495], [640, 1510], [520, 1500], [380, 1470],
                    [250, 1420], [170, 1340], [140, 1262]], width=4.0, grade=0.2)
road("east_road", [[900, 1335], [960, 1300], [1050, 1230], [1110, 1120], [1150, 1000], [1160, 880], [1170, 780],
                   [1190, 690], [1240, 620], [1300, 560], [1330, 528], [1330, 484]], width=4.0, grade=0.2)
road("east_cross", [[700, 900], [770, 895], [850, 890], [930, 905], [995, 920], [1060, 925], [1110, 900], [1160, 880]],
     width=3.0, kind="path", grade=0.25)
road("ruins_path", [[700, 790], [660, 782], [625, 772], [598, 768]], width=2.6, kind="path", grade=0.25)
road("north_pass", [[715, 618], [750, 570], [790, 505],
                    {"serpentine": {"to": [836, 372], "switchbacks": 3, "radius": 8.0, "span": 44.0}},
                    [836, 350]], width=3.5, grade=0.2)
road("lake_path", [[836, 350], [822, 336], [812, 322]], width=2.4, kind="path", grade=0.25)
road("sanctum_road", [[598, 768], [535, 700], [470, 620], [420, 540],
                      {"serpentine": {"to": [340, 430], "switchbacks": 3, "radius": 8.0, "span": 44.0}},
                      [330, 370],
                      {"serpentine": {"to": [304, 250], "switchbacks": 5, "radius": 7.0, "span": 40.0}},
                      [302, 222]], width=3.0, grade=0.25)
road("wastes_road", [[1330, 484], [1328, 420], [1308, 350], [1270, 290], [1240, 220], [1250, 150]], width=3.5, grade=0.2)
FORDS.append({"id": "ford_main", "river": "main", "at": [995, 920], "length": 14, "depth": 0.4, "road": "east_cross"})
BRIDGES.append({"id": "creek_bridge", "road": "south_road", "at": [700, 1470], "width": 5,
                "prop": "bridge_wood", "land_margin": 1.5})
poi("greenvale_north", "poi", 715, 618, 6)
poi("lake_shore", "waypoint", 836, 350, 6)
poi("west_mill", "poi", 140, 1262, 8)
poi("sanctum_foothold", "poi", 302, 222, 8)
pad_poly("sanctum_terrace", blob(302, 214, 17, 15, 4.1, 0.18, 22), blend=16, ground="dirt", late=True)
poi("east_ford", "poi", 995, 920, 8)

# ------------------------------------------------------------------ mob groups (data/regions/*.json mob_spawns)
GV_MOBS = [("skeleton_warrior", -25, 60, 4, 8), ("skeleton_warrior", 28, 55, 4, 10), ("bandit_cutthroat", -10, 42, 4, 8),
           ("bandit_cutthroat", 15, 30, 4, 8), ("forest_wolf", -40, 15, 4, 10), ("forest_wolf", 45, 15, 4, 10),
           ("cultist_acolyte", -30, -12, 3, 8), ("cultist_acolyte", 30, -12, 3, 8), ("dire_wolf", -60, -25, 4, 8),
           ("cultist_zealot", 0, -55, 5, 12), ("grave_knight", -36, -62, 2, 6), ("bandit_marauder", 40, -55, 3, 6),
           ("bandit_chieftain", 45, -72, 1, 3)]
EW_MOBS = [("bandit_marauder", -30, 10, 8, 4), ("bandit_marauder", 30, 15, 8, 4), ("cultist_zealot", -35, -35, 8, 4),
           ("cultist_zealot", 35, -35, 8, 4), ("bandit_marauder", -10, 40, 5, 4), ("cultist_zealot", 15, 45, 5, 4),
           ("bandit_chieftain", 0, 50, 1, 3), ("grave_knight", -45, 35, 2, 5)]
cnt = {}
mob_pois = []
for mob, a, b, n, r in GV_MOBS:
    x, z = gv(a, b)
    cnt[mob] = cnt.get(mob, 0) + 1
    mob_pois.append((f"{mob}_{cnt[mob]}", x, z, n, r, mob, "main_road"))
for mob, a, b, n, r in EW_MOBS:
    x, z = ew(a, b)
    cnt[mob] = cnt.get(mob, 0) + 1
    mob_pois.append((f"{mob}_w{cnt[mob]}", x, z, n, r, mob, "wastes_road"))
for pid, x, z, n, r, mob, base in mob_pois:
    poi(pid, "mob_spawn", x, z, max(16, r * 2), mob=mob, count=n, spawn_radius=r)
pad_poly("grave_knight_w2_clearing", blob(*ew(-45, 35), 12, 11, 7.3, 0.15, 20), blend=14, ground="dirt", late=True)


def branch(x, z, base_pts, name):
    """A short path from the nearest point of the base road to the clearing centre."""
    bx, bz = min(base_pts, key=lambda p: (p[0] - x) ** 2 + (p[1] - z) ** 2)
    if math.hypot(bx - x, bz - z) < 22:
        return
    mx, mz = (bx + x) / 2 + (z - bz) * 0.12, (bz + z) / 2 - (x - bx) * 0.12
    road(name, [[rd(bx), rd(bz)], [rd(mx), rd(mz)], [rd(x), rd(z)]], width=2.2, kind="path", grade=0.3)


def dense(road_pts):
    """The road's true centreline samples (same spline as the generator), so branches start on the road."""
    from terrain import sample_path
    return [tuple(q) for q in sample_path(road_pts, 4.0)[0]]


_base = {r["id"]: dense(r["points"]) for r in ROADS if r["id"] in ("main_road", "wastes_road", "east_cross")}
for pid, x, z, n, r, mob, base in mob_pois:
    branch(x, z, _base[base], "path_" + pid)

# ------------------------------------------------------------------ named places
poi("greenvale_gate", "waypoint", 700, 1134, 4)
poi("greenvale_crossroads", "waypoint", 700, 900, 4)
poi("greenvale_ruins", "waypoint", 598, 757, 4)
poi("eastern_watch", "poi", 835, 840, 8)
branch(835, 840, _base["east_cross"], "path_eastern_watch")
poi("crypt_entrance", "dungeon_portal", 598, 768, 5, dungeon="crypt_of_whispers")
poi("sunken_bastion_entrance", "dungeon_portal", 812, 322, 5, dungeon="sunken_bastion")
poi("ashen_sanctum_entrance", "dungeon_portal", 302, 215, 5, dungeon="ashen_sanctum")
poi("wastes_arrival", "waypoint", 1330, 484, 5)
poi("wastes_gate", "poi", 1330, 528, 6)
poi("ember_obelisk_ring", "poi", *min(_base["wastes_road"], key=lambda q: (q[0] - 1290) ** 2 + (q[1] - 300) ** 2), 8)
poi("npc_scout_tavian", "npc", 708, 1146, 2, npc="scout_tavian")
poi("npc_warden_corvin", "npc", 708, 906, 2, npc="warden_corvin")
poi("npc_sister_aldara", "npc", 608, 762, 2, npc="sister_aldara")
prop("crypt_portal", 598, 768, 0, col=circ(1.2))
prop("bastion_portal", 812, 322, 0, col=circ(1.2))
prop("sanctum_portal", 302, 215, 0, col=circ(1.2))
for (rx, rz, ry, rl) in ((580, 738, 0, 6), (618, 742, 0, 6), (560, 760, 90, 6), (636, 760, 90, 6), (586, 790, 0, 6),
                         (612, 792, 0, 6)):
    prop("ruin_wall", rx, rz, ry, col=box(rl, 1) if ry == 0 else box(1, rl))
for (px, pz) in ((570, 748), (626, 750), (572, 782), (624, 784), (598, 728)):
    prop("ruin_pillar", px, pz, kind="rock", col=circ(0.7))
prop("signpost", 716, 1134, kind="decor", col=circ(0.2))
prop("signpost", 716, 898, kind="decor", col=circ(0.2))
prop("watchtower_wood", 835, 840, 0, col=box(3, 3))
prop("campfire", 838, 846, kind="decor", col=circ(0.5))
prop("mill", 160, 1285, 0, col=circ(4.0))
prop("farm_house", 200, 1310, 0, col=box(9, 6))
prop("farm_house", 1050, 1380, 20, col=box(9, 6))
prop("mill", 1090, 1350, 0, col=circ(4.0))
for (x, z) in ((1290, 224), (1318, 232), (1305, 262), (1258, 330), (1352, 336), (1330, 388), (1300, 424), (1360, 430)):
    prop("ember_obelisk", x, z, kind="building", col=circ(0.8))
prop("ember_gate", 1330, 530, 0, col=[box(2.4, 2.4, -4.4, 0), box(2.4, 2.4, 4.4, 0)])
prop("ember_brazier", 1322, 496, kind="decor", col=circ(0.5))
prop("ember_brazier", 1338, 496, kind="decor", col=circ(0.5))
for (x, z, yaw) in ((1195, 300, 0), (1215, 270, 90), (1420, 330, 0), (1455, 300, 90), (1260, 120, 0)):
    prop("ruin_wall", x, z, yaw, col=box(6, 1) if yaw == 0 else box(1, 6))
for (x, z) in ((1250, 80), (1340, 90), (1480, 140), (1410, 60)):
    prop("ash_pile", x, z, kind="decor")
for (cx_, cz_) in (gv(40, -55), ew(-30, 10)):
    for k in range(3):
        a = k * 2.1
        prop("camp_tent", cx_ + 9 * math.cos(a), cz_ + 9 * math.sin(a), math.degrees(a) + 90, col=box(3.6, 3.0))
    prop("campfire", cx_, cz_, kind="decor", col=circ(0.5))

# reserved flat clearings for future content (irregular, wide blend, kept free of procedural objects)
for k, (pid, (x, z), (rx, rz)) in enumerate((("reserved_greenvale_camp", (545, 965), (24, 19)),
                                             ("reserved_lakeside", (770, 290), (24, 21)),
                                             ("reserved_east_farm", (1120, 1210), (26, 20)),
                                             ("reserved_wastes_fort", (1450, 250), (30, 24)),
                                             ("reserved_west_hamlet", (300, 1180), (24, 18)),
                                             ("reserved_mountain_hut", (480, 410), (18, 15)))):
    pad_poly(pid, blob(x, z, rx, rz, 1.7 + k, 0.2, 22), blend=18, ground="dirt")
    poi(pid, "reserved", x, z, 6)

# ------------------------------------------------------------------ fields: irregular parcels (crop tiles, fallow, pasture)
_rv = [sample_path([p[:2] for p in rv["points"]], 8.0)[0] for rv in L["rivers"] if rv["id"] in ("main", "south_creek")]
_rd = [sample_path([q for q in r["points"] if not isinstance(q, dict)], 8.0)[0] for r in ROADS
       if r["id"] in ("south_road", "east_road", "high_street", "main_road", "quay_north", "quay_south")]
_fields = [poly((0, 1230), (260, 1170), (480, 1240), (500, 1536), (0, 1536)),
           poly((500, 1436), (880, 1436), (880, 1536), (500, 1536)),
           poly((870, 1160), (1000, 1200), (1120, 1150), (1260, 1250), (1536, 1300), (1536, 1536), (880, 1536), (870, 1440))]
_avoid_pads = [pd["points"] for pd in PADS if "points" in pd]
_rng = _random.Random(77)
CELL = 46.0
_V = {(i, j): (i * CELL + _rng.uniform(-9, 9), 1180 + j * CELL + _rng.uniform(-9, 9))
      for i in range(0, int(1536 / CELL) + 2) for j in range(0, int(360 / CELL) + 2)}
PARCELS = []
for i in range(int(1536 / CELL) + 1):
    for j in range(int(360 / CELL) + 1):
        quad = [_V[(i, j)], _V[(i + 1, j)], _V[(i + 1, j + 1)], _V[(i, j + 1)]]
        cx_, cz_ = sum(q[0] for q in quad) / 4, sum(q[1] for q in quad) / 4
        if not any(sdf_at(f, cx_, cz_) < -6 for f in _fields):
            continue
        pts = [[cx_ + (q[0] - cx_) * 0.9, cz_ + (q[1] - cz_) * 0.9] for q in quad]
        if any(line_dist(_rd, x, z) < 7 or line_dist(_rv, x, z) < 11 or sdf_at(LOOP_SAFE, x, z) < 12
               or any(sdf_at(pp, x, z) < 10 for pp in _avoid_pads) for x, z in pts + [[cx_, cz_]]):
            continue
        if any(not any(sdf_at(f, x, z) < 0 for f in _fields) for x, z in pts):
            continue
        r = _rng.random()
        kind = "wheat" if r < 0.38 else "cabbage" if r < 0.62 else "fallow" if r < 0.8 else "pasture"
        pts = [[rd(x), rd(z)] for x, z in pts]
        PARCELS.append({"points": pts, "dirt": {"wheat": 0.7, "cabbage": 0.6, "fallow": 0.4, "pasture": 0.0}[kind]})
        if kind in ("wheat", "cabbage"):
            S.append({"type": "fill", "polygon": pts, "id": "field_" + kind, "step": 4.0, "margin": 2.0})
        for e in range(4):
            a_, b_ = pts[e], pts[(e + 1) % 4]
            if _rng.random() < (0.7 if kind == "pasture" else 0.35):
                S.append({"type": "row", "id": "fence_field", "from": a_, "to": b_, "spacing": 3.0, "chain": True,
                          "along": True, "kind": "building", "collision": box(3.0, 0.3)})
            elif _rng.random() < 0.35:
                S.append({"type": "row", "id": "bush_green", "from": a_, "to": b_, "spacing": 2.4, "along": True,
                          "kind": "bush", "collision": {"shape": "circle", "r": 0.8, "solid": False, "slow": 0.6}})
L["parcels"] = PARCELS

# ------------------------------------------------------------------ zones (features.json)
WP = poly((1112, 0), (1536, 0), (1536, 552), (1470, 546), (1368, 527), (1330, 530), (1292, 524), (1190, 470),
          (1125, 330), (1105, 120))
CITY = LOOP_SAFE
zone("safe", "polygon", id="haelion", points=CITY)
zone("safe", "polygon", id="haelion_quay", points=poly((780, 1262), (846, 1262), (846, 1420), (780, 1420)))
zone("safe", "circle", id="wastes_arrival", center=[1330, 484], radius=30)
zone("pvp", "polygon", id="ember_wastes", points=WP)
for lo, hi, z0, z1 in ((1, 3, 1100, 1536), (3, 6, 985, 1100), (6, 10, 840, 985), (10, 14, 750, 840)):
    zone("level", "polygon", range=[lo, hi], points=poly((0, z0), (1536, z0), (1536, z1), (0, z1)))
zone("level", "polygon", range=[14, 18], points=poly((0, 440), (1110, 440), (1110, 545), (1536, 552), (1536, 750), (0, 750)))
zone("level", "polygon", range=[15, 20], points=poly((0, 0), (1110, 0), (1110, 440), (0, 440)))
zone("level", "polygon", range=[14, 18], points=WP)
zone("area", "polygon", id="haelion_city", points=CITY)
zone("area", "polygon", id="haelion_upper_town", points=T1)
zone("area", "polygon", id="haelion_quay", points=QUAY)
zone("area", "circle", id="old_ruins", center=[598, 750], radius=60)
zone("area", "circle", id="eastern_watch", center=[835, 840], radius=40)
zone("area", "circle", id="greenvale_crossroads", center=[700, 900], radius=40)
zone("area", "circle", id="mirror_lake", center=[890, 250], radius=120)
zone("area", "circle", id="grey_peaks", center=[500, 180], radius=260)
zone("area", "polygon", id="greenvale", points=poly((120, 560), (1010, 560), (1010, 1180), (120, 1180)))
zone("area", "polygon", id="haelion_fields", points=poly((0, 1200), (1536, 1200), (1536, 1536), (0, 1536)))
zone("area", "polygon", id="ember_wastes", points=WP)

# ------------------------------------------------------------------ biomes (later zones override earlier ones)
def _ext(p):
    """Push zone corners on the map border outside it, so the domain warp never exposes the default biome there."""
    return [-400 if p[0] <= 0 else 1936 if p[0] >= 1536 else p[0], -400 if p[1] <= 0 else 1936 if p[1] >= 1536 else p[1]]


def bz(biome, pts, blend=40, **kw):
    L.setdefault("biome_zones", []).append({"biome": biome, "shape": "polygon", "edge_blend": blend,
                                            "points": [_ext(p) for p in pts], **kw})


L["biome_warp"] = {"amp": 42, "wavelength": 200}
L["soft_forest_splat"] = 12.0
bz("fields", poly((0, 1230), (260, 1170), (480, 1240), (500, 1536), (0, 1536)), 36)
bz("fields", poly((500, 1436), (880, 1436), (880, 1536), (500, 1536)), 36)
bz("fields", poly((870, 1160), (1000, 1200), (1120, 1150), (1260, 1250), (1536, 1300), (1536, 1536), (880, 1536), (870, 1440)), 36)
bz("forest", poly((0, 780), (180, 700), (420, 590), (640, 545), (900, 560), (1010, 640), (1010, 1100), (880, 1170),
                  (500, 1160), (300, 1090), (0, 1120)), 50, height_bias=[58, -0.8])
bz("forest", poly((1010, 640), (1230, 610), (1330, 700), (1340, 1000), (1100, 1150), (1010, 1100)), 50)
bz("hills", poly((0, 470), (300, 440), (620, 420), (800, 440), (1000, 450), (1110, 480), (1110, 600), (900, 600),
                 (640, 560), (420, 590), (180, 650), (0, 700)), 55, height_bias=[38, 0.7])
bz("mountain", poly((0, 0), (1120, 0), (1112, 480), (1000, 450), (800, 440), (620, 420), (300, 440), (0, 470)), 60,
   height_bias=[62, 0.7])
bz("volcanic", poly((1120, 0), (1536, 0), (1536, 545), (1368, 520), (1330, 516), (1292, 515), (1195, 462), (1135, 330),
                    (1112, 120)), 24, warp=0.35)
bz("city", LOOP_SAFE, 5, warp=0.05)


def _c(r):
    return {"shape": "circle", "r": r}


def _b(w, d):
    return {"shape": "box", "size": [w, d]}


NEEDS = {  # id: (description, collision footprint at scale 1 (None = none), size [x, y, z] metres)
    "castle_keep": ("Stone castle keep with crenellated corner turrets and a gatehouse door; the upper-town landmark.", _b(15, 15), [14, 26, 14]),
    "dock_pier": ("Wooden pier on piles reaching into the river; walkable deck ~0.5 m above water.", None, [3, 1.5, 12]),
    "boat_rowing": ("Small wooden rowing boat, floats on the water surface (y = water level), decor.", None, [2, 1.2, 5]),
    "statue_fountain": ("Plaza fountain: round basin with a statue in the middle.", _c(2.6), [5, 4, 5]),
    "signpost": ("Wooden crossroads signpost with two plank arms.", _c(0.2), [0.5, 2.4, 0.5]),
    "watchtower_wood": ("Wooden lookout tower on stilts with a small roofed platform.", _b(3, 3), [3, 9, 3]),
    "campfire": ("Campfire ring with logs, animated flame, decor.", None, [1, 0.8, 1]),
    "camp_tent": ("Ragged bandit camp tent.", _b(3.6, 3.0), [3.6, 2.4, 3.0]),
    "farm_house": ("Farm house with thatched roof and a lean-to.", _b(9, 6), [9, 6, 6]),
    "scarecrow": ("Scarecrow on a pole, decor with a tiny collision.", _c(0.3), [0.8, 2.2, 0.8]),
    "ruin_pillar": ("Broken weathered stone pillar for the old ruins.", _c(0.7), [1.4, 4, 1.4]),
}
# waterfall: steepest 8-sample drop of the main river (found on the generated water.json), pool at its foot
prop("waterfall", 893.5, 378.0, 25.2, kind="decor", on_water=True)
prop("waterfall_pool", 900.4, 392.1, 25.2, kind="decor", on_water=True)
for k, (vx, vz) in enumerate(L["lakes"][0]["polygon"]):
    dx, dz = vx - 890, vz - 250
    n = math.hypot(dx, dz)
    prop("lake_shore_rocks", vx + dx / n * 9, vz + dz / n * 9, 40 * k, kind="rock", col=circ(1.0))
KIT = ["rock_snow_small", "rock_snow_large", "tree_pine_snow_01", "tree_pine_snow_02", "waterfall", "waterfall_pool",
       "reeds_01", "reeds_02", "lake_shore_rocks", "rock_volcanic_small", "rock_volcanic_large", "rock_volcanic_spire",
       "lava_crack_01", "lava_crack_02", "tree_burnt_01", "tree_burnt_02", "ash_pile", "house_hill_a", "house_hill_b",
       "house_hill_c", "stairs_stone_wide", "quay_straight", "bollard", "mill", "field_wheat", "field_cabbage",
       "haystack", "gate_lower", "bridge_stone_large", "retaining_wall_straight", "retaining_wall_stairs", "fence_field", "gate_upper", "quay_corner", "quay_stairs"]   # promised by the client session (kits in progress); not yet in client/assets/generated/props
FALLS = []   # filled by hand after looking at the river profile (see main)


def make_island():
    """Island coastline (island.py) around every non-field structure, road, pad and POI; fields and decor that would end up
    in the sea or on the beach are dropped."""
    import island
    items = [[p["pos"]] for p in POIS if "pos" in p]
    for r in ROADS:
        pts = [q[:2] for q in r["points"] if not isinstance(q, dict)]
        if len(pts) > 1:
            items.append(pts)
    for pd in PADS:
        if "points" in pd:
            items.append(pd["points"])
        elif "c" in pd:
            items.append([pd["c"]])
    for st in S:
        if st["type"] == "fill":
            continue
        for key in ("pos", "from", "to"):
            if key in st:
                items.append([st[key]])
        for key in ("nodes", "polygon"):
            if key in st:
                items.append(st[key])
    poly, r, c = island.make_coast((W, D), island.content_points(items), L["seed"] + 77)
    L["island"] = {"level": 7.0, "beach_m": 14.0, "cliff_m": 9.0, "coast": [[round(float(x), 1), round(float(z), 1)] for x, z in poly],
                   "walk_bounds": island.offset_polygon(r, c, 25.0, (W, D))}
    from util import poly_sdf
    keep = []
    for st in S:
        if st["type"] == "fill" or (st["type"] == "prop" and st.get("id") == "ash_pile"):
            pts = np.array(st["polygon"] if st["type"] == "fill" else [st["pos"]], float)
            if (poly_sdf(pts[:, 0], pts[:, 1], poly) > -20.0).any():
                continue
        keep.append(st)
    S[:] = keep


def main():
    make_island()
    L["structures"] = S
    L["pads"] = PADS
    L["roads"] = ROADS
    L["fords"] = FORDS
    L["bridges"] = BRIDGES
    L["pois"] = POIS
    L["zones"] = ZONES
    L["needs_assets"] = NEEDS
    L["kit_assets"] = KIT
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(L, separators=(",", ":")), encoding="utf8")
    print("wrote", OUT, OUT.stat().st_size, "bytes;", len(S), "structures,", len(ROADS), "roads,", len(POIS), "pois")


if __name__ == "__main__":
    main()
