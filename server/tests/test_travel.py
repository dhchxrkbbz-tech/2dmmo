import json

import pytest

from conftest import DATA, HAELION, WILD, join as ws_join, poi, recv_until
from haelion_server.persist import Persistence
from haelion_server.db import repository as repo
from haelion_server.world.realm import Realm, TravelError
from test_combat import place
from test_persist import db, make_char  # noqa: F401 (db is a fixture)
from test_realm import enter, entered, msgs, tick

WP = {w["id"]: w for r in DATA.regions.values() if r["id"] == "haelion" for w in r.get("waypoints", ())}
PLAZA, CROSS, GATE_WP, RUINS = "haelion_plaza", "greenvale_crossroads", "greenvale_gate", "greenvale_ruins"
FIELD = (640.0, 1000.0)  # open ground away from every waypoint


def at(realm, p, wp_id):
    place(realm.of(p), p, *WP[wp_id]["pos"])
    tick(realm)


def code(realm, p, wp_id):
    with pytest.raises(TravelError) as e:
        realm.teleport(p, wp_id)
    return e.value.code


def test_waypoint_data_comes_from_the_world_map():
    assert set(WP) == {PLAZA, "east_bank", "lake_shore", GATE_WP, CROSS, RUINS, "wastes_arrival"}
    assert all(tuple(w["pos"]) == poi(wid) for wid, w in WP.items())
    assert all(3 <= w["radius"] <= 6 for w in WP.values())


def test_discovery_on_proximity_emits_event_once_and_shows_in_char_state():
    r = Realm(HAELION)
    s, p, st = entered(r, "haelion")
    assert st["waypoints"] == []
    w = r.worlds["haelion"]
    place(w, p, WP[CROSS]["pos"][0] + WP[CROSS]["radius"] - 0.1, WP[CROSS]["pos"][1])
    tick(r)
    assert p.waypoints == {CROSS}
    assert [e for d in msgs(s, "ev") for e in d["list"] if e["k"] == "waypoint"] == [{"k": "waypoint", "id": CROSS}]
    s.sent.clear()
    tick(r, 3)
    assert not [e for d in msgs(s, "ev") for e in d["list"] if e["k"] == "waypoint"]
    place(w, p, WP[RUINS]["pos"][0] + WP[RUINS]["radius"] + 0.5, WP[RUINS]["pos"][1])
    tick(r)
    assert p.waypoints == {CROSS}
    place(w, p, *WP[GATE_WP]["pos"])
    tick(r)
    assert p.waypoints == {CROSS, GATE_WP}
    assert not msgs(s, "region_change")


def test_not_discovered_and_unknown_ids_are_rejected():
    r = Realm(HAELION)
    s, p, _ = enter(r)
    assert code(r, p, PLAZA) == "NOT_DISCOVERED" and code(r, p, CROSS) == "NOT_DISCOVERED"
    for bad in ("nowhere", 5, None, ["x"], True):
        assert code(r, p, bad) == "INVALID_INPUT"


def test_teleport_from_waypoint_to_discovered_target_is_a_position_move():
    r = Realm(HAELION)
    s, p, _ = enter(r)
    at(r, p, PLAZA)
    p.waypoints.add(CROSS)
    pid = p.id
    s.sent.clear()
    r.teleport(p, CROSS)
    assert p.region == "haelion" and p.id == pid and (p.x, p.z) == tuple(WP[CROSS]["pos"]) and p.state == "idle"
    assert not msgs(s, "region_change") and not msgs(s, "inventory")
    tick(r)
    moved = [e for d in s.snaps() for e in d["ents"] if e["id"] == pid]
    assert moved and list(moved[-1]["pos"]) == list(WP[CROSS]["pos"])
    assert r.worlds["haelion"].players == {pid: p}


def test_teleport_from_a_safe_zone_needs_no_waypoint_underfoot():
    r = Realm(HAELION)
    s, p, _ = enter(r)
    place(r.worlds["haelion"], p, *poi("keep"))
    p.waypoints.add(RUINS)
    r.teleport(p, RUINS)
    assert (p.x, p.z) == tuple(WP[RUINS]["pos"])


