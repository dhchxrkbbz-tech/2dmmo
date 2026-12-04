import json

import pytest

from conftest import DATA
from haelion_server.db import repository as repo
from haelion_server.items import Item
from haelion_server.net import trade as net_trade
from haelion_server.net.dispatcher import ProtocolError
from haelion_server.world.realm import Realm
from haelion_server.world.social import SocialError
from test_persist import db, make_char  # noqa: F401 (db is a fixture)
from test_world import FakeSession

CFG = DATA.balance["trade"]


def row(base, qty=1, bound=False, ilvl=1):
    return {**Item(0, base, "common", ilvl, bound=bound, qty=qty).to_row()}


async def setup(db, a_items=(), b_items=(), a_gold=0, b_gold=0):
    """Two characters in the capital (same spot), with DB-backed bag items (a_items: list of (base, qty, bound))."""
    realm = Realm(DATA)
    out = []
    for n, items, gold in ((1, a_items, a_gold), (2, b_items, b_gold)):
        c = await make_char(db, n)
        entries = [(row(b, q, bd), i, None) for i, (b, q, bd) in enumerate(items)]
        if entries:
            await db.run(repo.insert_items, c["id"], entries)
        await db.run(lambda conn, g, i: conn.execute("UPDATE characters SET gold=? WHERE id=?", (g, i)).connection.commit(),
                     gold, c["id"])
        c["items"] = await db.run(repo.load_items, c["id"])
        c["gold"] = gold
        s = FakeSession()
        p, _ = realm.enter(s, {**c, "name": f"Hero{n}"})
        out.append((s, p))
    return realm, out


def msgs(s, t):
    return [d for tt, d in s.sent if tt == t]


def code(fn, *a):
    with pytest.raises(SocialError) as e:
        fn(*a)
    return e.value.code


def start(realm, a, b):
    realm.trades.request(a, b.char_id)
    realm.trades.accept(b, a.char_id)
    return realm.trades.of(a)


async def both_confirm(db, realm, a, b):
    for p in (a, b):
        realm.trades.lock(p)
    await net_trade.confirm(db, realm, a)
    await net_trade.confirm(db, realm, b)


async def db_items(db, cid):
    return {r["bag_idx"]: (r["base"], r["qty"]) for r in await db.run(repo.load_items, cid)}


async def db_gold(db, cid):
    return (await db.run(repo.get_character, cid))["gold"]


async def test_happy_path_swaps_items_and_gold_and_logs(db):
    realm, [(sa, a), (sb, b)] = await setup(db, [("sword_t1", 1, False)], [("sword_t2", 1, False)], 100, 50)
    ua, ub = a.bag[0].uid, b.bag[0].uid
    realm.trades.request(a, b.char_id)
    assert msgs(sb, "trade_request") == [{"from_id": a.char_id, "from": "Hero1"}]
    realm.trades.accept(b, a.char_id)
    st = msgs(sa, "trade")[-1]
    assert st["with"] == "Hero2" and st["mine"]["items"] == [] and not st["mine"]["locked"]
    realm.trades.offer(a, [{"uid": ua}], 30)
    realm.trades.offer(b, [{"uid": ub}], 0)
    st = msgs(sb, "trade")[-1]
    assert st["theirs"]["gold"] == 30 and st["theirs"]["items"][0]["uid"] == ua and st["mine"]["items"][0]["uid"] == ub
    assert code(realm.trades.confirm, a) == "INVALID_INPUT"
    await both_confirm(db, realm, a, b)
    assert msgs(sa, "trade")[-1] == {"id": None, "reason": "completed"}
    assert realm.trades.of(a) is None and realm.trades.of(b) is None
    assert a.bag[0].base == "sword_t2" and b.bag[0].base == "sword_t1"
    assert a.bag[0].uid == ub and b.bag[0].uid == ua
    assert (a.gold, b.gold) == (70, 80)
    assert await db_items(db, a.char_id) == {0: ("sword_t2", 1)} and await db_items(db, b.char_id) == {0: ("sword_t1", 1)}
    assert (await db_gold(db, a.char_id), await db_gold(db, b.char_id)) == (70, 80)
    log = await db.run(lambda c: [dict(r) for r in c.execute("SELECT * FROM trade_log")])
    assert len(log) == 1 and (log[0]["char_a"], log[0]["char_b"], log[0]["gold_a"], log[0]["gold_b"]) == (a.char_id, b.char_id, 30, 0)
    assert json.loads(log[0]["items_a"])[0]["uid"] == ua and log[0]["ts"] > 0
    realm.tick(1)
    assert any(e["k"] == "inv" for t, d in sa.sent if t == "ev" for e in d["list"])


