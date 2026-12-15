import math
import random

import pytest

from conftest import DATA, HAELION, POIS, WILD, poi
from haelion_server.world.realm import Realm, TravelError
from haelion_server.world.region import Region
from haelion_server.world.world import World
from haelion_server.world.zones import ZoneMap
from test_combat import HIT, place
from test_dungeon import evs
from test_realm import enter, entered, msgs, tick

TERRAIN = DATA.terrains["haelion"]
REGION = Region.from_data(DATA.regions["haelion"], TERRAIN)
RUINS, WASTES = poi("greenvale_ruins"), (1330.0, 300.0)


def standable(x, z, r=0.5):
    return (not REGION.blocked(x, z, r) and not REGION.swim_at(x, z)
            and TERRAIN.slope_deg(x, z) <= TERRAIN.rules.max_slope_deg)


def test_zone_map_shapes_and_precedence():
    zm = ZoneMap([
        {"type": "area", "shape": "circle", "id": "big", "center": [0, 0], "radius": 50},
        {"type": "area", "shape": "rect", "id": "small", "center": [0, 0], "size": [10, 10]},
        {"type": "area", "shape": "polygon", "id": "tri", "points": [[100, 100], [140, 100], [100, 140]]},
        {"type": "level", "shape": "circle", "range": [1, 3], "center": [0, 0], "radius": 60},
        {"type": "level", "shape": "circle", "range": [3, 6], "center": [0, 0], "radius": 20},
        {"type": "safe", "shape": "rect", "center": [0, 0], "size": [4, 4]},
        {"type": "pvp", "shape": "circle", "center": [0, 0], "radius": 30}])
    inner = zm.at(0, 0)
    assert inner.area == "small" and inner.areas == ("small", "big") and inner.level == (3, 6)
    assert inner.safe and not inner.pvp  # a safe spot inside a pvp zone is not pvp
    mid = zm.at(15, 0)
    assert mid.area == "big" and mid.pvp and not mid.safe and mid.level == (3, 6)
    assert zm.at(40, 0).level == (1, 3) and not zm.at(40, 0).pvp
    assert zm.at(110, 110).area == "tri" and zm.at(110, 110).level is None
    assert zm.at(139, 139).area is None and zm.at(0, 0) is zm.at(0, 0)


def test_world_zones_city_wastes_and_greenvale():
    city = REGION.spot(*poi("player_spawn"))
    assert city.safe and not city.pvp and city.area == "haelion_city"
    assert REGION.spot(*poi("greenvale_crossroads")).area == "greenvale_crossroads"
    assert REGION.spot(*poi("greenvale_ruins")).areas[:2] == ("old_ruins", "greenvale")
    arrival = REGION.spot(*poi("wastes_arrival"))
    assert arrival.safe and not arrival.pvp and arrival.area == "ember_wastes"
    assert REGION.spot(*WASTES).pvp and not REGION.spot(*WASTES).safe
    assert REGION.spot(*WILD).level is not None and not REGION.spot(*WILD).safe
    assert REGION.in_safe_zone(*poi("player_spawn")) and not REGION.in_safe_zone(*WILD)


def test_zone_event_on_entry_and_on_change():
    r = Realm(HAELION)
    s, p, _ = enter(r)
    tick(r)
    assert evs(s, "zone")[0] == {"k": "zone", "id": "haelion_city", "name": "Haelion", "kind": "safe", "level": [1, 3]}
    n = len(evs(s, "zone"))
    tick(r, 3)
    assert len(evs(s, "zone")) == n  # no event without a change
    place(r.worlds["haelion"], p, *poi("greenvale_crossroads"))
    tick(r)
    ev = evs(s, "zone")[-1]
    assert (ev["id"], ev["name"], ev["kind"]) == ("greenvale_crossroads", "Greenvale Crossroads", "wild") and ev["level"]
    place(r.worlds["haelion"], p, *WASTES)
    tick(r)
    assert evs(s, "zone")[-1]["kind"] == "pvp" and p.pvp
    place(r.worlds["haelion"], p, *WILD)
    tick(r)
    assert not p.pvp and [e for e in evs(s, "pvp_zone")][-1] == {"k": "pvp_zone", "on": False}


