import json
from collections import deque
from pathlib import Path

import pytest

from haelion_server.data import DataError, load_game_data
from haelion_server.world.entities import PLAYER_RADIUS
from haelion_server.world.region import Region
from conftest import DATA
from test_data import data_dir  # noqa: F401

STEP = 0.5


def _reachable(reg: Region) -> set[tuple[int, int]]:
    def cell(p):
        return (round((p[0] - reg.min_x) / STEP), round((p[1] - reg.min_z) / STEP))

    def free(c):
        return not reg.blocked(reg.min_x + c[0] * STEP, reg.min_z + c[1] * STEP, PLAYER_RADIUS)

    nx, nz = round((reg.max_x - reg.min_x) / STEP), round((reg.max_z - reg.min_z) / STEP)
    start = cell(reg.spawn)
    assert free(start)
    seen, q = {start}, deque([start])
    while q:
        cx, cz = q.popleft()
        for n in ((cx + 1, cz), (cx - 1, cz), (cx, cz + 1), (cx, cz - 1)):
            if n not in seen and 0 <= n[0] <= nx and 0 <= n[1] <= nz and free(n):
                seen.add(n)
                q.append(n)
    return seen


def test_city_everything_reachable():
    reg = Region.from_data(DATA.regions["haelion_city"])
    seen = _reachable(reg)

    def reach(p):
        c = (round((p[0] - reg.min_x) / STEP), round((p[1] - reg.min_z) / STEP))
        return c in seen

    assert reach(reg.respawn)
    ex = reg.exit("south_gate")
    assert reach(ex.arrive) and reach((ex.x, ex.z))
    for w in reg.waypoints:
        assert reach((w.x, w.z)), w.id
    npcs = [(k, n["pos"]) for k, n in DATA.npcs.items() if n["region"] == "haelion_city"]
    assert npcs
    for k, pos in npcs:
        assert reach(pos), k


def test_city_house_doors_walkable_and_reachable():
    import math

    reg = Region.from_data(DATA.regions["haelion_city"])
    seen = _reachable(reg)
    doors = [o for o in DATA.regions["haelion_city"]["obstacles"] if o["prop"] == "wall_door"]
    assert len(doors) == 12
    for o in doors:
        x = o["pos"][0] + math.sin(o["yaw"])
        z = o["pos"][1] + math.cos(o["yaw"])
        assert not reg.blocked(x, z, PLAYER_RADIUS), o["pos"]
        assert (round((x - reg.min_x) / STEP), round((z - reg.min_z) / STEP)) in seen, o["pos"]


def test_city_has_ground_roads_decor():
    city = DATA.regions["haelion_city"]
    assert city["ground"] == "terrain_cobble_01"
    assert city["roads"] and city["decor"]
    assert DATA.regions["greenvale"]["ground"] == "terrain_grass_02"


def _broken(data_dir: Path, fn, expect: str) -> None:
    p = data_dir / "regions" / "greenvale.json"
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
    p = data_dir / "regions" / "greenvale.json"
    obj = json.loads(p.read_text(encoding="utf-8"))
    obj["roads"] = [ROAD]
    obj["decor"] = [{"prop": "roof_gable", "pos": [0, 0], "yaw": 0, "scale": 1}]
    p.write_text(json.dumps(obj), encoding="utf-8")
    assert load_game_data(data_dir).regions["greenvale"]["roads"][0]["width"] == 2


def test_greenvale_everything_reachable():
    raw = DATA.regions["greenvale"]
    reg = Region.from_data(raw)
    seen = _reachable(reg)

    def reach(p):
        return (round((p[0] - reg.min_x) / STEP), round((p[1] - reg.min_z) / STEP)) in seen

    points = {"respawn": reg.respawn}
    for e in raw["exits"]:
        points[e["id"]] = e["pos"]
        points[e["id"] + ":arrive"] = e["arrive"]
    for w in reg.waypoints:
        points[w.id] = (w.x, w.z)
    for o in raw["obstacles"]:
        if o["prop"].endswith("_portal"):
            points[o["prop"]] = (o["pos"][0], o["pos"][1] + 2.5)
    for k, n in DATA.npcs.items():
        if n["region"] == "greenvale":
            points[k] = n["pos"]
    for i, m in enumerate(raw["mob_spawns"]):
        points[f"mob_spawn[{i}]"] = m["pos"]
    for name, p in points.items():
        assert reach(p), name


def test_greenvale_budget_and_clear_spawns():
    raw = DATA.regions["greenvale"]
    assert len(raw["obstacles"]) <= 220 and len(raw["decor"]) <= 600
    for m in raw["mob_spawns"]:
        for o in raw["obstacles"]:
            if o["shape"] == "circle":
                near = ((o["pos"][0] - m["pos"][0]) ** 2 + (o["pos"][1] - m["pos"][1]) ** 2) ** 0.5 - o["radius"]
            else:
                dx = max(abs(m["pos"][0] - o["pos"][0]) - o["size"][0] / 2, 0)
                dz = max(abs(m["pos"][1] - o["pos"][1]) - o["size"][1] / 2, 0)
                near = (dx * dx + dz * dz) ** 0.5
            assert near > m["radius"], (m["mob"], o["pos"])
