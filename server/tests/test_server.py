import json

import pytest
import pytest_asyncio
from websockets.asyncio.client import connect
from websockets.exceptions import ConnectionClosed

from haelion_server.config import Config
from haelion_server.net.server import start_server


@pytest_asyncio.fixture
async def url():
    server = await start_server(Config(host="127.0.0.1", port=0, max_message_bytes=1024))
    port = server.sockets[0].getsockname()[1]
    yield f"ws://127.0.0.1:{port}"
    server.close()
    await server.wait_closed()


async def rpc(ws, raw):
    await ws.send(raw)
    return json.loads(await ws.recv())


async def test_hello_ok(url):
    async with connect(url) as ws:
        msg = await rpc(ws, '{"t":"hello","rid":1,"d":{"proto":0,"client":"haelion/0.1"}}')
    assert msg == {"t": "hello_ok", "rid": 1, "d": {"proto": 0, "tick_rate": 20}}


async def test_hello_proto_mismatch(url):
    async with connect(url) as ws:
        msg = await rpc(ws, '{"t":"hello","d":{"proto":9}}')
    assert msg["t"] == "error" and msg["d"]["code"] == "PROTO_MISMATCH"


async def test_unknown_type(url):
    async with connect(url) as ws:
        msg = await rpc(ws, '{"t":"zzz","d":{}}')
    assert msg["d"]["code"] == "UNKNOWN_TYPE"


async def test_malformed_keeps_connection_and_server_alive(url):
    async with connect(url) as ws:
        assert (await rpc(ws, "{not json"))["d"]["code"] == "BAD_MESSAGE"
        assert (await rpc(ws, b"\x00\x01"))["d"]["code"] == "BAD_MESSAGE"
        assert (await rpc(ws, '{"t":"hello","d":{"proto":0}}'))["t"] == "hello_ok"


async def test_oversized_message_closes_only_that_connection(url):
    async with connect(url) as ws:
        await ws.send("x" * 2048)
        with pytest.raises(ConnectionClosed):
            await ws.recv()
    async with connect(url) as ws:
        assert (await rpc(ws, '{"t":"hello","d":{"proto":0}}'))["t"] == "hello_ok"
