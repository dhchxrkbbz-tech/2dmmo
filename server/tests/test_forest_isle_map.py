"""The real generated giant-forest map (shared/world/forest_isle, tools/worldgen/design_forest.py): skipped while it is missing.
Server loaders accept it, deck ramps stay under balance.deck.max_slope_deg, the region loads with it, and every required site is
reachable on foot (coarse grid, slope / water / solid circles; the feet of each root / log crossing are joined by its deck)."""
import json
import math
from collections import deque
from pathlib import Path

import pytest

from conftest import ROOT
from haelion_server.data import load_game_data
from haelion_server.world.terrain import Terrain, TerrainRules
from test_data import REAL

MAP = ROOT / "shared" / "world" / "forest_isle"
LAYOUT = ROOT / "tools" / "worldgen" / "forest_layout.json"
pytestmark = pytest.mark.skipif(not (MAP / "meta.json").is_file(), reason="forest_isle map not generated")
RULES = TerrainRules(40, 0.1, 0.9, 1.2, 0.6, 0.7, 0.0)
CELL = 6.0


@pytest.fixture(scope="module")
def terrain():
    return Terrain.load(MAP, RULES)


def test_decks_load_and_ramps_are_walkable(terrain):
    bal = json.loads((REAL / "balance.json").read_text(encoding="utf-8"))
    assert terrain.decks is not None and len(terrain.decks.surfaces) >= 10
    assert terrain.decks.steepest_deg() <= bal["deck"]["max_slope_deg"]


def test_trees_keep_off_roads_pads_and_the_capital(terrain):
    feat = json.loads((MAP / "features.json").read_text(encoding="utf-8"))
    cap = next(p["pos"] for p in feat["pois"] if p["id"] == "capital")
    objs = json.loads((MAP / "objects.json").read_text(encoding="utf-8"))["objects"]
    trees = [o for o in objs if o["kind"] == "tree" and o["src"] == "proc"]
    assert 400 <= len(trees) <= 500 and {o["id"] for o in trees} <= {f"giant_tree_0{i}" for i in range(1, 5)}
    for t in trees:
        x, z = t["pos"]
        r = t["collision"]["r"]
        assert 0.85 <= t["scale"] <= 1.1 and math.hypot(x - cap[0], z - cap[1]) >= 130
        for pd in feat["pads"]:
            assert math.hypot(x - pd["center"][0], z - pd["center"][1]) >= pd["radius"] + r
        for rd in feat["roads"]:
            assert min(math.hypot(x - s[0], z - s[1]) for s in rd["samples"]) >= rd["width"] / 2 + r


def test_region_loads_with_the_real_map():
    gd = load_game_data(REAL)
    reg = gd.regions["forest_isle"]
    t = gd.terrains["forest_isle"] if hasattr(gd, "terrains") else None
    assert reg["spawn"] and any(c.get("deck") and "y" in c for c in reg["camps"])
    if t is not None:
        assert t.zones.safe_at(*reg["spawn"])


def test_every_site_is_reachable_on_foot(terrain):
    lay = json.loads(LAYOUT.read_text(encoding="utf-8"))
    pois = {p["id"]: p["pos"] for p in json.loads((MAP / "features.json").read_text(encoding="utf-8"))["pois"]}
    meta = json.loads((MAP / "meta.json").read_text(encoding="utf-8"))
    n = int(1536 / CELL)
    solids = {}
    for o in terrain.objects:
        col = o.get("collision")
        for sh in col if isinstance(col, list) else ([col] if col else []):
            if sh["shape"] != "circle" or not sh.get("solid", True):
                continue
            if "profile" in sh:
                r = max(r for y, r in sh["profile"] if y <= sh["y0"] + 2.0)
            else:
                if sh.get("y0", -1e9) > o.get("y", 0) + 1.8 and "y" in o:
                    continue
                r = sh["r"]
            solids.setdefault((int(o["pos"][0] // 24), int(o["pos"][1] // 24)), []).append((o["pos"][0], o["pos"][1], r))

    def free(x, z):
        if terrain.slope_deg(x, z) > RULES.max_slope_deg or terrain.depth(x, z) > 1.8:
            return False
        cx, cz = int(x // 24), int(z // 24)
        return not any(math.hypot(x - a, z - b) < r + 0.6 for i in (-1, 0, 1) for j in (-1, 0, 1)
                       for a, b, r in solids.get((cx + i, cz + j), ()))

    cell = lambda p: (min(int(p[0] / CELL), n - 1), min(int(p[1] / CELL), n - 1))
    ctr = lambda c: ((c[0] + 0.5) * CELL, (c[1] + 0.5) * CELL)
    links = {}
    for d in meta["decks"]:
        if d["kind"] in ("root", "log"):
            a, b = cell(d["feet"][0]), cell(d["feet"][1])
            links.setdefault(a, []).append(b)
            links.setdefault(b, []).append(a)
    start = cell(pois["player_spawn"])
    seen, q = {start}, deque([start])
    while q:
        c = q.popleft()
        x, z = ctr(c)
        nbrs = [(c[0] + i, c[1] + j) for i in (-1, 0, 1) for j in (-1, 0, 1) if i or j]
        for b in nbrs + links.get(c, []):
            if b in seen or not (0 <= b[0] < n and 0 <= b[1] < n):
                continue
            bx, bz = ctr(b)
            if b in links.get(c, []) or (free(bx, bz) and terrain.can_step(x, z, bx, bz, True)):
                seen.add(b)
                q.append(b)
    near = lambda p: any((cell(p)[0] + i, cell(p)[1] + j) in seen for i in range(-3, 4) for j in range(-3, 4))
    assert [s for s in lay["required_poi_ids"] if not near(pois[s])] == []
