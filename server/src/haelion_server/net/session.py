import asyncio
from typing import Any

from websockets.exceptions import ConnectionClosed

from .codec import Codec

OUTBOX_MAX = 200


class Session:
    def __init__(self, ws: Any, codec: Codec, limiter: Any = None) -> None:
        self.ws = ws
        self.codec = codec
        self.limiter = limiter
        self.hello_done = False
        self.ip: str | None = None
        self.account_id: int | None = None
        self.token: str | None = None
        self.player: Any = None
        self._outbox: asyncio.Queue[str | bytes] = asyncio.Queue(OUTBOX_MAX)
        self._dropping = False

    async def send(self, t: str, d: dict[str, Any], rid: Any = None) -> None:
        await self.ws.send(self.codec.encode(t, d, rid))

    def send_nowait(self, t: str, d: dict[str, Any], rid: Any = None) -> None:
        """Ordered, non-blocking send for the tick loop; a client that cannot keep up is disconnected."""
        try:
            self._outbox.put_nowait(self.codec.encode(t, d, rid))
        except asyncio.QueueFull:
            if not self._dropping:
                self._dropping = True
                asyncio.get_running_loop().create_task(self.ws.close(1008, "slow client"))

    async def pump(self) -> None:
        try:
            while True:
                await self.ws.send(await self._outbox.get())
        except ConnectionClosed:
            pass

    async def send_error(self, code: str, msg: str, rid: Any = None) -> None:
        await self.send("error", {"code": code, "msg": msg}, rid)
