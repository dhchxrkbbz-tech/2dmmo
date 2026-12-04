"""Server changes requested by the client session after its acceptance walk (player names, crash-safe level-ups)."""
from conftest import DATA
from haelion_server.db import repository as repo
from haelion_server.persist import Persistence
from haelion_server.world import progression
from haelion_server.world.realm import Realm
from haelion_server.world.snapshot import _full
from test_persist import db, make_char  # noqa: F401
from test_realm import entered


def test_player_first_appearance_carries_the_name():
    r = Realm(DATA)
    _, p, _ = entered(r, "greenvale", 1)
    ent = _full(p.id, p)
    assert ent["kind"] == "player" and ent["name"] == p.name and p.name and ent["char_id"] == p.char_id


async def test_level_up_is_saved_on_the_next_tick(db):  # noqa: F811
    r = Realm(DATA)
    c = await make_char(db, 1)
    _, p, _ = entered(r, "greenvale", c["id"])
    world = r.of(p)
    per = Persistence(db, r)
    progression.grant_xp(world, world.combat, p, DATA.xp_to_next(1))
    assert p.level == 2 and r.urgent_saves.get(p.id) is p
    per.tick(1)  # not a periodic tick: only the urgent save runs
    assert not r.urgent_saves
    for t in list(per._tasks):
        await t
    assert (await db.run(repo.get_character, c["id"]))["level"] == 2
