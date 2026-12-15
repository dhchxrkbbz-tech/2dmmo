"""forest_isle decoration (D-64): cliff pieces and spires on the risers, grouped rocks and boulders, bushes, ferns, reeds, crystal
clusters, swamp props and ford stones. Existing asset ids only, plus the crystal / swamp ids supplied by the client session.

Collision follows haelion: rocks solid circles (forest style: absolute y0 / y1), cliff pieces solid boxes 7 x 3, bushes non-solid
slow zones (`slow` 0.6), small plants none. Roads, trails, deck strips, cave rooms and (but for their edges) pads stay clear."""
import math

import numpy as np

import forest_relief as fr
from util import dist_to_polyline

ROCK = {"rock_large": (1.4, 3.0), "rock_medium": (0.76, 1.8), "rock_small": (0.55, 1.0), "rock_mossy_cluster": (1.73, 2.2),
        "boulder_river": (0.77, 1.3), "lake_shore_rocks": (1.0, 1.0), "rock_spire": (0.9, 4.0)}
BUSH = ["bush_green", "bush_green_02", "bush_berry", "bush_flowering"]
BUSH_P = [0.35, 0.25, 0.25, 0.15]
# collider radius and height at scale 1 from docs/art_review/forest/data/prop_<id>.json (client session)
CRYSTAL = {"crystal_cluster_a": (0.2, 1.0), "crystal_cluster_b": (0.4, 2.0), "crystal_cluster_c": (0.52, 3.0)}
SNAG = {"snag_stump_a": (0.38, 2.8), "snag_stump_b": (0.54, 1.5)}
# wall footprints (size, centre offset) from the client GLBs: cliff_wall x -2.96..2.94 z -1.47..1.63, cliff_wall_b x -2.64..2.84 z -1.39..1.55
CLIFF_BOX = {"cliff_wall": ([5.9, 3.1], [-0.01, 0.08]), "cliff_wall_b": ([5.48, 2.94], [0.1, 0.08])}
CLIFF_SLOPE = 52.0


def r2(v):
    return round(float(v), 2)


