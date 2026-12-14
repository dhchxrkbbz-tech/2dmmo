import dataclasses
import math
import time

import pytest

from conftest import DATA, flat
from haelion_server.combat.damage import roll_damage
from haelion_server.world.world import World
from test_combat import FixedRng, HIT, add_circle, evs, place, setup, tick
from test_world import FakeSession, char

MOB = DATA.mobs["skeleton_warrior"]


@pytest.fixture
def aw():
    return flat(World(DATA, rng=FixedRng()))


def mob(world, x, z, i=0, radius=3.0):
    m = world.mobs[i]
    place(world, m, x, z)
    m.home, m.spawn = (x, z), {"pos": [x, z], "radius": radius}
    return m


def player(world, x, z, cid=1):
    s, p = setup(world, "warrior", cid)
    place(world, p, x, z)
    return s, p


def dist(a, b):
    return math.hypot(a.x - b.x, a.z - b.z)


def test_aggro_by_radius(aw):
    s, p = player(aw, 0, 0)
    near, far = mob(aw, 10, 0), mob(aw, 13, 0, 1)
    tick(aw)
    assert near.ai == "chase" and p.id in near.threat
    assert far.ai == "idle" and not far.threat


def test_aggro_by_damage(aw):
    s, p = player(aw, 0, 0)
    m = mob(aw, 25, 0)
    tick(aw)
    assert m.ai == "idle"
    aw.combat._apply(p, m, HIT)
    assert m.threat[p.id] > 0
    tick(aw)
    assert m.ai == "chase"


def test_chase_closes_distance(aw):
    s, p = player(aw, 0, 0)
    m = mob(aw, 10, 0)
    tick(aw, 40)
    assert dist(m, p) < 4.0 and m.state == "move"
    tick(aw, 40)
    assert dist(m, p) <= MOB["attack_range_m"] + 0.1


def test_chase_blocked_by_wall_then_steers_around_circle(aw):
    s, p = player(aw, 0, 0)
    p.hp = p.hp_max = 10 ** 6
    m = mob(aw, 8, 0)
    aw.region = dataclasses.replace(aw.region, boxes=((4.0, -3.0, 5.0, 3.0),))
    for _ in range(200):
        tick(aw)
        assert not (4.0 < m.x < 5.0 and -3.0 < m.z < 3.0)


def test_chase_steers_around_circle(aw):
    s, p = player(aw, 0, 0)
    m = mob(aw, 8, 0)
    m.threat[p.id] = 0.0  # the circle blocks the line of sight: it has to be a fight already
    add_circle(aw, 4.0, 0, 1.0)
    tick(aw, 250)
    assert dist(m, p) <= MOB["attack_range_m"] + 0.1


def test_attack_interval_and_damage(aw):
    s, p = player(aw, 0, 0)
    m = mob(aw, 1.5, 0)
    AI = DATA.balance["ai"]
    windup = round(AI["attack_windup_s"] * aw.tick_rate)
    interval = round(MOB["attack_interval_s"] * AI["attack_interval_mult"] * aw.tick_rate)
    tick(aw)
    cast = evs(s, "cast")[0]
    assert cast == {"k": "cast", "src": m.id, "ab": "attack", "dst": p.id,
                    "windup_ms": round(AI["attack_windup_s"] * 1000)} and p.hp == p.hp_max
    assert not evs(s, "telegraph")
    hit = roll_damage(MOB["attack"], 1.0, p.defense, MOB["level"], 0, DATA.balance["damage"], FixedRng())[0]
    tick(aw, windup)
    assert p.hp == p.hp_max - hit and m.state == "attack"
    assert evs(s, "cast")[0]["src"] == m.id
    tick(aw, interval - windup - 1)
    assert p.hp == p.hp_max - hit
    tick(aw, windup + 1)
    assert p.hp == p.hp_max - 2 * hit
    assert [e["dst"] for e in evs(s, "dmg")] == [p.id, p.id]


def test_iframes_prevent_mob_damage(aw):
    s, p = player(aw, 0, 0)
    mob(aw, 1.5, 0)
    p.iframe_until = 100
    tick(aw, 20)
    assert p.hp == p.hp_max and not evs(s, "dmg") and evs(s, "cast")


