import json

import pytest
from websockets.asyncio.client import connect

from conftest import join, recv_until, rpc
from haelion_server.db import repository as repo
from haelion_server.net import friends
from test_persist import db, make_char  # noqa: F401 (db is a fixture)


async def send(ws, t, d):
    await ws.send(json.dumps({"t": t, "d": d}))


def friend_ev(**want):
    def pred(m):
        return m["t"] == "ev" and any(e["k"] == "friend" and want.items() <= e.items() for e in m["d"]["list"])
    return pred


async def error(ws):
    return (await recv_until(ws, lambda m: m["t"] == "error"))["d"]["code"]


async def pair(url_):
    a, b = await connect(url_), await connect(url_)
    ia = (await join(a, "alice", "Alice"))["d"]["self"]["id"]
    ib = (await join(b, "bobby", "Bobby"))["d"]["self"]["id"]
    return a, b, ia, ib


async def test_request_accept_remove_events(url):
    a, b, ia, ib = await pair(url)
    async with a, b:
        await send(a, "friend_add", {"name": "bobby"})
        e = (await recv_until(a, friend_ev(char_id=ib, status="pending_out")))["d"]["list"][0]
        assert e["name"] == "Bobby" and e["online"] is True and e["class"] == "warrior"
        assert (await recv_until(b, friend_ev(char_id=ia, status="pending_in")))["d"]["list"][0]["name"] == "Alice"
        await send(b, "friend_accept", {"char_id": ia})
        await recv_until(a, friend_ev(char_id=ib, status="accepted"))
        await recv_until(b, friend_ev(char_id=ia, status="accepted"))
        await send(a, "friend_remove", {"char_id": ib})
        await recv_until(a, friend_ev(char_id=ib, status="removed"))
        await recv_until(b, friend_ev(char_id=ia, status="removed"))
        await send(a, "friend_remove", {"char_id": ib})
        assert await error(a) == "PLAYER_NOT_FOUND"


async def test_errors_and_mutual_add(url, monkeypatch):
    a, b, ia, ib = await pair(url)
    async with a, b, connect(url) as c:
        await join(c, "carol", "Carol")
        await send(a, "friend_add", {"name": "nobody"})
        assert await error(a) == "PLAYER_NOT_FOUND"
        await send(a, "friend_add", {"name": "ALICE"})
        assert await error(a) == "INVALID_INPUT"
        await send(a, "friend_add", {"name": 5})
        assert await error(a) == "INVALID_INPUT"
        await send(a, "friend_accept", {"char_id": ib})
        assert await error(a) == "PLAYER_NOT_FOUND"
        await send(a, "friend_add", {"name": "Bobby"})
        await recv_until(a, friend_ev(status="pending_out"))
        await send(a, "friend_add", {"name": "Bobby"})
        assert await error(a) == "INVALID_INPUT"
        await send(b, "friend_add", {"name": "Alice"})
        await recv_until(a, friend_ev(char_id=ib, status="accepted"))
        await send(a, "friend_add", {"name": "Bobby"})
        assert await error(a) == "ALREADY_FRIENDS"
        monkeypatch.setattr(friends, "MAX_FRIENDS", 1)
        await send(a, "friend_add", {"name": "Carol"})
        assert await error(a) == "FRIEND_LIST_FULL"
        await send(c, "friend_add", {"name": "Alice"})
        assert await error(c) == "FRIEND_LIST_FULL"


async def test_not_in_world(ws):
    assert (await rpc(ws, "friend_add", {"name": "x"}))["d"]["code"] == "NOT_IN_WORLD"


async def test_list_on_enter_and_presence_events(url):
    a, b, ia, ib = await pair(url)
    async with a:
        await send(a, "friend_add", {"name": "Bobby"})
        await recv_until(a, friend_ev(char_id=ib, status="pending_out"))
        await send(b, "friend_accept", {"char_id": ia})
        await recv_until(a, friend_ev(char_id=ib, status="accepted"))
        await b.close()
        await recv_until(a, friend_ev(char_id=ib, online=False))
        async with connect(url) as b2:
            await rpc(b2, "login", {"user": "bobby", "pass": "password123"})
            await send(b2, "enter_world", {"char_id": ib})
            await recv_until(a, friend_ev(char_id=ib, online=True))
            msgs = []
            lst = await recv_until(b2, lambda m: msgs.append(m["t"]) or m["t"] == "friends")
            assert msgs.index("quest_log") < msgs.index("friends")
            assert lst["d"]["list"] == [{"char_id": ia, "name": "Alice", "class": "warrior", "level": 1,
                                         "online": True, "status": "accepted"}]


async def test_persistence_and_statuses(db):  # noqa: F811
    c1, c2, c3 = await make_char(db, 1), await make_char(db, 2), await make_char(db, 3)
    await db.run(repo.friend_add, c1["id"], c2["id"])
    await db.run(repo.friend_add, c3["id"], c1["id"])
    await db.run(repo.friend_accept, c3["id"], c1["id"])
    got = {e["char_id"]: e["status"] for e in await db.run(repo.friend_entries, c1["id"])}
    assert got == {c2["id"]: "pending_out", c3["id"]: "accepted"}
    assert [e["status"] for e in await db.run(repo.friend_entries, c2["id"])] == ["pending_in"]
    assert not await db.run(repo.friend_accept, c1["id"], c2["id"] + 99)
    assert await db.run(repo.friend_count, c1["id"]) == 2
    assert await db.run(repo.friend_remove, c2["id"], c1["id"])
    assert await db.run(repo.friend_row, c1["id"], c2["id"]) is None
    assert (await db.run(repo.find_character_by_name, "hero3"))["id"] == c3["id"]
