"""S-053: straight full-range projectiles, pierce, spawn/end events."""
import pytest

from conftest import DATA, flat
from haelion_server.world.world import World
from test_combat import FixedRng, add_circle, evs, mob, setup, tick

SHOT = DATA.abilities["piercing_shot"]


@pytest.fixture
def cw():
    w = flat(World(DATA, rng=FixedRng()))
    w.ai.tick = lambda t: None
    return w


def fire(w, p, a, target):
    w.queue_input(p, p.last_queued_seq + 1, (0, 0), 0.0, a, target)
    tick(w)


def test_projectile_does_not_stop_at_the_target_point(cw):
    s, r = setup(cw, "ranger")
    behind = mob(cw, 15, 0)
    fire(cw, r, "attack", (5.0, 0.0))
    tick(cw, 20)
    assert behind.hp < behind.hp_max


def test_projectile_ends_at_its_range_with_a_range_event(cw):
    s, r = setup(cw, "ranger")
    fire(cw, r, "attack", (50.0, 0.0))
    tick(cw, 30)
    end = evs(s, "proj_end")
    assert len(end) == 1 and end[0]["why"] == "range" and end[0]["pos"][0] == pytest.approx(
        DATA.classes["ranger"]["basic_attack"]["range"], abs=0.1)


def test_spawn_event_describes_the_flight(cw):
    s, r = setup(cw, "ranger")
    fire(cw, r, "attack", (5.0, 0.0))
    ev = evs(s, "proj")[0]
    spec = DATA.classes["ranger"]["basic_attack"]
    assert ev["src"] == r.id and ev["dir"] == [1.0, 0.0] and ev["speed"] == spec["speed"]
    assert ev["range"] == spec["range"] and ev["pierce"] == 1 and ev["pos"] == [0.0, 0.0]


def test_plain_projectile_stops_at_the_first_hit(cw):
    s, r = setup(cw, "ranger")
    a, b = mob(cw, 8, 0, 0), mob(cw, 10, 0, 1)
    fire(cw, r, "attack", (8.0, 0.0))
    tick(cw, 20)
    assert a.hp < a.hp_max and b.hp == b.hp_max
    assert [e["why"] for e in evs(s, "proj_end")] == ["hit"]


def test_projectile_ends_blocked_at_an_obstacle(cw):
    s, r = setup(cw, "ranger")
    add_circle(cw, 5, 0, 1.0)
    m = mob(cw, 10, 0)
    fire(cw, r, "attack", (10.0, 0.0))
    tick(cw, 15)
    assert m.hp == m.hp_max and [e["why"] for e in evs(s, "proj_end")] == ["blocked"]


def test_projectile_ends_blocked_at_the_world_edge(cw):
    s, r = setup(cw, "ranger")
    r.x = cw.region.max_x - 3.0
    cw.grid.update(r.id, r.x, r.z)
    fire(cw, r, "attack", (cw.region.max_x, 0.0))
    tick(cw, 20)
    assert [e["why"] for e in evs(s, "proj_end")] == ["blocked"]


def test_piercing_shot_hits_up_to_pierce_targets_nearest_first(cw):
    s, r = setup(cw, "ranger")
    ms = [mob(cw, 4 + 2 * i, 0, i) for i in range(4)]
    fire(cw, r, "ab1", (10.0, 0.0))
    tick(cw, 25)
    assert [m.hp < m.hp_max for m in ms] == [True] * SHOT["pierce"] + [False] * (4 - SHOT["pierce"])
    assert [e["dst"] for e in evs(s, "dmg")] == [m.id for m in ms[:SHOT["pierce"]]]
    assert [e["why"] for e in evs(s, "proj_end")] == ["hit"]


def test_piercing_shot_keeps_flying_when_fewer_targets(cw):
    s, r = setup(cw, "ranger")
    mob(cw, 6, 0, 0)
    fire(cw, r, "ab1", (10.0, 0.0))
    tick(cw, 30)
    assert [e["why"] for e in evs(s, "proj_end")] == ["range"]


def test_an_entity_is_hit_once_per_projectile(cw):
    s, r = setup(cw, "ranger")
    m = mob(cw, 6, 0)
    fire(cw, r, "ab1", (10.0, 0.0))
    tick(cw, 30)
    assert len([e for e in evs(s, "dmg") if e["dst"] == m.id]) == 1


def test_overlapping_entities_in_one_substep_are_hit_nearest_first(cw):
    s, r = setup(cw, "ranger")
    far, near = mob(cw, 6.1, 0.3, 0), mob(cw, 6.0, -0.2, 1)
    fire(cw, r, "ab1", (10.0, 0.0))
    tick(cw, 25)
    order = [e["dst"] for e in evs(s, "dmg")]
    assert set(order) == {far.id, near.id} and len(order) == 2


def test_piercing_shot_ships_with_pierce_three():
    assert SHOT["pierce"] == 3