async def test_request_errors(db):
    realm, [(sa, a), (sb, b)] = await setup(db)
    T = realm.trades
    assert code(T.request, a, 999) == "PLAYER_OFFLINE"
    assert code(T.request, a, "x") == "INVALID_INPUT"
    assert code(T.request, a, a.char_id) == "INVALID_INPUT"
    b.x += CFG["request_range_m"] + 1
    assert code(T.request, a, b.char_id) == "TOO_FAR"
    b.x = a.x
    b.combat_tick = realm.of(b).tick_no
    assert code(T.request, a, b.char_id) == "IN_COMBAT"
    b.combat_tick = -10 ** 9
    b.state = "dead"
    assert code(T.request, a, b.char_id) == "BUSY"
    b.state = "idle"
    start(realm, a, b)
    assert code(T.request, a, b.char_id) == "BUSY"
    assert code(T.accept, b, a.char_id) == "INVITE_EXPIRED"
    assert code(T.offer, a, [], -1) == "INVALID_INPUT"
    assert code(T.offer, a, [{"uid": 1}] * 9, 0) == "INVALID_INPUT"


async def test_request_expires_and_decline(db):
    realm, [(sa, a), (sb, b)] = await setup(db)
    t = [1000.0]
    realm.clock = lambda: t[0]
    realm.trades.request(a, b.char_id)
    t[0] += CFG["request_ttl_s"] + 1
    assert code(realm.trades.accept, b, a.char_id) == "INVITE_EXPIRED"
    realm.trades.request(a, b.char_id)
    realm.trades.decline(b, a.char_id)
    assert code(realm.trades.accept, b, a.char_id) == "INVITE_EXPIRED"
    assert realm.trades.of(a) is None


async def test_bound_and_invalid_offers_rejected(db):
    realm, [(sa, a), (sb, b)] = await setup(db, [("sword_t1", 1, True), ("sword_t2", 1, False), ("bone_dust", 5, False)])
    start(realm, a, b)
    T = realm.trades
    assert code(T.offer, a, [{"uid": a.bag[0].uid}], 0) == "ITEM_BOUND"
    assert code(T.offer, a, [{"uid": 99999}], 0) == "INVALID_INPUT"
    assert code(T.offer, a, [{"uid": a.bag[1].uid}, {"uid": a.bag[1].uid}], 0) == "INVALID_INPUT"
    assert code(T.offer, a, [{"uid": a.bag[2].uid, "qty": 6}], 0) == "INVALID_INPUT"
    assert code(T.offer, a, [{"uid": a.bag[2].uid, "qty": 0}], 0) == "INVALID_INPUT"
    assert code(T.offer, a, [], 1) == "INVALID_INPUT"  # more gold than owned
    assert code(T.offer, b, [{"uid": a.bag[1].uid}], 0) == "INVALID_INPUT"  # not in b's bag
    a.equip["weapon"] = a.bag[1]
    a.bag[1] = None
    assert code(T.offer, a, [{"uid": a.equip["weapon"].uid}], 0) == "INVALID_INPUT"  # equipped


async def test_offer_change_unlocks_both(db):
    realm, [(sa, a), (sb, b)] = await setup(db, [("sword_t1", 1, False)], [], 10, 10)
    T = realm.trades
    start(realm, a, b)
    T.lock(a)
    T.lock(b)
    assert msgs(sb, "trade")[-1]["mine"]["locked"] and msgs(sb, "trade")[-1]["theirs"]["locked"]
    T.confirm(a)
    T.offer(b, [], 5)
    st = msgs(sa, "trade")[-1]
    assert not st["mine"]["locked"] and not st["theirs"]["locked"] and not st["mine"]["confirmed"]
    assert code(T.confirm, a) == "INVALID_INPUT"


async def test_partial_stack_and_merge(db):
    realm, [(sa, a), (sb, b)] = await setup(db, [("bone_dust", 10, False)], [("bone_dust", 95, False)])
    start(realm, a, b)
    realm.trades.offer(a, [{"uid": a.bag[0].uid, "qty": 4}], 0)
    realm.trades.lock(a)
    realm.trades.lock(b)
    await net_trade.confirm(db, realm, a)
    await net_trade.confirm(db, realm, b)
    # b's 95 tops up to 99, the remaining 0..: 95 + 4 = 99 exactly; a keeps 6
    assert a.bag[0].qty == 6 and b.bag[0].qty == 99 and b.bag[1] is None
    assert await db_items(db, a.char_id) == {0: ("bone_dust", 6)} and await db_items(db, b.char_id) == {0: ("bone_dust", 99)}


