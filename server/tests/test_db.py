import pytest

from haelion_server.db import Database
from haelion_server.db import repository as repo


@pytest.fixture
def db(tmp_path):
    d = Database(str(tmp_path / "sub" / "t.db"))
    yield d
    d.close()


async def test_migrations_applied_once(tmp_path):
    path = str(tmp_path / "t.db")
    Database(path).close()
    d = Database(path)
    rows = await d.run(lambda c: c.execute("SELECT version FROM schema_version").fetchall())
    d.close()
    assert [r["version"] for r in rows] == [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13]


async def test_account_username_case_insensitive(db):
    aid = await db.run(repo.create_account, "Alice", "h")
    assert (await db.run(repo.get_account_by_username, "alice"))["id"] == aid
    with pytest.raises(repo.NameTaken):
        await db.run(repo.create_account, "ALICE", "h2")
    assert await db.run(repo.get_account_by_username, "bob") is None


async def test_characters_create_list_limit_and_name_unique(db):
    a = await db.run(repo.create_account, "a", "h")
    b = await db.run(repo.create_account, "b", "h")
    c = await db.run(repo.create_character, a, "Hero", "warrior", 2)
    assert (c["level"], c["xp"], c["class"]) == (1, 0, "warrior")
    with pytest.raises(repo.NameTaken):
        await db.run(repo.create_character, b, "hero", "cleric", 2)
    await db.run(repo.create_character, a, "Two", "ranger", 2)
    with pytest.raises(repo.CharLimit):
        await db.run(repo.create_character, a, "Three", "ranger", 2)
    assert [x["name"] for x in await db.run(repo.list_characters, a)] == ["Hero", "Two"]
    assert await db.run(repo.list_characters, b) == []


async def test_save_character_state(db):
    a = await db.run(repo.create_account, "a", "h")
    c = await db.run(repo.create_character, a, "Hero", "warrior", 4)
    await db.run(repo.save_character_state, c["id"], level=3, xp=50, region="r", pos_x=1.5,
                 pos_z=-2.0, yaw=0.5, hp=77, last_city="town")
    got = await db.run(repo.get_character, c["id"])
    assert (got["level"], got["xp"], got["region"], got["pos_x"], got["pos_z"], got["hp"], got["last_city"]) == (
        3, 50, "r", 1.5, -2.0, 77, "town")
    assert await db.run(repo.get_character, 999) is None
