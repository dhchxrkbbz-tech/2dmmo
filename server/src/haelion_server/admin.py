"""Offline admin CLI: `python -m haelion_server.admin backup <out> | restore <file> [--db PATH]`."""
import argparse
import os
import sqlite3
import sys
from pathlib import Path

from .config import Config
from .db.lock import DbLock


class AdminError(Exception):
    pass


def backup(db_path: str, out: str) -> None:
    """SQLite online backup: a consistent snapshot, safe while the server is running."""
    if not Path(db_path).is_file():
        raise AdminError(f"no database at {db_path}")
    out_path = Path(out)
    if out_path.exists():
        raise AdminError(f"{out} already exists")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    src = sqlite3.connect(f"file:{Path(db_path).as_posix()}?mode=ro", uri=True, timeout=5)
    dst = sqlite3.connect(out)
    try:
        src.backup(dst)
        if dst.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise AdminError("backup failed its integrity check")
    except BaseException:
        dst.close()
        out_path.unlink(missing_ok=True)
        raise
    finally:
        src.close()
        dst.close()


def _check_backup(file: str) -> None:
    if not Path(file).is_file():
        raise AdminError(f"no backup file at {file}")
    conn = sqlite3.connect(f"file:{Path(file).as_posix()}?mode=ro", uri=True)
    try:
        ok = conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        has = conn.execute("SELECT 1 FROM sqlite_master WHERE name = 'schema_version'").fetchone()
    except sqlite3.DatabaseError as e:
        raise AdminError(f"{file} is not a valid database: {e}") from None
    finally:
        conn.close()
    if not ok or not has:
        raise AdminError(f"{file} is not a valid Haelion database")


def restore(db_path: str, file: str) -> None:
    """Replace the database with a backup. Refuses while the server holds the lock; the old file is kept as `.pre-restore`."""
    lock = DbLock(db_path)
    if not lock.acquire():
        raise AdminError("the server is running (database lock held); stop it first")
    try:
        _check_backup(file)
        db = Path(db_path)
        db.parent.mkdir(parents=True, exist_ok=True)
        tmp = db.with_name(db.name + ".restore-tmp")
        tmp.unlink(missing_ok=True)
        src, dst = sqlite3.connect(f"file:{Path(file).as_posix()}?mode=ro", uri=True), sqlite3.connect(tmp)
        try:
            src.backup(dst)
        finally:
            src.close()
            dst.close()
        if db.exists():
            os.replace(db, db.with_name(db.name + ".pre-restore"))
        for suffix in ("-wal", "-shm"):
            Path(str(db) + suffix).unlink(missing_ok=True)
        os.replace(tmp, db)
    finally:
        lock.release()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="haelion_server.admin")
    ap.add_argument("--db", default=None, help="database path (default: HAELION_DB_PATH)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("backup").add_argument("out")
    sub.add_parser("restore").add_argument("file")
    args = ap.parse_args(argv)
    db_path = args.db or Config.from_env().db_path
    try:
        if args.cmd == "backup":
            backup(db_path, args.out)
        else:
            restore(db_path, args.file)
    except AdminError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
