import json
import random

import pytest

from conftest import DATA, WILD, near, poi, join as ws_join, move_to, recv_until
from haelion_server.data import DataError, load_game_data
from haelion_server.persist import Persistence
from haelion_server.db import repository as repo
from haelion_server.items import Item
from haelion_server.world import inventory as inv
from haelion_server.world import loot, npcs, quests
from haelion_server.world.world import World
from test_combat import mob, place
from test_data import data_dir, edit  # noqa: F401 (data_dir is a fixture)
from test_inventory import enter, evs, row, tick
from test_persist import db, make_char  # noqa: F401 (db is a fixture)

ELDER, SCOUT = "elder_maren", "scout_tavian"
ROAD, BONES, CHARMS, RUINS, DAILY = ("main_road_warning", "main_bones_in_the_grass", "main_bone_charms",
                                     "side_ruins_scouting", "daily_skeleton_patrol")


def at(w, proto, **kw):
    s, p, _ = enter(w, **kw)
    e = next(e for e in w.npc_ents if e.proto == proto)
    place(w, p, e.x + 1, e.z)
    return s, p


def done(p, *ids):
    for q in ids:
        p.quests[q] = {"status": "completed", "progress": [1], "completed_at": 0}


def code(fn, *a):
    with pytest.raises(inv.InvError) as e:
        fn(*a)
    return e.value.code


def kill(w, p, *others, proto="skeleton_warrior"):
    m = mob(w, p.x + 1, p.z)
    m.proto, m.threat = proto, {x.id: 1.0 for x in (p, *others)}
    w.combat._die(m)
    return m


@pytest.fixture
def gv():
    w = World(DATA)
    w.ai.tick = lambda t: None
    w.item_rng = random.Random(1)
    return w


@pytest.fixture
def ct(city):
    return city


def mutate(data_dir, fn):  # noqa: F811
    edit(data_dir, "quests", fn)
    return load_game_data(data_dir)


@pytest.mark.parametrize("fn,expect", [
    (lambda o: o[ROAD].__setitem__("giver", "merchant_brenna"), "must be a quest_giver npc"),
    (lambda o: o[ROAD].__setitem__("turn_in", "ghost"), "must be a quest_giver npc"),
    (lambda o: o[ROAD].__setitem__("type", "epic"), "'type' must be one of"),
    (lambda o: o[ROAD].__setitem__("prerequisites", ["ghost"]), "'prerequisites'"),
    (lambda o: o[ROAD].__setitem__("prerequisites", [BONES]), "prerequisite cycle"),
    (lambda o: o[ROAD].__setitem__("objectives", []), "'objectives' must be a non-empty list"),
    (lambda o: o[BONES]["objectives"][0].__setitem__("mob", "ghost"), "unknown mob"),
    (lambda o: o[BONES]["objectives"][0].__setitem__("count", 0), "'count' must be >= 1"),
    (lambda o: o[ROAD]["objectives"][0].__setitem__("npc", "ghost"), "unknown npc"),
    (lambda o: o[CHARMS]["objectives"][0].__setitem__("item", "enhance_shard"), "not a quest item"),
    (lambda o: o[CHARMS]["objectives"][0]["from"][0].__setitem__("chance", 1.5), "'chance' must be in"),
    (lambda o: o[CHARMS]["objectives"][0].__setitem__("from", []), "'from' must be"),
    (lambda o: o[RUINS]["objectives"][0].__setitem__("zone", "nowhere"), "unknown area zone"),
    (lambda o: o[RUINS]["objectives"][0].pop("zone"), "missing field 'zone'"),
    (lambda o: o["daily_ember_hunt"]["objectives"][0].__setitem__("zone", "nowhere"), "unknown area zone"),
    (lambda o: o[ROAD]["objectives"][0].__setitem__("type", "dance"), "objective 'type' must be"),
    (lambda o: o[ROAD]["objectives"].append({"type": "clear_dungeon"}), "missing field 'dungeon'"),
    (lambda o: o[ROAD]["rewards"].__setitem__("choices", [{"base": "ghost", "rarity": "rare"}]), "known gear 'base'"),
    (lambda o: o[ROAD]["rewards"].__setitem__("items", [{"base": "sword_t1", "rarity": "mythic"}]), "known 'rarity'"),
    (lambda o: o[ROAD]["dialog"].pop("offer"), "missing field 'offer'"),
    (lambda o: o[ROAD].__setitem__("min_level", 0), "'min_level' must be >= 1"),
])
def test_quest_validation(data_dir, fn, expect):  # noqa: F811
    edit(data_dir, "quests", fn)
    with pytest.raises(DataError, match=expect):
        load_game_data(data_dir)


