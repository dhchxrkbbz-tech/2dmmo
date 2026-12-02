from typing import Any

from .codec import Codec


class Session:
    def __init__(self, ws: Any, codec: Codec) -> None:
        self.ws = ws
        self.codec = codec
        self.account_id: int | None = None
        self.token: str | None = None

    async def send(self, t: str, d: dict[str, Any], rid: Any = None) -> None:
        await self.ws.send(self.codec.encode(t, d, rid))

    async def send_error(self, code: str, msg: str, rid: Any = None) -> None:
        await self.send("error", {"code": code, "msg": msg}, rid)
