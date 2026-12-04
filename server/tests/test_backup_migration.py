import sqlite3
import subprocess
import sys
from importlib import resources
from pathlib import Path

import pytest

from haelion_server import admin
from haelion_server.db import Database
from haelion_server.db import repository as repo
from haelion_server.db.lock import DbLock

SERVER_DIR = Path(__file__).resolve().parents[1]


def _make_db(path: Path, gold: int = 7) -> int:
    Database(str(path)).close()
    conn = sqlite3.connect(path)
    conn.execute("INSERT INTO accounts (username, pass_hash, created_at) VALUES ('alice', 'x', 1)")
    cid = conn.execute("INSERT INTO characters (account_id, name, class, created_at, gold) VALUES (1, 'Alice', 'warrior', 1, ?)",
                       (gold,)).lastrowid
    conn.commit()
    conn.close()
    return cid


def test_pragmas(tmp_path):
    db = Database(str(tmp_path / "a.db"))
    conn = db._conn
    assert conn.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
    assert conn.execute("PRAGMA synchronous").fetchone()[0] == 1  # NORMAL
    assert conn.execute("PRAGMA busy_timeout").fetchone()[0] == 5000
    assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1
    db.close()


def test_backup_while_open_and_restore(tmp_path):
    path = tmp_path / "live.db"
    cid = _make_db(path)
    live = Database(str(path))  # server still has the DB open (WAL)
    out = tmp_path / "bk" / "snap.db"
    admin.backup(str(path), str(out))
    live.close()
    with pytest.raises(admin.AdminError):
        admin.backup(str(path), str(out))  # never overwrites an existing backup

    conn = sqlite3.connect(path)
    conn.execute("UPDATE characters SET gold = 999")
    conn.commit()
    conn.close()

    admin.restore(str(path), str(out))
    conn = sqlite3.connect(path)
    assert conn.execute("SELECT gold FROM characters WHERE id = ?", (cid,)).fetchone()[0] == 7
    conn.close()
    assert (tmp_path / "live.db.pre-restore").exists()
    Database(str(path)).close()


def test_restore_refuses_while_server_locked(tmp_path):
    path = tmp_path / "live.db"
    _make_db(path)
    out = tmp_path / "snap.db"
    admin.backup(str(path), str(out))
    lock = DbLock(str(path))
    assert lock.acquire()
    try:
        assert not DbLock(str(path)).acquire()
        with pytest.raises(admin.AdminError, match="running"):
            admin.restore(str(path), str(out))
    finally:
        lock.release()
    admin.restore(str(path), str(out))


def test_restore_rejects_garbage(tmp_path):
    bad = tmp_path / "bad.db"
    bad.write_bytes(b"not a database" * 100)
    with pytest.raises(admin.AdminError):
        admin.restore(str(tmp_path / "live.db"), str(bad))
    assert not (tmp_path / "live.db").exists()


def test_cli(tmp_path):
    path = tmp_path / "live.db"
    _make_db(path)
    out = tmp_path / "cli.db"
    run = lambda *a: subprocess.run([sys.executable, "-m", "haelion_server.admin", "--db", str(path), *a],
                                    capture_output=True, text=True, cwd=SERVER_DIR)
    assert run("backup", str(out)).returncode == 0
    assert run("restore", str(out)).returncode == 0
    r = run("restore", str(tmp_path / "missing.db"))
    assert r.returncode == 1 and "error" in r.stderr


async def test_v1_database_migrates_and_loads(tmp_path):
    path = tmp_path / "v1.db"
    conn = sqlite3.connect(path)
    mig = {int(f.name[:3]): f for f in resources.files("haelion_server.db").joinpath("migrations").iterdir()
           if f.name.endswith(".sql")}
    conn.executescript(mig[1].read_text(encoding="utf-8"))
    conn.execute("CREATE TABLE schema_version (version INTEGER PRIMARY KEY)")
    conn.execute("INSERT INTO schema_version VALUES (1)")
    conn.execute("INSERT INTO accounts (username, pass_hash, created_at) VALUES ('old', 'h', 5)")
    conn.execute("INSERT INTO characters (account_id, name, class, level, xp, region, pos_x, pos_z, created_at) "
                 "VALUES (1, 'Veteran', 'ranger', 4, 120, 'start', 3.5, -2.0, 5)")
    conn.commit()
    conn.close()

    db = Database(str(path))
    try:
        top = db._conn.execute("SELECT MAX(version) FROM schema_version").fetchone()[0]
        assert top == max(mig)
        char = await db.run(repo.list_characters, 1)
        assert [(c["name"], c["class"], c["level"], c["xp"], c["pos_x"]) for c in char] == [("Veteran", "ranger", 4, 120, 700.0)]  # W-007c: the legacy region moves into the world
        assert char[0]["gold"] == 0 and char[0]["entered"] == 0
        acct = await db.run(repo.get_account_by_username, "old")
        assert acct["pass_hash"] == "h"
        new = await db.run(repo.create_character, 1, "Fresh", "warrior", 4)
        uids = await db.run(repo.insert_items, new["id"], [({"base": "sword_t1", "rarity": "common", "ilvl": 1, "affixes": "[]",
                                                            "enhance": 0, "bound": 0, "qty": 1}, 0, None)])
        assert len(await db.run(repo.load_items, new["id"])) == len(uids) == 1
        assert await db.run(repo.load_quests, new["id"]) == []
    finally:
        db.close()
    Database(str(path)).close()  # migrating twice is a no-op
