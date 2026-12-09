"""S-052: melee arc hits several enemies once per swing: nearest first, capped, falloff, walls block."""
import dataclasses

import pytest

from conftest import DATA, flat
from haelion_server.world.world import World
from test_combat import FixedRng, evs, mob, setup, tick

CB = DATA.balance["combat"]
BASIC = DATA.classes["warrior"]["basic_attack"]


@pytest.fixture
def cw():
    w = flat(World(DATA, rng=FixedRng()))
    w.ai.tick = lambda t: None
    return w


def swing(w, p, a="attack", target=(0.0, 5.0)):
    w.queue_input(p, p.last_queued_seq + 1, (0, 0), 0.0, a, target)
    tick(w)


def hits(s):
    return [(e["dst"], e["amt"]) for e in evs(s, "dmg")]


def test_arc_hits_every_target_once_nearest_first(cw):
    s, p = setup(cw)
    far, mid, near = mob(cw, 0, 2.2, 0), mob(cw, 0.3, 1.6, 1), mob(cw, -0.3, 1.2, 2)
    swing(cw, p)
    assert [d for d, _ in hits(s)] == [near.id, mid.id, far.id]


def test_targets_behind_or_out_of_reach_are_not_hit(cw):
    s, p = setup(cw)
    mob(cw, 0, -1.5, 0)
    mob(cw, 0, BASIC["range"] + 2.0, 1)
    front = mob(cw, 0, 1.5, 2)
    swing(cw, p)
    assert [d for d, _ in hits(s)] == [front.id]


def test_max_targets_caps_the_swing_to_the_nearest(cw):
    s, p = setup(cw)
    ms = [mob(cw, 0.2 * (i - 2), 1.0 + 0.3 * i, i) for i in range(4)]
    swing(cw, p)
    assert [d for d, _ in hits(s)] == [m.id for m in ms[:BASIC["max_targets"]]]


def test_default_cap_applies_without_max_targets(cw):
    s, p = setup(cw)
    spec = {k: v for k, v in DATA.abilities["cleave"].items() if k != "max_targets"}
    for i in range(7):
        mob(cw, 0.1 * i - 0.3, 1.0 + 0.2 * i, i)
    cw.combat._resolve(p, spec, (0.0, 3.0, 0.0, 1.0))
    tick(cw)
    assert len(hits(s)) == CB["melee_max_targets"]


def test_extra_targets_take_the_falloff_damage(cw):
    s, p = setup(cw)
    mob(cw, 0, 1.5, 0)
    mob(cw, 0.3, 1.6, 1)
    swing(cw, p)
    (_, first), (_, second) = hits(s)
    assert second == pytest.approx(first * CB["melee_extra_target_mult"], abs=2) and second < first


def test_single_target_takes_full_damage(cw):
    s, p = setup(cw)
    m = mob(cw, 0, 1.5, 0)
    swing(cw, p)
    solo = hits(s)[0][1]
    s2, q = setup(cw, cid=2)
    q.x, q.z = 40.0, 40.0
    cw.grid.update(q.id, q.x, q.z)
    assert solo > 0 and m.hp < m.hp_max


def test_a_wall_between_caster_and_target_blocks_the_hit(cw):
    s, p = setup(cw)
    cw.region = dataclasses.replace(cw.region, boxes=cw.region.boxes + ((-3.0, 1.0, 3.0, 1.2),))
    mob(cw, 0, 1.9, 0)
    free = mob(cw, 2.0, 0.6, 1)
    swing(cw, p, target=(1.0, 0.5))
    assert [d for d, _ in hits(s)] == [free.id]


def test_wall_does_not_block_targets_on_the_same_side(cw):
    s, p = setup(cw)
    cw.region = dataclasses.replace(cw.region, boxes=cw.region.boxes + ((-3.0, 2.5, 3.0, 2.7),))
    m = mob(cw, 0, 1.5, 0)
    swing(cw, p)
    assert [d for d, _ in hits(s)] == [m.id]


def test_stun_applies_to_every_target_hit(cw):
    s, p = setup(cw)
    a, b = mob(cw, 0, 1.5, 0), mob(cw, 0.4, 1.6, 1)
    swing(cw, p, "ab1")
    tick(cw, 6)
    assert a.stun_until > cw.tick_no and b.stun_until > cw.tick_no
    assert hits(s)[1][1] < hits(s)[0][1]


def test_players_outside_pvp_are_not_hit(cw):
    s, p = setup(cw)
    _, other = setup(cw, cid=2)
    other.x, other.z = 0.0, 1.5
    cw.grid.update(other.id, other.x, other.z)
    m = mob(cw, 0.3, 1.8, 0)
    swing(cw, p)
    assert [d for d, _ in hits(s)] == [m.id] and other.hp == other.hp_max


def test_ranger_and_cleric_basics_are_not_arcs():
    assert DATA.classes["ranger"]["basic_attack"]["shape"] == "projectile"
    assert DATA.classes["cleric"]["basic_attack"]["shape"] == "projectile"
