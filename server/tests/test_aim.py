"""S-051: camera-direction aiming: `target` (ground point) beats `yaw`, range clamp, line of fire of ground circles."""
import dataclasses
import math

import pytest

from conftest import DATA, flat
from haelion_server.world.world import World
from test_combat import FixedRng, add_circle, evs, mob, place, setup, tick

MIN = DATA.balance["combat"]["aim_min_dist_m"]


@pytest.fixture
def cw():
    w = flat(World(DATA, rng=FixedRng()))
    w.ai.tick = lambda t: None
    return w


def act(w, p, a, target=None, yaw=0.0, strafe=False, move=(0, 0)):
    w.queue_input(p, p.last_queued_seq + 1, move, yaw, a, target, strafe)
    tick(w)


def cast_target(s):
    return evs(s, "cast")[-1]["target"]


def test_target_beats_yaw_for_direction(cw):
    s, p = setup(cw)
    act(cw, p, "attack", target=(5.0, 0.0), yaw=math.pi)
    assert p.yaw == pytest.approx(math.pi / 2) and cast_target(s)[0] > 0


def test_null_target_uses_yaw_at_full_range(cw):
    s, p = setup(cw, "ranger")
    act(cw, p, "attack", yaw=math.pi / 2)
    rng = DATA.classes["ranger"]["basic_attack"]["range"]
    assert cast_target(s) == [pytest.approx(rng), pytest.approx(0.0, abs=0.01)]


def test_target_closer_than_min_dist_uses_yaw(cw):
    _, p = setup(cw)
    act(cw, p, "attack", target=(MIN / 2, 0.0), yaw=math.pi)
    assert abs(p.yaw) == pytest.approx(math.pi)


def test_target_just_beyond_min_dist_is_used(cw):
    _, p = setup(cw)
    p.next_attack = 0
    act(cw, p, "attack", target=(MIN + 0.1, 0.0), yaw=math.pi)
    assert p.yaw == pytest.approx(math.pi / 2)


def test_ground_circle_target_is_clamped_to_range(cw):
    s, p = setup(cw, "ranger")
    act(cw, p, "ab2", target=(40.0, 0.0))
    assert cast_target(s) == [DATA.abilities["arrow_rain"]["range"], 0.0]


def test_inside_range_ground_circle_lands_on_the_point(cw):
    s, p = setup(cw, "ranger")
    act(cw, p, "ab2", target=(0.0, 9.0))
    assert cast_target(s) == [0.0, 9.0]


def test_ground_circle_stops_before_a_wall(cw):
    s, p = setup(cw, "ranger")
    cw.region = dataclasses.replace(cw.region, boxes=cw.region.boxes + ((5.9, -5.0, 6.1, 5.0),))
    act(cw, p, "ab2", target=(12.0, 0.0))
    x = cast_target(s)[0]
    assert 5.0 < x < 6.0


def test_ground_circle_stops_before_a_round_obstacle(cw):
    s, p = setup(cw, "ranger")
    add_circle(cw, 6.0, 0.0, 0.5)
    act(cw, p, "ab2", target=(12.0, 0.0))
    assert cast_target(s)[0] < 5.5


def test_ground_circle_stops_at_the_world_edge(cw):
    s, p = setup(cw, "ranger")
    place(cw, p, cw.region.max_x - 5.0, 0.0)
    act(cw, p, "ab2", target=(cw.region.max_x + 10.0, 0.0))
    assert cast_target(s)[0] <= cw.region.max_x


def test_heal_circle_also_stops_before_a_wall(cw):
    s, p = setup(cw, "cleric")
    cw.region = dataclasses.replace(cw.region, boxes=cw.region.boxes + ((3.9, -5.0, 4.1, 5.0),))
    act(cw, p, "ab2", target=(9.0, 0.0))
    assert cast_target(s)[0] < 4.0


def test_projectile_still_stops_at_a_wall(cw):
    _, p = setup(cw, "ranger")
    m = mob(cw, 10, 0)
    cw.region = dataclasses.replace(cw.region, boxes=cw.region.boxes + ((4.9, -5.0, 5.1, 5.0),))
    act(cw, p, "attack", target=(10.0, 0.0))
    tick(cw, 20)
    assert m.hp == m.hp_max


def test_arc_is_blocked_by_a_wall_in_between(cw):
    _, p = setup(cw)
    m = mob(cw, 1.5, 0)
    cw.region = dataclasses.replace(cw.region, boxes=cw.region.boxes + ((0.95, -5.0, 1.05, 5.0),))
    act(cw, p, "attack", target=(1.5, 0.0))
    assert m.hp == m.hp_max


def test_huge_yaw_is_wrapped(cw):
    _, p = setup(cw)
    act(cw, p, "attack", yaw=1e300)
    assert math.isfinite(p.yaw) and -math.pi <= p.yaw <= math.pi


def test_near_target_keeps_the_circle_centre_close_to_the_caster(cw):
    s, p = setup(cw, "cleric")
    act(cw, p, "ab2", target=(0.0, MIN / 2), yaw=math.pi / 2)
    x, z = cast_target(s)
    assert math.hypot(x, z) == pytest.approx(MIN / 2, abs=0.01) and x > 0


def test_strafe_true_faces_the_camera_yaw_while_moving(cw):
    _, p = setup(cw)
    act(cw, p, None, yaw=2.0, strafe=True, move=(1, 0))
    assert p.yaw == pytest.approx(2.0)


def test_no_turn_rate_limit(cw):
    _, p = setup(cw)
    act(cw, p, "attack", target=(0.0, 5.0))
    act(cw, p, "ab1", target=(0.0, -5.0))
    assert abs(p.yaw) == pytest.approx(math.pi)

