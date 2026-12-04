import json
import math
import time

import pytest

from conftest import DATA, join as ws_join, move_to, recv_until
from haelion_server.combat.system import PLAYER_RESPAWN_S
from haelion_server.data import DataError, load_game_data
from haelion_server.world.region import Region
from haelion_server.world.realm import Realm, TravelError
from test_combat import place
from test_data import data_dir, edit  # noqa: F401 (data_dir is a fixture)
from test_realm import enter, entered, msgs, tick

D = "crypt_of_whispers"
DEF = DATA.dungeons[D]
ENT = DEF["entrance"]
TPL = DATA.regions[D]
EXIT = TPL["exits"][0]
ROAD = "main_road_warning"
LEVEL = DEF["min_level"]


def at_portal(realm, cid=1, level=LEVEL, **kw):
    """A player standing inside the portal radius in greenvale."""
    s, p, _ = entered(realm, "haelion", cid, level=level, pos_x=ENT["pos"][0], pos_z=ENT["pos"][1] + 2.0, **kw)
    return s, p


def code(realm, p, did=D):
    with pytest.raises(TravelError) as e:
        realm.dungeon_enter(p, did)
    return e.value.code


def evs(s, kind):
    return [e for d in msgs(s, "ev") for e in d["list"] if e["k"] == kind]


def inside(realm, cid=1, **kw):
    s, p = at_portal(realm, cid, **kw)
    realm.dungeon_enter(p, D)
    return s, p, realm.of(p)


def test_dungeon_data_and_template():
    assert DEF["min_level"] == 8 and DEF["max_players"] == 1 and DEF["empty_timeout_s"] == 300
    assert TPL["instance"]
    mobs = [sp["mob"] for sp in TPL["mob_spawns"] for _ in range(sp["count"])]
    assert len(mobs) == 12 and sum(DATA.mobs[m]["rank"] == "elite" for m in mobs) == 1
    assert all(8 <= DATA.mobs[m]["level"] <= 14 for m in mobs)
    region = Region.from_data(TPL)
    assert not region.blocked(*TPL["spawn"], 0.4) and not region.blocked(*EXIT["pos"], 0.4)
    for sp in TPL["mob_spawns"]:
        assert not region.blocked(*sp["pos"], 0.5), sp
    g = Region.from_data(DATA.regions[ENT["region"]], DATA.terrains["haelion"])
    assert not g.blocked(*ENT["arrive"], 0.4) and not g.blocked(ENT["pos"][0], ENT["pos"][1] + 2.0, 0.4)


def test_template_is_reachable_from_spawn_to_the_last_room():
    """Walk a straight path through the doors: spawn -> hall -> corridor -> pillar room -> corridor -> arena."""
    region = Region.from_data(TPL)
    x, z = TPL["spawn"]
    while z < 85:
        nx, nz = region.resolve(x, z + 0.2, 0.4)
        assert nz > z + 0.1, (x, z)
        x, z = nx, nz


@pytest.mark.parametrize("name,fn,expect", [
    ("dungeons", lambda o: o[D].__setitem__("region", "haelion"), "instance template region"),
    ("dungeons", lambda o: o[D].__setitem__("min_level", 0), "'min_level' must be > 0"),
    ("dungeons", lambda o: o[D].__setitem__("max_players", 1.5), "'max_players' must be an integer"),
    ("dungeons", lambda o: o[D]["entrance"].__setitem__("region", "crypt_of_whispers"), "must be a normal region"),
    ("dungeons", lambda o: o[D]["entrance"].__setitem__("arrive", [o[D]["entrance"]["pos"][0], o[D]["entrance"]["pos"][1] + 1]), "outside the entrance radius"),
    ("dungeons", lambda o: o[D].pop("entrance"), "missing field 'entrance'|must be an object"),
    ("dungeons", lambda o: o.clear(), "not used by any dungeon"),
])
def test_dungeon_validation(data_dir, name, fn, expect):  # noqa: F811
    edit(data_dir, name, fn)
    with pytest.raises(DataError, match=expect):
        load_game_data(data_dir)


def test_instance_template_rules(data_dir):  # noqa: F811
    edit(data_dir, "dungeons", lambda o: None)
    p = data_dir / "regions" / f"{D}.json"
    reg = json.loads(p.read_text(encoding="utf-8"))
    reg["exits"] = []
    p.write_text(json.dumps(reg), encoding="utf-8")
    with pytest.raises(DataError, match="needs at least one exit"):
        load_game_data(data_dir)


def test_enter_and_leave_with_protocol_fields():
    r = Realm(DATA)
    s, p = at_portal(r)
    gv_id = p.id
    r.dungeon_enter(p, D)
    w = r.of(p)
    assert p.instance.startswith(f"{D}#") and p.region == D and p.id != gv_id
    assert w is r.instances[p.instance].world and r.worlds["haelion"].players == {} and w.players == {p.id: p}
    assert (p.x, p.z) == tuple(TPL["spawn"]) and r.owned[1].id == p.instance
    rc = msgs(s, "region_change")[-1]
    assert rc["region"] == D and rc["instance"] == p.instance and rc["you"] == p.id
    assert len(w.mobs) == 13 and w.mobs[-1].boss and all(m.state != "dead" for m in w.mobs)
    r.dungeon_leave(p)
    assert p.instance is None and p.region == "haelion" and p.id in r.worlds["haelion"].players
    assert (p.x, p.z) == tuple(ENT["arrive"])
    rc = msgs(s, "region_change")[-1]
    assert rc["region"] == "haelion" and "instance" not in rc
    assert p.instance not in r.instances and r.of(p) is r.worlds["haelion"]


