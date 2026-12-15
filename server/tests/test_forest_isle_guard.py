"""Regression guard on the COMMITTED forest_isle map (shared/world/forest_isle): fails when one of its contracts drifts.
Static: the 23 required POIs, the flat capital, deck ramps and deck ends, no tree on a road, pad or near the capital.
Dynamic: a tick-level walking bot (server/tools/walk_bot.py) drives a real World from player_spawn along the road / trail
polylines of features.json to the sites, with no falls and no long stalls. A quick subset runs by default; the walk to every
outpost, camp, the boss site and the crypt is marked slow (`pytest -m slow`)."""
import json
import math
import sys
from pathlib import Path

import pytest

from conftest import ROOT
from haelion_server.world.terrain import Terrain, TerrainRules
from test_data import REAL

sys.path.insert(0, str(ROOT / "server" / "tools"))
import walk_bot  # noqa: E402

MAP = ROOT / "shared" / "world" / "forest_isle"
LAYOUT = ROOT / "tools" / "worldgen" / "forest_layout.json"
pytestmark = pytest.mark.skipif(not (MAP / "meta.json").is_file(), reason="forest_isle map not generated")
RULES = TerrainRules(40, 0.1, 0.9, 1.2, 0.6, 0.7, 0.0)
QUICK = ("outpost_ravine", "bandit_treecamp", "outpost_deepwood")  # the ravine, tree-platform and hill-ramp routes
MAX_STALL_TICKS = 40  # 2 s without moving
SPEED_SLACK = 1.35  # walking time allowed over length / move_speed


