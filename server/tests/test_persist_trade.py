from types import SimpleNamespace

from conftest import DATA
from haelion_server.persist import Persistence
from haelion_server.world.world import World
from test_persist import db, make_char, row  # noqa: F401 - db is a fixture
from test_world import FakeSession


async def test_batched_save_skips_a_player_whose_trade_is_committing(db):
    """The trade transaction writes both gold totals; a batched save built from the not-yet-applied memory
    state would run after it and overwrite them with the pre-trade gold."""
    w = World(DATA)
    w.trades = SimpleNamespace(of=lambda p: SimpleNamespace(committing=True))
    per = Persistence(db, w)
    c = await make_char(db, 1)
    p, _ = w.enter(FakeSession(), c)
    p.gold = 123
    await per.save([p])
    assert (await row(db, c["id"]))["gold"] == 0
    w.trades = SimpleNamespace(of=lambda p: None)
    await per.save([p])
    assert (await row(db, c["id"]))["gold"] == 123