def test_enter_errors():
    r = Realm(DATA)
    s, p = at_portal(r, level=LEVEL - 1)
    assert code(r, p, "nowhere") == "INVALID_INPUT" and code(r, p, 5) == "INVALID_INPUT"
    assert code(r, p) == "LEVEL_TOO_LOW"
    p.level = LEVEL
    place(r.worlds["haelion"], p, ENT["pos"][0], ENT["pos"][1] + ENT["radius"] + 0.5)
    assert code(r, p) == "NOT_AT_ENTRANCE"
    place(r.worlds["haelion"], p, ENT["pos"][0], ENT["pos"][1] + ENT["radius"] - 0.1)
    p.combat_tick = r.of(p).tick_no
    assert code(r, p) == "IN_COMBAT"
    p.combat_tick = -10 ** 9
    p.state = "dead"
    assert code(r, p) == "INVALID_INPUT"
    p.state = "idle"
    r.dungeon_enter(p, D)
    assert code(r, p) == "INVALID_INPUT"
    assert len(r.instances) == 1
    sc, pc, _ = enter(r, 2)
    with pytest.raises(TravelError) as e:
        r.dungeon_leave(pc)
    assert e.value.code == "INVALID_INPUT"


def test_two_players_get_isolated_instances():
    r = Realm(DATA)
    sa, a, wa = inside(r, 1)
    sb, b, wb = inside(r, 2)
    assert a.instance != b.instance and wa is not wb and len(r.instances) == 2
    assert {m.id for m in wa.mobs}.isdisjoint({m.id for m in wb.mobs})
    for m in wa.mobs:
        wa.combat._die(m)
    assert wa.cleared and not wb.cleared and all(m.state != "dead" for m in wb.mobs)
    tick(r, 3)
    seen_b = {e["id"] for d in sb.snaps() for e in d["ents"]}
    assert a.id not in seen_b and not {m.id for m in wa.mobs} & seen_b
    assert not evs(sb, "dungeon") and len(evs(sa, "dungeon")) == 1


def test_instance_mobs_do_not_respawn_and_player_respawns_at_the_entrance():
    r = Realm(DATA)
    s, p, w = inside(r)
    m = w.mobs[0]
    w.combat._die(m)
    w.combat._respawns(w.tick_no + 100_000)
    assert m.state == "dead" and w.mobs.count(m) == 1
    place(w, p, 10.0, 8.0)
    w.combat._die(p)
    tick(r, round(PLAYER_RESPAWN_S * r.tick_rate) + 2)
    assert r.of(p) is w and p.state != "dead" and p.hp == p.hp_max and (p.x, p.z) == tuple(TPL["spawn"])
    assert p.instance in r.instances and p.region == D
    assert r.worlds["haelion"].players == {} and not msgs(s, "region_change")[1:]


def test_exit_zone_leaves_the_dungeon():
    r = Realm(DATA)
    s, p, w = inside(r)
    place(w, p, *EXIT["pos"])
    tick(r)
    assert p.instance is None and p.region == "haelion" and (p.x, p.z) == tuple(ENT["arrive"])
    assert math.hypot(p.x - ENT["pos"][0], p.z - ENT["pos"][1]) > ENT["radius"]


def test_empty_instance_is_destroyed_after_the_timeout_and_rejoinable_before():
    r = Realm(DATA)
    now = [1000.0]
    r.clock = lambda: now[0]
    s, p, w = inside(r)
    iid = p.instance
    m = w.mobs[0]
    w.combat._die(m)
    r.dungeon_leave(p)
    tick(r)
    now[0] += 299
    tick(r)
    assert iid in r.instances
    place(r.worlds["haelion"], p, ENT["pos"][0], ENT["pos"][1] + 2.0)
    r.dungeon_enter(p, D)
    assert p.instance == iid and m.state == "dead"
    tick(r)
    now[0] += 10_000
    tick(r)
    assert iid in r.instances
    r.dungeon_leave(p)
    tick(r)
    now[0] += 299.9
    tick(r)
    assert iid in r.instances
    now[0] += 0.2
    tick(r)
    assert iid not in r.instances and 1 not in r.owned
    place(r.worlds["haelion"], p, ENT["pos"][0], ENT["pos"][1] + 2.0)
    r.dungeon_enter(p, D)
    assert p.instance != iid and all(x.state != "dead" for x in r.of(p).mobs)


def test_empty_instances_are_not_simulated():
    r = Realm(DATA)
    s, p, w = inside(r)
    r.dungeon_leave(p)
    tick(r, 3)
    assert w.tick_no < r.tick_no


