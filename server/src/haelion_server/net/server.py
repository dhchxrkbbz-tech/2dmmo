import asyncio
import logging

from websockets.asyncio.server import Server, ServerConnection, serve
from websockets.exceptions import ConnectionClosed

from ..config import Config
from ..db import Database
from ..persist import Persistence
from ..world.world import World
from .auth import register_auth_handlers
from .codec import Codec, CodecError, JsonCodec
from .dispatcher import Dispatcher
from .handlers import register_handlers
from .session import Session
from .world_handlers import register_world_handlers

log = logging.getLogger(__name__)


async def start_server(
    config: Config, db: Database, world: World, codec: Codec | None = None, persistence: Persistence | None = None
) -> Server:
    codec = codec or JsonCodec()
    persistence = persistence or Persistence(db, world)
    dispatcher = Dispatcher()
    register_handlers(dispatcher, config)
    register_auth_handlers(dispatcher, db, data=world.data)
    register_world_handlers(dispatcher, db, world)

    async def on_connection(ws: ServerConnection) -> None:
        session = Session(ws, codec)
        pump = asyncio.create_task(session.pump())
        try:
            async for raw in ws:
                try:
                    env = codec.decode(raw)
                except CodecError as e:
                    await session.send_error("BAD_MESSAGE", str(e))
                    continue
                await dispatcher.dispatch(session, env)
        except ConnectionClosed:
            pass
        except Exception:
            log.exception("session failed")
            await ws.close(1011)
        finally:
            player = world.leave(session)
            if player is not None:
                await persistence.save([player])
            pump.cancel()

    return await serve(on_connection, config.host, config.port, max_size=config.max_message_bytes)
