"""S-063 / D-63: target-lock combat: selection, auto-attack and its pauses, facing, homing projectiles, ability shapes,
the miss roll, the ability / auto interplay and the slow rules."""
import dataclasses
import math

import pytest

from conftest import DATA
from test_combat import (FixedRng, HIT, HP, SeqRng, WINDUP, add_circle, cw, do, evs, mob, place, setup, tick)  # noqa: F401
from test_decks import fw, on_deck  # noqa: F401 (fw is a fixture)

STEP = 5.0 / 20
BAL = DATA.balance["combat"]


def snaps(s):
    return [d for t, d in s.sent if t == "snap"]


def inp(w, p, act=None, yaw=0.0, move=(0, 0), **kw):
    w.queue_input(p, p.last_queued_seq + 1, move, yaw, act, **kw)
    tick(w)


# --- selection -----------------------------------------------------------------------------------------------------

def test_select_sets_the_target_is_sticky_and_null_clears(cw):
    s, p = setup(cw)
    m = mob(cw, 0, 2)
    inp(cw, p, select=m.id)
    assert p.sel == m.id and p.auto is True
    inp(cw, p)  # no `select` field: unchanged
    inp(cw, p, move=(1, 0))
    assert p.sel == m.id
    inp(cw, p, select=None)
    assert p.sel == 0


def test_an_invalid_select_is_ignored_and_the_old_target_stays(cw):
    s, p = setup(cw)
    m, far, dead = mob(cw, 0, 2), mob(cw, 0, cw.aoi + 10, 1), mob(cw, 5, 5, 2)
    dead.hp, dead.state = 0, "dead"
    inp(cw, p, select=m.id)
    for bad in (p.id, 999999, far.id, dead.id, 0):
        inp(cw, p, select=bad)
        assert p.sel == m.id, bad


def test_selecting_a_friendly_player_or_npc_never_starts_the_auto_attack(cw):
    s, p = setup(cw)
    s2, q = setup(cw, cid=2)
    place(cw, q, 0.0, 1.5)
    inp(cw, p, select=q.id)
    assert p.sel == q.id and p.auto is False
    tick(cw, 30)
    assert not evs(s, "cast") and p.pause is None
    npc = next(iter(cw.npc_ents))
    place(cw, npc, 1.0, 1.0)
    inp(cw, p, select=npc.id)
    assert p.sel == npc.id and p.auto is False
    m = mob(cw, 0, 2)
    inp(cw, p, select=m.id)  # a hostile select sets auto true again
    assert p.auto is True


def test_auto_is_sticky_and_a_new_hostile_select_sets_it(cw):
    s, p = setup(cw)
    a, b = mob(cw, 0, 2), mob(cw, 2, 0, 1)
    inp(cw, p, select=a.id, auto=False)
    assert p.auto is False
    inp(cw, p, select=b.id)
    assert p.auto is True
    inp(cw, p, auto=False)
    inp(cw, p, select=None)
    assert p.auto is False and p.sel == 0


def test_the_selection_is_cleared_by_death_despawn_aoi_exit_region_change_and_own_death(cw):
    s, p = setup(cw)
    m = mob(cw, 0, 2)
    inp(cw, p, select=m.id)
    cw.combat._die(m)
    tick(cw)
    assert p.sel == 0
    m2 = mob(cw, 0, 2, 1)
    inp(cw, p, select=m2.id)
    cw.remove_mob(m2)
    tick(cw)
    assert p.sel == 0
    m3 = mob(cw, 0, 2, 2)
    inp(cw, p, select=m3.id)
    place(cw, m3, 0.0, cw.aoi + 5)
    tick(cw)
    assert p.sel == 0
    m4 = mob(cw, 0, 2, 3)
    inp(cw, p, select=m4.id)
    cw.release(p)
    cw.adopt(p, 5.0, 5.0, 0.0)
    assert p.sel == 0
    place(cw, m4, 5.0, 7.0)
    inp(cw, p, select=m4.id)
    cw.combat._die(p)
    assert p.sel == 0
    tick(cw, 105)
    assert p.state == "idle" and p.sel == 0


