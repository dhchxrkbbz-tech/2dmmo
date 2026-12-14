"""S-065: player hp regeneration (balance.hp_regen): slow in combat, faster out of combat after a delay."""
from conftest import DATA
from test_combat import cw, mob, setup, tick  # noqa: F401 (cw is a fixture)

CFG = DATA.balance["hp_regen"]
RATE = 20


def hurt(p, hp):
    p.hp = hp
    p.hp_frac = 0.0


def test_out_of_combat_regenerates_the_configured_percent_per_second(cw):
    s, p = setup(cw)
    hurt(p, 1)
    tick(cw, RATE)
    want = p.hp_max * CFG["out_combat_pct_per_s"] / 100
    assert abs((p.hp - 1) - want) <= 1


def test_it_caps_at_hp_max_and_stops(cw):
    s, p = setup(cw)
    hurt(p, p.hp_max - 1)
    tick(cw, 3 * RATE)
    assert p.hp == p.hp_max and p.hp_frac == 0.0


def test_in_combat_is_slow_and_the_delay_switches_to_the_fast_rate(cw):
    s, p = setup(cw)
    hurt(p, 1)
    p.fight_tick = cw.tick_no
    tick(cw, RATE)
    slow = p.hp - 1
    assert abs(slow - p.hp_max * CFG["in_combat_pct_per_s"] / 100) <= 1
    tick(cw, round(CFG["out_combat_delay_s"] * RATE))  # the delay passes, the fast rate takes over
    hp = p.hp
    tick(cw, RATE)
    assert p.hp - hp > 3 * max(slow, 1)


def test_dealing_taking_damage_or_being_targeted_marks_the_fight(cw):
    s, p = setup(cw)
    m = mob(cw, 0, 2)
    assert p.fight_tick < 0
    cw.combat._apply(m, p, {"shape": "target", "skill_pct": 1.0, "effects": ()})
    assert p.fight_tick == cw.tick_no
    p.fight_tick = m.fight_tick = -10 ** 9
    cw.combat._begin(m, "attack", {"shape": "target", "skill_pct": 1.0, "effects": ()}, p, 5, False)
    assert p.fight_tick == cw.tick_no and m.fight_tick == cw.tick_no
    p.fight_tick = -10 ** 9
    cw.combat._apply(p, m, {"shape": "target", "skill_pct": 1.0, "effects": ()})
    assert p.fight_tick == cw.tick_no


def test_no_regeneration_while_dead_or_falling(cw):
    s, p = setup(cw)
    hurt(p, 5)
    p.hp, p.state = 0, "dead"
    tick(cw, RATE)
    assert p.hp == 0
    p.state = "idle"
    hurt(p, 5)
    p.fall = [10.0, 0.0, 10.0]
    cw._regen_hp(p)
    assert p.hp == 5


def test_no_regeneration_in_an_arena_duel(cw):
    s, p = setup(cw)
    hurt(p, 5)
    cw.arena = object()
    cw._regen_hp(p)
    assert p.hp == 5
