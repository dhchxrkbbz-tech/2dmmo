import asyncio

from haelion_server.game_loop import GameLoop


async def test_ticks_advance_at_rate_and_run_systems():
    loop = GameLoop(tick_rate=50)
    seen = []
    loop.add_system(seen.append)
    task = asyncio.create_task(loop.run())
    await asyncio.sleep(0.5)
    loop.stop()
    await task
    assert 20 <= loop.tick <= 27
    assert seen == list(range(1, loop.tick + 1))