def test_teleport_in_the_field_requires_standing_at_a_discovered_waypoint():
    r = Realm(HAELION)
    s, p, _ = entered(r, "haelion")
    p.waypoints.add(RUINS)
    place(r.worlds["haelion"], p, *FIELD)
    assert code(r, p, RUINS) == "NOT_AT_WAYPOINT"
    p.waypoints.discard(RUINS)
    at(r, p, CROSS)
    assert CROSS in p.waypoints and code(r, p, RUINS) == "NOT_DISCOVERED"
    place(r.worlds["haelion"], p, WP[CROSS]["pos"][0] + WP[CROSS]["radius"] + 0.5, WP[CROSS]["pos"][1])
    p.waypoints.add(RUINS)
    assert code(r, p, RUINS) == "NOT_AT_WAYPOINT"


def test_no_teleport_while_in_combat_for_five_seconds_or_when_dead():
    r = Realm(HAELION)
    s, p, _ = entered(r, "haelion")
    w = r.worlds["haelion"]
    p.waypoints |= {CROSS, RUINS}
    at(r, p, CROSS)
    p.combat_tick = w.tick_no
    assert code(r, p, RUINS) == "IN_COMBAT"
    tick(r, 99)
    assert code(r, p, RUINS) == "IN_COMBAT"
    tick(r, 1)
    r.teleport(p, RUINS)
    assert (p.x, p.z) == tuple(WP[RUINS]["pos"])
    p.state = "dead"
    assert code(r, p, CROSS) == "INVALID_INPUT"


def test_dealing_or_taking_damage_marks_combat():
    r = Realm(HAELION)
    s, p, _ = entered(r, "haelion")
    w = r.worlds["haelion"]
    m = w.mobs[0]
    place(w, p, *WILD)
    place(w, m, WILD[0] + 1.0, WILD[1])
    tick(r)
    w.combat.attack(m, p)
    assert p.combat_tick == w.tick_no and m.combat_tick == w.tick_no


async def test_discovery_persists_across_save_and_reentry(db):  # noqa: F811
    r = Realm(HAELION)
    c = await make_char(db, 1)
    s, p, _ = entered(r, "haelion", c["id"])
    at(r, p, CROSS)
    await Persistence(db, r).save([r.leave(s)])
    saved = await db.run(repo.get_character, c["id"])
    assert json.loads(saved["waypoints"]) == [CROSS]
    s2, p2, st = entered(Realm(HAELION), "haelion", c["id"], waypoints=saved["waypoints"])
    assert p2.waypoints == {CROSS} and st["waypoints"] == [CROSS]
    s3, p3, st3 = enter(Realm(HAELION), 5, waypoints=json.dumps([CROSS, "stale_id", "greenvale_gate_old"]))
    assert st3["waypoints"] == [CROSS]


async def test_ws_teleport_errors_and_success(url, realm):
    from websockets.asyncio.client import connect

    async with connect(url) as ws:
        await ws_join(ws, "alice", "Hero")
        p = realm.all_players()[0]

        async def send(d):
            await ws.send(json.dumps({"t": "teleport", "d": d}))
            return await recv_until(ws, lambda m: m["t"] in ("error", "snap") and (m["t"] == "error" or any(
                e["id"] == p.id and list(e["pos"]) == list(WP[CROSS]["pos"]) for e in m["d"]["ents"])))

        assert (await send({}))["d"]["code"] == "INVALID_INPUT"
        assert (await send({"id": 3}))["d"]["code"] == "INVALID_INPUT"
        assert (await send({"id": CROSS}))["d"]["code"] == "NOT_DISCOVERED"
        p.waypoints.add(CROSS)
        assert (await send({"id": CROSS}))["t"] == "snap" and (p.x, p.z) == tuple(WP[CROSS]["pos"])
        place(realm.of(p), p, *FIELD)
        await ws.send(json.dumps({"t": "teleport", "d": {"id": CROSS}}))
        assert (await recv_until(ws, lambda m: m["t"] == "error"))["d"]["code"] == "NOT_AT_WAYPOINT"
