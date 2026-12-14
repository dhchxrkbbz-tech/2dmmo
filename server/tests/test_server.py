import json

import pytest
from websockets.asyncio.client import connect
from websockets.exceptions import ConnectionClosed


async def raw_rpc(ws, raw):
    await ws.send(raw)
    return json.loads(await ws.recv())


async def test_hello_ok(url):
    async with connect(url) as ws:
        msg = await raw_rpc(ws, '{"t":"hello","rid":1,"d":{"proto":2,"client":"haelion/0.1"}}')
    assert msg == {"t": "hello_ok", "rid": 1, "d": {"proto": 2, "tick_rate": 20}}


async def test_hello_rejects_the_old_protos(url):
    for old in (0, 1):
        async with connect(url) as ws:
            msg = await raw_rpc(ws, '{"t":"hello","d":{"proto":%d}}' % old)
        assert msg["d"]["code"] == "PROTO_MISMATCH"


async def test_hello_proto_mismatch(url):
    async with connect(url) as ws:
        msg = await raw_rpc(ws, '{"t":"hello","d":{"proto":9}}')
    assert msg["t"] == "error" and msg["d"]["code"] == "PROTO_MISMATCH"


async def test_unknown_type(url):
    async with connect(url) as ws:
        msg = await raw_rpc(ws, '{"t":"zzz","d":{}}')
    assert msg["d"]["code"] == "UNKNOWN_TYPE"


async def test_malformed_keeps_connection_and_server_alive(url):
    async with connect(url) as ws:
        assert (await raw_rpc(ws, "{not json"))["d"]["code"] == "BAD_MESSAGE"
        assert (await raw_rpc(ws, b"\x00\x01"))["d"]["code"] == "BAD_MESSAGE"
        assert (await raw_rpc(ws, '{"t":"hello","d":{"proto":2}}'))["t"] == "hello_ok"


async def test_oversized_message_closes_only_that_connection(url):
    async with connect(url) as ws:
        await ws.send("x" * 2048)
        with pytest.raises(ConnectionClosed):
            await ws.recv()
    async with connect(url) as ws:
        assert (await raw_rpc(ws, '{"t":"hello","d":{"proto":2}}'))["t"] == "hello_ok"