def test_real_quests_and_dungeon_shape_validate(data_dir):  # noqa: F811
    assert {q["type"] for q in DATA.quests.values()} == {"main", "side", "daily"}
    gd = mutate(data_dir, lambda o: o[ROAD]["objectives"].append({"type": "clear_dungeon", "dungeon": "crypt"}))
    assert gd.quests[ROAD]["objectives"][1]["dungeon"] == "crypt"


def test_accept_rules_and_dialog_lists(ct, gv):
    s, p = at(ct, ELDER)
    assert quests.npc_lists(ct, p, ELDER) == {"available": [ROAD], "turn_in": [], "active": []}
    assert code(quests.accept, ct, p, BONES) == "NOT_NEAR_NPC"
    assert code(quests.accept, ct, p, "ghost") == "QUEST_UNAVAILABLE"
    assert quests.accept(ct, p, ROAD) == []
    assert code(quests.accept, ct, p, ROAD) == "QUEST_UNAVAILABLE"
    assert npcs.dialog(ct, p, next(e.id for e in ct.npc_ents if e.proto == ELDER))["quests"] == \
        {"available": [], "turn_in": [], "active": [ROAD]}
    tick(ct)
    assert evs(s, "quest") == [{"k": "quest", "id": ROAD, "status": "active", "progress": [0]}]
    g, q = at(gv, SCOUT)
    assert code(quests.accept, gv, q, BONES) == "QUEST_UNAVAILABLE"
    assert quests.npc_lists(gv, q, SCOUT)["available"] == [DAILY]
    done(q, ROAD)
    q.level = 1
    assert quests.npc_lists(gv, q, SCOUT)["available"] == [BONES, DAILY]
    assert code(quests.accept, gv, q, RUINS) == "QUEST_UNAVAILABLE" and q.quests.get(RUINS) is None


def test_talk_objective_and_turn_in_rewards(gv):
    s, p = at(gv, SCOUT)
    p.quests[ROAD] = {"status": "active", "progress": [0], "completed_at": 0}
    assert code(quests.turn_in, gv, p, ROAD) == "QUEST_INCOMPLETE"
    sid = next(e.id for e in gv.npc_ents if e.proto == SCOUT)
    d = npcs.dialog(gv, p, sid)
    assert d["quests"]["turn_in"] == [ROAD]
    gold, xp = p.gold, p.xp
    assert quests.turn_in(gv, p, ROAD) == []
    assert p.gold == gold + 10 and p.xp == xp + DATA.quests[ROAD]["rewards"]["xp"] and p.quests[ROAD]["status"] == "completed"
    assert code(quests.turn_in, gv, p, ROAD) == "QUEST_NOT_ACTIVE"
    tick(gv)
    assert [e["status"] for e in evs(s, "quest")] == ["ready", "completed"]


def test_turn_in_needs_the_turn_in_npc(ct):
    s, p = at(ct, ELDER)
    p.quests[ROAD] = {"status": "active", "progress": [1], "completed_at": 0}
    assert code(quests.turn_in, ct, p, ROAD) == "NOT_NEAR_NPC"


def test_kill_credits_only_threat_map(gv):
    s1, p1 = at(gv, SCOUT)
    s2, p2, _ = enter(gv, cid=2)
    for p in (p1, p2):
        p.quests[BONES] = {"status": "active", "progress": [0], "completed_at": 0}
    for _ in range(5):
        kill(gv, p1)
        assert p2.quests[BONES]["progress"] == [0]
    assert p1.quests[BONES]["progress"] == [5] and quests.ready(gv, p1, BONES)
    kill(gv, p1)
    assert p1.quests[BONES]["progress"] == [5]
    tick(gv)
    assert [e["status"] for e in evs(s1, "quest")] == ["active"] * 4 + ["ready"]
    assert evs(s2, "quest") == []


