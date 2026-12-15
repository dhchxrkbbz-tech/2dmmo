"""S-062a: per-region environment, the saved floor height, deck slope validation at load."""
import dataclasses
import json
import shutil
from types import MappingProxyType

import pytest

from conftest import DATA, HAELION, move_to
from haelion_server.data import DataError, load_game_data
from haelion_server.db import Database, repository as repo
from haelion_server.persist import char_row
from haelion_server.world.decks import DeckMap
from haelion_server.world.environment import Environment, time_of_day
from haelion_server.world.realm import Realm
from haelion_server.world.snapshot import save_sig
from haelion_server.world.world import World
from test_combat import FixedRng
from test_data import REAL
from test_decks import poly, region
from test_environment import Clock
from test_realm import enter, msgs, tick
from test_world import FakeSession, char



def env_realm(clock, sample_env, **world):
    regions = {**DATA.regions, "sample": {**DATA.regions["sample"], "environment": sample_env}}
    bal = MappingProxyType({**HAELION.balance, "world": MappingProxyType({**HAELION.balance["world"], **world})})
    realm = Realm(dataclasses.replace(HAELION, balance=bal, regions=regions))
    realm.utc = clock
    realm.env = Environment(realm, clock, "test")
    return realm


# --- per-region environment ---------------------------------------------------------------------------------------------

def test_a_region_can_freeze_the_time_and_drop_the_weather_while_others_keep_the_cycle():
    clock = Clock(1_700_000_000.0)
    realm = env_realm(clock, {"fixed_time": 0.85, "weather_enabled": False})
    env = realm.env
    assert env.zones  # the world still has weather
    assert env.fixed_in("sample") == 0.85 and env.fixed_in("haelion") is None
    assert not env.weather_in("sample") and env.weather_in("haelion")
    assert env.phase(region_id="sample") == "dusk"
    day = DATA.balance["world"]["day_s"]
    assert env.time_msg(clock.now, "haelion")["t"] == round(time_of_day(clock.now, day), 6)
    frozen = env.time_msg(clock.now, "sample")
    assert frozen["t"] == 0.85 and frozen["day_s"] > 10 ** 8

    s, p, _ = enter(realm)
    move_to(realm, p, "sample", *DATA.regions["sample"]["spawn"])
    s.sent.clear()
    env.enter(p)
    assert msgs(s, "world_time")[0]["t"] == 0.85 and not msgs(s, "weather") and p.wzone == ""
    tick(realm)
    clock.now += 10 ** 6
    tick(realm)
    assert not msgs(s, "weather") and msgs(s, "world_time")[-1]["t"] == 0.85  # the periodic sync repeats the frozen time


def test_the_global_value_is_the_default_of_a_region_without_an_override():
    clock = Clock(1_700_000_000.0)
    realm = env_realm(clock, {}, fixed_time=0.5, weather_enabled=False)
    env = realm.env
    assert env.fixed_in("sample") == env.fixed_in("haelion") == 0.5 and not env.zones
    realm = env_realm(clock, {"weather_enabled": True}, fixed_time=0.5, weather_enabled=False)
    assert realm.env.weather_in("sample") and not realm.env.weather_in("haelion") and realm.env.zones


def test_set_time_moves_only_regions_with_a_running_clock():
    clock = Clock(1_700_000_000.0)
    realm = env_realm(clock, {"fixed_time": 0.85})
    s1, p1, _ = enter(realm, 1)
    s2, p2, _ = enter(realm, 2)
    move_to(realm, p2, "sample", *DATA.regions["sample"]["spawn"])
    s1.sent.clear(), s2.sent.clear()
    realm.env.set_time(0.25)
    assert msgs(s1, "world_time")[0]["t"] == pytest.approx(0.25, abs=1e-4) and msgs(s2, "world_time")[0]["t"] == 0.85


