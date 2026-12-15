"""Cave frame, terrain sampling and part-file writer of the three forest_isle caves (C-081, D-64). No Blender needed:

    python tools/blender/hae/forest_caves_geo.py          # writes tools/worldgen/parts/forest_isle/cave_*.json

Local cave frame (u, v): origin = the cave POI on the ground, v = into the hill (sin yaw, cos yaw), u = (cos yaw, -sin yaw);
heights are relative to the POI ground. The shell GLBs (forest_caves.py) are built in this frame and placed with the cave yaw.
Part files are site-local: world-aligned offsets from the POI, y above the POI ground (tools/worldgen/forest_decks.py).
"""
import json
import math
import random
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
WORLD = ROOT / "shared" / "world" / "forest_isle"
PARTS = ROOT / "tools" / "worldgen" / "parts" / "forest_isle"
PIECES = ["wall", "roof_1", "roof_2", "roof_3"]
CEIL_CLEAR = 9.0
LANE = 1.6

CAVES = {
    "goblin": dict(poi="cave_goblin", vf=20.5, a_max=10.5, mouth=(9.0, 5.6), hc=(6.8, 7.6), dome=3.0, taper=5.0, seed=11, crystals=0, pool=None, fore=13.0),
    "crystal1": dict(poi="cave_crystal_1", vf=3.0, a_max=7.2, mouth=(8.0, 5.2), hc=(5.8, 7.2), dome=4.0, taper=5.0, seed=23, crystals=26, pool=(4.1, 17.0, 1.6)),
    "crystal2": dict(poi="cave_crystal_2", vf=4.0, a_max=7.2, mouth=(8.0, 5.2), hc=(5.8, 7.2), dome=4.0, taper=5.0, seed=37, crystals=26, pool=(-4.1, 16.0, 1.6)),
}


