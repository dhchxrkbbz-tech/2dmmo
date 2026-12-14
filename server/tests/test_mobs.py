import math
import random
import time

import pytest

from conftest import DATA, POIS, flat
from haelion_server.data import DataError, load_game_data
from haelion_server.world.region import Region
from haelion_server.world.world import World
from test_combat import FixedRng, cw, do, evs, place, setup, tick  # noqa: F401 (cw is a fixture)
from test_data import data_dir, edit  # noqa: F401 (data_dir is a fixture)
from test_world import FakeSession, char

AB = DATA.abilities


def spawn_mob(world, proto, x, z):
    """A mob of `proto` (moved from the first mob of that kind), parked at (x, z)."""
    m = next(e for e in world.mobs if e.proto == proto)
    place(world, m, x, z)
    m.home, m.spawn = (x, z), {"pos": [x, z], "radius": 1.0}
    return m


def tough(p):
    p.hp = p.hp_max = 10 ** 6
    return p


def windup(world, m, key, target):
    """Start mob ability `key` against `target`."""
    world.combat.mob_ability(m, key, AB[key], target)
    world.combat.flush()
    return m.cast


def run_to_resolve(world, m):
    while m.cast is not None:
        tick(world)


def test_elite_multipliers_apply_to_stats_xp_and_loot(cw):
    d = DATA.mobs["grave_knight"]
    el = d["elite"]
    m = next(e for e in cw.mobs if e.proto == "grave_knight")
    assert m.hp == m.hp_max == round(d["hp"] * el["hp_mult"]) and m.atk == d["attack"] * el["dmg_mult"]
    normal = next(e for e in cw.mobs if e.proto == "forest_wolf")
    assert normal.hp == DATA.mobs["forest_wolf"]["hp"] and normal.atk == DATA.mobs["forest_wolf"]["attack"]
    s, p = setup(cw)
    p.level = d["level"]
    cw.item_rng = random.Random(3)
    cw.combat._apply(p, m, {"skill_pct": 1.0, "effects": []})
    m.hp = 1
    xp0 = p.xp
    cw.combat._apply(p, m, {"skill_pct": 1.0, "effects": []})
    assert m.state == "dead" and p.xp - xp0 == d["xp_reward"] * el["xp_mult"]
    gold = [l.gold for l in p.loot.values() if l.item is None]
    lo, hi = DATA.loot["grave_knight"]["gold"]
    assert gold and round(lo * el["loot_mult"]) <= gold[0] <= round(hi * el["loot_mult"])
    assert {"bone_dust"} <= {l.item.base for l in p.loot.values() if l.item}


def test_a_mob_ability_announces_a_cast_with_its_target_and_windup_and_no_telegraph(cw):
    s, p = setup(cw)
    m = spawn_mob(cw, "cultist_acolyte", 8, 0)
    windup(cw, m, "profane_circle", p)
    tick(cw)
    assert evs(s, "cast") == [{"k": "cast", "src": m.id, "ab": "profane_circle", "dst": p.id,
                               "windup_ms": round(AB["profane_circle"]["windup_s"] * 1000)}]
    assert not evs(s, "telegraph") and m.state == "cast" and m.cast is not None
    assert m.yaw == pytest.approx(math.atan2(-8, 0))


def hp_after(world, p, m):
    hp = p.hp
    run_to_resolve(world, m)
    return hp - p.hp


def test_circle_hits_the_target_and_those_around_it_at_the_hit_tick(cw):
    s, p = setup(cw)
    tough(p)
    near, far = tough(setup(cw, cid=2)[1]), tough(setup(cw, cid=3)[1])
    place(cw, near, 2.0, 0.0)
    place(cw, far, 12.0, 0.0)
    m = spawn_mob(cw, "cultist_acolyte", 8, 0)
    windup(cw, m, "profane_circle", p)
    tick(cw, 5)
    assert p.hp == p.hp_max and m.cast is not None
    assert hp_after(cw, p, m) > 0 and near.hp < near.hp_max and far.hp == far.hp_max
    assert {e["dst"] for e in evs(s, "dmg")} == {p.id, near.id}


def test_there_is_no_stepping_out_the_circle_follows_the_target(cw):
    s, p = setup(cw)
    tough(p)
    m = spawn_mob(cw, "cultist_acolyte", 8, 0)
    windup(cw, m, "profane_circle", p)
    tick(cw, 5)
    place(cw, p, 6.0, 8.0)
    assert hp_after(cw, p, m) > 0


def test_a_dead_target_ends_the_ability_with_a_gone_miss(cw):
    s, p = setup(cw)
    m = spawn_mob(cw, "bandit_cutthroat", 2, 0)
    windup(cw, m, "cutthroat_slash", p)
    cw.combat._die(p)
    run_to_resolve(cw, m)
    assert evs(s, "miss") == [{"k": "miss", "src": m.id, "dst": p.id, "ab": "cutthroat_slash", "why": "gone"}]
    assert not evs(s, "dmg")


