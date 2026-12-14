"""S-055: enemy AI: slower chase, swing windup, ranged back-off, give-up, line-of-sight aggro, sound."""
import dataclasses

import pytest

from conftest import DATA, flat
from haelion_server.world.world import World
from test_ai import MOB, dist, mob, player
from test_combat import FixedRng, HIT, evs, tick

AI = DATA.balance["ai"]


@pytest.fixture
def aw():
    return flat(World(DATA, rng=FixedRng()))


def wall(w, x0, z0, x1, z1):
    w.region = dataclasses.replace(w.region, boxes=w.region.boxes + ((x0, z0, x1, z1),))


def test_chase_speed_is_scaled(aw):
    s, p = player(aw, 0, 0)
    m = mob(aw, 10, 0)
    tick(aw)
    x0 = m.x
    tick(aw, 20)
    assert x0 - m.x == pytest.approx(MOB["move_speed_mps"] * AI["chase_speed_mult"], abs=0.15)


def test_there_is_no_stepping_out_of_a_windup(aw):
    s, p = player(aw, 0, 0)
    mob(aw, 1.5, 0)
    tick(aw)
    assert evs(s, "cast")[0]["ab"] == "attack" and not evs(s, "telegraph")
    p.x = -6.0
    aw.grid.update(p.id, p.x, p.z)
    tick(aw, round(AI["attack_windup_s"] * aw.tick_rate))
    assert p.hp < p.hp_max


def test_zero_windup_override_keeps_the_instant_hit(aw):
    s, p = player(aw, 0, 0)
    m = mob(aw, 1.5, 0)
    assert m.proto
    aw.ai.cfg = {**AI, "attack_windup_s": 0}  # the shared data is immutable: swap the AI config of this world
    tick(aw)
    assert p.hp < p.hp_max and not evs(s, "telegraph")


def test_ranged_mob_backs_off_when_closed_in_on(aw):
    s, p = player(aw, 0, 0)
    m = mob(aw, 3, 0)
    m.proto = "cultist_acolyte"
    m.threat[p.id] = 0.0
    m.cd = {k: 10 ** 6 for k in DATA.mobs[m.proto]["abilities"]}
    m.next_attack = 10 ** 6
    tick(aw, 20)
    assert dist(m, p) > 3.0


def test_melee_mob_does_not_back_off(aw):
    s, p = player(aw, 0, 0)
    m = mob(aw, 6, 0)
    m.threat[p.id] = 0.0
    tick(aw, 60)
    assert dist(m, p) <= MOB["attack_range_m"] + 0.2


def test_player_beyond_give_up_is_dropped_and_the_mob_leashes(aw):
    s, p = player(aw, 0, 0)
    m = mob(aw, 10, 0)
    m.home = (25.0, 0.0)
    m.threat[p.id] = 0.0
    m.ai = "chase"
    p.x = AI["give_up_m"] + 20.0
    aw.grid.update(p.id, p.x, p.z)
    tick(aw)
    assert not m.threat and m.ai == "leash"


def test_leash_radius_has_a_floor(aw):
    s, p = player(aw, 0, 0)
    m = mob(aw, 10, 0)
    m.home = (10 - (AI["leash_min_m"] - 5.0), 0.0)
    m.threat[p.id] = 0.0
    tick(aw)
    assert m.ai == "chase"


def test_pack_call_does_not_pull_a_player_beyond_give_up(aw):
    s, p = player(aw, 0, 0)
    a, b = mob(aw, 5, 0, 0), mob(aw, 6, 0, 1)
    for m in (a, b):
        m.proto = "forest_wolf"
    b.x = AI["give_up_m"] + 8.0
    aw.grid.update(b.id, b.x, b.z)
    a.threat[p.id] = 0.0
    tick(aw, 6)
    assert p.id not in b.threat


def test_a_wall_blocks_aggro_by_sight(aw):
    s, p = player(aw, 0, 0)
    m = mob(aw, 8, 0)
    wall(aw, 3.9, -5.0, 4.1, 5.0)
    tick(aw)
    assert m.ai == "idle" and not m.threat


def test_clear_sight_aggros(aw):
    s, p = player(aw, 0, 0)
    m = mob(aw, 8, 0)
    tick(aw)
    assert m.ai == "chase"


def test_combat_noise_pulls_a_mob_without_sight_after_a_delay(aw):
    s, p = player(aw, 0, 0)
    target, hidden = mob(aw, 2, 0, 0), mob(aw, 16, 0, 1)
    wall(aw, 7.9, -5.0, 8.1, 5.0)
    aw.combat._apply(p, target, HIT)
    delay = round(AI["noise_delay_s"] * aw.tick_rate)
    tick(aw, 8)
    assert not hidden.threat and hidden.alert_at
    tick(aw, delay + 6)
    assert p.id in hidden.threat


def test_no_noise_without_a_fight(aw):
    s, p = player(aw, 0, 0)
    hidden = mob(aw, 16, 0)
    wall(aw, 7.9, -5.0, 8.1, 5.0)
    tick(aw, 80)
    assert not hidden.threat and not hidden.alert_at


def test_noise_out_of_radius_is_not_heard(aw):
    s, p = player(aw, 0, 0)
    near = mob(aw, 2, 0, 0)
    far = mob(aw, AI["noise_radius_m"] + 10.0, 0, 1)
    aw.combat._apply(p, near, HIT)
    tick(aw, 40)
    assert not far.threat


def test_bosses_are_exempt_from_sight_and_give_up(aw):
    s, p = player(aw, 0, 0)
    m = mob(aw, 10, 0)
    m.boss = True
    m.proto = "whisper_lich"
    wall(aw, 4.9, -5.0, 5.1, 5.0)
    tick(aw)
    assert m.threat and m.ai == "chase"


def test_wildlife_that_fights_back_never_starts_a_fight(aw):
    s, p = player(aw, 0, 0)
    m = mob(aw, 5, 0)
    m.proto = "wild_boar"
    tick(aw, 10)
    assert not m.threat and not m.alert_at