def test_reconnect_rejoins_a_live_instance_else_the_portal():
    r = Realm(DATA)
    s, p, w = inside(r)
    place(w, p, 0.0, 30.0)
    saved = {"id": 1, "name": "c1", "class": "warrior", "level": LEVEL, "entered": 1, "region": D,
             "pos_x": 0.0, "pos_z": 30.0, "yaw": 0.5, "hp": 80, "last_city": "haelion"}
    iid = p.instance
    r.leave(s)
    assert not r.has_char(1) and r.instances[iid].world.players == {}
    p2, _ = r.enter(type(s)(), saved)
    assert p2.instance == iid and p2.region == D and (p2.x, p2.z) == (0.0, 30.0) and p2.hp == 80
    assert r.of(p2) is w
    r.leave(p2.session)
    r._destroy(r.instances[iid])
    p3, _ = r.enter(type(s)(), saved)
    assert p3.instance is None and p3.region == "haelion" and (p3.x, p3.z) == tuple(ENT["arrive"]) and p3.hp == 80
    assert r.has_char(1)
    r.leave(p3.session)
    p4, _ = r.enter(type(s)(), {**saved, "hp": 0})
    assert p4.region == "haelion" and p4.instance is None


def test_dead_character_rejoining_a_live_instance_wakes_at_the_entrance():
    r = Realm(DATA)
    s, p, w = inside(r)
    saved = {"id": 1, "name": "c1", "class": "warrior", "level": LEVEL, "entered": 1, "region": D,
             "pos_x": 0.0, "pos_z": 30.0, "yaw": 0.0, "hp": 0, "last_city": "haelion"}
    r.leave(s)
    p2, _ = r.enter(type(s)(), saved)
    assert p2.instance and (p2.x, p2.z) == tuple(TPL["spawn"]) and p2.hp == p2.hp_max


def test_clear_credits_the_quest_and_a_cleared_left_instance_is_destroyed(data_dir):  # noqa: F811
    edit(data_dir, "quests", lambda o: o[ROAD].__setitem__("objectives", [{"type": "clear_dungeon", "dungeon": D}]))
    r = Realm(load_game_data(data_dir))
    s, p = at_portal(r)
    p.quests = {ROAD: {"status": "active", "progress": [0], "completed_at": 0}}
    r.dungeon_enter(p, D)
    w = r.of(p)
    iid = p.instance
    for m in w.mobs[:-1]:
        w.combat._die(m)
    assert not w.cleared and p.quests[ROAD]["progress"] == [0]
    w.combat._die(w.mobs[-1])
    assert w.cleared and p.quests[ROAD]["progress"] == [1]
    tick(r)
    assert evs(s, "dungeon") == [{"k": "dungeon", "id": D, "status": "cleared"}]
    assert any(e["k"] == "quest" and e["status"] == "ready" for d in msgs(s, "ev") for e in d["list"])
    r.dungeon_leave(p)
    assert iid not in r.instances and 1 not in r.owned
    place(r.worlds["haelion"], p, ENT["pos"][0], ENT["pos"][1] + 2.0)
    r.dungeon_enter(p, D)
    assert p.instance != iid and not r.of(p).cleared


def test_twenty_concurrent_instances_fit_the_tick_budget():
    r = Realm(DATA)
    players = [inside(r, cid)[1] for cid in range(1, 21)]
    assert len(r.instances) == 20 and len({p.instance for p in players}) == 20
    for p in players:
        place(r.of(p), p, 0.0, 38.0)
    tick(r, 5)
    t0 = time.perf_counter()
    tick(r, 100)
    per_tick_ms = (time.perf_counter() - t0) / 100 * 1000
    assert per_tick_ms < 50.0, per_tick_ms


async def test_ws_dungeon_messages(url, realm):
    from websockets.asyncio.client import connect

    async with connect(url) as ws:
        await ws_join(ws, "alice", "Hero")
        p = realm.all_players()[0]

        async def send(t, d):
            await ws.send(json.dumps({"t": t, "d": d}))
            return await recv_until(ws, lambda m: m["t"] in ("error", "region_change"))

        assert (await send("dungeon_enter", {}))["d"]["code"] == "INVALID_INPUT"
        assert (await send("dungeon_enter", {"id": D}))["d"]["code"] == "NOT_AT_ENTRANCE"
        move_to(realm, p, "haelion", ENT["pos"][0], ENT["pos"][1] + 2.0)
        await recv_until(ws, lambda m: m["t"] == "region_change")
        assert (await send("dungeon_enter", {"id": D}))["d"]["code"] == "LEVEL_TOO_LOW"
        p.level = LEVEL
        msg = await send("dungeon_enter", {"id": D})
        assert msg["t"] == "region_change" and msg["d"]["region"] == D and msg["d"]["instance"] == p.instance
        msg = await send("dungeon_leave", {})
        assert msg["d"]["region"] == "haelion" and "instance" not in msg["d"]
        assert (await send("dungeon_leave", {}))["d"]["code"] == "INVALID_INPUT"
