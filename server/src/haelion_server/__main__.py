import asyncio
import gc
import logging
import signal

from .config import Config
from .data import load_game_data
from .db import Database
from .db.lock import DbLock
from .game_loop import GameLoop
from .logging_setup import setup_logging
from .net.admin_server import start_admin_server
from .net.server import start_server
from .persist import Persistence
from .world.realm import Realm


async def main() -> None:
    config = Config.from_env()
    loop = asyncio.get_running_loop()
    stop = asyncio.Event()
    for sig in (signal.SIGINT, signal.SIGTERM, getattr(signal, "SIGBREAK", signal.SIGINT)):
        signal.signal(sig, lambda *_: loop.call_soon_threadsafe(stop.set))

    dblock = DbLock(config.db_path)
    if not dblock.acquire():
        raise SystemExit(f"another server already uses {config.db_path}")
    game_data = load_game_data(config.data_dir)
    db = Database(config.db_path)
    realm = Realm(game_data, tick_rate=config.tick_rate, living_world=config.living_world)
    gc.collect()
    gc.freeze()  # the loaded game data and the worlds never die: keep them out of every later collection (shorter pauses)
    persistence = Persistence(db, realm)
    game = GameLoop(config.tick_rate)
    server = await start_server(config, db, realm, persistence=persistence, loop_stats=game.stats)
    admin_server = await start_admin_server(config, db, realm)
    game.add_system(realm.tick)
    game.add_system(persistence.tick)
    logging.info("loaded %d classes, %d abilities, %d mobs", len(game_data.classes), len(game_data.abilities), len(game_data.mobs))
    loop_task = asyncio.create_task(game.run())
    logging.info("listening on %s:%s, %s Hz", config.host, config.port, config.tick_rate)

    await stop.wait()
    logging.info("shutting down")
    game.stop()
    await loop_task
    await persistence.flush_all()
    server.close()
    await server.wait_closed()
    if admin_server is not None:
        admin_server.close()
        await admin_server.wait_closed()
    db.close()
    dblock.release()


if __name__ == "__main__":
    setup_logging(Config.from_env().log_format)
    asyncio.run(main())