def sstep(x, a, b):
    t = min(1.0, max(0.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


class Terrain:
    def __init__(self):
        meta = json.loads((WORLD / "meta.json").read_text())
        n = meta["width_px"]
        self.res = meta["resolution_m"]
        self.n = n
        lo, hi = meta["height_min"], meta["height_max"]
        self.h = np.fromfile(WORLD / "height.r16", "<u2").reshape(n, n).astype(np.float64) / 65535 * (hi - lo) + lo

    def at(self, x, z):
        fx, fz = x / self.res - 0.5, z / self.res - 0.5
        i, j = int(math.floor(fx)), int(math.floor(fz))
        i, j = min(max(i, 0), self.n - 2), min(max(j, 0), self.n - 2)
        a, b = fx - i, fz - j
        h = self.h
        return h[j, i] * (1 - a) * (1 - b) + h[j, i + 1] * a * (1 - b) + h[j + 1, i] * (1 - a) * b + h[j + 1, i + 1] * a * b


_TERRAIN = []


def terrain():
    if not _TERRAIN:
        _TERRAIN.append(Terrain())
    return _TERRAIN[0]


class Cave:
    def __init__(self, key):
        self.key = key
        cfg = CAVES[key]
        self.__dict__.update(cfg)
        feat = json.loads((WORLD / "features.json").read_text())
        poi = next(p for p in feat["pois"] if p["id"] == cfg["poi"])
        self.pos = poi["pos"]
        self.yaw = poi["yaw"]
        self.gy = poi["ground_y"]
        self.hw = poi["room"]["width_m"] / 2
        self.L = poi["room"]["length_m"]
        self.mouth_w, self.mouth_h = cfg["mouth"]
        self.aM = self.mouth_w / 2
        self.Wp = self.hw + 3.2
        self.Lp = self.L + 3.2
        self.cy, self.sy = math.cos(self.yaw), math.sin(self.yaw)

    def world(self, u, v):
        return self.pos[0] + u * self.cy + v * self.sy, self.pos[1] - u * self.sy + v * self.cy

    def site(self, u, v):
        return u * self.cy + v * self.sy, -u * self.sy + v * self.cy

    def terr(self, u, v):
        x, z = self.world(u, v)
        return terrain().at(x, z) - self.gy

    def dome_fac(self, v):
        d = self.L - v
        if d >= self.dome:
            return 1.0
        return math.sqrt(max(0.0, 1.0 - ((self.dome - d) / self.dome) ** 2))

    def half_w(self, v):
        if v >= self.L:
            return 0.0
        a = self.aM + (self.a_max - self.aM) * sstep(v, self.vf, self.vf + self.taper)
        return a * self.dome_fac(v)

    def slice_of(self, v):
        return min(2, max(0, int((v - self.vf) / (self.Lp - self.vf) * 3)))

    def boulders(self):
        """(u, v, R, H) rocks around the mouth."""
        rng = random.Random(self.seed + 5)
        out = []
        for sgn in (-1, 1):
            out.append((sgn * (self.aM + 3.0 + rng.uniform(0, 0.8)), self.vf - 2.6, rng.uniform(1.2, 1.6), rng.uniform(1.0, 1.5)))
            out.append((sgn * (self.aM + 5.6 + rng.uniform(0, 1.0)), self.vf - 1.6, rng.uniform(0.9, 1.3), rng.uniform(0.8, 1.2)))
        out.append((rng.choice((-1, 1)) * rng.uniform(1.0, 1.8), self.vf - 4.2, 0.0, 0.0))
        return [b for b in out if b[2] > 0]

    def foot_rocks(self):
        """(u, v, R) rocks at the foot of the forecourt cliffs; none without a forecourt."""
        if not getattr(self, "fore", None):
            return []
        rng = random.Random(self.seed + 9)
        out = []
        for sgn in (-1, 1):
            for v in (15.0, 17.5, 19.6):
                R = rng.uniform(0.6, 1.0)
                out.append((sgn * (self.hw + 0.35 - R * 0.35), v + rng.uniform(-0.4, 0.4), R))
            for u in (17.0, 22.0, 27.0, 31.0):
                R = rng.uniform(0.7, 1.1)
                v = self.fore - 2.0
                while self.terr(sgn * u, v) < 0.3:
                    v += 0.05
                out.append((sgn * u, v - R * 0.5, R))
        return out

    def slabs(self):
        """Framing rocks of the mouth: dict(u, v, z0, hx, hy, hz, yaw, lean)."""
        aM, vf, H = self.aM, self.vf, self.mouth_h
        out = []
        for sgn in (-1, 1):
            out.append(dict(u=sgn * (aM + 1.0), v=vf - 0.5, z0=-0.6, hx=1.15, hy=1.3, hz=(H + 1.0) / 2 + 0.3, yaw=sgn * 0.12, lean=-sgn * 0.1))
        out.append(dict(u=0.0, v=vf - 0.45, z0=H + 0.05, hx=aM + 2.0, hy=1.2, hz=0.9, yaw=0.0, lean=0.0))
        return out


def circle(r, y0, y1):
    return [{"shape": "circle", "r": round(r, 2), "solid": True, "y0": round(y0, 2), "y1": round(y1, 2)}]


class Part:
    def __init__(self, cave):
        self.c = cave
        self.objs = []
        self.fixed = []

    def add(self, oid, u, v, yaw=0.0, scale=1.0, r=None, y1=1.0, vis=True, rel=True):
        c = self.c
        x, z = c.site(u, v)
        gy = c.terr(u, v) if vis else 0.0
        ob = {"id": oid, "kind": "decor", "pos": [round(x, 2), round(z, 2)], "y": round(gy, 2), "yaw": round(yaw + (c.yaw if rel else 0.0), 3),
              "scale": scale, "collision": circle(r, gy - 0.5, gy + y1) if r else None}
        if not vis:
            ob["vis"] = False
        self.objs.append(ob)
        if r:
            self.fixed.append((u, v, r))

    def collider(self, u, v, r, y1=CEIL_CLEAR):
        c = self.c
        x, z = c.site(u, v)
        self.objs.append({"id": "cave_collider", "kind": "decor", "pos": [round(x, 2), round(z, 2)], "y": 0.0, "yaw": 0.0, "scale": 1.0,
                          "collision": circle(r, -1.0, y1), "vis": False})


def shell(p):
    c = p.c
    for n in PIECES:
        p.objs.append({"id": f"cave_{c.key}_{n}", "kind": "decor", "pos": [0.0, 0.0], "y": 0.0, "yaw": round(c.yaw, 3), "scale": 1.0, "collision": None})
    v = c.vf + 1.0
    while v < c.L + 0.5:
        a = c.half_w(v)
        for sgn in (-1, 1):
            p.collider(sgn * (a + 0.9), v, 1.5)
        v += 2.0
    p.collider(0.0, c.L + 0.8, 2.6)
    for u, v, R in c.foot_rocks():
        p.collider(u, v, R * 0.8, 3.0)
    aM = c.aM
    u = aM + 1.6
    while u < c.Wp - 0.5:
        for sgn in (-1, 1):
            p.collider(sgn * u, c.vf + 0.9, 1.5)
        u += 2.4
    for sl in c.slabs()[:2]:
        p.collider(sl["u"], sl["v"], 1.25)
    for u, v, R, H in c.boulders():
        p.collider(u, v, R * 0.8, H + 0.5)
    if c.pool:
        pu, pv, pr = c.pool
        for k in range(9):
            a = math.tau * k / 9
            p.collider(pu + (pr + 0.5) * math.cos(a), pv + (pr + 0.5) * math.sin(a), 0.5, 1.0)


def clear_of_lane(p, u, v, r):
    return abs(u) - r >= LANE or v < p.c.vf - 0.5


def free(p, u, v, r):
    return all(math.hypot(u - fu, v - fv) >= r + fr + 0.2 for fu, fv, fr in p.fixed)


def place(p, rng, oid, r, vlo, vhi, side=None, margin=1.4, tries=60, **kw):
    """A prop with a circle collider of radius r at a random free floor spot inside the room, off the central lane."""
    c = p.c
    for _ in range(tries):
        v = rng.uniform(vlo, vhi)
        a = c.half_w(v) - margin - r
        if a < LANE + r:
            continue
        u = rng.uniform(LANE + r, a) * (side if side else rng.choice((-1, 1)))
        if free(p, u, v, r):
            p.add(oid, u, v, rng.uniform(-math.pi, math.pi), r=r, **kw)
            return True
    return False


def crystal_cave(p):
    c = p.c
    rng = random.Random(c.seed + 101)
    lo, hi = c.vf + 2.5, c.L - 2.5
    for oid, r, n in (("crystal_cluster_c", 0.55, 4), ("crystal_cluster_b", 0.45, 8), ("crystal_cluster_a", 0.2, 9)):
        for _ in range(n):
            place(p, rng, oid, r, lo, hi, scale=round(rng.uniform(0.85, 1.25), 2), y1=2.0 if oid.endswith("c") else 1.2)
    if c.pool:
        pu, pv, pr = c.pool
        for k in range(8):
            a = math.tau * (k + rng.uniform(-0.2, 0.2)) / 8
            oid = ("forest_shroom_a", "forest_shroom_b", "forest_shroom_c")[k % 3]
            p.add(oid, pu + (pr + 1.1) * math.cos(a), pv + (pr + 1.1) * math.sin(a), rng.uniform(0, 6.28), scale=round(rng.uniform(1.6, 2.4), 2))
        p.add("forest_shroom_giant_a", -math.copysign(4.4, pu), c.L - 3.8, 0.0, scale=0.7, r=0.7, y1=4.5)
    for oid, r, sc in (("rock_mossy_cluster", 1.3, 1.0), ("rock_medium", 0.8, 1.1), ("rock_medium", 0.8, 0.9)):
        place(p, rng, oid, r * sc, lo, hi - 1.0, scale=sc, y1=1.6)
    for _ in range(6):
        place(p, rng, "forest_shroom_c", 0.1, lo, hi, scale=round(rng.uniform(1.8, 2.6), 2), margin=0.9)


def goblin_den(p):
    c = p.c
    rng = random.Random(c.seed + 202)
    vf, L = c.vf, c.L
    p.add("campfire", 3.4, vf + 4.0, 0.0, r=0.6, y1=0.8)
    p.add("camp_tent", -6.2, vf + 4.3, 0.5, r=1.5, y1=2.3)
    p.add("camp_tent", 6.4, vf + 6.0, -0.7, r=1.5, y1=2.3)
    p.add("haystack", -7.4, vf + 1.8, 0.3, scale=0.8, r=1.2, y1=1.6)
    p.add("fence_post", -8.8, vf + 2.6, 0.0, scale=1.6, r=0.3, y1=2.2)
    p.add("fence_post", -8.8, vf + 5.4, 0.0, scale=1.6, r=0.3, y1=2.2)
    p.add("crate", 7.6, vf + 1.6, 0.4, r=0.5, y1=0.9)
    p.add("crate", 7.5, vf + 2.6, -0.3, scale=0.85, r=0.45, y1=0.8)
    p.add("barrel", 8.4, vf + 2.2, 0.0, r=0.5, y1=1.0)
    p.add("barrel", -3.8, L - 1.8, 0.0, r=0.5, y1=1.0)
    p.add("crate", -3.0, L - 1.5, 0.9, r=0.5, y1=0.9)
    p.add("gold_pile", 2.6, L - 1.5, 0.0, scale=1.4, r=0.5, y1=0.4)
    p.add("loot_bag", 3.8, L - 2.2, 0.6, scale=1.1, r=0.3, y1=0.6)
    for sgn in (-1, 1):
        p.add("crypt_brazier", sgn * (c.aM + 0.4), vf + 1.2, 0.0, scale=1.1, r=0.35, y1=2.2)
    p.add("crypt_brazier", -5.4, L - 2.4, 0.0, scale=1.1, r=0.35, y1=2.2)
    p.add("crypt_brazier", 5.4, L - 2.4, 0.0, scale=1.1, r=0.35, y1=2.2)
    for u, v, yw in ((2.6, vf + 3.0, 0.4), (-2.9, vf + 6.5, 2.1), (4.8, vf + 7.6, 4.0), (-5.6, vf + 7.4, 1.0), (1.3, L - 4.2, 5.0)):
        p.add("cave_bones", u, v, yw, scale=round(rng.uniform(0.9, 1.3), 2))
    for u, v in ((-9.6, vf - 6.0), (9.8, vf - 5.0), (-10.4, vf - 3.0)):
        p.add("camp_tent" if v < vf - 4.5 else "crate", u, v, rng.uniform(-1, 1), r=1.5 if v < vf - 4.5 else 0.5, y1=2.3)
    p.add("barrel", 9.6, vf - 2.6, 0.0, r=0.5, y1=1.0)
    p.add("crate", 10.4, vf - 3.4, 0.7, r=0.5, y1=0.9)
    p.add("campfire", -9.6, vf - 9.0, 0.0, r=0.6, y1=0.8)
    place(p, rng, "rock_medium", 0.8, vf + 2.0, L - 3.0, scale=1.1, y1=1.4)
    place(p, rng, "rock_large", 1.3, vf + 3.0, L - 3.0, scale=1.0, y1=2.2)


def build_part(key):
    c = Cave(key)
    p = Part(c)
    shell(p)
    (goblin_den if key == "goblin" else crystal_cave)(p)
    for u, v, r in p.fixed:
        if abs(u) - r < LANE and c.vf <= v <= c.L - 3.0:
            raise ValueError(f"{key}: prop at u={u:.1f} v={v:.1f} blocks the central lane")
    data = {"site": c.poi, "objects": p.objs}
    PARTS.mkdir(parents=True, exist_ok=True)
    (PARTS / f"{c.poi}.json").write_text(json.dumps(data, indent=1))
    return len(p.objs), len(p.fixed)


if __name__ == "__main__":
    for k in CAVES:
        print(k, build_part(k))
