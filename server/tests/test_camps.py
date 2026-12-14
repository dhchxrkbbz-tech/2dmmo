"""Living world, phase 1 (LW-A1..A4): camp placement, density, lazy activation, respawn, elites, wildlife, night layer."""
import math
import random
import statistics
import time

import pytest

from conftest import DATA
from haelion_server.world.camps import Site, generate_sites
from haelion_server.world.snapshot import _full
from haelion_server.world.world import World
from test_combat import tick
from test_data import data_dir, edit  # noqa: F401 (data_dir is a fixture)
from test_world import join

CFG = DATA.camps
PL = CFG["placement"]
RARE_UP = ("rare", "epic", "legendary")


@pytest.fixture
def lw():
    return World(DATA, "haelion", camps=True)


@pytest.fixture(scope="module")
def sites():
    w = World(DATA, "haelion", camps=True)
    return [c.site for c in w.camps.camps]


def tough(p):
    p.hp = p.hp_max = 10 ** 7
    return p


def at(world, site, dx=None, dz=0.0):
    """A player standing near a site (by default just outside the pack's aggro); ticks until the camp has come alive.
    Only this site can activate: the camps around it would disturb a test of one pack."""
    dx = (35.0 if site.x < 100 else -35.0) if dx is None else dx
    world.camps.cells = {(math.floor(site.x / 64), math.floor(site.z / 64)): [world.camps.camps[site.id]]}
    s, p, _ = join(world, pos=(site.x + dx, site.z + dz))
    tough(p)
    tick(world, world.camps.cfg["activation"]["check_ticks"] + 1)
    return s, p


def camp(world, site):
    return world.camps.camps[site.id]


def find(sites, **kw):
    """The first site matching `kw` that no hand-placed spawn group is near enough to disturb a test."""
    return next(s for s in sites if all(getattr(s, k) == v for k, v in kw.items()) and 150 < s.x < 1400 and 150 < s.z < 1400 and not any(
        math.hypot(sp["pos"][0] - s.x, sp["pos"][1] - s.z) < 60 + sp["radius"] for sp in DATA.regions["haelion"]["mob_spawns"]))


def calm(c):
    for m in c.members:
        m.threat.clear()
        m.cast = None  # a windup still pending would land (and re-stamp the combat) whatever the distance
        m.combat_tick = -10 ** 9


def day_camps(sites):
    return [s for s in sites if s.kind == "camp" and not s.night_only]


# ---- placement ---------------------------------------------------------------------------------------------------

def test_sites_stay_off_safe_zones_roads_water_and_steep_ground(lw, sites):
    t, region = lw.region.terrain, lw.region
    assert len(sites) > 800
    for s in sites:
        assert not region.in_safe_zone(s.x, s.z), s
        assert t.biome_at(s.x, s.z) != "city" and t.depth(s.x, s.z) <= 0.05 and t.slope_deg(s.x, s.z) <= PL["max_slope_deg"]
        assert region.min_x < s.x < region.max_x and region.min_z < s.z < region.max_z


def test_sites_keep_the_road_and_safe_buffers(lw, sites):
    t = lw.region.terrain
    pts = [(x, z, r["width"] / 2) for r in t.roads for x, z, _ in r["samples"]]
    for s in sites:
        gap = min(math.hypot(s.x - x, s.z - z) - half for x, z, half in pts if abs(x - s.x) < 40 and abs(z - s.z) < 40) \
            if any(abs(x - s.x) < 40 and abs(z - s.z) < 40 for x, z, _ in pts) else math.inf
        assert gap >= PL["road_buffer_m"] - 0.01, (s, gap)
        for k in range(16):
            a = k * math.pi / 8
            assert not lw.region.in_safe_zone(s.x + math.cos(a) * PL["safe_buffer_m"], s.z + math.sin(a) * PL["safe_buffer_m"])


def test_sites_avoid_pois_and_hand_placed_spawns(lw, sites):
    t = lw.region.terrain
    for s in sites:
        for p in t.pois:
            assert math.hypot(s.x - p["pos"][0], s.z - p["pos"][1]) >= p["radius"] + min(PL["poi_buffer_m"], PL["mob_spawn_buffer_m"])
        for sp in lw.region.mob_spawns:
            assert math.hypot(s.x - sp["pos"][0], s.z - sp["pos"][1]) >= sp["radius"] + PL["mob_spawn_buffer_m"]


def test_generation_is_deterministic(lw, sites):
    again = generate_sites(lw.region.terrain, lw.region, CFG, DATA.mobs)
    assert again == sites and all(isinstance(s, Site) for s in again)


