import json

import pytest_asyncio
from websockets.asyncio.client import connect

from haelion_server.config import Config
from haelion_server.db import Database
from haelion_server.net.server import start_server


@pytest_asyncio.fixture
async def url(tmp_path):
    db = Database(str(tmp_path / "t.db"))
    server = await start_server(Config(host="127.0.0.1", port=0, max_message_bytes=1024), db)
    port = server.sockets[0].getsockname()[1]
    yield f"ws://127.0.0.1:{port}"
    server.close()
    await server.wait_closed()
    db.close()


@pytest_asyncio.fixture
async def ws(url):
    async with connect(url) as conn:
        yield conn


async def rpc(ws, t, d=None, rid=None):
    msg = {"t": t, "d": d or {}}
    if rid is not None:
        msg["rid"] = rid
    await ws.send(json.dumps(msg))
    return json.loads(await ws.recv())
