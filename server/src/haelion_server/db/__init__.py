import asyncio
import re
import sqlite3
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from importlib import resources
from pathlib import Path
from typing import Any


def _migrate(conn: sqlite3.Connection) -> None:
    conn.execute("CREATE TABLE IF NOT EXISTS schema_version (version INTEGER PRIMARY KEY)")
    current = conn.execute("SELECT COALESCE(MAX(version), 0) FROM schema_version").fetchone()[0]
    files = sorted(
        (int(m.group(1)), f)
        for f in resources.files(__package__).joinpath("migrations").iterdir()
        if (m := re.match(r"(\d+)_.*\.sql$", f.name))
    )
    for version, f in files:
        if version > current:
            conn.executescript(f"BEGIN;\n{f.read_text(encoding='utf-8')}\n"
                               f"INSERT INTO schema_version VALUES ({version});\nCOMMIT;")


def configure(conn: sqlite3.Connection, path: str) -> None:
    """WAL lets the online backup read while the server writes. synchronous=NORMAL in WAL mode never corrupts and
    keeps every commit across a process kill; only an OS crash or power loss can drop the last few commits
    (their fsync happens at checkpoint), a trade-off taken for the 20 Hz game thread's latency."""
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 5000")
    if path != ":memory:":
        conn.execute("PRAGMA journal_mode = WAL")
        conn.execute("PRAGMA synchronous = NORMAL")


class Database:
    """One SQLite connection served by a single worker thread, so DB calls never block the event loop."""

    def __init__(self, path: str) -> None:
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="db")
        self._conn = sqlite3.connect(path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        configure(self._conn, path)
        _migrate(self._conn)

    async def run(self, fn: Callable[..., Any], *args: Any, **kwargs: Any) -> Any:
        """Run fn(conn, *args, **kwargs) on the DB thread."""
        return await asyncio.get_running_loop().run_in_executor(
            self._executor, lambda: fn(self._conn, *args, **kwargs)
        )

    def close(self) -> None:
        self._executor.submit(self._conn.close).result()
        self._executor.shutdown()