def test_range_los_and_facing_only_pause_and_never_clear(cw):
    s, p = setup(cw)
    m = mob(cw, 0, 6)
    inp(cw, p, select=m.id)
    assert p.sel == m.id and p.pause == "range"
    place(cw, m, 0.0, 1.5)
    tick(cw)
    assert p.pause is None and p.sel == m.id


def test_the_combat_block_goes_out_on_change_only(cw):
    s, p = setup(cw)
    m = mob(cw, 0, 6)
    tick(cw)
    assert snaps(s)[0]["combat"] == {"target": None, "auto": True, "pause": None}
    n = len([d for d in snaps(s) if "combat" in d])
    tick(cw, 3)
    assert len([d for d in snaps(s) if "combat" in d]) == n
    inp(cw, p, select=m.id)
    assert [d["combat"] for d in snaps(s) if "combat" in d][-1] == {"target": m.id, "auto": True, "pause": "range"}
    inp(cw, p, auto=False)
    assert [d["combat"] for d in snaps(s) if "combat" in d][-1] == {"target": m.id, "auto": False, "pause": None}


# --- pauses and facing ---------------------------------------------------------------------------------------------

def test_pause_reasons_and_automatic_resume(cw):
    s, p = setup(cw)
    m = mob(cw, 0, 6)
    inp(cw, p, select=m.id)
    assert p.pause == "range"
    place(cw, m, 0.0, 3.0)
    add_circle(cw, 0.0, 1.5, 0.5)
    tick(cw)
    assert p.pause == "los" and not evs(s, "cast")
    cw.region = dataclasses.replace(cw.region, circles=())
    tick(cw)
    assert p.pause is None and evs(s, "cast")


def test_facing_cone_edges_are_plus_minus_ninety_degrees(cw):
    assert BAL["front_deg"] == 180
    s, p = setup(cw)
    m = mob(cw, 2.0, 0.0)  # exactly 90 degrees right of the body yaw (0 = +z)
    inp(cw, p, select=m.id, yaw=0.0)
    assert p.pause is None and evs(s, "cast")
    s2, q = setup(cw, cid=2)
    place(cw, q, 0.0, 0.0)
    m2 = mob(cw, 2.0, -0.04, 1)  # a little behind the side line
    inp(cw, q, select=m2.id, yaw=0.0)
    assert q.pause == "facing" and not evs(s2, "cast")
    inp(cw, q, yaw=math.atan2(2.0, -0.04))  # the camera turns toward it: the swing resumes by itself
    assert q.pause is None and evs(s2, "cast")


def test_the_server_never_turns_the_player_yaw_is_the_camera_while_selected(cw):
    s, p = setup(cw)
    m = mob(cw, 0, 20)
    inp(cw, p, move=(1, 0), yaw=0.0)
    assert p.yaw == pytest.approx(math.pi / 2)  # no target: the movement direction
    inp(cw, p, select=m.id, move=(1, 0), yaw=0.3)
    assert p.yaw == pytest.approx(0.3)  # target: the camera yaw, whatever the movement
    inp(cw, p, select=None, move=(0, -1), yaw=0.3)
    assert p.yaw == pytest.approx(math.pi)  # cleared: the movement direction again


def test_backpedal_is_slower_and_never_sprints_strafing_is_full_speed(cw):
    s, p = setup(cw)
    m = mob(cw, 0, 20)
    inp(cw, p, select=m.id)
    z0 = p.z
    inp(cw, p, move=(0, -1), sprint=True)
    assert z0 - p.z == pytest.approx(STEP * BAL["backpedal_mult"]) and p.stamina == p.stamina_max
    place(cw, p, 0.0, 0.0)
    for deg in (80, 100):  # 80..100 degrees: a strafe at full speed, sprint allowed
        place(cw, p, 0.0, 0.0)
        a = math.radians(deg)
        inp(cw, p, move=(math.sin(a), math.cos(a)), sprint=True)
        assert math.hypot(p.x, p.z) == pytest.approx(STEP * DATA.balance["player"]["sprint_mult"], rel=1e-3), deg
    place(cw, p, 0.0, 0.0)
    a = math.radians(101)
    inp(cw, p, move=(math.sin(a), math.cos(a)))
    assert math.hypot(p.x, p.z) == pytest.approx(STEP * BAL["backpedal_mult"], rel=1e-3)