def test_a_single_target_ability_hits_only_its_target(cw):
    s, p = setup(cw)
    tough(p)
    side = tough(setup(cw, cid=2)[1])
    m = spawn_mob(cw, "bandit_cutthroat", 2, 0)
    place(cw, side, 2.0, 1.0)
    windup(cw, m, "cutthroat_slash", p)
    run_to_resolve(cw, m)
    assert p.hp < p.hp_max and side.hp == side.hp_max


def test_pounce_is_a_target_hit_with_knockback_and_the_mob_closes_in(cw):
    assert AB["wolf_pounce"]["shape"] == "target" and AB["wolf_pounce"]["effects"][0]["type"] == "knockback"
    s, p = setup(cw)
    tough(p)
    m = spawn_mob(cw, "forest_wolf", 2, 0)
    windup(cw, m, "wolf_pounce", p)
    run_to_resolve(cw, m)
    assert p.hp < p.hp_max and p.x < 0


def test_self_centered_circle_hits_around_the_caster_and_stun_interrupts(cw):
    s, p = setup(cw)
    tough(p)
    m = spawn_mob(cw, "grave_knight", 3, 0)
    windup(cw, m, "grave_slam", p)
    run_to_resolve(cw, m)
    assert p.hp < p.hp_max
    hp = p.hp
    windup(cw, m, "grave_slam", p)
    cw.combat._apply(p, m, {"skill_pct": 0.1, "effects": [{"type": "stun", "duration_s": 1.5}]})
    assert m.cast is None
    tick(cw, 40)
    assert p.hp == hp


def test_projectile_ability_casts_then_homes_in(cw):
    s, p = setup(cw)
    tough(p)
    m = spawn_mob(cw, "cultist_acolyte", 10, 0)
    windup(cw, m, "acolyte_bolt", p)
    assert m.cast is not None and not any(pr.owner is m for pr in cw.combat.projectiles)
    tick(cw, 80)
    assert evs(s, "cast")[0]["ab"] == "acolyte_bolt" and p.hp < p.hp_max
    assert evs(s, "proj")[0]["dst"] == p.id and evs(s, "proj_end")[0]["why"] == "hit"


@pytest.fixture
def aw():
    return flat(World(DATA, rng=FixedRng()))


def test_ai_uses_abilities_by_cooldown(aw):
    s, p = setup(aw)
    tough(p)
    place(aw, p, 90.0, 90.0)
    m = spawn_mob(aw, "bandit_cutthroat", 90.0, 92.5)
    tick(aw, 135)
    first = [e for e in evs(s, "cast") if e["ab"] != "attack"]
    assert len(first) == 1 and first[0]["ab"] == "cutthroat_slash"
    tick(aw, 60)
    n = [e for e in evs(s, "cast") if e["ab"] != "attack"]
    assert len(n) == 2


def test_the_mob_attack_loop_faces_its_target_swings_with_a_windup_and_hits(aw):
    s, p = setup(aw)
    tough(p)
    place(aw, p, 90.0, 90.0)
    m = spawn_mob(aw, "skeleton_warrior", 90.0, 92.0)
    m.yaw = 2.0
    m.threat[p.id] = 1.0
    tick(aw, 2)
    cast = [e for e in evs(s, "cast") if e["ab"] == "attack"]
    assert cast and cast[0]["dst"] == p.id and cast[0]["windup_ms"] == round(aw.data.balance["ai"]["attack_windup_s"] * 1000)
    assert m.yaw == pytest.approx(math.atan2(0, -2))
    tick(aw, 12)
    assert p.hp < p.hp_max and not evs(s, "telegraph")


def test_caster_keeps_range(aw):
    s, p = setup(aw)
    tough(p)
    place(aw, p, 90.0, 90.0)
    m = spawn_mob(aw, "cultist_acolyte", 90.0, 76.0)
    tick(aw, 100)
    assert math.hypot(m.x - p.x, m.z - p.z) >= DATA.mobs["cultist_acolyte"]["keep_range_m"] - 1.0
    assert evs(s, "cast")


def test_wolf_pack_shares_aggro(aw):
    s, p = setup(aw)
    place(aw, p, 90.0, 90.0)
    w1, w2, w3 = [e for e in aw.mobs if e.proto == "forest_wolf"][:3]
    spawn_mob(aw, "forest_wolf", 90.0, 78.0)
    place(aw, w2, 90.0, 66.0)
    place(aw, w3, 90.0, 40.0)
    for w in (w2, w3):
        w.home, w.spawn = (w.x, w.z), {"pos": [w.x, w.z], "radius": 1.0}
    tick(aw, 2)
    assert p.id in w2.threat and p.id not in w3.threat


@pytest.mark.parametrize("rid", [r for r in DATA.regions if DATA.regions[r]["mob_spawns"] and not DATA.regions[r].get("instance")
                                  and not DATA.regions[r].get("dev")])
