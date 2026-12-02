from haelion_server.bot import run


async def test_two_bots_for_three_seconds(url):
    stats = await run(url, 2, 3.0, seed=1)
    assert stats.connected == 2 and stats.errors == 0, stats.messages
    assert stats.snaps > 0 and stats.msgs_in > 0 and stats.msgs_out > 100