def test_decks_reach_and_sight_are_3d_terrain_to_terrain_stays_2d(fw):
    s, p = setup(fw)
    ground = mob(fw, 0.0, 1.5)
    inp(fw, p, select=ground.id)
    assert p.pause is None and evs(s, "cast")
    on_deck(fw, p, 15.0, 17.0, 0.0)
    p.deck, p.fy = "plat", 6.0
    above = mob(fw, 15.0, 18.0, 1)
    above.deck, above.fy = None, 0.0
    inp(fw, p, select=above.id, yaw=0.0)
    tick(fw, 25)
    assert fw.dist3(p, above) > 6 and p.pause == "range"  # 1 m away in 2D, 6 m in 3D
    on_deck(fw, p, 15.0, 18.0, 6.0)
    ranger_s, r = setup(fw, "ranger", 2)
    on_deck(fw, r, 15.0, 18.0, 6.0)
    low = mob(fw, 15.0, 5.0, 2)
    inp(fw, r, select=low.id, yaw=math.pi)
    assert r.pause == "los"  # the platform floor is in the way


# --- the swing and the homing projectile ---------------------------------------------------------------------------

def test_an_auto_swing_never_slows_the_player(cw):
    s, p = setup(cw)
    m = mob(cw, 0, 2.2)
    inp(cw, p, select=m.id)
    assert p.cast is not None and p.slow_until == 0


def test_the_projectile_homes_in_on_a_moving_target_and_the_hit_follows_proj_end(cw):
    s, r = setup(cw, "ranger")
    m = mob(cw, 10, 0)
    inp(cw, r, select=m.id, yaw=math.pi / 2)
    tick(cw, 8)
    pr = evs(s, "proj")[0]
    assert pr["src"] == r.id and pr["dst"] == m.id and pr["ab"] == "attack" and pr["speed"] == 22 and "dir" not in pr
    for i in range(12):
        place(cw, m, 10.0, 0.4 * i)  # it walks sideways; the projectile steers after it
        tick(cw)
    assert evs(s, "proj_end")[0]["why"] == "hit" and m.hp < HP
    dmg_tick = [d["tick"] for t, d in s.sent if t == "ev" and any(e["k"] == "dmg" for e in d["list"])][0]
    end_tick = [d["tick"] for t, d in s.sent if t == "ev" and any(e["k"] == "proj_end" for e in d["list"])][0]
    assert dmg_tick == end_tick


def test_a_projectile_flies_through_walls_los_is_checked_at_the_windup_start_only(cw):
    s, r = setup(cw, "ranger")
    m = mob(cw, 10, 0)
    inp(cw, r, select=m.id, yaw=math.pi / 2)
    add_circle(cw, 5.0, 0.0, 1.0)  # a wall appears after the swing began
    tick(cw, 30)
    assert m.hp < HP and evs(s, "proj_end")[0]["why"] == "hit"


@pytest.mark.parametrize("how", ["dies", "despawns"])
def test_projectile_ends_lost_without_damage_when_the_target_is_gone(cw, how):
    s, r = setup(cw, "ranger")
    m = mob(cw, 15, 0)
    inp(cw, r, select=m.id, yaw=math.pi / 2)
    tick(cw, 8)
    assert cw.combat.projectiles
    hp = m.hp
    if how == "dies":
        cw.combat._die(m)
    else:
        cw.remove_mob(m)
    tick(cw)
    ends = evs(s, "proj_end")
    assert len(ends) == 1 and ends[0]["why"] == "lost" and m.hp in (hp, 0) and not cw.combat.projectiles
    assert not evs(s, "dmg")


def test_a_projectile_gives_up_after_one_and_a_half_times_its_range(cw):
    s, r = setup(cw, "ranger")
    m = mob(cw, 10, 0)
    cw.combat._launch(r, "attack", DATA.classes["ranger"]["basic_attack"], m)
    n = 0
    while cw.combat.projectiles and n < 200:
        place(cw, m, m.x + 1.3, 0.0)  # faster than the 1.1 m/tick of the arrow
        tick(cw)
        n += 1
    assert evs(s, "proj_end")[0]["why"] == "range" and m.hp == HP
    assert abs(n - 1.5 * 18 / (22 / 20)) < 3