@pytest.fixture(scope="module")
def feat():
    return json.loads((MAP / "features.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def terrain():
    return Terrain.load(MAP, RULES)


def test_required_pois_exist(feat):
    lay = json.loads(LAYOUT.read_text(encoding="utf-8"))
    ids = {p["id"] for p in feat["pois"]}
    assert len(lay["required_poi_ids"]) == 23
    assert not [i for i in lay["required_poi_ids"] if i not in ids]


def test_capital_pad_is_flat_at_capital_ground_y(feat, terrain):
    cap = next(p["pos"] for p in feat["pois"] if p["id"] == "capital")
    ys = [terrain.height(cap[0] + r * math.cos(a), cap[1] + r * math.sin(a))
          for r in (0, 15, 30, 45, 58) for a in [k * math.pi / 6 for k in range(12)]]
    assert max(abs(y - feat["capital_ground_y"]) for y in ys) <= 0.05, (min(ys), max(ys), feat["capital_ground_y"])


def test_decks_load_and_every_ramp_is_walkable(terrain):
    bal = json.loads((REAL / "balance.json").read_text(encoding="utf-8"))
    assert terrain.decks is not None and len(terrain.decks.surfaces) >= 10
    assert terrain.decks.steepest_deg() <= bal["deck"]["max_slope_deg"]


def test_deck_ends_that_meet_the_ground_are_mountable(terrain):
    """A crossing's two ends (and a tree-camp ramp's foot) must sit within the step limit of dry ground, else a walker cannot
    get on: the first strip point may be at most 0.4 m from the terrain (STEP_UP is 0.5 m)."""
    bad = []
    for sf in json.loads((MAP / "decks.json").read_text(encoding="utf-8"))["surfaces"]:
        if sf["kind"] != "strip":
            continue
        for e in [p for p, k in zip((sf["pts"][0], sf["pts"][-1]), sf["ends"]) if k == "open"]:  # a linked end meets a deck
            gy = terrain.height(e[0], e[2])
            if abs(e[1] - gy) > 0.4 or terrain.depth(e[0], e[2]) > 0.05:
                bad.append((sf["id"], round(e[1] - gy, 2)))
    assert not bad, bad


def test_no_tree_on_a_road_pad_or_near_the_capital(feat):
    cap = next(p["pos"] for p in feat["pois"] if p["id"] == "capital")
    trees = [o for o in json.loads((MAP / "objects.json").read_text(encoding="utf-8"))["objects"] if o["kind"] == "tree"]
    assert len(trees) >= 350  # D-64: open ridges, 350-420 trees
    for t in trees:
        x, z = t["pos"]
        r = t["collision"]["r"]
        assert math.hypot(x - cap[0], z - cap[1]) >= 130, t
        for pd in feat["pads"] if t["src"] == "proc" else ():  # the tree-camp trunks stand on their own pad by design
            assert math.hypot(x - pd["center"][0], z - pd["center"][1]) >= pd["radius"] + r, t
        for rd in feat["roads"]:
            assert min(math.hypot(x - s[0], z - s[1]) for s in rd["samples"]) >= rd["width"] / 2 + r, (rd["id"], t)


def _walk(feat, sid):
    realm, world, p = walk_bot.world_with_player()
    start = (p.x, p.z)
    nodes, adj, s = walk_bot.graph(feat, start)
    pos = walk_bot.sites(feat)[sid]
    path = [start] + walk_bot.route(nodes, adj, s, pos)
    length = sum(math.dist(a, b) for a, b in zip(path, path[1:]))
    limit = int(length / world.data.balance["player"]["move_speed_mps"] * realm.tick_rate * SPEED_SLACK) + 40
    r = walk_bot.walk(realm, world, p, path, max_ticks=limit)
    assert r["left_m"] <= walk_bot.ARRIVE_M, (sid, "did not arrive", r, p.x, p.z)
    assert not r["falls"], (sid, "fell", r["falls"][:3])
    assert r["worst_still_ticks"] <= MAX_STALL_TICKS, (sid, "stalled", r)


@pytest.mark.parametrize("sid", QUICK)
def test_bot_walks_the_roads_to_a_site(feat, sid):
    _walk(feat, sid)


@pytest.mark.slow
@pytest.mark.parametrize("sid", [s for s in (walk_bot.sites(walk_bot.features()) if (MAP / "features.json").is_file() else ())
                                 if s not in QUICK])
def test_bot_walks_the_roads_to_every_other_site(feat, sid):
    _walk(feat, sid)


def test_thirty_bots_on_the_island_fit_the_tick_budget():
    """Load guard (server/tools/bench_forest.py): 30 bots wandering and fighting camps cost about 4-5 ms per 50 ms tick; the
    bounds (mean 15 ms, p95 25 ms) leave a wide margin and still catch deck / profile-collider regressions."""
    import bench_forest
    res = bench_forest.run(30, 400, seed=1, at_camps=True)
    assert res["tick_mean_ms"] < 15 and res["tick_p95_ms"] < 25, res


def _capital_deck_ids():
    path = MAP / "decks.json"
    return {s["id"] for s in json.loads(path.read_text(encoding="utf-8"))["surfaces"]} if path.is_file() else set()


@pytest.mark.slow
@pytest.mark.skipif("capital_ramp_9" not in _capital_deck_ids(), reason="capital part not merged into the map")
@pytest.mark.parametrize("target,min_above", [("capital_ramp_9", 67.5), ("capital_plaza", 35.5), ("capital_pad_0", 22.5)])
def test_bot_climbs_the_capital_ramp_to_the_top_plaza_and_hall(feat, target, min_above):
    """From player_spawn on the ground, a tick-level walk up the capital's spiral ramp (route found with the server's own deck
    step rules) reaches the top ramp (y about 70 m over the pad), the plaza and the hall pad: standing on a deck, no fall."""
    realm, world, p = walk_bot.world_with_player()
    path = walk_bot.deck_route(world, (p.x, p.z), {target})
    length = sum(math.dist(a, b) for a, b in zip(path, path[1:]))
    limit = int(length / world.data.balance["player"]["move_speed_mps"] * realm.tick_rate * SPEED_SLACK) + 80
    r = walk_bot.walk(realm, world, p, path, max_ticks=limit)
    assert r["left_m"] <= walk_bot.ARRIVE_M and not r["falls"], (target, r)
    assert p.deck is not None and p.fy >= feat["capital_ground_y"] + min_above, (target, p.deck, p.fy)
