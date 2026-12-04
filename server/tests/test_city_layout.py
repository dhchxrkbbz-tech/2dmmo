"""World layout as the server sees it (collision objects, slope, water): the places the game sends players to can be
walked to from the spawn, and the region ground / roads / decor data is validated."""
import heapq
import json
import math
import time
from pathlib import Path

import pytest

from conftest import DATA, poi
from haelion_server.data import DataError, load_game_data
from haelion_server.world.entities import PLAYER_RADIUS
from haelion_server.world.region import Region
from test_data import data_dir  # noqa: F401

STEP = 2.0
REGION = Region.from_data(DATA.regions["haelion"], DATA.terrains["haelion"])
NEIGHBOURS = tuple((dx, dz) for dx in (-1, 0, 1) for dz in (-1, 0, 1) if dx or dz)


def _free(x, z):
    return not REGION.blocked(x, z, PLAYER_RADIUS)


def _walk_exists(start, goal, budget=60000):
    """Weighted A* on a 2 m grid; a step is allowed like in `Region.move`: not blocked, slope and water rules."""
    cell = lambda p: (round(p[0] / STEP), round(p[1] / STEP))  # noqa: E731
    g0, goal_c = cell(start), cell(goal)
    heap, best = [(0.0, 0.0, g0)], {g0: 0.0}
    t = REGION.terrain
    while heap and budget:
        _, g, c = heapq.heappop(heap)
        if math.hypot(c[0] - goal_c[0], c[1] - goal_c[1]) <= 2:
            return True
        budget -= 1
        for dx, dz in NEIGHBOURS:
            n = (c[0] + dx, c[1] + dz)
            x, z = n[0] * STEP, n[1] * STEP
            if not (0 < x < 1536 and 0 < z < 1536) or not _free(x, z) \
                    or not t.can_step(c[0] * STEP, c[1] * STEP, x, z, True):
                continue
            ng = g + math.hypot(dx, dz)
            if ng < best.get(n, 1e18):
                best[n] = ng
                heapq.heappush(heap, (ng + 1.5 * math.hypot(n[0] - goal_c[0], n[1] - goal_c[1]), ng, n))
    return False


def test_the_places_of_the_game_are_walkable_from_the_spawn():
    start = tuple(REGION.spawn)
    targets = {"respawn": REGION.respawn}
    targets.update({w.id: (w.x, w.z) for w in REGION.waypoints})
    targets.update({k: n["pos"] for k, n in DATA.npcs.items()})
    targets.update({f"{k}:arrive": d["entrance"]["arrive"] for k, d in DATA.dungeons.items()})
    targets.update({f"mob:{i}": sp["pos"] for i, sp in enumerate(DATA.regions["haelion"]["mob_spawns"])})
    t0 = time.perf_counter()
    missing = [name for name, p in targets.items() if not _walk_exists(start, tuple(p))]
    assert not missing, missing
    assert time.perf_counter() - t0 < 60


def test_every_portal_can_be_reached_within_its_radius():
    for did, d in DATA.dungeons.items():
        ent = d["entrance"]
        near = next(((ent["pos"][0] + dx, ent["pos"][1] + dz) for dx in (-3, -2, 0, 2, 3) for dz in (2, 3, -2, -3, 0)
                     if _free(ent["pos"][0] + dx, ent["pos"][1] + dz) and math.hypot(dx, dz) < ent["radius"]), None)
        assert near is not None, did
    assert _walk_exists(tuple(REGION.spawn), poi("wastes_arrival"))


def _broken(data_dir: Path, fn, expect: str) -> None:
    p = data_dir / "regions" / "crypt_of_whispers.json"
    obj = json.loads(p.read_text(encoding="utf-8"))
    fn(obj)
    p.write_text(json.dumps(obj), encoding="utf-8")
    with pytest.raises(DataError, match=expect):
        load_game_data(data_dir)


ROAD = {"tile": "terrain_dirt_road_01", "from": [0, 0], "to": [10, 0], "width": 2}


@pytest.mark.parametrize("fn,expect", [
    (lambda o: o.__setitem__("ground", "terrain_lava_01"), "'ground' must be one of"),
    (lambda o: o.__setitem__("roads", [{**ROAD, "tile": "grass"}]), "roads\\[0\\]: 'tile' must be one of"),
    (lambda o: o.__setitem__("roads", [{**ROAD, "width": 0}]), "roads\\[0\\].*'width'"),
    (lambda o: o.__setitem__("roads", [{**ROAD, "to": [999, 0]}]), "roads\\[0\\]: 'from' and 'to' must be inside"),
    (lambda o: o.__setitem__("roads", {}), "'roads' must be a list"),
    (lambda o: o.__setitem__("decor", [{"prop": "roof_gable", "pos": [999, 0], "yaw": 0, "scale": 1}]),
     "decor\\[0\\]: 'pos' must be inside bounds"),
    (lambda o: o.__setitem__("decor", [{"prop": "roof_gable", "pos": [0, 0], "yaw": 0, "scale": 0}]),
     "decor\\[0\\].*'scale'"),
    (lambda o: o["obstacles"][0].__setitem__("visual", "no"), "obstacles\\[0\\]: 'visual' must be"),
])
def test_broken_ground_roads_decor(data_dir, fn, expect):
    _broken(data_dir, fn, expect)


def test_valid_roads_accepted(data_dir):
    p = data_dir / "regions" / "crypt_of_whispers.json"
    obj = json.loads(p.read_text(encoding="utf-8"))
    obj["roads"] = [ROAD]
    obj["decor"] = [{"prop": "roof_gable", "pos": [0, 0], "yaw": 0, "scale": 1}]
    p.write_text(json.dumps(obj), encoding="utf-8")
    assert load_game_data(data_dir).regions["crypt_of_whispers"]["roads"][0]["width"] == 2
