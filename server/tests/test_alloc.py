import json

from conftest import DATA, join as ws_join, recv_until, rpc
from haelion_server.world.stats import attributes
from test_combat import place


async def send(ws, t, d):
    await ws.send(json.dumps({"t": t, "d": d}))
    return await recv_until(ws, lambda m: m["t"] == "error" or (m["t"] == "ev" and any(
        e["k"] == "stats" for e in m["d"]["list"])))


async def test_alloc_points_validation_and_stats(ws, world):
    await ws_join(ws, "alice", "Hero")
    p = next(iter(world.players.values()))
    p.free_points = 5
    base = attributes(DATA, "warrior", 1)
    for bad in ({"str": -1}, {"str": 1.5}, {"str": "1"}, {"str": True}, {"str": 6}, {"str": 3, "vit": 3},
                {"luck": 1}):
        assert (await send(ws, "alloc_points", bad))["d"]["code"] == "INVALID_INPUT"
    assert p.free_points == 5
    ev = await send(ws, "alloc_points", {"str": 2, "vit": 1})
    st = next(e for e in ev["d"]["list"] if e["k"] == "stats")
    assert st["free_points"] == 2
    assert st["attributes"] == {**base, "str": base["str"] + 2, "vit": base["vit"] + 1}
    assert st["hp_max"] == st["derived"]["hp"] == p.hp_max and p.alloc["str"] == 2


async def test_respec_only_in_city_refunds_allocated(ws, world):
    await ws_join(ws, "alice", "Hero")
    p = next(iter(world.players.values()))
    p.free_points, p.alloc = 1, {"str": 2, "dex": 0, "int": 0, "vit": 3}
    place(world, p, 0.0, 0.0)
    assert (await send(ws, "respec", {}))["d"]["code"] == "NOT_IN_CITY"
    assert p.free_points == 1
    place(world, p, *world.region.spawn)
    ev = await send(ws, "respec", {})
    st = next(e for e in ev["d"]["list"] if e["k"] == "stats")
    assert st["free_points"] == 6 and st["attributes"] == attributes(DATA, "warrior", 1)
    assert p.alloc == {"str": 0, "dex": 0, "int": 0, "vit": 0}


async def test_alloc_and_respec_require_world(ws):
    await rpc(ws, "register", {"user": "bob", "pass": "password123"})
    for t in ("alloc_points", "respec"):
        assert (await rpc(ws, t, {}))["d"]["code"] == "NOT_IN_WORLD"
