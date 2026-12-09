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
    """Start mob ability `key` against `target`; returns the telegraph event."""
    world.combat.mob_ability(m, key, AB[key], target)
    world.combat.flush()
    return m.cast


def telegraph(s):
    return evs(s, "telegraph")[-1]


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


def test_telegraph_event_circle_has_resolve_tick_and_geometry(cw):
    s, p = setup(cw)
    m = spawn_mob(cw, "cultist_acolyte", 8, 0)
    windup(cw, m, "profane_circle", p)
    tick(cw)
    ev = telegraph(s)
    spec = AB["profane_circle"]
    assert ev == {"k": "telegraph", "src": m.id, "ab": "profane_circle", "shape": "circle", "pos": [0.0, 0.0],
                  "yaw": round(math.atan2(-8, 0), 3), "radius": spec["radius"],
                  "resolve_tick": 0 + round(spec["telegraph_s"] * cw.tick_rate)}
    assert m.state == "cast" and m.cast is not None


def test_telegraph_event_cone_and_line_fields(cw):
    s, p = setup(cw)
    m = spawn_mob(cw, "bandit_cutthroat", 2, 0)
    windup(cw, m, "cutthroat_slash", p)
    tick(cw)
    ev = telegraph(s)
    assert (ev["shape"], ev["pos"], ev["length"], ev["angle"]) == ("cone", [2.0, 0.0], 3.0, 100)
    w = spawn_mob(cw, "forest_wolf", 5, 0)
    windup(cw, w, "wolf_pounce", p)
    tick(cw)
    ev = telegraph(s)
    assert (ev["shape"], ev["length"], ev["width"]) == ("line", 6.0, 1.6) and "radius" not in ev


def hp_after(world, p, m):
    hp = p.hp
    run_to_resolve(world, m)
    return hp - p.hp


def test_circle_resolves_only_at_resolve_tick_hitting_those_inside(cw):
    s, p = setup(cw)
    tough(p)
    far = tough(setup(cw, cid=2)[1])
    place(cw, far, 12.0, 0.0)
    m = spawn_mob(cw, "cultist_acolyte", 8, 0)
    windup(cw, m, "profane_circle", p)
    tick(cw, 10)
    assert p.hp == p.hp_max and m.cast is not None
    assert hp_after(cw, p, m) > 0 and far.hp == far.hp_max
    assert [e["dst"] for e in evs(s, "dmg")] == [p.id]


def test_dodging_out_before_resolve_avoids_and_stepping_in_gets_hit(cw):
    s, p = setup(cw)
    tough(p)
    m = spawn_mob(cw, "cultist_acolyte", 8, 0)
    windup(cw, m, "profane_circle", p)
    tick(cw, 5)
    place(cw, p, 6.0, 0.0)
    assert hp_after(cw, p, m) == 0
    s2, q = setup(cw, cid=2)
    tough(q)
    place(cw, p, 0.0, 0.0)
    place(cw, q, 12.0, 0.0)
    windup(cw, m, "profane_circle", p)
    tick(cw, 5)
    place(cw, p, 20.0, 0.0)
    place(cw, q, 0.5, 0.0)
    assert hp_after(cw, q, m) > 0 and p.hp == p.hp_max


def test_iframes_at_resolve_tick_avoid_damage(cw):
    s, p = setup(cw)
    tough(p)
    m = spawn_mob(cw, "grave_knight", 3, 0)
    windup(cw, m, "grave_slam", p)
    while m.cast[0] - cw.tick_no > 2:
        tick(cw)
    do(cw, p, "dodge", move=(1, 0))
    assert p.iframe_until > m.cast[0]
    assert hp_after(cw, p, m) == 0 and not evs(s, "dmg")


def test_cone_hits_front_not_behind_or_outside_angle(cw):
    s, p = setup(cw)
    tough(p)
    side, back = tough(setup(cw, cid=2)[1]), tough(setup(cw, cid=3)[1])
    m = spawn_mob(cw, "bandit_cutthroat", 2, 0)
    place(cw, side, 2.0, 2.5)
    place(cw, back, 3.5, 0.0)
    windup(cw, m, "cutthroat_slash", p)
    run_to_resolve(cw, m)
    assert p.hp < p.hp_max and side.hp == side.hp_max and back.hp == back.hp_max


def test_line_hits_along_length_and_width_only(cw):
    s, p = setup(cw)
    tough(p)
    wide, long_ = tough(setup(cw, cid=2)[1]), tough(setup(cw, cid=3)[1])
    m = spawn_mob(cw, "forest_wolf", 5, 0)
    place(cw, wide, 3.0, 2.0)
    place(cw, long_, -2.0, 0.0)
    windup(cw, m, "wolf_pounce", p)
    run_to_resolve(cw, m)
    assert p.hp < p.hp_max and wide.hp == wide.hp_max and long_.hp == long_.hp_max