def test_the_swing_hits_or_misses_only_if_the_target_still_lives_else_a_gone_miss(cw):
    s, p = setup(cw)
    m = mob(cw, 0, 2)
    inp(cw, p, select=m.id)
    cw.combat._die(m)
    tick(cw, WINDUP)
    assert evs(s, "miss") == [{"k": "miss", "src": p.id, "dst": m.id, "ab": "attack", "why": "gone"}]
    assert not evs(s, "dmg")


def test_nothing_but_existence_is_rechecked_at_the_hit_tick(cw):
    s, p = setup(cw)
    m = mob(cw, 0, 2)
    inp(cw, p, select=m.id)
    place(cw, m, 0.0, 9.0)  # out of reach and range at the hit tick
    tick(cw, WINDUP)
    assert m.hp < HP


# --- abilities by shape --------------------------------------------------------------------------------------------

def test_a_target_ability_needs_a_hostile_target_in_range_in_front_and_in_sight(cw):
    s, p = setup(cw)
    inp(cw, p, "ab1")
    assert evs(s, "deny")[-1] == {"k": "deny", "ab": "shield_bash", "why": "target"}
    far = mob(cw, 0, 8)
    tick(cw, 12)
    inp(cw, p, "ab1", select=far.id, auto=False)
    assert evs(s, "deny")[-1]["why"] == "range"
    place(cw, far, 0.0, 2.0)
    tick(cw, 12)
    inp(cw, p, "ab1", yaw=math.pi)
    assert evs(s, "deny")[-1]["why"] == "facing"
    tick(cw, 12)
    add_circle(cw, 0.0, 1.0, 0.3)
    inp(cw, p, "ab1", yaw=0.0)
    assert evs(s, "deny")[-1]["why"] == "los"
    assert not evs(s, "cd") and "shield_bash" not in p.cd


def test_deny_events_are_rate_limited_per_reason(cw):
    s, p = setup(cw)
    for _ in range(5):
        inp(cw, p, "ab1")
    assert len([e for e in evs(s, "deny") if e["why"] == "target"]) == 1
    tick(cw, 12)
    inp(cw, p, "ab1")
    assert len([e for e in evs(s, "deny") if e["why"] == "target"]) == 2


def test_a_circle_around_the_target_caps_its_victims_nearest_first(cw):
    s, p = setup(cw)
    mobs = [mob(cw, 0.2 * i, 2.5, i) for i in range(7)]
    inp(cw, p, "ab2", select=mobs[0].id, auto=False)
    tick(cw, 8)
    hit = [m for m in mobs if m.hp < HP]
    assert len(hit) == DATA.abilities["cleave"]["max_targets"] == 5
    assert all(m.hp < HP for m in mobs[:5]) and all(m.hp == HP for m in mobs[5:])


def test_a_self_circle_needs_no_target(cw):
    s, p = setup(cw)
    a, b = mob(cw, 0, 2.0), mob(cw, 0, 9.0, 1)
    inp(cw, p, "ab3")
    tick(cw, 8)
    assert evs(s, "cast")[0]["ab"] == "whirlwind" and evs(s, "cast")[0]["dst"] == p.id
    assert a.hp < HP and b.hp == HP


def test_a_splash_projectile_hits_the_neighbours_of_the_impact(cw):
    s, p = setup(cw, "mage")
    m, near, far = mob(cw, 0, 8), mob(cw, 1.5, 8, 1), mob(cw, 0, 14, 2)
    inp(cw, p, "ab4", select=m.id, auto=False)
    tick(cw, 40)
    assert m.hp < HP and near.hp < HP and far.hp == HP
    assert evs(s, "proj")[0]["ab"] == "fireball"


def test_heal_circle_centres_on_a_friendly_selection_else_on_the_caster(cw):
    s, p = setup(cw, "mage")
    s2, q = setup(cw, cid=2)
    place(cw, q, 9.0, 0.0)
    p.hp = q.hp = 10
    inp(cw, p, "ab2", select=q.id, yaw=math.pi / 2)
    tick(cw, 14)
    assert q.hp > 10 and p.hp == 10  # radius 5: the caster stands out of it
    q.hp = 10
    m = mob(cw, 0, 6)
    tick(cw, 240)
    inp(cw, p, "ab2", select=m.id, yaw=0.0)  # a hostile selection: the heal goes on the caster
    tick(cw, 14)
    assert p.hp > 10 and q.hp == 10


