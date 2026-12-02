import json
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


def load_items(conn: sqlite3.Connection, char_id: int) -> list[dict[str, Any]]:
    return [dict(r) for r in conn.execute("SELECT * FROM items WHERE char_id = ? ORDER BY uid", (char_id,))]


def insert_items(conn: sqlite3.Connection, char_id: int, entries: list[tuple[dict[str, Any], int | None, str | None]]) -> list[int]:
    """Insert (item row, bag_idx, equip_slot) entries; returns the new uids."""
    with conn:
        return [_insert_item(conn, char_id, row, bag_idx, slot) for row, bag_idx, slot in entries]


def _insert_item(conn: sqlite3.Connection, char_id: int, row: dict[str, Any], bag_idx: int | None, slot: str | None) -> int:
    return conn.execute(
        "INSERT INTO items (char_id, base, rarity, ilvl, affixes, enhance, bound, qty, bag_idx, equip_slot) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (char_id, row["base"], row["rarity"], row["ilvl"], row["affixes"], row["enhance"], row["bound"],
         row["qty"], bag_idx, slot)).lastrowid


def apply_item_ops(conn: sqlite3.Connection, ops: list[tuple], char_id: int = 0) -> list[int]:
    """Atomically apply item ops: move (uid, bag_idx, equip_slot), delete (uid,), insert ("new", Item, bag_idx),
    ("qty", uid, n) or ("enhance", uid, level). Moves are vacated first so swaps never collide; inserts run last
    and their uids are returned in order."""
    uids = []
    with conn:
        for op in ops:
            if len(op) == 3 and isinstance(op[0], int):
                conn.execute("UPDATE items SET bag_idx=NULL, equip_slot=NULL WHERE uid=?", (op[0],))
        for op in ops:
            if op[0] == "qty":
                conn.execute("UPDATE items SET qty=? WHERE uid=?", (op[2], op[1]))
            elif op[0] == "enhance":
                conn.execute("UPDATE items SET enhance=? WHERE uid=?", (op[2], op[1]))
            elif len(op) == 3 and isinstance(op[0], int):
                conn.execute("UPDATE items SET bag_idx=?, equip_slot=? WHERE uid=?", (op[1], op[2], op[0]))
            elif len(op) == 1:
                conn.execute("DELETE FROM items WHERE uid=?", (op[0],))
        for op in ops:
            if op[0] == "new":
                uids.append(_insert_item(conn, char_id, op[1].to_row(), op[2], None))
    return uids


def load_quests(conn: sqlite3.Connection, char_id: int) -> list[dict[str, Any]]:
    return [dict(r) for r in conn.execute("SELECT * FROM quests WHERE char_id = ?", (char_id,))]


def save_quests(conn: sqlite3.Connection, entries: list[tuple[int, str, dict[str, Any] | None]]) -> None:
    """Upsert (char_id, quest, state) entries; a None state deletes the row (abandoned quest)."""
    with conn:
        for char_id, quest, s in entries:
            if s is None:
                conn.execute("DELETE FROM quests WHERE char_id=? AND quest=?", (char_id, quest))
            else:
                conn.execute(
                    "INSERT INTO quests (char_id, quest, status, progress, completed_at) VALUES (?, ?, ?, ?, ?) "
                    "ON CONFLICT(char_id, quest) DO UPDATE SET status=excluded.status, progress=excluded.progress, "
                    "completed_at=excluded.completed_at",
                    (char_id, quest, s["status"], json.dumps(s["progress"]), s["completed_at"]))


def save_characters(conn: sqlite3.Connection, rows: list[dict[str, Any]]) -> None:
    """Persist several characters in one transaction."""
    with conn:
        conn.executemany(
            "UPDATE characters SET level=:level, xp=:xp, region=:region, pos_x=:pos_x, pos_z=:pos_z, "
            "yaw=:yaw, hp=:hp, last_city=:last_city, free_points=:free_points, gold=:gold, waypoints=:waypoints, alloc_str=:alloc_str, "
            "alloc_dex=:alloc_dex, alloc_int=:alloc_int, alloc_vit=:alloc_vit, entered=1 WHERE id=:char_id",
            rows,
        )