async def test_partial_stack_overflows_into_new_slot(db):
    realm, [(sa, a), (sb, b)] = await setup(db, [("bone_dust", 10, False)], [("bone_dust", 95, False)])
    start(realm, a, b)
    realm.trades.offer(a, [{"uid": a.bag[0].uid}], 0)
    realm.trades.lock(a)
    realm.trades.lock(b)
    await net_trade.confirm(db, realm, a)
    await net_trade.confirm(db, realm, b)
    assert a.bag[0] is None and (b.bag[0].qty, b.bag[1].qty) == (99, 6) and b.bag[1].uid > 0
    assert await db_items(db, a.char_id) == {} and await db_items(db, b.char_id) == {0: ("bone_dust", 99), 1: ("bone_dust", 6)}


def fill(p, upto=30):
    for i in range(upto):
        if p.bag[i] is None:
            p.bag[i] = Item(10_000 + p.char_id * 100 + i, "sword_t1", "common", 1)


async def test_bag_full_cancels_and_changes_nothing(db):
    realm, [(sa, a), (sb, b)] = await setup(db, [("sword_t1", 1, False)], [], 50, 0)
    fill(b)
    start(realm, a, b)
    realm.trades.offer(a, [{"uid": a.bag[0].uid}], 20)
    with pytest.raises(ProtocolError) as e:
        await both_confirm(db, realm, a, b)
    assert e.value.code == "BAG_FULL"
    assert msgs(sb, "trade")[-1] == {"id": None, "reason": "bag_full"} and realm.trades.of(a) is None
    assert a.bag[0].base == "sword_t1" and a.gold == 50 and b.gold == 0
    assert await db_items(db, a.char_id) == {0: ("sword_t1", 1)} and await db_gold(db, a.char_id) == 50


async def test_both_bags_full_but_swap_fits(db):
    realm, [(sa, a), (sb, b)] = await setup(db, [("sword_t1", 1, False)], [("sword_t2", 1, False)])
    fill(a)
    fill(b)
    start(realm, a, b)
    realm.trades.offer(a, [{"uid": a.bag[0].uid}], 0)
    realm.trades.offer(b, [{"uid": b.bag[0].uid}], 0)
    await both_confirm(db, realm, a, b)
    assert a.bag[0].base == "sword_t2" and b.bag[0].base == "sword_t1"
    assert await db_items(db, a.char_id) == {0: ("sword_t2", 1)}  # filler items were never stored


async def test_disconnect_mid_trade_cancels(db):
    realm, [(sa, a), (sb, b)] = await setup(db, [("sword_t1", 1, False)])
    start(realm, a, b)
    realm.trades.offer(a, [{"uid": a.bag[0].uid}], 0)
    realm.leave(sa)
    assert realm.trades.of(b) is None and msgs(sb, "trade")[-1] == {"id": None, "reason": "disconnect"}
    assert a.bag[0].base == "sword_t1"


async def test_distance_death_and_region_cancel(db):
    realm, [(sa, a), (sb, b)] = await setup(db)
    start(realm, a, b)
    b.x += CFG["cancel_range_m"] - 1
    realm.trades.tick()
    assert realm.trades.of(a) is not None
    b.x += 2
    realm.trades.tick()
    assert realm.trades.of(a) is None and msgs(sa, "trade")[-1]["reason"] == "distance"
    b.x = a.x
    start(realm, a, b)
    a.state = "dead"
    realm.trades.tick()
    assert msgs(sb, "trade")[-1]["reason"] == "death"
    a.state = "idle"
    start(realm, a, b)
    realm._relocate(b, realm.worlds["sample"], 5.0, 5.0, 0.0)
    assert msgs(sa, "trade")[-1]["reason"] == "region" and realm.trades.of(a) is None


async def test_atomic_rollback_when_commit_fails_midway(db, monkeypatch):
    realm, [(sa, a), (sb, b)] = await setup(db, [("sword_t1", 1, False), ("bone_dust", 8, False)], [("sword_t2", 1, False)], 40, 10)
    start(realm, a, b)
    realm.trades.offer(a, [{"uid": a.bag[0].uid}, {"uid": a.bag[1].uid, "qty": 3}], 15)
    realm.trades.offer(b, [{"uid": b.bag[0].uid}], 5)

    def boom(conn, log):
        raise RuntimeError("disk full")

    monkeypatch.setattr(repo, "_trade_log", boom)
    with pytest.raises(ProtocolError) as e:
        await both_confirm(db, realm, a, b)
    assert e.value.code == "INTERNAL_ERROR"
    assert realm.trades.of(a) is None and msgs(sa, "trade")[-1]["reason"] == "error"
    assert [i.base for i in a.bag if i] == ["sword_t1", "bone_dust"] and a.bag[1].qty == 8 and (a.gold, b.gold) == (40, 10)
    assert await db_items(db, a.char_id) == {0: ("sword_t1", 1), 1: ("bone_dust", 8)}
    assert await db_items(db, b.char_id) == {0: ("sword_t2", 1)}
    assert (await db_gold(db, a.char_id), await db_gold(db, b.char_id)) == (40, 10)