class Placer:
    def __init__(self, T, kp, trees, sl, rng, extra=()):
        self.T, self.kp, self.sl, self.rng = T, kp, sl, rng
        self.extra = np.array([o["pos"] for o in extra], float).reshape(-1, 2)  # part objects: later dressing keeps clear of them
        self.g, self.H, self.W = T["g"], T["H"], T["water"]
        self.trees = np.asarray(trees, float).reshape(-1, 3)
        self.cap = T["sites"]["capital"]
        self.rooms = [c for c in fr.CAVES]
        self.out = []
        self.solid = {}

    # -- terrain queries
    def ground(self, x, z):
        return float(self.g.at(self.H, x, z))

    def depth(self, x, z):
        return float(self.g.at(self.W, x, z))

    def filt(self, xs, zs, r, water="dry", slope=40.0, strip=3.0, road=1.2, pad=-1.5, rim=10.0):
        """Vectorised acceptance of candidate points for an object of footprint radius r."""
        xs, zs = np.asarray(xs, float), np.asarray(zs, float)
        T, g = self.T, self.g
        th = np.arctan2(zs - 768.0, xs - 768.0)
        ok = (T["rim"].R(th) - np.hypot(xs - 768.0, zs - 768.0) - T["rim"].W(th)) > rim + r
        ok &= np.hypot(xs - self.cap["pos"][0], zs - self.cap["pos"][1]) > self.cap["pad"] + 25.0
        w = g.nearest(self.W, xs, zs)
        if water == "dry":
            ok &= w < 0.02
        elif water == "shallow":
            ok &= (w >= 0.02) & (w <= 0.45)
        ok &= g.nearest(self.sl, xs, zs) <= slope
        ok &= g.nearest(T["road_edge"], xs, zs) > r + road
        ok &= self.kp.strip_clear(xs, zs) > r + strip
        ok &= self.kp.site_clear(xs, zs, "pad") > pad
        for c in self.rooms:
            ok &= fr.room_sdf(c, xs, zs)[0] > 1.0 + r
        isl = T["lake"]["island"]
        ok &= np.hypot(xs - isl["center"][0], zs - isl["center"][1]) > isl["radius"] + r
        for x_, z_, r_ in self.trees if len(self.trees) else ():
            ok &= np.hypot(xs - x_, zs - z_) > r_ + r + 0.8
        return ok

    def room(self, x, z, r=0.0):
        return any(fr.room_sdf(c, np.array([x]), np.array([z]))[0][0] < r + 1.0 for c in self.rooms)

    # -- solid spacing
    def _cell(self, x, z):
        return int(x // 6), int(z // 6)

    def clear_of_solids(self, x, z, r):
        cx, cz = self._cell(x, z)
        return not any(math.hypot(x - a, z - b) < r + rr + 0.5 for i in (-1, 0, 1) for j in (-1, 0, 1)
                       for a, b, rr in self.solid.get((cx + i, cz + j), ()))

    def add_solid(self, x, z, r):
        self.solid.setdefault(self._cell(x, z), []).append((x, z, r))

    # -- builders
    def rock(self, name, x, z, sc, yaw=None):
        r0, top = ROCK[name]
        gy = self.ground(x, z)
        o = {"id": name, "kind": "rock", "pos": [r2(x), r2(z)], "y": r2(gy),
             "yaw": r2(self.rng.uniform(0, 6.28) if yaw is None else yaw), "scale": r2(sc),
             "collision": {"shape": "circle", "r": r2(r0 * sc), "solid": True, "y0": r2(gy - 1.0), "y1": r2(gy + top * sc)},
             "src": "proc"}
        self.out.append(o)
        self.add_solid(x, z, r0 * sc)
        return o

    def bush(self, name, x, z, sc):
        gy = self.ground(x, z)
        self.out.append({"id": name, "kind": "bush", "pos": [r2(x), r2(z)], "y": r2(gy), "yaw": r2(self.rng.uniform(0, 6.28)),
                         "scale": r2(sc), "collision": {"shape": "circle", "r": r2(0.8 * sc), "solid": False, "slow": 0.6},
                         "src": "proc"})

    def plant(self, name, x, z, sc, y=None, kind="decor"):
        self.out.append({"id": name, "kind": kind, "pos": [r2(x), r2(z)], "y": r2(self.ground(x, z) if y is None else y),
                         "yaw": r2(self.rng.uniform(0, 6.28)), "scale": r2(sc), "collision": None, "src": "proc"})

    def crystal(self, x, z):
        rng = self.rng
        name = str(rng.choice(list(CRYSTAL), p=[0.5, 0.35, 0.15]))
        r0, top = CRYSTAL[name]
        sc = float(rng.uniform(0.8, 1.2))
        gy = self.ground(x, z)
        col = {"shape": "circle", "r": r2(r0 * sc), "solid": True, "y0": r2(gy - 0.5), "y1": r2(gy + top * sc)}
        self.out.append({"id": name, "kind": "rock", "pos": [r2(x), r2(z)], "y": r2(gy), "yaw": r2(rng.uniform(0, 6.28)),
                         "scale": r2(sc), "collision": col, "src": "proc"})
        self.add_solid(x, z, r0 * sc)

    # -- candidates
    def uniform(self, n, lo=40.0, hi=1496.0):
        return self.rng.uniform(lo, hi, (n, 2))

    def spaced(self, pts, gap, want):
        out = []
        for p in pts:
            if all(math.hypot(p[0] - o[0], p[1] - o[1]) > gap for o in out):
                out.append(p)
            if len(out) >= want:
                break
        return out


CLIFF_GAP = 9.0  # fewer, larger pieces (was 5 m apart at scale 1): scale 1.2-1.6, partly sunk into the slope


def _piece_scale(x, z):
    """1.2-1.6 from the position (no RNG draw)."""
    return 1.2 + 0.4 * ((math.sin(x * 12.9898 + z * 78.233) * 43758.5453) % 1.0)


def cliffs(P):
    """Cliff pieces (`cliff_wall` / `cliff_wall_b`, front downhill, y = ground - 0.4) on every riser steeper than 52 deg, with
    `cliff_corner` where the run turns or ends. Returns the pieces [(x, z, gx, gz)] after placing the objects."""
    T, g, rng = P.T, P.g, P.rng
    gz, gx = np.gradient(P.H, g.res)
    ok = (P.sl >= CLIFF_SLOPE) & (T["road_edge"] > 3.0) & (P.W < 0.02)
    jj, ii = np.nonzero(ok)
    x, z = (ii + 0.5) * g.res, (jj + 0.5) * g.res
    th = np.arctan2(z - 768.0, x - 768.0)
    keep = (T["rim"].R(th) - np.hypot(x - 768.0, z - 768.0) - T["rim"].W(th)) > 8.0  # the coast cliff is not decorated
    keep &= np.hypot(x - P.cap["pos"][0], z - P.cap["pos"][1]) > P.cap["pad"] + 20.0
    keep &= P.kp.site_clear(x, z, "pad") > 4.0
    keep &= P.kp.strip_clear(x, z) > 8.0
    for c in P.rooms:
        keep &= fr.room_sdf(c, x, z)[0] > 5.0
    idx = np.flatnonzero(keep)
    placed, cell = [], {}
    for k in rng.permutation(idx):
        px, pz = float(x[k]), float(z[k])
        cx, cz = int(px // CLIFF_GAP), int(pz // CLIFF_GAP)
        if any(math.hypot(px - a, pz - b) < CLIFF_GAP for i in (-1, 0, 1) for j in (-1, 0, 1) for a, b, _ in cell.get((cx + i, cz + j), ())):
            continue
        gx_, gz_ = float(gx[jj[k], ii[k]]), float(gz[jj[k], ii[k]])
        cell.setdefault((cx, cz), []).append((px, pz, math.atan2(-gx_, -gz_)))
        placed.append((px, pz, math.atan2(-gx_, -gz_), float(P.H[jj[k], ii[k]])))
        if len(placed) >= 330:
            break
    for px, pz, yaw, gy in placed:
        near = [yy for a, b, yy in (q for i in (-1, 0, 1) for j in (-1, 0, 1) for q in cell.get((int(px // CLIFF_GAP) + i, int(pz // CLIFF_GAP) + j), ()))
                if 0 < math.hypot(px - a, pz - b) < 1.9 * CLIFF_GAP]
        turn = max((abs((yy - yaw + math.pi) % (2 * math.pi) - math.pi) for yy in near), default=0.0)
        if not near or turn > 0.9:
            sc = _piece_scale(px, pz)
            P.out.append({"id": "cliff_corner", "kind": "rock", "pos": [r2(px), r2(pz)], "y": r2(gy - 0.55 * sc), "yaw": r2(yaw),
                          "scale": r2(sc), "collision": {"shape": "circle", "r": r2(2.0 * sc), "solid": True}, "src": "cliff"})
        else:
            wid = "cliff_wall" if rng.random() < 0.5 else "cliff_wall_b"
            sc = _piece_scale(px, pz)
            P.out.append({"id": wid, "kind": "rock", "pos": [r2(px), r2(pz)], "y": r2(gy - 0.55 * sc), "yaw": r2(yaw), "scale": r2(sc),
                          "collision": {"shape": "box", "size": [r2(v * sc) for v in CLIFF_BOX[wid][0]],
                                        "offset": [r2(v * sc) for v in CLIFF_BOX[wid][1]], "solid": True}, "src": "cliff"})
    return placed


def spires(P, pieces, want=70):
    """`rock_spire` along the riser tops (3 m back) and feet (3 m out)."""
    rng = P.rng
    n = 0
    for k in rng.permutation(len(pieces)):
        if n >= want:
            break
        px, pz, yaw, _ = pieces[k]
        side = 1.0 if rng.random() < 0.5 else -1.0
        d = rng.uniform(2.6, 4.0) * side
        x, z = px + math.sin(yaw) * d, pz + math.cos(yaw) * d
        sc = float(rng.uniform(0.9, 1.8))
        if P.filt([x], [z], 0.8 * sc, slope=48.0)[0] and P.clear_of_solids(x, z, 0.8 * sc):
            P.rock("rock_spire", x, z, sc)
            n += 1


def rock_group(P, x, z, kinds, p, n, spread=2.8, scale=(0.8, 1.7)):
    rng = P.rng
    for i in range(n):
        a, d = rng.uniform(0, 6.28), (0.0 if i == 0 else rng.uniform(1.2, spread))
        name = str(rng.choice(kinds, p=p))
        sc = float(rng.uniform(*scale))
        if name in ("rock_mossy_cluster",):
            sc = min(sc, 1.4)
        px, pz = x + d * math.cos(a), z + d * math.sin(a)
        r = ROCK[name][0] * sc
        if P.filt([px], [pz], r, slope=46.0, road=2.2)[0] and P.clear_of_solids(px, pz, r):
            P.rock(name, px, pz, sc)


def rocks(P, pieces):
    rng, T, g = P.rng, P.T, P.g
    kinds = ["rock_large", "rock_medium", "rock_small", "rock_mossy_cluster", "boulder_river"]
    # outcrops on slopes
    pts = P.uniform(60000)
    ok = P.filt(pts[:, 0], pts[:, 1], 1.0, slope=44.0) & (g.nearest(P.sl, pts[:, 0], pts[:, 1]) >= 14)
    for x, z in P.spaced(pts[ok], 24.0, 85):
        rock_group(P, x, z, kinds, [0.2, 0.3, 0.2, 0.2, 0.1], int(rng.integers(2, 5)))
    # moss boulders on the valley floor
    pts = P.uniform(40000)
    ok = P.filt(pts[:, 0], pts[:, 1], 1.0, slope=12.0)
    for x, z in P.spaced(pts[ok], 30.0, 70):
        rock_group(P, x, z, kinds, [0.1, 0.2, 0.25, 0.4, 0.05], int(rng.integers(1, 4)), 2.2, (0.7, 1.4))
    # at the feet of the cliffs
    for k in rng.permutation(len(pieces))[:130]:
        px, pz, yaw, _ = pieces[k]
        d = rng.uniform(4.0, 8.0)
        rock_group(P, px + math.sin(yaw) * d, pz + math.cos(yaw) * d, kinds, [0.3, 0.3, 0.1, 0.25, 0.05], int(rng.integers(1, 3)), 2.0)
    # lake shore
    lk = T["lake"]
    for a in np.linspace(0, 2 * math.pi, 64, endpoint=False):
        if rng.random() > 0.3:
            continue
        rr = float(lk["rn_at"](np.array([lk["center"][0] + lk["radius"] * math.cos(a)]), np.array([lk["center"][1] + lk["radius"] * math.sin(a)]))[0])
        for _ in range(3):
            rr = float(lk["rn_at"](np.array([lk["center"][0] + rr * math.cos(a)]), np.array([lk["center"][1] + rr * math.sin(a)]))[0])
        d = rr + rng.uniform(1.5, 4.5)
        rock_group(P, lk["center"][0] + d * math.cos(a), lk["center"][1] + d * math.sin(a), ["lake_shore_rocks", "boulder_river", "rock_small"],
                   [0.45, 0.35, 0.2], int(rng.integers(1, 3)), 2.0, (0.9, 1.4))
    # streams and brooks
    for st in T["streams"] + T["brooks"]:
        for p in st["pts"][8::13]:
            off = rng.uniform(-1, 1, 2) * 5.5
            rock_group(P, p[0] + off[0], p[1] + off[1], ["boulder_river", "rock_small", "rock_mossy_cluster"], [0.5, 0.3, 0.2],
                       int(rng.integers(1, 3)), 2.0, (0.8, 1.4))
    for pd in T["ponds"]:
        for a in rng.uniform(0, 6.28, 5):
            d = pd["radius"] * 1.25 + rng.uniform(0.5, 3.0)
            rock_group(P, pd["pos"][0] + d * math.cos(a), pd["pos"][1] + d * math.sin(a), ["boulder_river", "rock_small", "rock_mossy_cluster"],
                       [0.4, 0.4, 0.2], 1, 2.0, (0.7, 1.3))
    sw = fr.SWAMP
    for _ in range(14):
        a, d = rng.uniform(0, 6.28), rng.uniform(0.7, 1.15)
        rock_group(P, sw["center"][0] + d * sw["a"] * math.cos(a), sw["center"][1] + d * sw["b"] * math.sin(a), ["rock_mossy_cluster", "rock_small"],
                   [0.6, 0.4], int(rng.integers(1, 3)), 1.8, (0.7, 1.2))


def bushes(P):
    rng, g = P.rng, P.g
    pts = P.uniform(60000)
    ok = P.filt(pts[:, 0], pts[:, 1], 0.9, slope=30.0, road=1.2)
    for x, z in P.spaced(pts[ok], 17.0, 120):
        for _ in range(int(rng.integers(3, 8))):
            a, d = rng.uniform(0, 6.28), rng.uniform(0.0, 5.0)
            px, pz = x + d * math.cos(a), z + d * math.sin(a)
            if P.filt([px], [pz], 0.9, slope=32.0, road=1.2)[0] and P.clear_of_solids(px, pz, 0.6):
                P.bush(str(rng.choice(BUSH, p=BUSH_P)), px, pz, float(rng.uniform(0.8, 1.3)))


def ferns(P):
    rng = P.rng
    pts = P.uniform(60000)
    ok = P.filt(pts[:, 0], pts[:, 1], 0.5, slope=34.0, road=0.8, strip=1.0)
    for x, z in P.spaced(pts[ok], 13.0, 140):
        for _ in range(int(rng.integers(3, 9))):
            a, d = rng.uniform(0, 6.28), rng.uniform(0.0, 4.5)
            px, pz = x + d * math.cos(a), z + d * math.sin(a)
            if P.filt([px], [pz], 0.5, slope=36.0, road=0.8, strip=1.0)[0] and P.clear_of_solids(px, pz, 0.3):
                P.plant("fern", px, pz, float(rng.uniform(0.8, 1.4)))


def reeds(P):
    """Reeds in the shallows and on the banks of the lake, ponds and streams."""
    rng, T = P.rng, P.T
    pts = P.uniform(80000)
    w = P.g.nearest(P.W, pts[:, 0], pts[:, 1])
    th = np.arctan2(pts[:, 1] - 768.0, pts[:, 0] - 768.0)
    inland = (T["rim"].R(th) - np.hypot(pts[:, 0] - 768.0, pts[:, 1] - 768.0)) > 80.0
    shallow_edge = (w >= 0.02) & (w <= 0.5) & _near_water(P, pts, dry=False)
    ok = (shallow_edge | ((w < 0.02) & _near_water(P, pts))) & inland
    ok &= P.filt(pts[:, 0], pts[:, 1], 0.5, water="any", slope=30.0, road=0.8, strip=1.0)
    for x, z in P.spaced(pts[ok], 7.0, 150):
        for _ in range(int(rng.integers(2, 6))):
            a, d = rng.uniform(0, 6.28), rng.uniform(0.0, 2.5)
            px, pz = x + d * math.cos(a), z + d * math.sin(a)
            if P.filt([px], [pz], 0.5, water="any", slope=30.0, road=0.8, strip=1.0)[0] and P.depth(px, pz) <= 0.5:
                P.plant(str(rng.choice(["reeds_01", "reeds_02"])), px, pz, float(rng.uniform(0.9, 1.4)))


def _near_water(P, pts, dry=True):
    """dry: points with water within 4 m; not dry: points with dry ground within 6 m (the shore band of the shallows)."""
    near = np.zeros(len(pts), bool)
    for dx, dz in ((4, 0), (-4, 0), (0, 4), (0, -4)):
        k = 1.0 if dry else 1.5
        w = P.g.nearest(P.W, pts[:, 0] + dx * k, pts[:, 1] + dz * k)
        near |= (w >= 0.02) if dry else (w < 0.02)
    return near


def crystals(P, pieces):
    rng = P.rng
    n_cave = {"cave_goblin": 5, "cave_crystal_1": 11, "cave_crystal_2": 11}
    for c in fr.CAVES:
        d, nv = fr._room_frame(c)
        m = np.array(c["mouth"])
        spots = []
        for _ in range(n_cave[c["id"]]):
            kind = rng.random()
            if kind < 0.55:  # along the side walls
                u, v = rng.uniform(2.0, c["length"] - 2.0), float(rng.choice([-1, 1])) * (c["hw"] - rng.uniform(0.8, 2.0))
            elif kind < 0.8:  # back wall
                u, v = c["length"] - rng.uniform(0.8, 2.0), rng.uniform(-c["hw"] + 3.0, c["hw"] - 3.0)
            else:  # flanking the mouth outside
                u, v = -rng.uniform(1.0, 4.0), float(rng.choice([-1, 1])) * rng.uniform(5.0, 9.0)
            spots.append(m + d * u + nv * v)
        for x, z in spots:
            if (not P.room(x, z) and P.clear_of_solids(x, z, 0.8) and P.g.nearest(P.W, x, z) < 0.02
                    and P.g.nearest(P.T["road_edge"], x, z) > 2.2):  # the room interior is dressed by the cave part file
                P.crystal(x, z)
    feet = [o for o in P.out if o["id"] in ("rock_large", "rock_mossy_cluster", "rock_spire", "boulder_river")]
    n = 0
    for k in rng.permutation(len(feet)):
        if n >= 18:
            break
        o = feet[k]
        a, d = rng.uniform(0, 6.28), o["collision"]["r"] + rng.uniform(1.0, 1.8)
        x, z = o["pos"][0] + d * math.cos(a), o["pos"][1] + d * math.sin(a)
        if P.filt([x], [z], 0.9, slope=38.0, road=2.0)[0] and P.clear_of_solids(x, z, 0.9):
            P.crystal(x, z)
            n += 1
    n = 0
    for k in rng.permutation(len(pieces)):  # cliff niches
        if n >= 14:
            break
        px, pz, yaw, _ = pieces[k]
        d = rng.uniform(2.0, 3.5)
        x, z = px + math.sin(yaw) * d, pz + math.cos(yaw) * d
        if P.filt([x], [z], 0.9, slope=40.0, road=2.0)[0] and P.clear_of_solids(x, z, 0.9):
            P.crystal(x, z)
            n += 1


def swamp_props(P, level):
    """Cattails, lily pads (y = water surface), snags, half-sunk logs and reeds in the Deepwood swamp."""
    rng, sw = P.rng, fr.SWAMP
    c, s = math.cos(sw["yaw"]), math.sin(sw["yaw"])

    def pick(n_try):
        for _ in range(n_try):
            a, rr = rng.uniform(0, 6.28), math.sqrt(rng.random()) * 0.93
            lx, lz = rr * sw["a"] * math.cos(a), rr * sw["b"] * math.sin(a)
            x, z = sw["center"][0] + lx * c - lz * s, sw["center"][1] + lx * s + lz * c
            if P.kp.strip_clear(np.array([x]), np.array([z]))[0] > 5.0:
                yield x, z

    def take(n, cond, build):
        got = 0
        for x, z in pick(400):
            if got >= n:
                break
            if cond(P.depth(x, z)):
                build(x, z)
                got += 1

    take(40, lambda d: d < 0.3, lambda x, z: P.plant(str(rng.choice(["cattail_clump_a", "cattail_clump_b"])), x, z, float(rng.uniform(0.8, 1.3))))
    take(26, lambda d: d >= 0.18, lambda x, z: P.plant(str(rng.choice(["lily_pads_a", "lily_pads_b"])), x, z, float(rng.uniform(0.8, 1.3)),
                                                      y=level))
    take(45, lambda d: d < 0.4, lambda x, z: P.plant(str(rng.choice(["reeds_01", "reeds_02"])), x, z, float(rng.uniform(0.9, 1.4))))
    take(16, lambda d: d < 0.35, lambda x, z: P.plant("fern", x, z, float(rng.uniform(0.8, 1.3))))

    def stump(x, z):
        name = str(rng.choice(list(SNAG)))
        r0, h = SNAG[name]
        sc = float(rng.uniform(0.8, 1.2))
        gy = P.ground(x, z)
        P.out.append({"id": name, "kind": "decor", "pos": [r2(x), r2(z)], "y": r2(gy), "yaw": r2(rng.uniform(0, 6.28)), "scale": r2(sc),
                      "collision": {"shape": "circle", "r": r2(r0 * sc), "solid": True, "y0": r2(gy - 0.5), "y1": r2(gy + h * sc)},
                      "src": "proc"})
        P.add_solid(x, z, r0 * sc)

    take(13, lambda d: d < 0.35, lambda x, z: stump(x, z) if P.clear_of_solids(x, z, 0.7) else None)

    def log(x, z):
        """bog_log_a: centreline at local y 0, so y = the water or ground line; a 7 x 1 box collider when it lies above the water."""
        sc = float(rng.uniform(0.9, 1.2))
        gy, dep = P.ground(x, z), P.depth(x, z)
        col = {"shape": "box", "size": [r2(7.0 * sc), r2(1.0 * sc)], "offset": [0, 0], "solid": True} if dep < 0.15 else None
        P.out.append({"id": "bog_log_a", "kind": "decor", "pos": [r2(x), r2(z)], "y": r2(gy + dep), "yaw": r2(rng.uniform(0, 6.28)),
                      "scale": r2(sc), "collision": col, "src": "proc"})
        if col:
            P.add_solid(x, z, 3.5 * sc)

    take(7, lambda d: d < 0.5, lambda x, z: log(x, z) if P.clear_of_solids(x, z, 3.6) else None)


CAVE_KEEP_M = 45.0  # the later dressing passes stay this far from every cave mouth (terrain and forecourts are lined by the client)
MEADOW_SEED = 7120450 + 31
FLOWERS = ["flowers_white", "flowers_yellow", "flowers_purple"]


def _far_from_caves(x, z, m=CAVE_KEEP_M):
    ok = np.ones(np.shape(x), bool)
    for c in fr.CAVES:
        ok &= np.hypot(x - c["mouth"][0], z - c["mouth"][1]) > m
    return ok


def ledge_plants(P, rng, px, pz, yaw):
    """Moss, ferns and bushes at the foot of a riser piece and on the lip above it. Returns how many were placed."""
    fx, fz = math.sin(yaw), math.cos(yaw)  # downhill
    n = 0
    for d, kind in ((rng.uniform(4.5, 7.0), "foot"), (-rng.uniform(2.5, 4.5), "top")):
        for q in range(2):
            off = float(rng.uniform(-3.5, 3.5))
            mx, mz = px + fx * d - fz * off, pz + fz * d + fx * off
            if P.filt([mx], [mz], 0.9, slope=34.0, road=1.5)[0] and P.clear_of_solids(mx, mz, 0.6) and _far_from_caves(mx, mz):
                u = rng.random()
                if kind == "foot" and q == 0 and u < 0.5:
                    P.plant("forest_moss_mat_a" if rng.random() < 0.5 else "forest_moss_mat_b", mx, mz, float(rng.uniform(1.0, 1.6)))
                elif u < 0.5:
                    P.bush(str(rng.choice(BUSH, p=BUSH_P)), mx, mz, float(rng.uniform(0.8, 1.2)))
                else:
                    P.plant("fern", mx, mz, float(rng.uniform(1.0, 1.6)))
                n += 1
    return n


def risers(P):
    """Terrace and riser faces of 38-52 deg (bare rock splat, not covered by the cliff pieces): `cliff_wall` pieces along the riser
    line, rocks and moss / bushes at the foot. Closest to roads and sites first (what players see). Own RNG stream."""
    T, g = P.T, P.g
    rng = np.random.default_rng(MEADOW_SEED)
    gz, gx = np.gradient(P.H, g.res)
    ok = (P.sl >= 38.0) & (P.sl < CLIFF_SLOPE) & (P.W < 0.02)
    jj, ii = np.nonzero(ok)
    sel = (ii % 2 == 0) & (jj % 2 == 0)
    jj, ii = jj[sel], ii[sel]
    x, z = (ii + 0.5) * g.res, (jj + 0.5) * g.res
    th = np.arctan2(z - 768.0, x - 768.0)
    keep = (T["rim"].R(th) - np.hypot(x - 768.0, z - 768.0) - T["rim"].W(th)) > 12.0
    keep &= np.hypot(x - P.cap["pos"][0], z - P.cap["pos"][1]) > P.cap["pad"] + 20.0
    keep &= (P.kp.site_clear(x, z, "pad") > 4.0) & (P.kp.strip_clear(x, z) > 8.0) & (P.kp.road_clear(x, z) > 4.0) & _far_from_caves(x, z)
    for c in P.rooms:
        keep &= fr.room_sdf(c, x, z)[0] > 8.0
    idx = np.flatnonzero(keep)
    near = np.minimum(P.kp.road_clear(x[idx], z[idx]), np.maximum(P.kp.site_clear(x[idx], z[idx]), 0.0) + 5.0) + rng.uniform(0, 60, len(idx))
    idx = idx[np.argsort(near)]
    prior = [(o["pos"][0], o["pos"][1]) for o in P.out if o["id"].startswith("cliff_")]
    cell = {}
    for a, b in prior:
        cell.setdefault((int(a // CLIFF_GAP), int(b // CLIFF_GAP)), []).append((a, b))
    n_wall = n_rock = n_foot = 0
    for o in [o for o in P.out if o["id"] in ("cliff_wall", "cliff_wall_b") and o.get("src") == "cliff"]:
        if _far_from_caves(o["pos"][0], o["pos"][1]) and rng.random() < 0.6:
            n_foot += ledge_plants(P, rng, o["pos"][0], o["pos"][1], o["yaw"])
    for k in idx:
        if n_wall >= 260:
            break
        px, pz = float(x[k]), float(z[k])
        cx, cz = int(px // CLIFF_GAP), int(pz // CLIFF_GAP)
        if any(math.hypot(px - a, pz - b) < CLIFF_GAP for i in (-1, 0, 1) for j in (-1, 0, 1) for a, b in cell.get((cx + i, cz + j), ())):
            continue
        cell.setdefault((cx, cz), []).append((px, pz))
        gx_, gz_ = float(gx[jj[k], ii[k]]), float(gz[jj[k], ii[k]])
        yaw = math.atan2(-gx_, -gz_)
        gy = float(P.H[jj[k], ii[k]])
        wid = "cliff_wall" if rng.random() < 0.5 else "cliff_wall_b"
        sc = float(rng.uniform(1.2, 1.6))
        size = [r2(CLIFF_BOX[wid][0][0] * sc), r2(CLIFF_BOX[wid][0][1] * sc)]
        P.out.append({"id": wid, "kind": "rock", "pos": [r2(px), r2(pz)], "y": r2(gy - 0.55 * sc), "yaw": r2(yaw), "scale": r2(sc),
                      "collision": {"shape": "box", "size": size, "offset": [r2(CLIFF_BOX[wid][1][0] * sc), r2(CLIFF_BOX[wid][1][1] * sc)], "solid": True},
                      "src": "cliff"})
        n_wall += 1
        fx, fz = math.sin(yaw), math.cos(yaw)  # downhill
        if n_wall % 2 == 0:  # a mass of rock at the foot
            name = "rock_large" if rng.random() < 0.5 else "rock_mossy_cluster"
            rs = float(rng.uniform(1.2, 1.6))
            d = float(rng.uniform(3.0, 5.0))
            rx, rz = px + fx * d, pz + fz * d
            if P.filt([rx], [rz], ROCK[name][0] * rs, slope=46.0, road=2.2)[0] and P.clear_of_solids(rx, rz, ROCK[name][0] * rs) \
                    and _far_from_caves(rx, rz):
                P.rock(name, rx, rz, rs)
                n_rock += 1
        n_foot += ledge_plants(P, rng, px, pz, yaw)
    return n_wall, n_rock, n_foot


def meadows(P):
    """Ground-level dressing in the open meadows around the capital, the outposts and the boss clearing: clumps of ferns, bushes,
    flowers, small rocks and the odd fallen log, outside the pads (roads, camp centres, the fight disc stay clear). Own RNG stream."""
    rng = np.random.default_rng(MEADOW_SEED + 1)
    cnt = {"clumps": 0, "objects": 0}
    for s in P.T["plan"]["sites"]:
        if s["kind"] not in ("capital", "outpost", "boss"):
            continue
        r0 = s["pad"] + 3.0 if s["kind"] != "capital" else P.cap["pad"] + 28.0
        r1 = s["clear"] + 8.0 if s["kind"] != "capital" else s["clear"] + 30.0
        want = {"capital": 40, "outpost": 18, "boss": 18}[s["kind"]]
        a = rng.uniform(0, 2 * math.pi, 4000)
        rr = np.sqrt(rng.uniform(r0 ** 2, r1 ** 2, 4000))
        xs, zs = s["pos"][0] + rr * np.cos(a), s["pos"][1] + rr * np.sin(a)
        ok = P.filt(xs, zs, 1.0, slope=22.0, road=3.0, pad=2.0) & _far_from_caves(xs, zs)
        ok &= np.array([P.extra.size == 0 or float(np.hypot(P.extra[:, 0] - px, P.extra[:, 1] - pz).min()) > 3.5 for px, pz in zip(xs, zs)])
        centres = P.spaced(np.column_stack([xs[ok], zs[ok]]), 7.0 if s["kind"] != "capital" else 9.0, want)
        for cx_, cz_ in centres:
            cnt["clumps"] += 1
            for i in range(int(rng.integers(4, 9))):
                d, aa = (0.0 if i == 0 else rng.uniform(0.6, 3.6)), rng.uniform(0, 6.28)
                px, pz = cx_ + d * math.cos(aa), cz_ + d * math.sin(aa)
                if not (P.filt([px], [pz], 0.5, slope=26.0, road=2.5, pad=2.0)[0] and _far_from_caves(px, pz)
                        and (P.extra.size == 0 or float(np.hypot(P.extra[:, 0] - px, P.extra[:, 1] - pz).min()) > 2.0)):
                    continue
                u = rng.random()
                if u < 0.42:
                    P.plant("fern", px, pz, float(rng.uniform(0.9, 1.5)))
                elif u < 0.62:
                    P.bush(str(rng.choice(BUSH, p=BUSH_P)), px, pz, float(rng.uniform(0.8, 1.3)))
                elif u < 0.84:
                    P.plant(str(rng.choice(FLOWERS)), px, pz, float(rng.uniform(1.0, 1.6)))
                elif u < 0.95:
                    rs = float(rng.uniform(0.7, 1.3))
                    nm = "rock_small" if rng.random() < 0.6 else "rock_mossy_cluster"
                    if P.clear_of_solids(px, pz, ROCK[nm][0] * rs):
                        P.rock(nm, px, pz, min(rs, 1.0) if nm == "rock_mossy_cluster" else rs)
                else:
                    sc = float(rng.uniform(0.8, 1.1))
                    if P.clear_of_solids(px, pz, 3.6 * sc) and P.filt([px], [pz], 3.6 * sc, slope=14.0, road=3.0, pad=2.0)[0]:
                        gy = P.ground(px, pz)
                        P.out.append({"id": "bog_log_a", "kind": "decor", "pos": [r2(px), r2(pz)], "y": r2(gy - 0.1), "yaw": r2(rng.uniform(0, 6.28)),
                                      "scale": r2(sc), "collision": {"shape": "box", "size": [r2(7.0 * sc), r2(1.0 * sc)], "offset": [0, 0], "solid": True,
                                                                     "y0": r2(gy - 0.3), "y1": r2(gy + 1.2 * sc)}, "src": "proc"})
                        P.add_solid(px, pz, 3.5 * sc)
                cnt["objects"] += 1
    return cnt


def harden(P, road_margin=0.6, strip_margin=1.5):
    """Last pass, whatever the RNG did: drop every solid rock / crystal (not the cliff pieces) whose collider reaches a road or trail
    (the real polylines plus width plus margin, not the edge raster) or a crossing / deck end. A post-filter, so the RNG stream
    (and with it every other object) stays as it was."""
    idx, rad = [], []
    for i, o in enumerate(P.out):
        c = o.get("collision")
        if o["kind"] != "rock" or o.get("src") == "cliff" or not c or not c.get("solid", True):
            continue
        idx.append(i)
        rad.append(c["r"] if c["shape"] == "circle" else math.hypot(*c["size"]) / 2)
    if not idx:
        return 0
    xs = np.array([P.out[i]["pos"][0] for i in idx])
    zs = np.array([P.out[i]["pos"][1] for i in idx])
    rad = np.array(rad)
    bad = (P.kp.road_clear(xs, zs) < rad + road_margin) | (P.kp.strip_clear(xs, zs) < rad + strip_margin)
    drop = {idx[k] for k in np.flatnonzero(bad)}
    P.out[:] = [o for i, o in enumerate(P.out) if i not in drop]
    return len(drop)


def fords(P):
    """Ford stones where a road or trail crosses a stream; (objects, water.json ford records). Long axis across the water."""
    T, g = P.T, P.g
    out, rec, spots = [], [], []
    for st in T["streams"]:
        pts = st["pts"]
        for rd in T["roads"]:
            d = dist_to_polyline(pts[:, 0], pts[:, 1], rd["pts"])
            k = int(np.argmin(d))
            if d[k] < rd["width"] / 2 + 1.0:
                spots.append((st, k))
    for st in T["streams"]:  # shallow reaches as stepping stones
        for f in (0.2, 0.5, 0.8):
            k = int(len(st["pts"]) * f)
            if not spots or all(math.dist(st["pts"][k], s["pts"][j]) > 60 for s, j in spots):
                spots.append((st, k))
    for st, k in spots[:6]:
        pts = st["pts"]
        t = pts[min(k + 2, len(pts) - 1)] - pts[max(k - 2, 0)]
        t = t / np.hypot(*t)
        n = np.array([-t[1], t[0]])
        p = pts[k]
        if P.kp.strip_clear(np.array([p[0]]), np.array([p[1]]))[0] < 10.0:
            continue
        y = float(st["S"][k]) - 0.3
        sid = f"ford_{len(rec) + 1}"
        out.append({"id": "ford_stones", "kind": "decor", "pos": [r2(p[0]), r2(p[1])], "y": r2(y), "yaw": r2(math.atan2(-n[1], n[0])),
                    "scale": [1.5, 1.0, 1.0], "collision": None, "src": "layout", "ford": sid})
        rec.append({"id": sid, "river": st["id"], "pos": [r2(p[0]), r2(p[1])], "length": 7, "depth": 0.4, "surface": r2(st["S"][k])})
    return out, rec


def scatter(T, kp, trees, sl, rng, extra=(), log=None):
    """All D-64 decoration. `extra` = the part objects (kept clear by the meadow dressing). Returns (objects, ford records)."""
    P = Placer(T, kp, trees, sl, rng, extra)
    pieces = cliffs(P)
    spires(P, pieces)
    rocks(P, pieces)
    crystals(P, pieces)
    swamp_props(P, T["swamp"]["level"])
    bushes(P)
    ferns(P)
    reeds(P)
    main_rng, P.rng = P.rng, np.random.default_rng(MEADOW_SEED + 2)  # the shared stream (shrooms, lanterns) must not see these passes
    r_stats, m_stats = risers(P), meadows(P)
    P.rng = main_rng
    dropped = harden(P)
    near = lambda o: any(math.hypot(o["pos"][0] - c["mouth"][0], o["pos"][1] - c["mouth"][1]) < 30.0 for c in fr.CAVES)
    cave_pruned = [o for o in P.out if near(o)]  # the cave part files own everything within 30 m of a mouth
    P.out[:] = [o for o in P.out if not near(o)]
    if log:
        log(f"riser dressing (walls, rocks, foot plants) {r_stats}, meadow dressing {m_stats}, rocks dropped off roads / deck ends {dropped}, generator objects pruned within 30 m of a cave mouth {len(cave_pruned)}")
    objs, rec = fords(P)
    return P.out + objs, rec
