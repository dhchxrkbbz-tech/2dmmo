import logging
from collections.abc import Awaitable, Callable

from websockets.exceptions import ConnectionClosed

from .codec import Envelope
from .session import Session

log = logging.getLogger(__name__)

Handler = Callable[[Session, Envelope], Awaitable[None]]


class ProtocolError(Exception):
    def __init__(self, code: str, msg: str) -> None:
        super().__init__(msg)
        self.code = code
        self.msg = msg


class Dispatcher:
    def __init__(self) -> None:
        self._handlers: dict[str, Handler] = {}

    def register(self, t: str, handler: Handler) -> None:
        self._handlers[t] = handler

    async def dispatch(self, session: Session, env: Envelope) -> None:
        limiter = session.limiter
        if limiter is not None and not limiter.allow(env.t):
            await session.send_error("RATE_LIMITED", "too many messages, slow down", env.rid)
            if limiter.abusive():
                await session.ws.close(1008, "rate limit exceeded")
            return
        handler = self._handlers.get(env.t)
        if handler is None:
            await session.send_error("UNKNOWN_TYPE", f"unknown message type: {env.t}", env.rid)
            return
        try:
            await handler(session, env)
        except ProtocolError as e:
            await session.send_error(e.code, e.msg, env.rid)
        except ConnectionClosed:
            raise
        except Exception:
            log.exception("handler %s failed", env.t)
            await session.send_error("INTERNAL_ERROR", "the request could not be processed", env.rid)