def test_weather_follows_the_weather_zone():
    r = Realm(HAELION)
    s, p, _ = enter(r)
    r.env.enter(p)
    assert p.wzone == "valley" and msgs(s, "weather")[-1]["zone"] == "valley" and msgs(s, "weather")[-1]["season"] == "spring"
    place(r.worlds["haelion"], p, *poi("greenvale_crossroads"))
    tick(r)
    assert p.wzone == "hills" and msgs(s, "weather")[-1]["zone"] == "hills" and msgs(s, "weather")[-1]["season"] == "summer"
    n = len(msgs(s, "weather"))
    place(r.worlds["haelion"], p, *poi("greenvale_ruins"))
    tick(r)
    assert len(msgs(s, "weather")) == n  # old_ruins has no weather zone of its own: still the hills
    place(r.worlds["haelion"], p, *poi("lake_shore"))
    tick(r)
    assert msgs(s, "weather")[-1]["zone"] == "peaks"
    place(r.worlds["haelion"], p, *WASTES)
    tick(r)
    assert msgs(s, "weather")[-1] == r.env.zones["wastes"].message()


def test_weather_changes_reach_only_the_players_of_that_zone():
    r = Realm(HAELION)
    sa, a, _ = enter(r, 1)
    sb, b, _ = entered(r, "haelion", 2)
    for p in (a, b):
        r.env.enter(p)
    tick(r)
    sa.sent.clear()
    sb.sent.clear()
    r.env.force_weather("hills", "storm", 1.0, None, None)
    assert [m["zone"] for m in msgs(sb, "weather")] == ["hills"] and not msgs(sa, "weather")


def test_explore_quest_needs_the_area_zone():
    r = Realm(HAELION)
    s, p, _ = enter(r, 1, level=5)
    p.quests = {"side_ruins_scouting": {"status": "active", "progress": [0], "completed_at": 0}}
    w = r.worlds["haelion"]
    place(w, p, *WILD)
    tick(r, 2)
    assert p.quests["side_ruins_scouting"]["progress"] == [0]
    place(w, p, *RUINS)
    tick(r, 2)
    assert p.quests["side_ruins_scouting"]["progress"] == [1]
    assert evs(s, "quest")[-1] == {"k": "quest", "id": "side_ruins_scouting", "status": "ready", "progress": [1]}


def test_safe_zone_blocks_damage_to_and_from_everyone():
    r = Realm(HAELION)
    s, p, _ = enter(r, 1)
    w = r.worlds["haelion"]
    mob = w.mobs[0]
    tick(r)
    hp = p.hp
    place(w, mob, p.x + 1.0, p.z)
    w.combat._apply(mob, p, HIT)
    assert p.hp == hp
    w.combat._apply(p, mob, HIT)
    assert mob.hp == mob.hp_max
    place(w, p, *WILD)
    place(w, mob, WILD[0] + 1.0, WILD[1])
    w.combat._apply(mob, p, HIT)
    assert p.hp < hp


def test_waypoint_discovery_and_teleport_from_the_city():
    r = Realm(HAELION)
    s, p, _ = enter(r, 1)
    w = r.worlds["haelion"]
    tick(r)
    assert "haelion_plaza" not in p.waypoints
    place(w, p, *poi("haelion_plaza"))
    tick(r)
    assert "haelion_plaza" in p.waypoints and {"k": "waypoint", "id": "haelion_plaza"} in evs(s, "waypoint")
    place(w, p, *poi("greenvale_gate"))
    tick(r)
    assert "greenvale_gate" in p.waypoints
    place(w, p, *WILD)
    tick(r)
    with pytest.raises(TravelError) as e:
        r.teleport(p, "haelion_plaza")
    assert e.value.code == "NOT_AT_WAYPOINT"
    place(w, p, *poi("greenvale_gate"))
    r.teleport(p, "haelion_plaza")
    assert (p.x, p.z) == poi("haelion_plaza") and p.region == "haelion" and not msgs(s, "region_change")
    with pytest.raises(TravelError) as e:
        r.teleport(p, "lake_shore")  # in the city, but not discovered yet
    assert e.value.code == "NOT_DISCOVERED"


# --- the content moved into the world (W-007c) -----------------------------------------------------------------