def test_collect_drops_pickup_and_turn_in_with_choice(gv, ct):
    s, p = at(gv, SCOUT)
    p.quests[CHARMS] = {"status": "active", "progress": [0], "completed_at": 0}
    gv.item_rng = random.Random(2)
    wanted = lambda: [l for l in p.loot.values() if l.item and l.item.base == "skeleton_charm"]  # noqa: E731
    while len(wanted()) < 3:
        kill(gv, p)
    assert all(l.item.bound and l.rarity == "common" for l in wanted())
    for l in wanted()[:3]:
        place(gv, p, l.x, l.z)
        loot.pickup(gv, p, l.id)
    assert inv.count(p, "skeleton_charm") == 3 and quests.progress(gv, p, CHARMS) == [3] and quests.ready(gv, p, CHARMS)
    assert quests.quest_drops(gv, p, "skeleton_warrior") == []
    tick(gv)
    assert evs(s, "quest")[-1] == {"k": "quest", "id": CHARMS, "status": "ready", "progress": [3]}

    cs, cp, _ = enter(ct, [row(1, "boots_t1_a", bag=5)], cid=3)
    cp.level = 2
    cp.bag[0] = Item(900, "skeleton_charm", "common", 1, bound=True, qty=3)
    cp.quests[CHARMS] = {"status": "active", "progress": [0], "completed_at": 0}
    e = next(e for e in ct.npc_ents if e.proto == ELDER)
    place(ct, cp, e.x + 1, e.z)
    assert code(quests.turn_in, ct, cp, CHARMS) == "INVALID_INPUT"
    assert code(quests.turn_in, ct, cp, CHARMS, 2) == "INVALID_INPUT"
    gold = cp.gold
    ops = quests.turn_in(ct, cp, CHARMS, 1)
    tick(ct)
    assert (900,) in ops and inv.count(cp, "skeleton_charm") == 0
    assert [(o[1].base, o[1].rarity, o[1].ilvl) for o in ops if o[0] == "new"] == [("helmet_t1_b", "rare", 6)]
    assert cp.gold == gold + 50 and cp.quests[CHARMS]["status"] == "completed"
    assert evs(cs, "xp")[-1]["amt"] == DATA.quests[CHARMS]["rewards"]["xp"]


def test_turn_in_bag_full_changes_nothing(data_dir):  # noqa: F811
    gd = mutate(data_dir, lambda o: o[CHARMS]["rewards"].__setitem__("items", [{"base": "sword_t1", "rarity": "common"}]))
    w = World(gd, "haelion")
    s, p, _ = enter(w, [row(i + 1, "boots_t1_a", bag=i) for i in range(1, inv.BAG_SIZE)])
    p.bag[0] = Item(900, "skeleton_charm", "common", 1, bound=True, qty=3)
    p.quests[CHARMS] = {"status": "active", "progress": [0], "completed_at": 0}
    e = next(e for e in w.npc_ents if e.proto == ELDER)
    place(w, p, e.x + 1, e.z)
    gold, xp = p.gold, p.xp
    assert code(quests.turn_in, w, p, CHARMS, 0) == "BAG_FULL"
    assert p.bag[0].qty == 3 and p.gold == gold and p.xp == xp and p.quests[CHARMS]["status"] == "active"
    assert p.bag[0] is not None and inv.free_slots(p) == 0
    p.bag[1] = None
    ops = quests.turn_in(w, p, CHARMS, 0)
    assert sorted(o[1].base for o in ops if o[0] == "new") == ["chest_t1_b", "sword_t1"] and (900,) in ops


def test_explore_objective_completes_on_entering_zone(gv):
    s, p = at(gv, SCOUT)
    p.quests[RUINS] = {"status": "active", "progress": [0], "completed_at": 0}
    place(gv, p, *WILD)
    tick(gv)
    assert p.quests[RUINS]["progress"] == [0]
    place(gv, p, *poi("greenvale_ruins"))
    tick(gv)
    assert p.quests[RUINS]["progress"] == [1] and evs(s, "quest")[-1]["status"] == "ready"


def test_clear_dungeon_objective(data_dir):  # noqa: F811
    gd = mutate(data_dir, lambda o: o[ROAD].__setitem__("objectives", [{"type": "clear_dungeon", "dungeon": "crypt"}]))
    w = World(gd, "haelion")
    s, p = at(w, ELDER)
    assert quests.accept(w, p, ROAD) == []
    quests.on_dungeon_clear(w, p, "other")
    assert not quests.ready(w, p, ROAD)
    quests.on_dungeon_clear(w, p, "crypt")
    assert quests.ready(w, p, ROAD)


def test_prerequisites_and_level_gate(gv):
    s, p = at(gv, SCOUT)
    done(p, BONES)
    assert code(quests.accept, gv, p, CHARMS) == "QUEST_UNAVAILABLE"
    p.level = 2
    assert quests.accept(gv, p, CHARMS) == []


