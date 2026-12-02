import asyncio
import logging
import signal

from .config import Config
from .db import Database
from .game_loop import GameLoop
from .net.server import start_server


async def main() -> None:
    config = Config.from_env()
    loop = asyncio.get_running_loop()
    stop = asyncio.Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: loop.call_soon_threadsafe(stop.set))

    db = Database(config.db_path)
    server = await start_server(config, db)
    game = GameLoop(config.tick_rate)
    loop_task = asyncio.create_task(game.run())
    logging.info("listening on %s:%s, %s Hz", config.host, config.port, config.tick_rate)

    await stop.wait()
    logging.info("shutting down")
    game.stop()
    await loop_task
    server.close()
    await server.wait_closed()
    db.close()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    asyncio.run(main())
