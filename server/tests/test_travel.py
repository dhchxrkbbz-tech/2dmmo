import json

import pytest

from conftest import DATA, join as ws_join, move_to, recv_until
from haelion_server.persist import Persistence
from haelion_server.db import repository as repo
from haelion_server.world.realm import Realm, TravelError
from test_combat import place
from test_persist import db, make_char  # noqa: F401 (db is a fixture)
from test_realm import enter, entered, msgs, tick

WP = {w["id"]: w for r in DATA.regions.values() for w in r.get("waypoints", ())}
PLAZA, CROSS, GATE_WP, RUINS = "haelion_plaza", "greenvale_crossroads", "greenvale_gate", "greenvale_ruins"


def at(realm, p, wp_id):
    place(realm.of(p), p, *WP[wp_id]["pos"])
    tick(realm)


def code(realm, p, wp_id):
    with pytest.raises(TravelError) as e:
        realm.teleport(p, wp_id)
    return e.value.code


def test_waypoint_data_one_in_city_and_two_to_three_in_greenvale():
    assert len(DATA.regions["haelion_city"]["waypoints"]) == 1 and 2 <= len(DATA.regions["greenvale"]["waypoints"]) <= 3
    assert all(w["radius"] == 3 for w in WP.values())


def test_discovery_on_proximity_emits_event_once_and_shows_in_char_state():
    r = Realm(DATA)
    s, p, st = entered(r, "greenvale")
    assert st["waypoints"] == []
    place(r.worlds["greenvale"], p, WP[CROSS]["pos"][0] + 2.9, WP[CROSS]["pos"][1])
    tick(r)
    assert p.waypoints == {CROSS}
    assert [e for d in msgs(s, "ev") for e in d["list"] if e["k"] == "waypoint"] == [{"k": "waypoint", "id": CROSS}]
    s.sent.clear()
    tick(r, 3)
    assert not [e for d in msgs(s, "ev") for e in d["list"] if e["k"] == "waypoint"]
    place(r.worlds["greenvale"], p, WP[RUINS]["pos"][0] + 3.5, WP[RUINS]["pos"][1])
    tick(r)
    assert p.waypoints == {CROSS}
    place(r.worlds["greenvale"], p, *WP[GATE_WP]["pos"])
    tick(r)
    assert p.waypoints == {CROSS, GATE_WP}
    place(r.worlds["greenvale"], p, *DATA.regions["greenvale"]["exits"][0]["pos"])
    tick(r)
    assert p.region == "haelion_city"
    [rc] = msgs(s, "region_change")[-1:]
    assert rc["self"]["waypoints"] == sorted({CROSS, GATE_WP})


def test_not_discovered_and_unknown_ids_are_rejected():
    r = Realm(DATA)
    s, p, _ = enter(r)
    assert code(r, p, PLAZA) == "NOT_DISCOVERED" and code(r, p, CROSS) == "NOT_DISCOVERED"
    for bad in ("nowhere", 5, None, ["x"], True):
        assert code(r, p, bad) == "INVALID_INPUT"


def test_teleport_from_waypoint_to_discovered_target_in_another_region():
    r = Realm(DATA)
    s, p, _ = enter(r)
    at(r, p, PLAZA)
    p.waypoints.add(CROSS)
    r.teleport(p, CROSS)
    assert p.region == "greenvale" and (p.x, p.z) == tuple(WP[CROSS]["pos"]) and p.state == "idle"
    [rc] = msgs(s, "region_change")
    assert rc["region"] == "greenvale" and rc["you"] == p.id and rc["self"]["pos"] == list(WP[CROSS]["pos"])
    assert r.worlds["haelion_city"].players == {} and r.worlds["greenvale"].players == {p.id: p}
    assert not msgs(s, "inventory")


def test_teleport_within_region_is_a_position_move_in_the_snapshot():
    r = Realm(DATA)
    s, p, _ = entered(r, "greenvale")
    p.waypoints |= {CROSS, RUINS}
    at(r, p, CROSS)
    pid = p.id
    s.sent.clear()
    r.teleport(p, RUINS)
    assert p.id == pid and p.region == "greenvale" and not msgs(s, "region_change")
    tick(r)
    moved = [e for d in s.snaps() for e in d["ents"] if e["id"] == pid]
    assert moved and list(moved[-1]["pos"]) == list(WP[RUINS]["pos"])


