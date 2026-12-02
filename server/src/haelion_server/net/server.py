import asyncio
import logging
from collections import Counter

from websockets.asyncio.server import Server, ServerConnection, serve
from websockets.exceptions import ConnectionClosed

from ..config import Config
from ..db import Database
from ..logging_setup import ctx
from ..persist import Persistence
from ..world.realm import Realm
from . import errors, friends
from .auth import register_auth_handlers
from .codec import Codec, CodecError, JsonCodec
from .dev import LoopStats, register_dev_handlers
from .dispatcher import Dispatcher
from .handlers import register_handlers
from .ratelimit import RateLimiter
from .session import Session
from .social_handlers import register_social_handlers
from .trade import register_trade_handlers
from .world_handlers import register_world_handlers

log = logging.getLogger(__name__)


def build_dispatcher(config: Config, db: Database, realm: Realm, loop_stats: LoopStats | None = None) -> Dispatcher:
    dispatcher = Dispatcher()
    register_handlers(dispatcher, config)
    register_auth_handlers(dispatcher, db, data=realm.data)
    register_world_handlers(dispatcher, db, realm)
    register_social_handlers(dispatcher, db, realm)
    register_trade_handlers(dispatcher, db, realm)
    friends.register_friend_handlers(dispatcher, db, realm)
    if config.dev_cheats:
        register_dev_handlers(dispatcher, realm, loop_stats)
    return dispatcher


async def start_server(
    config: Config, db: Database, realm: Realm, codec: Codec | None = None, persistence: Persistence | None = None,
    loop_stats: LoopStats | None = None,
) -> Server:
    codec = codec or JsonCodec()
    persistence = persistence or Persistence(db, realm)
    dispatcher = build_dispatcher(config, db, realm, loop_stats)

    rate_limits = realm.data.balance.get("net", {}).get("rate_limits", {})
    per_ip: Counter[str] = Counter()

    def over_limit(ip: str) -> bool:
        if sum(per_ip.values()) >= config.max_connections:
            return True
        loopback = ip in ("127.0.0.1", "::1") and not config.ip_limit_loopback
        return not loopback and per_ip[ip] >= config.max_conn_per_ip

    async def hello_deadline(session: Session) -> None:
        await asyncio.sleep(config.handshake_timeout_s)
        if not session.hello_done:
            await session.ws.close(1008, "handshake timeout")

    async def on_connection(ws: ServerConnection) -> None:
        ip = (ws.remote_address or ("?",))[0]
        if over_limit(ip):
            await ws.close(1013, "too many connections")
            return
        per_ip[ip] += 1
        session = Session(ws, codec, RateLimiter(rate_limits))
        session.ip = ip
        pump = asyncio.create_task(session.pump())
        deadline = asyncio.create_task(hello_deadline(session))
        try:
            async for raw in ws:
                try:
                    env = codec.decode(raw)
                except CodecError as e:
                    if session.limiter.allow("bad_message"):
                        await session.send_error(errors.BAD_MESSAGE, str(e))
                    elif session.limiter.abusive():
                        await ws.close(1008, "rate limit exceeded")
                    continue
                await dispatcher.dispatch(session, env)
        except ConnectionClosed:
            pass
        except Exception:
            log.exception("session failed")
            await ws.close(1011)
        finally:
            per_ip[ip] -= 1
            if not per_ip[ip]:
                del per_ip[ip]
            deadline.cancel()
            session.token = None
            if session.account_id is not None:
                log.info("disconnect", extra={"event": "disconnect", **ctx(session)})
            player = realm.leave(session)
            if player is not None:
                done = realm.leaving[player.char_id] = asyncio.Event()
                try:
                    async with player.lock:
                        await persistence.save([player])
                    await friends.on_leave(db, realm, player)
                finally:
                    realm.leaving.pop(player.char_id, None)
                    done.set()
            pump.cancel()

    return await serve(on_connection, config.host, config.port, max_size=config.max_message_bytes)
