"""World layout as the server sees it (collision objects, slope, water): the places the game sends players to can be
walked to from the spawn, and the region ground / roads / decor data is validated."""
import functools
import json
import math
import time
from collections import deque
from pathlib import Path

import pytest

from conftest import DATA, poi
from haelion_server.data import DataError, load_game_data
from haelion_server.world.entities import PLAYER_RADIUS
from haelion_server.world.region import Region
from test_data import data_dir  # noqa: F401

STEP = 1.0
REGION = Region.from_data(DATA.regions["haelion"], DATA.terrains["haelion"])
NEIGHBOURS = tuple((dx, dz) for dx in (-1, 0, 1) for dz in (-1, 0, 1) if dx or dz)


def _free(x, z):
    return not REGION.blocked(x, z, PLAYER_RADIUS)


@functools.cache
def _reachable(start):
    """Flood fill on a 1 m grid (the slope raster's resolution: a coarser grid jumps over or lands on 1 m steep cells);
    a step is allowed like in `Region.move`: not blocked, inside the world edge, slope and water rules."""
    t = REGION.terrain
    c0 = (round(start[0] / STEP), round(start[1] / STEP))
    seen, todo = {c0}, deque([c0])
    while todo:
        c = todo.popleft()
        for dx, dz in NEIGHBOURS:
            n = (c[0] + dx, c[1] + dz)
            x, z = n[0] * STEP, n[1] * STEP
            if n in seen or not _free(x, z) or not t.can_step(c[0] * STEP, c[1] * STEP, x, z, True):
                continue
            seen.add(n)
            todo.append(n)
    return seen


def _walk_exists(start, goal):
    cells = _reachable(start)
    gx, gz = round(goal[0] / STEP), round(goal[1] / STEP)
    return any((gx + i, gz + j) in cells for i in range(-2, 3) for j in range(-2, 3))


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
