import asyncio
import json

from websockets.asyncio.client import connect

from conftest import join, recv_until, rpc


async def send_inputs(ws, move, start_seq, n=6):
    for i in range(n):
        await ws.send(json.dumps({"t": "input", "d": {"seq": start_seq + i, "move": move, "yaw": 0.5,
                                                       "act": None, "target": None}}))
        await asyncio.sleep(0.05)


async def test_enter_world_payload(ws, realm):
    msg = await join(ws, "alice", "Hero", "ranger")
    d = msg["d"]
    assert msg["t"] == "world_enter" and d["region"] == "haelion" and isinstance(d["tick"], int)
    assert d["self"]["class"] == "ranger" and d["self"]["name"] == "Hero" and d["self"]["abilities"]
    assert d["self"]["waypoints"] == []
    assert d["you"] in realm.worlds["haelion"].players


async def test_enter_world_errors(url):
    async with connect(url) as a, connect(url) as b:
        assert (await rpc(a, "enter_world", {"char_id": 1}))["d"]["code"] == "NOT_AUTHENTICATED"
        first = await join(a, "alice", "Hero")
        assert first["t"] == "world_enter"
        await a.send(json.dumps({"t": "enter_world", "d": {"char_id": first["d"]["self"]["id"]}}))
        assert (await recv_until(a, lambda m: m["t"] == "error"))["d"]["code"] == "ALREADY_IN_WORLD"

        await rpc(b, "login", {"user": "alice", "pass": "password123"})
        err = await rpc(b, "enter_world", {"char_id": first["d"]["self"]["id"]})
        assert err["d"]["code"] == "ALREADY_IN_WORLD"
        assert (await rpc(b, "enter_world", {"char_id": 999}))["d"]["code"] == "INVALID_INPUT"
        assert (await rpc(b, "enter_world", {"char_id": "x"}))["d"]["code"] == "INVALID_INPUT"


async def test_input_requires_world_and_validates(ws):
    await rpc(ws, "register", {"user": "alice", "pass": "password123"})
    assert (await rpc(ws, "input", {"seq": 1, "move": [0, 0], "yaw": 0}))["d"]["code"] == "NOT_IN_WORLD"
    await join(ws, "bob", "Hero")
    for bad in ({"seq": "1", "move": [0, 0]}, {"seq": 1, "move": [0]}, {"seq": 1, "move": [0, "x"]},
                {"seq": 1, "move": [0, 1e999]}, {"seq": 1, "move": [0, 0], "strafe": "yes"},
                {"seq": 1, "move": [0, 0], "strafe": 1}, {"seq": 1, "move": [0, 0], "sprint": "yes"},
                {"seq": 1, "move": [0, 0], "sprint": 1}, {"seq": 1, "move": [0, 0], "jump": True},
                {"seq": 1, "move": [0, 0], "jump": -1}, {"seq": 1, "move": [0, 0], "jump": 1.5},
                {"seq": 1, "move": [0, 0], "dodge_dir": [1]}, {"seq": 1, "move": [0, 0], "dodge_dir": [0, "x"]},
                {"seq": 1, "move": [0, 0], "dodge_dir": "up"}, {"seq": 1, "move": [0, 0], "target": [1e7, 0]},
                {"seq": 1, "move": [0, 0], "target": [0, -1e300]}, {"seq": 1, "move": [0, 0], "target": [1]}, {"seq": 1, "move": [0, 0], "act": "ab5"},
                {"seq": 1, "move": [0, 0], "act": "attack3"}):
        await ws.send(json.dumps({"t": "input", "d": bad}))
        err = await recv_until(ws, lambda m: m["t"] == "error")
        assert err["d"]["code"] == "INVALID_INPUT"


async def test_two_clients_see_each_other_move_and_leave(url):
    async with connect(url) as a, connect(url) as b:
        ea = (await join(a, "alice", "Alice"))["d"]["you"]
        await join(b, "bobby", "Bobby", "mage")
        first = await recv_until(b, lambda m: m["t"] == "snap" and any(e["id"] == ea for e in m["d"]["ents"]))
        ent = next(e for e in first["d"]["ents"] if e["id"] == ea)
        assert ent["kind"] == "player" and ent["proto"] == "warrior"
        x0 = ent["pos"][0]

        await send_inputs(a, [1, 0], 1)
        moved = await recv_until(
            b, lambda m: m["t"] == "snap" and any(e["id"] == ea and e.get("pos", [x0])[0] > x0 + 0.5 for e in m["d"]["ents"]))
        delta = next(e for e in moved["d"]["ents"] if e["id"] == ea)
        assert "kind" not in delta and "proto" not in delta

        ack = await recv_until(a, lambda m: m["t"] == "snap" and m["d"]["ack"] >= 5)
        assert ack["d"]["ack"] >= 5

        await a.close()
        gone = await recv_until(b, lambda m: m["t"] == "snap" and ea in m["d"]["gone"])
        assert ea in gone["d"]["gone"]