def test_leash_returns_invulnerable_and_heals(aw):
    s, p = player(aw, 5, 5)
    m = mob(aw, 5, 0)
    m.home, m.spawn = (-50.0, 0.0), {"pos": [-50, 0], "radius": 0}
    m.hp = 10
    tick(aw)
    assert m.ai == "leash" and not m.threat
    aw.combat._apply(p, m, HIT)
    assert m.hp >= 10 and not evs(s, "dmg")
    tick(aw, 420)
    assert m.ai == "idle" and m.hp == m.hp_max and dist(m, p) > 20
    assert math.hypot(m.x + 50, m.z) <= 1.0


def test_threat_switch_requires_110_percent(aw):
    s1, p1 = player(aw, 0, 0, 1)
    s2, p2 = player(aw, 2, 0, 2)
    m = mob(aw, 1, 0)
    m.ai, m.target, m.threat = "chase", p1.id, {p1.id: 100.0, p2.id: 105.0}
    m.next_attack = 10 ** 6  # no windup in the way of the re-pick
    tick(aw)
    assert m.target == p1.id
    m.threat[p2.id] = 111.0
    tick(aw)
    assert m.target == p2.id


def test_zero_threat_falls_back_to_nearest(aw):
    s1, p1 = player(aw, 0, 0, 1)
    s2, p2 = player(aw, 8, 0, 2)
    m = mob(aw, 4, 0)
    m.ai, m.threat = "chase", {p1.id: 0.0, p2.id: 0.0}
    m.x = 5.5
    aw.grid.update(m.id, m.x, m.z)
    tick(aw)
    assert m.target == p2.id


def test_dead_or_departed_target_resets(aw):
    s, p = player(aw, 0, 0)
    m = mob(aw, 1.5, 0)
    m.home = (6.0, 0.0)
    m.hp = 50
    m.next_attack = 10 ** 6  # no windup in the way of the reset
    tick(aw)
    p.hp = 1
    aw.combat._apply(m, p, HIT)
    assert p.state == "dead"
    tick(aw)
    assert m.ai == "leash" and not m.threat
    tick(aw, 90)  # the dead player respawns after PLAYER_RESPAWN_S (100 ticks) at the spawn, next to the mob
    assert m.ai == "idle" and m.hp == m.hp_max

    s2, q = player(aw, 0, 0, 2)
    tick(aw)
    assert m.ai == "chase"
    aw.leave(s2)
    tick(aw, 2)
    assert m.ai in ("leash", "idle") and not m.threat


def test_stunned_mob_does_not_act(aw):
    s, p = player(aw, 0, 0)
    m = mob(aw, 6, 0)
    m.stun_until = 30
    tick(aw, 29)
    assert (m.x, m.z) == (6, 0)
    tick(aw, 5)
    assert m.x < 6


def test_mobs_do_not_stack(aw):
    s, p = player(aw, 0, 0)
    a, b = mob(aw, 10, 0), mob(aw, 10, 0, 1)
    tick(aw, 120)
    assert dist(a, b) >= 0.9 and dist(a, p) < 4 and dist(b, p) < 4


def test_wander_is_seeded_and_bounded():
    a, b = World(DATA), World(DATA)
    for w in (a, b):
        tick(w, 400)
    m = a.mobs[0]
    (cx, cz), r = m.spawn["pos"], m.spawn["radius"]
    assert math.hypot(m.x - cx, m.z - cz) <= r + 1.0
    assert [(e.x, e.z) for e in a.mobs] == [(e.x, e.z) for e in b.mobs]
    assert any(e.state == "move" or e.wander_to for e in a.mobs)


def test_tick_cost_50_players_30_mobs(capsys):
    w = World(DATA, rng=FixedRng())
    sp = {"mob": "skeleton_warrior", "pos": [0, 0], "radius": 15}
    while len(w.mobs) < 30:
        w.spawn_mob(sp)
    for i in range(50):
        s = FakeSession()
        p, _ = w.enter(s, char(i + 1))
        place(w, p, (i % 10) * 3 - 15, (i // 10) * 3 - 6)
    tick(w, 20)
    t0 = time.perf_counter()
    tick(w, 100)
    ms = (time.perf_counter() - t0) * 10
    with capsys.disabled():
        print(f"\n50 players + 30 mobs: {ms:.2f} ms/tick")
    assert ms < 50
