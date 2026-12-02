"""Admin CLI. Offline: `backup <out> | restore <file> [--db PATH]`. Against the running server (token from env
HAELION_ADMIN_TOKEN, loopback admin channel): `health | who | kick <name> | ban <account|name> [--hours H] |
unban <account|name> | mute <name> --minutes M | unmute <name> | announce <text>`."""
import argparse
import asyncio
import json
import os
import sqlite3
import sys
from pathlib import Path
from typing import Any

import websockets.exceptions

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


async def _ws_call(url: str, request: dict[str, Any], timeout: float = 5.0) -> dict[str, Any]:
    from websockets.asyncio.client import connect
    try:
        async with asyncio.timeout(timeout):
            async with connect(url, open_timeout=timeout, max_size=1 << 20) as ws:
                await ws.send(json.dumps(request))
                return json.loads(await ws.recv())
    except (OSError, TimeoutError, ValueError, websockets.exceptions.WebSocketException) as e:
        raise AdminError(f"cannot reach {url}: {type(e).__name__}") from None


def health(config: Config, url: str | None = None) -> None:
    """Healthcheck: open the game WebSocket, say hello with the current proto, expect hello_ok."""
    from .net.handlers import PROTO_VERSION
    reply = asyncio.run(_ws_call(url or f"ws://127.0.0.1:{config.port}", {"t": "hello", "d": {"proto": PROTO_VERSION}, "rid": 1}))
    if reply.get("t") != "hello_ok":
        raise AdminError(f"unexpected reply: {reply.get('t')}")


def admin_call(config: Config, cmd: str, args: dict[str, Any], url: str | None = None) -> Any:
    if not config.admin_token:
        raise AdminError("HAELION_ADMIN_TOKEN is not set")
    reply = asyncio.run(_ws_call(url or f"ws://{config.admin_host}:{config.admin_port}",
                                 {"token": config.admin_token, "cmd": cmd, "args": args}))
    if not reply.get("ok"):
        raise AdminError(str(reply.get("error")))
    return reply.get("data")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="haelion_server.admin")
    ap.add_argument("--db", default=None, help="database path (default: HAELION_DB_PATH)")
    ap.add_argument("--url", default=None, help="override the admin (or, for health, game) WebSocket URL")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("backup").add_argument("out")
    sub.add_parser("restore").add_argument("file")
    sub.add_parser("health")
    sub.add_parser("who")
    sub.add_parser("kick").add_argument("name")
    p = sub.add_parser("ban")
    p.add_argument("target", help="account username or character name")
    p.add_argument("--hours", type=float, default=None, help="omit for a permanent ban")
    p.add_argument("--reason", default="")
    sub.add_parser("unban").add_argument("target")
    p = sub.add_parser("mute")
    p.add_argument("name")
    p.add_argument("--minutes", type=float, required=True)
    sub.add_parser("unmute").add_argument("name")
    sub.add_parser("announce").add_argument("text")
    args = ap.parse_args(argv)
    config = Config.from_env()
    try:
        if args.cmd == "backup":
            backup(args.db or config.db_path, args.out)
        elif args.cmd == "restore":
            restore(args.db or config.db_path, args.file)
        elif args.cmd == "health":
            health(config, args.url)
        else:
            payload = {k: v for k, v in vars(args).items() if k not in ("cmd", "db", "url") and v is not None}
            data = admin_call(config, args.cmd, payload, args.url)
            if args.cmd == "who":
                for r in data:
                    print(f"{r['name']}\tacct={r['account']}\tlvl={r['level']}\t{r['region']}\t{r['ip']}")
                print(f"{len(data)} online")
            else:
                print(json.dumps(data))
    except AdminError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
