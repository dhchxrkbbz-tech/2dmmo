import logging

from websockets.asyncio.server import Server, ServerConnection, serve
from websockets.exceptions import ConnectionClosed

from ..config import Config
from ..db import Database
from .auth import register_auth_handlers
from .codec import Codec, CodecError, JsonCodec
from .dispatcher import Dispatcher
from .handlers import register_handlers
from .session import Session

log = logging.getLogger(__name__)


async def start_server(config: Config, db: Database, codec: Codec | None = None) -> Server:
    codec = codec or JsonCodec()
    dispatcher = Dispatcher()
    register_handlers(dispatcher, config)
    register_auth_handlers(dispatcher, db)

    async def on_connection(ws: ServerConnection) -> None:
        session = Session(ws, codec)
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

    return await serve(on_connection, config.host, config.port, max_size=config.max_message_bytes)
