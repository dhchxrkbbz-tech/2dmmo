from haelion_server.bot import run


async def test_two_bots_for_three_seconds(url):
    stats = await run(url, 2, 3.0, seed=1)
    assert stats.connected == 2 and stats.errors == 0, stats.messages
    assert stats.snaps > 0 and stats.msgs_in > 0 and stats.msgs_out > 100


async def test_brawl_scenario_keeps_a_pack_alive_around_the_spot(cheat_url):
    stats = await run(cheat_url, 6, 8.0, seed=3, scenario="brawl")
    assert stats.connected == 6 and stats.errors == 0, (stats.by_code, stats.messages)
    assert stats.features["packs_spawned"] >= 1 and stats.server["players"] >= 1


async def test_dungeon_scenario_enters_group_instance(cheat_url):
    stats = await run(cheat_url, 3, 12.0, seed=2, scenario="dungeon")
    assert stats.connected == 3 and stats.errors == 0, (stats.by_code, stats.messages)
    assert stats.features["parties_formed"] == 1 and stats.features["instances_entered"] >= 1
