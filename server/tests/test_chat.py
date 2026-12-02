import json

import pytest
from websockets.asyncio.client import connect

from conftest import join, move_to, recv_until
from haelion_server.world import social
from test_world import FakeSession, char


def enter(realm, cid, name=None):
    s = FakeSession()
    p, _ = realm.enter(s, {**char(cid), "name": name or f"c{cid}"})
    return s, p


def chats(s):
    return [d for t, d in s.sent if t == "chat"]


def code(realm, p, *a, **kw):
    with pytest.raises(social.SocialError) as e:
        social.chat(realm, p, *a, **kw)
    return e.value.code


def test_say_reaches_only_players_in_range_and_same_region(realm):
    sa, a = enter(realm, 1, "Alice")
    sb, b = enter(realm, 2)
    sc, c = enter(realm, 3)
    sd, d = enter(realm, 4)
    for q, x in ((a, 0.0), (b, 29.0), (c, 31.0)):
        q.x, q.z = x, 0.0
    move_to(realm, d, "greenvale", 0.0, 0.0)
    social.chat(realm, a, "say", "  hello\x00 there\t ")
    assert chats(sa) == chats(sb) == [{"ch": "say", "from": "Alice", "from_id": 1, "text": "hello there"}]
    assert chats(sc) == [] and chats(sd) == []


def test_global_and_whisper(realm):
    sa, a = enter(realm, 1, "Alice")
    sb, b = enter(realm, 2, "Bob")
    sc, c = enter(realm, 3)
    move_to(realm, c, "greenvale", 100.0, 100.0)
    social.chat(realm, a, "global", "hi all")
    assert all(chats(s)[-1]["text"] == "hi all" for s in (sa, sb, sc))
    social.chat(realm, a, "whisper", "psst", to="bOB")
    assert chats(sb)[-1] == {"ch": "whisper", "from": "Alice", "from_id": 1, "text": "psst"}
    assert chats(sa)[-1] == {**chats(sb)[-1], "to": "Bob"}
    assert len(chats(sc)) == 1
    assert code(realm, a, "whisper", "x", to="nobody") == "PLAYER_OFFLINE"
    assert code(realm, a, "whisper", "x") == "PLAYER_OFFLINE"
    assert code(realm, a, "whisper", "x", to="alice") == "INVALID_INPUT"


@pytest.mark.parametrize("ch,text", [("say", ""), ("say", "  \x01\x02 "), ("say", "x" * 201), ("say", 5),
                                     ("shout", "hi"), (None, "hi")])
def test_validation(realm, ch, text):
    _, a = enter(realm, 1)
    assert code(realm, a, ch, text) == "INVALID_INPUT"


def test_max_length_ok_and_party_channel_without_party(realm):
    s, a = enter(realm, 1)
    social.chat(realm, a, "say", "x" * 200)
    assert len(chats(s)[0]["text"]) == 200
    assert code(realm, a, "party", "hi") == "NOT_IN_PARTY"


def test_rate_limit_window(realm):
    now = [100.0]
    realm.clock = lambda: now[0]
    s, a = enter(realm, 1)
    for _ in range(5):
        social.chat(realm, a, "say", "hi")
    assert code(realm, a, "say", "hi") == "RATE_LIMITED"
    now[0] += 5.0
    social.chat(realm, a, "say", "hi")
    assert len(chats(s)) == 6


async def test_ws_chat(url):
    async with connect(url) as a, connect(url) as b:
        await join(a, "alice", "Alice")
        await join(b, "bobby", "Bobby")
        await a.send(json.dumps({"t": "chat", "d": {"ch": "say", "text": "hello"}}))
        m = await recv_until(b, lambda m: m["t"] == "chat")
        assert m["d"] == {"ch": "say", "from": "Alice", "from_id": m["d"]["from_id"], "text": "hello"}
        await a.send(json.dumps({"t": "chat", "d": {"ch": "whisper", "text": "yo", "to": "ghost"}}))
        err = await recv_until(a, lambda m: m["t"] == "error")
        assert err["d"]["code"] == "PLAYER_OFFLINE"


async def test_ws_chat_requires_world(ws):
    from conftest import rpc
    assert (await rpc(ws, "chat", {"ch": "say", "text": "hi"}))["d"]["code"] == "NOT_IN_WORLD"