@pytest.mark.parametrize("env", [{"fixed_time": 1}, {"weather_enabled": 1}, {"fog": True}, [1]])
def test_a_bad_region_environment_is_rejected(tmp_path, env):
    d = tmp_path / "d"
    shutil.copytree(REAL, d)
    p = d / "regions" / "sample.json"
    r = json.loads(p.read_text(encoding="utf-8"))
    r["environment"] = env
    p.write_text(json.dumps(r), encoding="utf-8")
    with pytest.raises(DataError, match="environment"):
        load_game_data(d)


# --- the saved floor height ---------------------------------------------------------------------------------------------

DECKS = {"version": 1, "surfaces": [poly("plat", [[10, 6, 10], [20, 6, 10], [20, 6, 20], [10, 6, 20]], ["open"] * 4)]}


def deck_world(decks=DECKS):
    w = World(DATA, rng=FixedRng())
    w.region = region(decks)
    return w


def saved(x=15.0, z=15.0, fy=6.0, **kw):
    return {**char(), "entered": 1, "region": "decks", "pos_x": x, "pos_z": z, "yaw": 0.3, "hp": 100, "pos_fy": fy, **kw}


def test_a_character_saved_on_a_deck_logs_back_in_on_it():
    w = deck_world()
    p, _ = w.enter(FakeSession(), saved())
    assert (p.x, p.z, p.deck, p.fy) == (15.0, 15.0, "plat", 6.0)


@pytest.mark.parametrize("kw", [{"fy": None}, {"fy": 3.0}, {"x": 40.0, "z": 40.0}])
def test_no_floor_height_or_one_the_map_no_longer_has_means_the_ground(kw):
    w = deck_world()
    p, _ = w.enter(FakeSession(), saved(**kw))
    assert (p.x, p.z) == (kw.get("x", 15.0), kw.get("z", 15.0)) and p.deck is None and p.fy == 0.0


def test_a_deck_removed_from_the_map_falls_back_to_the_ground():
    w = deck_world({"version": 1, "surfaces": []})
    p, _ = w.enter(FakeSession(), saved())
    assert (p.x, p.z, p.deck, p.fy) == (15.0, 15.0, None, 0.0)


def test_the_region_spawn_still_wins_when_the_spot_is_blocked_or_the_region_changed():
    w = deck_world()
    p, _ = w.enter(FakeSession(), saved(region="elsewhere"))
    assert (p.x, p.z, p.deck) == (5.0, 5.0, None)


def test_the_floor_height_is_part_of_the_save_row_and_signature():
    w = deck_world()
    p, _ = w.enter(FakeSession(), saved())
    sig = save_sig(p, "decks")
    assert char_row(p, sig)["pos_fy"] == 6.0
    p.deck, p.fy = None, 0.0
    assert save_sig(p, "decks") != sig and char_row(p, save_sig(p, "decks"))["pos_fy"] is None
    p.deck, p.fy, p.fall = "plat", 6.0, None
    assert save_sig(p, "decks") == sig


async def test_the_floor_height_round_trips_through_the_database(tmp_path):
    db = Database(str(tmp_path / "t.db"))
    try:
        a = await db.run(repo.create_account, "a", "h")
        c = await db.run(repo.create_character, a, "Hero", "warrior", 4)
        assert c["pos_fy"] is None
        w = deck_world()
        p, _ = w.enter(FakeSession(), saved(id=c["id"]))
        await db.run(repo.save_characters, [char_row(p, save_sig(p, "decks"))])
        got = await db.run(repo.get_character, c["id"])
        assert got["pos_fy"] == 6.0
        p2, _ = deck_world().enter(FakeSession(), got)
        assert p2.deck == "plat" and p2.fy == 6.0
    finally:
        db.close()


# --- deck slope validation ----------------------------------------------------------------------------------------------

def test_the_slope_cap_is_in_the_balance_and_the_real_decks_respect_it():
    cap = DATA.balance["deck"]["max_slope_deg"]
    assert cap == 25
    for t in DATA.terrains.values():
        if t.decks is not None:
            assert t.decks.steepest_deg() <= cap


