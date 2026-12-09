"""S-050: jump (vertical offset `jy`, never lifts the walking rules) and the client-sent dodge direction."""
import dataclasses
import math

import pytest

from conftest import DATA, flat
from haelion_server.world.region import Region
from haelion_server.world.world import World
from test_combat import HIT, FixedRng, evs, mob, place, setup, tick
from test_playtest_1209 import ramp_terrain

J = DATA.balance["jump"]
ST = DATA.balance["stamina"]
DODGE = DATA.balance["dodge"]
N = round(J["duration_s"] * 20)


@pytest.fixture
def cw():
    w = flat(World(DATA, rng=FixedRng()))
    w.ai.tick = lambda t: None
    return w


def feed(w, p, move=(0, 0), jump=None, act=None, dodge_dir=None, target=None):
    w.queue_input(p, p.last_queued_seq + 1, move, 0.0, act, target, False, False, jump, dodge_dir)
    tick(w)


def test_jump_arc_follows_balance(cw):
    s, p = setup(cw)
    feed(cw, p, jump=1)
    assert 0 < p.jy < J["height_m"]
    ys = [p.jy]
    for _ in range(N + 2):
        feed(cw, p)
        ys.append(p.jy)
    assert max(ys) == pytest.approx(J["height_m"], abs=0.01) and ys[N - 1] == 0.0 and p.jump_n == 0
    assert ys.index(max(ys)) == N // 2 - 1


def test_press_counter_starts_a_jump_only_on_a_new_value(cw):
    _, p = setup(cw)
    feed(cw, p, jump=5)
    assert p.jump_n
    tick(cw, N + 5)
    assert p.jump_n == 0
    feed(cw, p, jump=5)
    assert p.jump_n == 0
    feed(cw, p, jump=6)
    assert p.jump_n


def test_repeating_the_value_and_mid_air_presses_do_not_restart(cw):
    _, p = setup(cw)
    feed(cw, p, jump=1)
    feed(cw, p, jump=1)
    feed(cw, p, jump=2)
    assert p.jump_n == 3
    tick(cw, N)
    assert p.jump_n == 0 and p.jy == 0.0


def test_landing_cooldown(cw):
    _, p = setup(cw)
    feed(cw, p, jump=1)
    tick(cw, N - 1)
    assert p.jump_n == 0
    feed(cw, p, jump=2)
    assert p.jump_n == 0
    tick(cw, 3)
    feed(cw, p, jump=3)
    assert p.jump_n


def test_jump_works_in_combat_and_during_the_action_root(cw):
    s, p = setup(cw)
    m = mob(cw, 2, 0)
    feed(cw, p, act="attack", target=(2.0, 0.0))
    assert cw.tick_no < p.root_until
    feed(cw, p, jump=1)
    assert p.jump_n and m.hp > 0
    assert evs(s, "jump")[0] == {"k": "jump", "src": p.id, "t": cw.tick_no}


@pytest.mark.parametrize("how", ["cast", "stun", "dodge", "dead", "swim"])
def test_jump_dropped_when_locked_or_swimming(cw, how):
    _, p = setup(cw)
    if how == "cast":
        p.cast = (cw.tick_no + 50, DATA.abilities[DATA.classes["warrior"]["abilities"][0]], (3.0, 0.0))
    elif how == "stun":
        p.stun_until = cw.tick_no + 50
    elif how == "dodge":
        feed(cw, p, act="dodge", move=(1, 0))
    elif how == "dead":
        cw.combat._die(p)
    else:
        p.state = "swim"
    feed(cw, p, jump=1)
    assert p.jump_n == 0 and p.jy == 0.0


def test_jump_costs_stamina_but_is_never_refused(cw):
    _, p = setup(cw)
    feed(cw, p, jump=1)
    assert p.stamina == ST["max"] - J["stamina_cost"] and p.stamina_spent == cw.tick_no
    tick(cw, N + 5)
    p.stamina, p.exhausted = 2.0, False
    feed(cw, p, jump=2)
    assert p.jump_n and p.stamina == 0.0 and not p.exhausted


def test_jump_does_not_cross_a_wall(cw):
    _, p = setup(cw)
    cw.region = dataclasses.replace(cw.region, boxes=cw.region.boxes + ((2.9, -5.0, 3.1, 5.0),))
    feed(cw, p, (1, 0), jump=1)
    for _ in range(30):
        feed(cw, p, (1, 0))
    assert p.x <= 2.9 - p.radius + 1e-6


def test_jump_does_not_climb_a_steep_face():
    t = ramp_terrain()
    reg = Region.from_data({"id": "ramp", "bounds": {"min": [0, 0], "max": [40, 40]}, "spawn": [5, 20],
                            "respawn": [5, 20], "obstacles": [], "mob_spawns": []}, t)
    w = World(DATA, rng=FixedRng())
    w.region = reg
    w.ai.tick = lambda tk: None
    _, p = setup(w)
    place(w, p, 12.0, 20.0)
    feed(w, p, (1, 0), jump=1)
    for _ in range(40):
        feed(w, p, (1, 0))
    assert p.x < 15.5 and t.slope_deg(p.x, p.z) <= 40


