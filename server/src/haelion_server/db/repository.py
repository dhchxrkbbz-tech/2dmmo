import sqlite3
import time
from typing import Any


class NameTaken(Exception):
    pass


class CharLimit(Exception):
    pass


def _row(row: sqlite3.Row | None) -> dict[str, Any] | None:
    return dict(row) if row else None


def create_account(conn: sqlite3.Connection, username: str, pass_hash: str) -> int:
    try:
        with conn:
            cur = conn.execute(
                "INSERT INTO accounts (username, pass_hash, created_at) VALUES (?, ?, ?)",
                (username, pass_hash, int(time.time())),
            )
    except sqlite3.IntegrityError as e:
        raise NameTaken(username) from e
    return cur.lastrowid


def get_account_by_username(conn: sqlite3.Connection, username: str) -> dict[str, Any] | None:
    return _row(conn.execute("SELECT * FROM accounts WHERE username = ?", (username,)).fetchone())


def list_characters(conn: sqlite3.Connection, account_id: int) -> list[dict[str, Any]]:
    rows = conn.execute("SELECT * FROM characters WHERE account_id = ? ORDER BY id", (account_id,))
    return [dict(r) for r in rows]


def get_character(conn: sqlite3.Connection, char_id: int) -> dict[str, Any] | None:
    return _row(conn.execute("SELECT * FROM characters WHERE id = ?", (char_id,)).fetchone())


def create_character(
    conn: sqlite3.Connection, account_id: int, name: str, char_class: str, max_per_account: int
) -> dict[str, Any]:
    try:
        with conn:
            count = conn.execute(
                "SELECT COUNT(*) FROM characters WHERE account_id = ?", (account_id,)
            ).fetchone()[0]
            if count >= max_per_account:
                raise CharLimit(account_id)
            cur = conn.execute(
                "INSERT INTO characters (account_id, name, class, created_at) VALUES (?, ?, ?, ?)",
                (account_id, name, char_class, int(time.time())),
            )
    except sqlite3.IntegrityError as e:
        raise NameTaken(name) from e
    return get_character(conn, cur.lastrowid)


def save_character_state(
    conn: sqlite3.Connection, char_id: int, *, level: int, xp: int, region: str,
    pos_x: float, pos_z: float, yaw: float, hp: int, last_city: str,
) -> None:
    with conn:
        conn.execute(
            "UPDATE characters SET level=?, xp=?, region=?, pos_x=?, pos_z=?, yaw=?, hp=?, last_city=? "
            "WHERE id=?",
            (level, xp, region, pos_x, pos_z, yaw, hp, last_city, char_id),
        )


def save_characters(conn: sqlite3.Connection, rows: list[dict[str, Any]]) -> None:
    """Persist several characters in one transaction."""
    with conn:
        conn.executemany(
            "UPDATE characters SET level=:level, xp=:xp, region=:region, pos_x=:pos_x, pos_z=:pos_z, "
            "yaw=:yaw, hp=:hp, last_city=:last_city, free_points=:free_points, alloc_str=:alloc_str, "
            "alloc_dex=:alloc_dex, alloc_int=:alloc_int, alloc_vit=:alloc_vit, entered=1 WHERE id=:char_id",
            rows,
        )