def _steep_world(tmp_path, rise):
    """A copy of the data and of the sample map whose decks.json holds one ramp that climbs `rise` m over 10 m."""
    root = tmp_path / "data"
    shutil.copytree(REAL, root)
    world = tmp_path / "world"
    shutil.copytree(REAL.parent / "world" / "sample", world / "sample")
    decks = {"version": 1, "surfaces": [{"id": "r", "kind": "strip", "pts": [[20, 0, 20], [30, rise, 20]], "width": 2.0,
                                          "sides": ["open", "open"], "ends": ["open", "open"]}]}
    (world / "sample" / "decks.json").write_text(json.dumps(decks), encoding="utf-8")
    return root


def test_load_rejects_a_deck_steeper_than_the_cap_and_accepts_one_at_it(tmp_path):
    with pytest.raises(DataError, match="decks.json has a surface of .* deck.max_slope_deg 25"):
        load_game_data(_steep_world(tmp_path / "bad", 5.0))  # ~26.6 deg
    ok = load_game_data(_steep_world(tmp_path / "ok", 4.6))  # ~24.7 deg
    assert ok.terrains["sample"].decks.steepest_deg() < 25


# --- parked content -----------------------------------------------------------------------------------------------------

def test_parked_mob_spawns_are_not_spawned():
    spawns = list(DATA.regions["haelion"]["mob_spawns"])
    full = sum(e.kind == "mob" for e in World(DATA, rng=FixedRng()).entities.values())
    spawns[0] = {**spawns[0], "parked": True}
    data = dataclasses.replace(DATA, regions={**DATA.regions, "haelion": {**DATA.regions["haelion"], "mob_spawns": spawns}})
    assert sum(e.kind == "mob" for e in World(data, rng=FixedRng()).entities.values()) == full - spawns[0]["count"]


def test_parked_camp_templates_generate_no_sites():
    from haelion_server.world.camps import generate_sites
    w = World(DATA, rng=FixedRng())
    gen = lambda cfg: generate_sites(w.region.terrain, w.region, cfg, DATA.mobs)  # noqa: E731
    tpls = DATA.camps["templates"]
    allp = {**DATA.camps, "templates": {k: {**t, "parked": True} for k, t in tpls.items()}}
    assert gen(allp) == []
    wolves = {**DATA.camps, "templates": {k: {**t, "parked": True} if "wolf" in k else t for k, t in tpls.items()}}
    assert any("wolf" in x.template for x in gen(DATA.camps))
    assert gen(wolves) and not any("wolf" in x.template for x in gen(wolves))


def test_a_parked_quest_is_not_offered_or_accepted():
    from haelion_server.world import quests
    qid = "main_road_warning"
    data = dataclasses.replace(DATA, quests={**DATA.quests, qid: {**DATA.quests[qid], "parked": True}})
    w = World(data, rng=FixedRng())
    p, _ = w.enter(FakeSession(), char())
    assert quests._unavailable(w, p, qid) == "quest is not available"
    assert quests._unavailable(World(DATA, rng=FixedRng()), p, qid) is None


def test_a_parked_dungeon_cannot_be_entered():
    from haelion_server.world.realm import TravelError
    data = dataclasses.replace(DATA, dungeons={k: {**d, "parked": True} for k, d in DATA.dungeons.items()})
    realm = Realm(data)
    s, p, _ = enter(realm)
    with pytest.raises(TravelError, match="unknown dungeon"):
        realm.dungeon_enter(p, "crypt_of_whispers")


@pytest.mark.parametrize("name,path", [("quests", lambda o: o["main_road_warning"]), ("dungeons", lambda o: o["crypt_of_whispers"]),
                                       ("camps", lambda o: o["templates"]["goblin_camp"]),
                                       ("regions/haelion", lambda o: o["mob_spawns"][0])])
def test_parked_must_be_a_bool(tmp_path, name, path):
    d = tmp_path / "d"
    shutil.copytree(REAL, d)
    f = d / f"{name}.json"
    o = json.loads(f.read_text(encoding="utf-8"))
    path(o)["parked"] = "yes"
    f.write_text(json.dumps(o), encoding="utf-8")
    with pytest.raises(DataError, match="parked"):
        load_game_data(d)