def test_heal_never_misses_and_a_friendly_out_of_range_is_denied(cw):
    cw.combat.rng = FixedRng(0.0)
    s, p = setup(cw, "mage")
    p.hp = 10
    inp(cw, p, "ab2")
    tick(cw, 14)
    assert p.hp > 10 and not evs(s, "miss")
    s2, q = setup(cw, cid=2)
    place(cw, q, 0.0, 30.0)
    p.cd.clear()
    inp(cw, p, "ab2", select=q.id)
    assert evs(s, "deny")[-1]["why"] == "range"


# --- the miss roll -------------------------------------------------------------------------------------------------

def test_a_miss_is_an_event_without_damage_stun_or_knockback_and_keeps_the_mob_angry(cw):
    s, p = setup(cw)
    m = mob(cw, 0, 2)
    cw.combat.rng = FixedRng(0.0)  # below every dodge chance
    cw.combat._apply(p, m, {"skill_pct": 1.0, "effects": [{"type": "stun", "duration_s": 1.5},
                                                          {"type": "knockback", "distance_m": 2.0}]}, ab="shield_bash")
    tick(cw)
    assert m.hp == HP and m.stun_until == 0 and (m.x, m.z) == (0.0, 2.0)
    assert evs(s, "miss") == [{"k": "miss", "src": p.id, "dst": m.id, "why": "dodge", "ab": "shield_bash"}]
    assert not evs(s, "dmg") and m.threat[p.id] == 1.0


def test_a_crit_is_only_rolled_on_a_hit_and_after_the_miss_roll(cw):
    s, p = setup(cw)
    m = mob(cw, 0, 2)
    cw.combat.rng = SeqRng(0.0, 0.5, 0.0)  # miss; (no miss, crit)
    cw.combat._apply(p, m, HIT, ab="attack")
    cw.combat._apply(p, m, HIT, ab="attack")
    tick(cw)
    assert len(evs(s, "miss")) == 1 and evs(s, "dmg")[0]["crit"] is True


@pytest.mark.parametrize("roll,miss", [(0.02, True), (0.04, False)])
def test_a_normal_mob_dodges_three_percent(cw, roll, miss):
    s, p = setup(cw)
    m = mob(cw, 0, 2)
    cw.combat.rng = SeqRng(roll)
    cw.combat._apply(p, m, HIT, ab="attack")
    tick(cw)
    assert bool(evs(s, "miss")) is miss and bool(evs(s, "dmg")) is not miss


def test_an_elite_camp_mob_dodges_five_percent_and_a_mob_override_wins(cw):
    s, p = setup(cw)
    m = mob(cw, 0, 2)
    m.elite = True
    cw.combat.rng = SeqRng(0.04)
    cw.combat._apply(p, m, HIT)
    tick(cw)
    assert evs(s, "miss") and DATA.balance["dodge_stat"]["mob_by_rank"]["elite"] == 0.05
    assert cw.combat.dodge_of(m) == 0.05


def test_player_dodge_is_base_plus_dex_plus_gear_and_capped(cw):
    s, p = setup(cw)
    cfg = DATA.balance["dodge_stat"]
    dex = 6  # a level 1 warrior
    assert p.dodge == pytest.approx(cfg["base"] + cfg["dex_per_point"] * dex)
    p.dodge = 0.9
    assert cw.combat.dodge_of(p) == cfg["cap"] == 0.3
    killer = mob(cw, 0, 2)
    cw.combat.rng = SeqRng(0.29)
    cw.combat._apply(killer, p, HIT)
    tick(cw)
    assert evs(s, "miss") and p.hp == p.hp_max
    cw.combat.rng = SeqRng(0.31)
    cw.combat._apply(killer, p, HIT)
    assert p.hp < p.hp_max


def test_gear_dodge_stat_adds_to_the_player_dodge():
    from haelion_server.world.stats import stats_for
    from types import SimpleNamespace
    base = stats_for(DATA, "warrior", 1, {a: 0 for a in ("str", "dex", "int", "vit")}, {})[1]["dodge"]
    item = SimpleNamespace(base="sword_t1", enhance=0, affixes=[("dodge", 0.1)])
    withg = stats_for(DATA, "warrior", 1, {a: 0 for a in ("str", "dex", "int", "vit")}, {"weapon": item})[1]["dodge"]
    assert withg == pytest.approx(min(0.3, base + 0.1))