def test_jump_respects_the_world_edge(cw):
    _, p = setup(cw)
    place(cw, p, cw.region.max_x - 1.0, 0.0)
    feed(cw, p, (1, 0), jump=1)
    for _ in range(10):
        feed(cw, p, (1, 0))
    assert p.x <= cw.region.max_x - p.radius + 1e-6


def test_jump_gives_no_iframes(cw):
    _, p = setup(cw)
    attacker = mob(cw, 20, 20)
    feed(cw, p, jump=1)
    cw.combat._apply(attacker, p, HIT)
    assert p.hp < p.hp_max


def test_dodge_in_the_air_does_not_cancel_the_jump(cw):
    _, p = setup(cw)
    feed(cw, p, jump=1)
    tick(cw, 2)
    feed(cw, p, act="dodge", move=(1, 0))
    assert p.state == "dodge" and p.jump_n
    before = p.jy
    tick(cw, 1)
    assert p.jy != before


def test_jump_state_is_reset_by_death_and_teleport(cw):
    _, p = setup(cw)
    feed(cw, p, jump=1)
    cw.combat._die(p)
    assert p.jump_n == 0 and p.jy == 0.0
    _, q = setup(cw, cid=2)
    feed(cw, q, jump=1)
    cw.teleport_to(q, 5.0, 5.0)
    assert q.jump_n == 0 and q.jy == 0.0 and q.sig[7] == 0.0


def jys(s, qid):
    return [e["jy"] if "jy" in e else None for d in s.snaps() for e in d["ents"] if e["id"] == qid]


def test_snapshot_carries_jy_in_deltas_and_omits_it_in_full_entries_when_zero(cw):
    s, p = setup(cw)
    _, q = setup(cw, cid=2)
    place(cw, q, 3.0, 0.0)
    tick(cw)
    assert jys(s, q.id) == [None]
    feed(cw, q, jump=1)
    tick(cw, N)
    seen = jys(s, q.id)[1:]
    assert seen[0] == round(J["height_m"] * 4 * (1 / N) * (1 - 1 / N), 2) and seen[-1] == 0.0 and len(seen) >= N - 1


def test_full_entry_of_a_jumping_player_has_jy(cw):
    s, p = setup(cw)
    _, q = setup(cw, cid=2)
    place(cw, q, 3.0, 0.0)
    feed(cw, q, jump=1)
    p.known = {}
    s.sent.clear()
    tick(cw)
    assert jys(s, q.id)[0] > 0


# --- dodge direction ------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("cls", ["warrior", "ranger", "cleric"])
def test_dodge_dir_overrides_move_and_aim(cw, cls):
    s, p = setup(cw, cls)
    feed(cw, p, move=(1, 0), act="dodge", dodge_dir=(0.0, 1.0))
    tick(cw, 8)
    assert abs(p.x) < 1e-6 and p.z > 3.0
    assert evs(s, "dodge")[0]["yaw"] == pytest.approx(0.0)


def test_dodge_dir_is_normalised(cw):
    _, p = setup(cw)
    feed(cw, p, act="dodge", dodge_dir=(0.0, 7.0))
    tick(cw, 8)
    assert p.z == pytest.approx(DODGE["distance_m"])


def test_zero_or_missing_dodge_dir_falls_back_to_move_then_aim(cw):
    _, p = setup(cw)
    feed(cw, p, move=(1, 0), act="dodge", dodge_dir=(0.0, 0.0))
    tick(cw, 8)
    assert p.x == pytest.approx(DODGE["distance_m"]) and abs(p.z) < 1e-6
    tick(cw, 80)
    place(cw, p, 0.0, 0.0)
    feed(cw, p, act="dodge")
    tick(cw, 8)
    assert p.z == pytest.approx(DODGE["distance_m"]) and abs(p.x) < 1e-6  # aim (yaw 0) is +z


def test_blink_with_dodge_dir_still_stops_at_a_wall(cw):
    _, p = setup(cw, "cleric")
    cw.region = dataclasses.replace(cw.region, boxes=cw.region.boxes + ((-5.0, 2.9, 5.0, 3.1),))
    feed(cw, p, act="dodge", dodge_dir=(0.0, 1.0))
    assert 0 < p.z <= 2.9 - p.radius + 1e-6 and math.isclose(p.x, 0.0, abs_tol=1e-6)


def test_dodge_dir_ignored_for_other_acts(cw):
    _, p = setup(cw)
    feed(cw, p, move=(1, 0), act="attack", dodge_dir=(0.0, 1.0), target=(5.0, 0.0))
    assert p.dodge is None and p.x > 0