def test_teleport_from_a_city_needs_no_waypoint_underfoot():
    r = Realm(DATA)
    s, p, _ = enter(r)
    place(r.worlds["haelion_city"], p, -20.0, -20.0)
    p.waypoints.add(RUINS)
    r.teleport(p, RUINS)
    assert p.region == "greenvale" and (p.x, p.z) == tuple(WP[RUINS]["pos"])


def test_teleport_in_the_field_requires_standing_at_a_discovered_waypoint():
    r = Realm(DATA)
    s, p, _ = entered(r, "greenvale")
    p.waypoints.add(RUINS)
    place(r.worlds["greenvale"], p, 40.0, 40.0)
    assert code(r, p, RUINS) == "NOT_AT_WAYPOINT"
    p.waypoints.discard(RUINS)
    at(r, p, CROSS)
    assert CROSS in p.waypoints and code(r, p, RUINS) == "NOT_DISCOVERED"
    place(r.worlds["greenvale"], p, WP[CROSS]["pos"][0] + 3.5, WP[CROSS]["pos"][1])
    p.waypoints.add(RUINS)
    assert code(r, p, RUINS) == "NOT_AT_WAYPOINT"


def test_no_teleport_while_in_combat_for_five_seconds_or_when_dead():
    r = Realm(DATA)
    s, p, _ = entered(r, "greenvale")
    gv = r.worlds["greenvale"]
    p.waypoints |= {CROSS, RUINS}
    at(r, p, CROSS)
    p.combat_tick = gv.tick_no
    assert code(r, p, RUINS) == "IN_COMBAT"
    tick(r, 99)
    assert code(r, p, RUINS) == "IN_COMBAT"
    tick(r, 1)
    r.teleport(p, RUINS)
    assert (p.x, p.z) == tuple(WP[RUINS]["pos"])
    p.state = "dead"
    assert code(r, p, CROSS) == "INVALID_INPUT"


def test_dealing_or_taking_damage_marks_combat():
    r = Realm(DATA)
    s, p, _ = entered(r, "greenvale")
    gv = r.worlds["greenvale"]
    m = gv.mobs[0]
    place(gv, p, 0.0, 0.0)
    place(gv, m, 1.0, 0.0)
    tick(r)
    gv.combat.attack(m, p)
    assert p.combat_tick == gv.tick_no and m.combat_tick == gv.tick_no


async def test_discovery_persists_across_save_and_reentry(db):  # noqa: F811
    r = Realm(DATA)
    c = await make_char(db, 1)
    s, p, _ = entered(r, "greenvale", c["id"])
    at(r, p, CROSS)
    await Persistence(db, r).save([r.leave(s)])
    saved = await db.run(repo.get_character, c["id"])
    assert json.loads(saved["waypoints"]) == [CROSS]
    s2, p2, st = entered(Realm(DATA), "greenvale", c["id"], waypoints=saved["waypoints"])
    assert p2.waypoints == {CROSS} and st["waypoints"] == [CROSS]
    s3, p3, st3 = enter(Realm(DATA), 5, waypoints=json.dumps([CROSS, "stale_id"]))
    assert st3["waypoints"] == [CROSS]


async def test_ws_teleport_errors_and_success(url, realm):
    from websockets.asyncio.client import connect

    async with connect(url) as ws:
        await ws_join(ws, "alice", "Hero")
        p = realm.all_players()[0]

        async def send(d):
            await ws.send(json.dumps({"t": "teleport", "d": d}))
            return await recv_until(ws, lambda m: m["t"] in ("error", "region_change"))

        assert (await send({}))["d"]["code"] == "INVALID_INPUT"
        assert (await send({"id": 3}))["d"]["code"] == "INVALID_INPUT"
        assert (await send({"id": CROSS}))["d"]["code"] == "NOT_DISCOVERED"
        p.waypoints.add(CROSS)
        msg = await send({"id": CROSS})
        assert msg["t"] == "region_change" and msg["d"]["region"] == "greenvale" and msg["d"]["you"] == p.id
        assert msg["d"]["self"]["waypoints"] == [CROSS]
        move_to(realm, p, "greenvale", 40.0, 40.0)
        await ws.send(json.dumps({"t": "teleport", "d": {"id": CROSS}}))
        assert (await recv_until(ws, lambda m: m["t"] == "error"))["d"]["code"] == "NOT_AT_WAYPOINT"