def test_daily_resets_at_utc_midnight(gv):
    now = [11 * 86400 + 49600]
    gv.clock = lambda: now[0]
    s, p = at(gv, SCOUT)
    quests.accept(gv, p, DAILY)
    p.quests[DAILY]["progress"] = [8]
    quests.turn_in(gv, p, DAILY)
    assert code(quests.accept, gv, p, DAILY) == "QUEST_UNAVAILABLE"
    assert quests.log_view(gv, p) == {"active": [], "completed": [DAILY]}
    now[0] += 86400 - 49600 - 1
    assert code(quests.accept, gv, p, DAILY) == "QUEST_UNAVAILABLE"
    now[0] += 1
    assert quests.log_view(gv, p)["completed"] == []
    assert quests.accept(gv, p, DAILY) == [] and p.quests[DAILY]["progress"] == [0]


def test_log_full_and_abandon(data_dir):  # noqa: F811
    def add(o):
        for i in range(quests.MAX_ACTIVE + 1):
            o[f"filler{i}"] = {**o[RUINS], "min_level": 1}
    w = World(mutate(data_dir, add), "haelion")
    s, p = at(w, SCOUT)
    for i in range(quests.MAX_ACTIVE):
        quests.accept(w, p, f"filler{i}")
    assert code(quests.accept, w, p, "filler20") == "QUEST_LOG_FULL"
    assert code(quests.abandon, w, p, "nothing") == "QUEST_NOT_ACTIVE"
    assert quests.abandon(w, p, "filler0") == [] and "filler0" not in p.quests
    tick(w)
    assert evs(s, "quest")[-1] == {"k": "quest", "id": "filler0", "status": "abandoned", "progress": []}
    assert quests.accept(w, p, "filler20") == []


async def test_persistence_round_trip(db):  # noqa: F811
    w = World(DATA)
    c = await make_char(db, 1)
    from test_world import FakeSession
    p, _ = w.enter(FakeSession(), c)
    p.quests = {BONES: {"status": "active", "progress": [3], "completed_at": 0},
                ROAD: {"status": "completed", "progress": [1], "completed_at": 123},
                RUINS: {"status": "active", "progress": [0], "completed_at": 0}}
    p.quest_dirty = set(p.quests)
    per = Persistence(db, w)
    await per.save([p])
    assert not p.quest_dirty
    c2 = {**c, "quests": await db.run(repo.load_quests, c["id"])}
    p2, _ = World(DATA).enter(FakeSession(), c2)
    assert p2.quests == p.quests
    del p.quests[RUINS]
    p.quest_dirty.add(RUINS)
    await per.save([p])
    assert {r["quest"] for r in await db.run(repo.load_quests, c["id"])} == {BONES, ROAD}


async def test_ws_quest_log_accept_turn_in_errors(ws, realm):
    await ws_join(ws, "alice", "Hero")
    log = await recv_until(ws, lambda m: m["t"] == "quest_log")
    assert log["d"] == {"active": [], "completed": []}
    p = realm.all_players()[0]
    move_to(realm, p, "haelion", *near("npc_elder_maren", 1.0, 0.0))
    await ws.send(json.dumps({"t": "quest_accept", "d": {"quest": ROAD}}))
    ev = await recv_until(ws, lambda m: m["t"] == "ev" and any(e["k"] == "quest" for e in m["d"]["list"]))
    assert {"k": "quest", "id": ROAD, "status": "active", "progress": [0]} in ev["d"]["list"]
    await ws.send(json.dumps({"t": "quest_accept", "d": {"quest": ROAD}}))
    assert (await recv_until(ws, lambda m: m["t"] == "error"))["d"]["code"] == "QUEST_UNAVAILABLE"
    await ws.send(json.dumps({"t": "quest_turn_in", "d": {"quest": ROAD}}))
    assert (await recv_until(ws, lambda m: m["t"] == "error"))["d"]["code"] == "NOT_NEAR_NPC"
    await ws.send(json.dumps({"t": "quest_abandon", "d": {"quest": ROAD}}))
    ev = await recv_until(ws, lambda m: m["t"] == "ev" and any(e["k"] == "quest" for e in m["d"]["list"]))
    assert ev["d"]["list"][0]["status"] == "abandoned"
    await ws.send(json.dumps({"t": "quest_abandon", "d": {"quest": ROAD}}))
    assert (await recv_until(ws, lambda m: m["t"] == "error"))["d"]["code"] == "QUEST_NOT_ACTIVE"