def test_self_centered_circle_follows_caster_and_stun_interrupts(cw):
    s, p = setup(cw)
    tough(p)
    m = spawn_mob(cw, "grave_knight", 3, 0)
    windup(cw, m, "grave_slam", p)
    tick(cw)
    assert telegraph(s)["pos"] == [3.0, 0.0]
    cw.combat._apply(p, m, {"skill_pct": 0.1, "effects": [{"type": "stun", "duration_s": 1.5}]})
    assert m.cast is None
    tick(cw, 40)
    assert p.hp == p.hp_max


def test_projectile_ability_casts_then_hits(cw):
    s, p = setup(cw)
    tough(p)
    m = spawn_mob(cw, "cultist_acolyte", 10, 0)
    windup(cw, m, "acolyte_bolt", p)
    assert m.cast is not None and not any(pr.owner is m for pr in cw.combat.projectiles)
    tick(cw, 80)
    assert evs(s, "cast")[0]["ab"] == "acolyte_bolt" and p.hp < p.hp_max


@pytest.fixture
def aw():
    return flat(World(DATA, rng=FixedRng()))


def test_ai_uses_abilities_by_cooldown(aw):
    s, p = setup(aw)
    tough(p)
    place(aw, p, 90.0, 90.0)
    m = spawn_mob(aw, "bandit_cutthroat", 90.0, 92.5)
    tick(aw, 135)
    first = [e for e in evs(s, "telegraph") if e["ab"] != "attack"]
    assert len(first) == 1 and first[0]["ab"] == "cutthroat_slash"
    tick(aw, 40)
    rt = [e["resolve_tick"] for e in evs(s, "telegraph") if e["ab"] != "attack"]
    assert len(rt) == 2 and rt[1] - rt[0] >= round(AB["cutthroat_slash"]["cooldown_s"] * aw.tick_rate)


def test_caster_keeps_range(aw):
    s, p = setup(aw)
    tough(p)
    place(aw, p, 90.0, 90.0)
    m = spawn_mob(aw, "cultist_acolyte", 90.0, 76.0)
    tick(aw, 100)
    assert math.hypot(m.x - p.x, m.z - p.z) >= DATA.mobs["cultist_acolyte"]["keep_range_m"] - 1.0
    assert evs(s, "cast") or evs(s, "telegraph")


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
    assert 80 <= len(w.mobs) <= 100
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
            w.queue_input(p, t + 1, (rng.uniform(-1, 1), rng.uniform(-1, 1)), rng.uniform(-3, 3),
                          rng.choice((None, "attack", "ab1")), (rng.uniform(-9, 9), rng.uniform(-9, 9)))
        tick(w)
    ms = (time.perf_counter() - t0) * 1000 / 200
    with capsys.disabled():
        print(f"\n50 bots + {len(w.mobs)} greenvale mobs (abilities active): {ms:.2f} ms/tick")
    assert ms < 30


@pytest.mark.parametrize("name,fn,expect", [
    ("abilities", lambda o: o["acolyte_bolt"].__setitem__("shape", "melee_arc"), "mob ability shape must be one of"),
    ("abilities", lambda o: o["profane_circle"].pop("telegraph_s"), "'telegraph_s'"),
    ("abilities", lambda o: o["profane_circle"].__setitem__("center", "sky"), "'center' must be"),
    ("abilities", lambda o: o["cutthroat_slash"].__setitem__("angle_deg", 400), "'angle_deg' must be in (0, 360]"),
    ("abilities", lambda o: o["wolf_pounce"].pop("width"), "'width'"),
    ("abilities", lambda o: o["acolyte_bolt"].__setitem__("owner", "boss"), "'owner' must be 'mob'"),
    ("mobs", lambda o: o["forest_wolf"].__setitem__("abilities", ["cleave"]), "'cleave' is not a mob ability"),
    ("mobs", lambda o: o["forest_wolf"].__setitem__("abilities", ["nope"]), "'nope' is not a mob ability"),
    ("mobs", lambda o: o["forest_wolf"].__setitem__("rank", "king"), "'rank' must be"),
    ("mobs", lambda o: o["grave_knight"].pop("elite"), "exactly the elite rank carries"),
    ("mobs", lambda o: o["forest_wolf"].__setitem__("elite", {}), "exactly the elite rank carries"),
    ("mobs", lambda o: o["grave_knight"]["elite"].__setitem__("hp_mult", 0.5), "'hp_mult' must be >= 1"),
    ("mobs", lambda o: o["grave_knight"]["elite"].pop("xp_mult"), "'xp_mult'"),
    ("mobs", lambda o: o["forest_wolf"].pop("model"), "'model'"),
])
def test_broken_mob_data_fails(data_dir, name, fn, expect):
    edit(data_dir, name, fn)
    with pytest.raises(DataError) as e:
        load_game_data(data_dir)
    assert expect in str(e.value)