def test_waypoints_are_the_map_waypoint_pois():
    pois = {pid: p for pid, p in POIS.items() if p["type"] == "waypoint"}
    got = {w["id"]: w for w in DATA.regions["haelion"]["waypoints"]}
    assert set(got) == set(pois)
    for wid, w in got.items():
        assert tuple(w["pos"]) == tuple(pois[wid]["pos"]) and w["radius"] == pois[wid]["radius"]
        assert standable(*w["pos"], 0.4), wid
    assert {"haelion_plaza", "greenvale_gate", "greenvale_crossroads", "greenvale_ruins"} <= set(got)


def test_npcs_stand_on_their_map_spots():
    for nid, n in ((k, v) for k, v in DATA.npcs.items() if v["region"] == "haelion"):
        assert tuple(n["pos"]) == tuple(POIS[f"npc_{nid}"]["pos"]), nid
        assert standable(*n["pos"], 1.0), nid


def test_dungeon_portals_are_the_map_portals():
    for did, d in ((k, v) for k, v in DATA.dungeons.items() if v["entrance"]["region"] == "haelion"):
        ent = d["entrance"]
        pid = next(p for p, v in POIS.items() if v["type"] == "dungeon_portal" and v["dungeon"] == did)
        assert ent["region"] == "haelion" and tuple(ent["pos"]) == tuple(POIS[pid]["pos"]), did
        assert standable(*ent["arrive"], 0.4), did
        assert any(standable(ent["pos"][0] + dx, ent["pos"][1] + dz) and math.hypot(dx, dz) < ent["radius"]
                   for dx in range(-3, 4) for dz in range(-3, 4)), did


def test_mob_groups_follow_the_map_and_stand_on_walkable_ground():
    pois = [p for p in POIS.values() if p["type"] == "mob_spawn"]
    groups = DATA.regions["haelion"]["mob_spawns"]
    assert len(groups) == len(pois) == 21
    rng = random.Random(3)
    for sp in groups:
        src = next(p for p in pois if p["mob"] == sp["mob"] and math.hypot(p["pos"][0] - sp["pos"][0], p["pos"][1] - sp["pos"][1]) <= 10)
        assert (sp["count"], sp["radius"]) == (src["count"], src["spawn_radius"])
        assert standable(*sp["pos"]), sp
        ok = 0
        for _ in range(200):
            a, d = rng.uniform(0, math.tau), sp["radius"] * math.sqrt(rng.random())
            ok += standable(sp["pos"][0] + math.cos(a) * d, sp["pos"][1] + math.sin(a) * d)
        assert ok >= 180, (sp, ok)
    wild = [sp for sp in groups if not REGION.spot(*sp["pos"]).pvp]
    assert len(wild) == 13 and sum(sp["count"] for sp in wild) == 45
    assert len([sp for sp in groups if REGION.spot(*sp["pos"]).pvp]) == 8


def test_spawned_mobs_stand_on_walkable_ground():
    w = World(DATA)
    assert len(w.mobs) == 90
    assert all(standable(m.x, m.z, 0.4) for m in w.mobs)
    assert not any(REGION.in_safe_zone(m.x, m.z) for m in w.mobs)


def test_region_points_are_not_blocked():
    for pt in (DATA.regions["haelion"]["spawn"], DATA.regions["haelion"]["respawn"]):
        assert standable(*pt, 0.4)
    assert REGION.in_safe_zone(*DATA.regions["haelion"]["respawn"])


def test_pvp_flag_reaches_observers_as_a_delta_when_a_player_crosses_the_zone_border():
    from test_world import join
    w = World(DATA, "sample")  # pvp circle (150, 45) r 60
    sa, a, _ = join(w, 1, pos=(180.0, 45.0))
    sb, b, _ = join(w, 2, pos=(150.0 + 62.0, 45.0))
    w.tick(1)
    first = next(e for e in sa.snaps()[-1]["ents"] if e["id"] == b.id)
    assert "pvp" not in first and a.pvp and not b.pvp
    place(w, b, 150.0 + 55.0, 45.0)
    w.tick(2)
    assert next(e for e in sa.snaps()[-1]["ents"] if e["id"] == b.id)["pvp"] is True and b.pvp
    place(w, b, 150.0 + 62.0, 45.0)
    w.tick(3)
    assert next(e for e in sa.snaps()[-1]["ents"] if e["id"] == b.id)["pvp"] is False