def test_density_is_dense_and_packs_are_two_to_five(sites):
    day = day_camps(sites)
    assert all(2 <= s.size <= 5 for s in sites if s.kind == "camp")
    assert sum(s.size for s in sites) > 3000
    nearest = [min(math.hypot(a.x - b.x, a.z - b.z) for b in day if b is not a) for a in day[::6]]
    assert 20 <= statistics.median(nearest) <= 45
    assert min(nearest) >= 12


def test_camp_levels_follow_the_zone_bands(lw, sites):
    for s in sites:
        band = lw.region.spot(s.x, s.z).level
        lvl = DATA.mobs[s.tiers[s.base]]["level"]
        assert band is not None
        if s.kind == "camp":
            assert abs(lvl - (band[0] + band[1]) / 2) <= CFG["level_tolerance"], s


def test_every_template_is_used_and_undead_gather_at_the_ruins(lw, sites):
    assert {s.template for s in sites} == {t for t, v in CFG["templates"].items() if not v.get("fixed_only")}
    undead = ("undead_camp", "night_undead")
    near = [s for s in sites if s.kind == "camp" and math.hypot(s.x - 598, s.z - 750) < 120]
    rest = [s for s in sites if s.kind == "camp"]
    assert any("old_ruins" in lw.region.spot(s.x, s.z).areas and s.template in undead for s in near)
    assert sum(s.template in undead for s in near) / len(near) > 1.5 * sum(s.template in undead for s in rest) / len(rest)


# ---- lazy activation and respawn -----------------------------------------------------------------------------------

def test_nothing_exists_until_a_player_comes_near(lw, sites):
    base = len(lw.mobs)
    tick(lw, 40)
    assert len(lw.mobs) == base and not lw.camps.active
    s = find(sites, template="goblin_camp")
    _, p = at(lw, s)
    c = camp(lw, s)
    assert c.active and len(c.members) == s.size and len(lw.mobs) >= base + s.size
    assert all(m.camp is c and m in lw.mobs and m.id in lw.entities for m in c.members)
    ids = [m.id for m in c.members]
    lw.teleport_to(p, s.x + 400, s.z)
    tick(lw, 11)
    assert not c.active and not c.members and all(i not in lw.entities for i in ids)


def test_camp_in_a_fight_stays_while_the_player_is_within_the_give_up_range(lw, sites):
    s = find(sites, template="goblin_camp")
    _, p = at(lw, s)
    c = camp(lw, s)
    c.members[0].threat[p.id] = 1.0
    lw.teleport_to(p, s.x + 30, s.z)
    tick(lw, 11)
    assert c.active
    lw.teleport_to(p, s.x + 400, s.z)
    calm(c)
    tick(lw, 11)
    assert not c.active


