import math

import pytest

from conftest import DATA, flat, poi
from haelion_server.world.entities import PLAYER_RADIUS
from haelion_server.world.region import Region

STEP = 5.0 / 20


class FakeSession:
    def __init__(self):
        self.player = None
        self.sent = []

    def send_nowait(self, t, d, rid=None):
        self.sent.append((t, d))

    def snaps(self):
        return [d for t, d in self.sent if t == "snap"]


def char(cid=1, cls="warrior"):
    return {"id": cid, "name": f"c{cid}", "class": cls, "level": 1}


def join(world, cid=1, pos=None):
    s = FakeSession()
    p, state = world.enter(s, char(cid))
    if pos:
        p.x, p.z = pos
        world.grid.update(p.id, *pos)
        p.refresh_sig()
    return s, p, state


def run(world, p, move, n, seq0=1):
    for i in range(n):
        world.queue_input(p, seq0 + i, move, 0.0)
        world.tick(world.tick_no + 1)
    return seq0 + n


def test_enter_leave(world):
    s, p, state = join(world)
    assert p.id in world.players and world.has_char(1)
    assert state["id"] == 1 and state["abilities"] == list(DATA.classes["warrior"]["loadout"]["bar"])
    assert set(state["attributes"]) == {"str", "dex", "int", "vit"} and "attack" in state["derived"]
    assert state["hp"] == state["hp_max"] > 0 and state["pos"] == list(world.region.spawn)
    world.leave(s)
    assert p.id not in world.entities and not world.has_char(1) and s.player is None
    assert p.id not in world.grid.candidates(*world.region.spawn, 1)


def test_mobs_spawned_clear_of_obstacles(world):
    mobs = [e for e in world.entities.values() if e.kind == "mob"]
    assert len(mobs) == 90 and all(not world.region.blocked(m.x, m.z, 0.5) for m in mobs)


@pytest.fixture
def walled(world):
    """The world with a hand-made region instead of the map: a post (circle), a wall (box) and bounds at x = 100."""
    world.region = Region.from_data({
        "id": "walled", "bounds": {"min": [-100, -100], "max": [100, 100]}, "spawn": [0, 0], "respawn": [0, 0],
        "obstacles": [{"prop": "post", "shape": "circle", "pos": [-10, -10], "radius": 0.6, "yaw": 0, "scale": 1},
                      {"prop": "wall", "shape": "box", "pos": [30, -31], "size": [20, 3], "yaw": 0, "scale": 1}],
        "mob_spawns": []})
    return world


def test_input_clamped_acked_and_one_per_tick(world):
    s, p, _ = join(world)
    x0, z0 = p.x, p.z
    world.queue_input(p, 1, (3.0, 4.0), 0.0)
    world.tick(1)
    assert math.hypot(p.x - x0, p.z - z0) == pytest.approx(STEP) and p.ack == 1
    world.queue_input(p, 2, (0.0, 0.0), 0.0)
    world.queue_input(p, 3, (1.0, 0.0), 0.0)
    world.tick(2)
    assert p.ack == 2
    world.tick(3)
    assert p.ack == 3
    world.queue_input(p, 2, (1.0, 0.0), 0.0)
    world.tick(4)
    assert p.ack == 3


def test_input_queue_drops_oldest_when_flooded_within_a_tick(world):
    s, p, _ = join(world)
    for seq in range(1, 7):
        world.queue_input(p, seq, (0.0, 0.0), 0.0)
    world.tick(1)
    assert p.ack == 4


def test_input_flood_signalled(world):
    s, p, _ = join(world)
    results = [world.queue_input(p, i, (0.0, 0.0), 0.0) for i in range(61)]
    assert results[:60] == [True] * 60 and results[60] is False


def test_collision_circle_box_bounds_and_slide(walled):
    world = walled
    s, p, _ = join(world, pos=(-14, -10))
    run(world, p, (1.0, 0.0), 40)
    assert p.x <= -10 - 0.6 - PLAYER_RADIUS + 1e-6 and p.x > -11.1

    s, p, _ = join(world, 2, pos=(30, -26))
    run(world, p, (0.0, -1.0), 30)
    assert p.z == pytest.approx(-30 + 0.5 + PLAYER_RADIUS, abs=1e-6)

    s, p, _ = join(world, 3, pos=(28, -26))
    run(world, p, (1.0, -1.0), 10)
    assert p.x > 28 + 1.0 and p.z >= -29.1

    s, p, _ = join(world, 4, pos=(99, 0))
    run(world, p, (1.0, 0.0), 10)
    assert p.x == pytest.approx(100 - PLAYER_RADIUS)
    run(world, p, (-1.0, 0.0), 1, seq0=100)
    assert p.x < 100 - PLAYER_RADIUS


def test_cannot_tunnel_through_wall_at_full_speed(walled):
    world = walled
    s, p, _ = join(world, pos=(30, -22))
    run(world, p, (0.0, -1.0), 100)
    assert p.z > -30


def test_aoi_full_then_delta_then_gone(world):
    flat(world)  # the haelion map is an island: (95, 95) and (-50, -45) are in the sea
    sa, a, _ = join(world, 1, pos=(95, 95))
    sb, b, _ = join(world, 2, pos=(-50, -45))
    world.tick(1)
    first = sa.snaps()[-1]
    assert [e["id"] for e in first["ents"]] == [a.id] and first["ents"][0]["kind"] == "player"
    assert first["ents"][0]["proto"] == "warrior" and first["gone"] == []

    b.x, b.z = 85, 95
    world.grid.update(b.id, b.x, b.z)
    b.refresh_sig()
    world.tick(2)
    ent = next(e for e in sa.snaps()[-1]["ents"] if e["id"] == b.id)
    assert {"kind", "proto", "pos", "yaw", "hp", "hp_max", "state"} <= set(ent)

    n = len(sa.snaps())
    world.tick(3)
    assert len(sa.snaps()) == n

    run(world, b, (1.0, 0.0), 1)
    delta = next(e for e in sa.snaps()[-1]["ents"] if e["id"] == b.id)
    assert set(delta) == {"id", "pos", "yaw", "state"}  # facing follows the movement direction

    b.x, b.z = 95 - 55, 95
    world.grid.update(b.id, b.x, b.z)
    b.refresh_sig()
    world.tick(world.tick_no + 1)
    assert sa.snaps()[-1]["gone"] == [b.id]


def test_despawn_reports_gone(world):
    sa, a, _ = join(world, 1, pos=(0, 0))
    sb, b, _ = join(world, 2, pos=(5, 0))
    world.tick(1)
    world.leave(sb)
    world.tick(2)
    assert sa.snaps()[-1]["gone"] == [b.id]


def test_aoi_includes_mobs_with_kind(world):
    s, p, _ = join(world, pos=poi("skeleton_warrior_1"))
    world.tick(1)
    kinds = {e["kind"] for e in s.snaps()[0]["ents"]}
    assert kinds == {"player", "mob"}