async def test_item_moved_away_after_offer_is_not_duplicated(db):
    realm, [(sa, a), (sb, b)] = await setup(db, [("sword_t1", 1, False), ("sword_t2", 1, False)])
    start(realm, a, b)
    realm.trades.offer(a, [{"uid": a.bag[0].uid}], 0)
    realm.trades.lock(a)
    realm.trades.lock(b)
    a.equip["weapon"], a.bag[0] = a.bag[0], None  # equipped meanwhile (also persisted as such)
    await db.run(lambda c: c.execute("UPDATE items SET bag_idx=NULL, equip_slot='weapon' WHERE bag_idx=0").connection.commit())
    await net_trade.confirm(db, realm, a)
    with pytest.raises(ProtocolError) as e:
        await net_trade.confirm(db, realm, b)
    assert e.value.code == "INVALID_INPUT" and realm.trades.of(a) is None
    assert b.bag[0] is None and await db_items(db, b.char_id) == {}
    assert a.equip["weapon"].base == "sword_t1"


async def test_item_changed_or_gold_spent_after_offer_cancels(db):
    realm, [(sa, a), (sb, b)] = await setup(db, [("sword_t1", 1, False)], [], 30, 0)
    start(realm, a, b)
    realm.trades.offer(a, [{"uid": a.bag[0].uid}], 30)
    realm.trades.lock(a)
    realm.trades.lock(b)
    a.gold = 10
    await net_trade.confirm(db, realm, a)
    with pytest.raises(ProtocolError):
        await net_trade.confirm(db, realm, b)
    assert b.gold == 0 and a.bag[0].base == "sword_t1"
    start(realm, a, b)
    realm.trades.offer(a, [{"uid": a.bag[0].uid}], 0)
    realm.trades.lock(a)
    realm.trades.lock(b)
    a.bag[0].enhance = 3  # bait and switch
    await net_trade.confirm(db, realm, a)
    with pytest.raises(ProtocolError):
        await net_trade.confirm(db, realm, b)


async def test_db_rejects_a_row_the_giver_does_not_own(db):
    ca, cb = await make_char(db, 1), await make_char(db, 2)
    [uid] = await db.run(repo.insert_items, cb["id"], [(row("sword_t1"), 0, None)])
    log = {"a": ca["id"], "b": cb["id"], "items_a": [], "items_b": [], "gold_a": 0, "gold_b": 0}
    with pytest.raises(repo.TradeConflict):
        await db.run(repo.trade_commit, [("xfer", uid, ca["id"], cb["id"], 1)], {}, log)
    assert await db_items(db, cb["id"]) == {0: ("sword_t1", 1)}


async def test_trade_over_websocket(url, ws):
    from conftest import join, recv_until
    from websockets.asyncio.client import connect
    await join(ws, "alice1", "Alice")
    async with connect(url) as ws2:
        await join(ws2, "bobby1", "Bobby")
        await ws.send(json.dumps({"t": "trade_request", "d": {"char_id": 2}}))
        req = await recv_until(ws2, lambda m: m["t"] == "trade_request")
        assert req["d"]["from"] == "Alice"
        await ws2.send(json.dumps({"t": "trade_accept", "d": {"from_id": req["d"]["from_id"]}}))
        st = await recv_until(ws, lambda m: m["t"] == "trade")
        assert st["d"]["with"] == "Bobby"
        await ws.send(json.dumps({"t": "trade_offer", "d": {"items": [], "gold": 0}}))
        await ws.send(json.dumps({"t": "trade_cancel", "d": {}}))
        end = await recv_until(ws2, lambda m: m["t"] == "trade" and m["d"]["id"] is None)
        assert end["d"]["reason"] == "cancelled"
        await ws.send(json.dumps({"t": "trade_lock", "d": {}}))
        err = await recv_until(ws, lambda m: m["t"] == "error")
        assert err["d"]["code"] == "NOT_IN_TRADE"