def test_cleared_camp_respawns_after_its_delay(lw, sites):
    s = find(sites, template="bandit_camp")
    _, p = at(lw, s)
    c = camp(lw, s)
    for m in list(c.members):
        lw.combat._die(m, p)
    tick(lw, lw.combat.ticks(2.0) + 2)
    assert not c.active and not c.members
    delay = round(s.respawn_s * lw.tick_rate)
    assert delay - 2 * lw.tick_rate <= c.ready_tick - lw.tick_no <= delay
    tick(lw, 40)
    assert not c.active
    lw.tick(c.ready_tick // 10 * 10 + 10)
    assert c.active and len(c.members) == s.size and all(m.hp == m.hp_max for m in c.members)


def test_walking_away_from_a_fought_camp_does_not_reset_it(lw, sites):
    s = find(sites, template="goblin_camp")
    _, p = at(lw, s)
    c = camp(lw, s)
    lw.combat._die(c.members[0], p)
    tick(lw, 45)
    lw.teleport_to(p, s.x + 400, s.z)
    tick(lw, 11)
    lw.teleport_to(p, s.x, s.z)
    tick(lw, 11)
    assert not c.active and c.ready_tick > lw.tick_no


# ---- elites ----------------------------------------------------------------------------------------------------------

def test_elite_rate_is_about_the_configured_chance(sites):
    camps = [s for s in sites if s.kind == "camp"]
    rate = sum(bool(s.elite_name) for s in camps) / len(camps)
    assert abs(rate - CFG["elite"]["chance"]) < 0.05
    assert not any(s.elite_name for s in sites if s.kind == "wildlife")


def test_elite_has_a_name_multipliers_and_shows_in_the_snapshot(lw, sites):
    s = next(x for x in sites if x.elite_name and not x.night_only)
    _, p = at(lw, s)
    c = camp(lw, s)
    e, plain = c.members[0], c.members[1]
    d, el = DATA.mobs[e.proto], CFG["elite"]
    assert e.elite and e.name == s.elite_name and e.hp == round(d["hp"] * el["hp_mult"]) and e.atk == d["attack"] * el["dmg_mult"]
    assert e.xp_mult == el["xp_mult"] and not plain.elite and plain.hp == DATA.mobs[plain.proto]["hp"]
    full, plain_full = _full(e.id, e), _full(plain.id, plain)
    assert full["elite"] is True and full["name"] == s.elite_name
    assert "elite" not in plain_full and "name" not in plain_full


def test_elite_always_drops_rare_or_better_gear(lw, sites):
    s = next(x for x in sites if x.elite_name and not x.night_only)
    _, p = at(lw, s)
    e = camp(lw, s).members[0]
    for seed in range(40):
        lw.item_rng = random.Random(seed)
        p.loot.clear()
        e.threat = {p.id: 1.0}
        lw.combat._die(e, p)
        e.state = "idle"
        assert any(l.item is not None and l.rarity in RARE_UP for l in p.loot.values()), seed
    assert DATA.loot["bandit"]["item_chance"] < 0.5


def test_every_tier_of_every_camp_template_has_a_drop_pool():
    from haelion_server.data import drop_pool
    for t in CFG["templates"].values():
        if t["kind"] == "camp":
            for mob in t["tiers"]:
                assert drop_pool(DATA.items, DATA.mobs[mob]["level"], DATA.loot[DATA.mobs[mob]["loot_table"]].get("slots")), mob


# ---- wildlife --------------------------------------------------------------------------------------------------------

def test_deer_and_rabbits_run_from_players(lw, sites):
    for tpl in ("deer_herd", "rabbit_warren"):
        s = find(sites, template=tpl)
        _, p = at(lw, s, dx=-40)
        animals = camp(lw, s).members
        lw.teleport_to(p, animals[0].x - 4, animals[0].z)
        d0 = math.hypot(animals[0].x - p.x, animals[0].z - p.z)
        tick(lw, 8)
        assert animals[0].state == "move" and animals[0].ai == "flee"
        tick(lw, 22)
        assert math.hypot(animals[0].x - p.x, animals[0].z - p.z) > d0 + 3
        lw.release(p)


def test_wildlife_that_is_hit_runs_and_still_credits_the_kill(lw, sites):
    s = find(sites, template="deer_herd")
    _, p = at(lw, s, dx=-45)
    deer = camp(lw, s).members[0]
    deer.hp = deer.hp_max = 10 ** 6
    lw.teleport_to(p, deer.x - 30, deer.z)
    lw.combat._apply(p, deer, {"skill_pct": 0.2, "effects": []})
    tick(lw, 10)
    assert deer.ai == "flee" and deer.hp < deer.hp_max and p.id in deer.threat
    xp = p.xp
    lw.combat._die(deer, p)
    assert p.xp > xp


def test_boar_ignores_players_until_hit_then_fights_back(lw, sites):
    s = find(sites, template="boar_sounder")
    _, p = at(lw, s, dx=-40)
    boar = camp(lw, s).members[0]
    lw.teleport_to(p, boar.x - 3, boar.z)
    tick(lw, 60)
    assert p.hp == p.hp_max and boar.ai != "chase"
    lw.combat._apply(p, boar, {"skill_pct": 0.1, "effects": []})
    tick(lw, 80)
    assert boar.ai == "chase" and p.hp < p.hp_max


def test_wildlife_drops_small_materials_and_xp(lw, sites):
    s = find(sites, template="boar_sounder")
    _, p = at(lw, s)
    got = set()
    boar = camp(lw, s).members[0]
    for seed in range(30):
        lw.item_rng = random.Random(seed)
        p.loot.clear()
        boar.threat = {p.id: 1.0}
        lw.combat._die(boar, p)
        boar.state = "idle"
        got |= {l.proto for l in p.loot.values()}
    assert {"raw_hide", "boar_tusk"} <= got and not any(g in got for g in ("bandit_cloth", "wolf_pelt"))


# ---- night -----------------------------------------------------------------------------------------------------------

def test_night_only_packs_appear_at_night_and_leave_at_dawn(lw, sites):
    s = find(sites, template="night_undead")
    lw.camps.phase_fn = lambda: "day"
    _, p = at(lw, s, dx=-40)
    assert not camp(lw, s).active
    lw.camps.phase_fn = lambda: "night"
    tick(lw, 11)
    c = camp(lw, s)
    assert c.active and all(m.night for m in c.members)
    lw.camps.phase_fn = lambda: "dawn"
    lw.teleport_to(p, s.x - 70, s.z)  # beyond the AOI: nobody sees the pack go, so it goes at once
    tick(lw, 11)
    assert not c.active


def test_dawn_never_pulls_a_pack_out_of_a_fight_and_waits_in_view(lw, sites):
    s = find(sites, template="night_wolves")
    lw.camps.phase_fn = lambda: "night"
    _, p = at(lw, s, dx=-40)
    c = camp(lw, s)
    assert c.active
    lw.camps.phase_fn = lambda: "day"
    tick(lw, 11)
    assert c.active  # seen: stays for the grace period
    grace = lw.combat.ticks(CFG["activation"]["dawn_grace_s"])
    tick(lw, grace // 2)
    assert c.active
    lw.teleport_to(p, s.x - 8, s.z)
    tick(lw, grace)
    assert c.active and p.hp < p.hp_max  # in a fight, past the grace: stays
    lw.teleport_to(p, s.x - 70, s.z)
    calm(c)
    tick(lw, 11)
    assert not c.active


def test_day_camps_get_stronger_at_night(lw, sites):
    s = next(x for x in sites if x.kind == "camp" and not x.night_only and x.base + 1 < len(x.tiers) and not x.elite_name)
    lw.camps.phase_fn = lambda: "night"
    _, p = at(lw, s)
    c = camp(lw, s)
    n = CFG["night"]
    top = s.tiers[s.base + n["tier_bonus"]]
    assert c.active and all(m.night for m in c.members)
    m = next(m for m in c.members if m.proto == top)
    assert m.hp == round(DATA.mobs[top]["hp"] * n["hp_mult"]) and m.level > DATA.mobs[s.tiers[s.base]]["level"] - 1
    lw.camps.phase_fn = lambda: "day"
    lw.teleport_to(p, s.x + 100, s.z)
    tick(lw, 11)
    assert not c.active
    lw.teleport_to(p, s.x, s.z)
    tick(lw, 11)
    assert c.active and not any(m.night for m in c.members)


def test_night_kills_carry_the_flag_and_drop_better_loot(lw, sites):
    s = find(sites, template="bandit_camp")
    lw.camps.phase_fn = lambda: "day"
    _, p = at(lw, s)
    m = camp(lw, s).members[1]
    counts = {}
    for night in (False, True):
        m.night = night
        total = 0
        for seed in range(300):
            lw.item_rng = random.Random(seed)
            p.loot.clear()
            m.threat = {p.id: 1.0}
            lw.combat._die(m, p)
            m.state = "idle"
            total += sum(l.item is not None and l.rarity in RARE_UP for l in p.loot.values())
        counts[night] = total
    assert counts[True] > counts[False] * 1.2
    lw.combat.flush()
    m.night = True
    lw.combat._die(m, p)
    assert any(ev.get("night") for _, _, ev in lw.combat._events if ev["k"] == "death")
    assert _full(m.id, m)["night"] is True


# ---- data and performance --------------------------------------------------------------------------------------------

@pytest.mark.parametrize("change, err", [
    (lambda o: o["templates"]["goblin_camp"].__setitem__("tiers", ["ghost"]), "tiers"),
    (lambda o: o["templates"]["deer_herd"].__setitem__("tiers", ["wild_boar", "forest_wolf"]), "wildlife"),
    (lambda o: o["templates"]["wolf_den"].__setitem__("biomes", ["swamp"]), "biomes"),
    (lambda o: o["activation"].__setitem__("deactivate_m", 10), "deactivate_m"),
    (lambda o: o["elite"].__setitem__("chance", 2), "elite.chance"),
])
def test_camps_data_is_validated(data_dir, change, err):
    from haelion_server.data import DataError, load_game_data
    edit(data_dir, "camps", change)
    with pytest.raises(DataError, match=err):
        load_game_data(data_dir)


def test_living_world_is_off_by_default_and_on_for_the_server_realm():
    from haelion_server.config import Config
    from haelion_server.world.realm import Realm
    assert World(DATA, "haelion").camps is None and Realm(DATA).worlds["haelion"].camps is None
    assert Realm(DATA, living_world=True).worlds["haelion"].camps is not None and Config().living_world


def test_tick_time_with_a_scattered_crowd_and_a_fully_populated_map(lw, sites, capsys):
    rng = random.Random(5)
    players = []
    for i in range(20):
        s = rng.choice(day_camps(sites))
        players.append(join(lw, cid=i + 1, pos=(s.x, s.z))[1])
    tick(lw, 12)
    active, mobs = len(lw.camps.active), len(lw.mobs)
    t0 = time.perf_counter()
    tick(lw, 60)
    lazy_ms = (time.perf_counter() - t0) / 60 * 1000
    for c in lw.camps.camps:
        if not c.active:
            lw.camps._spawn(c, False, lw.tick_no)
    full_mobs = len(lw.mobs)
    t0 = time.perf_counter()
    tick(lw, 10)
    full_ms = (time.perf_counter() - t0) / 10 * 1000
    with capsys.disabled():
        print(f"\nlazy: {active} camps / {mobs} mobs {lazy_ms:.1f} ms/tick; every camp spawned: {full_mobs} mobs {full_ms:.1f} ms/tick")
    assert lazy_ms < 25 and mobs < full_mobs / 3