def test_spawn_placement_is_valid(rid):
    reg = DATA.regions[rid]
    region = Region.from_data(reg, DATA.terrains[reg["terrain"]])
    (x0, z0), (x1, z1) = reg["bounds"]["min"], reg["bounds"]["max"]
    for sp in reg["mob_spawns"]:
        (cx, cz), r = sp["pos"], sp["radius"]
        assert x0 + r <= cx <= x1 - r and z0 + r <= cz <= z1 - r, sp
        assert not region.blocked(cx, cz, 0.5), sp
        assert not region.in_safe_zone(cx, cz) and not region.spot(cx, cz).safe, sp
        assert math.hypot(cx - reg["spawn"][0], cz - reg["spawn"][1]) > r + 20, sp
    w = World(DATA, rid)
    assert (40 if rid == "forest_isle" else 80) <= len(w.mobs) <= 100  # the island is the small starter region
    for m in w.mobs:
        assert not region.blocked(m.x, m.z, 0.5) and x0 <= m.x <= x1 and z0 <= m.z <= z1


def test_levels_rise_away_from_the_city_gate():
    reg = DATA.regions["haelion"]
    zones = DATA.terrains["haelion"].zones
    gate_z = POIS["north_gate"]["pos"][1]
    wild = [sp for sp in reg["mob_spawns"] if not zones.at(*sp["pos"]).pvp]
    pts = sorted((gate_z - sp["pos"][1], DATA.mobs[sp["mob"]]["level"]) for sp in wild)
    near, far = pts[:4], pts[-4:]
    assert max(lv for _, lv in near) <= 6 and min(lv for _, lv in far) >= 6
    assert {sp["mob"] for sp in wild} == {
        "skeleton_warrior", "bandit_cutthroat", "forest_wolf", "cultist_acolyte", "grave_knight", "bandit_chieftain",
        "dire_wolf", "cultist_zealot", "bandit_marauder"}


def test_perf_fifty_bots_real_greenvale_mobs(capsys):
    w = World(DATA, rng=FixedRng())
    rng = random.Random(5)
    bots = []
    for i in range(50):
        p, _ = w.enter(FakeSession(), char(i + 1))
        tough(p)
        sp = rng.choice(w.region.mob_spawns)
        place(w, p, sp["pos"][0] + rng.uniform(-6, 6), sp["pos"][1] + rng.uniform(-6, 6))
        bots.append(p)
    tick(w, 20)
    t0 = time.perf_counter()
    for t in range(200):
        for p in bots:
            near = min((m for m in w.mobs if m.state != "dead"), key=lambda m: (m.x - p.x) ** 2 + (m.z - p.z) ** 2)
            w.queue_input(p, t + 1, (rng.uniform(-1, 1), rng.uniform(-1, 1)), rng.uniform(-3, 3),
                          rng.choice((None, "ab1", "ab2")), select=near.id)
        tick(w)
    ms = (time.perf_counter() - t0) * 1000 / 200
    with capsys.disabled():
        print(f"\n50 bots + {len(w.mobs)} greenvale mobs (abilities active): {ms:.2f} ms/tick")
    assert ms < 30


@pytest.mark.parametrize("name,fn,expect", [
    ("abilities", lambda o: o["acolyte_bolt"].__setitem__("shape", "cone"), "unknown shape"),
    ("abilities", lambda o: o["profane_circle"].pop("windup_s"), "'windup_s'"),
    ("abilities", lambda o: o["profane_circle"].__setitem__("centre", "sky"), "'centre' must be"),
    ("abilities", lambda o: o["profane_circle"].pop("centre"), "'centre' must be"),
    ("abilities", lambda o: o["cutthroat_slash"].__setitem__("shape", "melee_arc"), "unknown shape"),
    ("abilities", lambda o: o["wolf_pounce"].__setitem__("max_targets", 2), "'max_targets' is an integer for circles"),
    ("abilities", lambda o: o["acolyte_bolt"].__setitem__("owner", "boss"), "'owner' must be 'mob'"),
    ("mobs", lambda o: o["forest_wolf"].__setitem__("abilities", ["cleave"]), "'cleave' is not a mob ability"),
    ("mobs", lambda o: o["forest_wolf"].__setitem__("abilities", ["nope"]), "'nope' is not a mob ability"),
    ("mobs", lambda o: o["forest_wolf"].__setitem__("rank", "king"), "'rank' must be"),
    ("mobs", lambda o: o["grave_knight"].pop("elite"), "exactly the elite rank carries"),
    ("mobs", lambda o: o["forest_wolf"].__setitem__("elite", {}), "exactly the elite rank carries"),
    ("mobs", lambda o: o["grave_knight"]["elite"].__setitem__("hp_mult", 0.5), "'hp_mult' must be >= 1"),
    ("mobs", lambda o: o["grave_knight"]["elite"].pop("xp_mult"), "'xp_mult'"),
    ("mobs", lambda o: o["forest_wolf"].pop("model"), "'model'"),
    ("mobs", lambda o: o["forest_wolf"].__setitem__("dodge", 0.5), "'dodge' must be in 0..0.3"),
])
def test_broken_mob_data_fails(data_dir, name, fn, expect):
    edit(data_dir, name, fn)
    with pytest.raises(DataError) as e:
        load_game_data(data_dir)
    assert expect in str(e.value)