# --- ability and auto interplay -------------------------------------------------------------------------------------

def test_no_ability_during_a_swing_windup_and_the_swing_timer_waits_while_one_casts(cw):
    s, p = setup(cw)
    m = mob(cw, 0, 2)
    inp(cw, p, select=m.id)
    assert p.cast is not None and p.cast[1] == "attack"
    inp(cw, p, "ab1")
    assert not evs(s, "deny") and "shield_bash" not in p.cd and p.cast[1] == "attack"  # queued, not started in the windup
    tick(cw, 40)
    p.cast, p.cd = None, {}
    p.next_attack = cw.tick_no + 10
    t0, ready = cw.tick_no, p.next_attack
    inp(cw, p, "ab1")
    assert p.cast is not None and p.cast[1] == "shield_bash" and p.cast[4]
    tick(cw, 4)
    assert p.cast is None and p.next_attack == ready + 4  # paused for the 4 cast ticks, not reset
    tick(cw, 30)
    assert len([e for e in evs(s, "cast") if e["ab"] == "attack"]) >= 2


def test_a_press_in_a_swing_windup_fires_on_the_tick_the_swing_ends(cw):
    s, p = setup(cw)
    m = mob(cw, 0, 2)
    inp(cw, p, select=m.id)
    inp(cw, p, "ab1")
    assert p.queued[0] == "ab1" and p.cast[1] == "attack"
    end = p.cast[0]
    tick(cw, end - cw.tick_no - 1)
    assert p.cast[1] == "attack"
    tick(cw)
    assert p.cast[1] == "shield_bash" and p.queued is None and "shield_bash" in p.cd
    assert [e["ab"] for e in evs(s, "cast")][-2:] == ["attack", "shield_bash"] and not evs(s, "deny")


def test_the_latest_press_in_an_ability_windup_wins_and_only_one_waits(cw):
    s, p = setup(cw)
    m = mob(cw, 0, 2)
    inp(cw, p, "ab1", select=m.id, auto=False)
    assert p.cast[1] == "shield_bash"
    inp(cw, p, "ab2")
    inp(cw, p, "ab3")
    assert p.queued[0] == "ab3" and p.cast[1] == "shield_bash"
    tick(cw, 4)
    assert p.cast is not None and p.cast[1] == "whirlwind" and "cleave" not in p.cd and not evs(s, "deny")


def test_a_queued_press_runs_the_normal_checks_when_it_fires(cw):
    s, p = setup(cw)
    m = mob(cw, 0, 2)
    inp(cw, p, select=m.id)
    inp(cw, p, "ab1")
    place(cw, m, 0.0, 12.0)
    tick(cw, 8)
    assert evs(s, "deny") == [{"k": "deny", "ab": "shield_bash", "why": "range"}]
    assert p.queued is None and "shield_bash" not in p.cd


def test_a_queued_press_older_than_the_queue_age_is_dropped_with_deny_busy(cw):
    s, p = setup(cw)
    m = mob(cw, 0, 2)
    inp(cw, p, "ab1", select=m.id, auto=False)
    inp(cw, p, "ab2")
    p.cast = (cw.tick_no + 100, *p.cast[1:])
    age = cw.combat.ticks(BAL["ability_queue_s"])
    p.queued = ("ab2", cw.tick_no + 1 - age)  # exactly the maximum age at the next tick
    tick(cw)
    assert p.queued is not None
    tick(cw)
    assert p.queued is None and evs(s, "deny")[-1] == {"k": "deny", "ab": "cleave", "why": "busy"}


def test_cast_time_abilities_hold_still_and_auto_does_not_swing_meanwhile(cw):
    s, p = setup(cw)
    m = mob(cw, 0, 2)
    p.next_attack = 0
    inp(cw, p, "ab1", select=m.id)
    n = len([e for e in evs(s, "cast") if e["ab"] == "attack"])
    z0 = p.z
    inp(cw, p, move=(0, 1))
    assert p.z == z0 and len([e for e in evs(s, "cast") if e["ab"] == "attack"]) == n
