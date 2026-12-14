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


def apply_item_ops(conn: sqlite3.Connection, ops: list[tuple], char_id: int = 0,
                   char_row: dict[str, Any] | None = None,
                   quest_entries: list[tuple[int, str, dict[str, Any] | None]] | None = None) -> list[int]:
    """Atomically apply item ops: move (uid, bag_idx, equip_slot), delete (uid,), insert ("new", Item, bag_idx),
    ("qty", uid, n) or ("enhance", uid, level). Moves are vacated first so swaps never collide; inserts run last
    and their uids are returned in order. `char_row` (gold, xp...) and `quest_entries` commit in the same
    transaction, so a value exchange is never half-persisted."""
    uids = []
    with conn:
        if char_row is not None:
            _save_characters(conn, [char_row])
        if quest_entries:
            _save_quests(conn, quest_entries)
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
        _save_quests(conn, entries)


def _save_quests(conn: sqlite3.Connection, entries: list[tuple[int, str, dict[str, Any] | None]]) -> None:
    for char_id, quest, s in entries:
        if s is None:
            conn.execute("DELETE FROM quests WHERE char_id=? AND quest=?", (char_id, quest))
        else:
            conn.execute(
                "INSERT INTO quests (char_id, quest, status, progress, completed_at) VALUES (?, ?, ?, ?, ?) "
                "ON CONFLICT(char_id, quest) DO UPDATE SET status=excluded.status, progress=excluded.progress, "
                "completed_at=excluded.completed_at",
                (char_id, quest, s["status"], json.dumps(s["progress"]), s["completed_at"]))


def load_lockouts(conn: sqlite3.Connection, char_id: int) -> list[dict[str, Any]]:
    return [dict(r) for r in conn.execute("SELECT raid, until FROM raid_lockouts WHERE char_id = ?", (char_id,))]


def save_lockouts(conn: sqlite3.Connection, entries: list[tuple[int, str, int]]) -> None:
    """Upsert (char_id, raid, until) entries."""
    with conn:
        conn.executemany(
            "INSERT INTO raid_lockouts (char_id, raid, until) VALUES (?, ?, ?) "
            "ON CONFLICT(char_id, raid) DO UPDATE SET until=excluded.until", entries)


def save_characters(conn: sqlite3.Connection, rows: list[dict[str, Any]]) -> None:
    """Persist several characters in one transaction."""
    with conn:
        _save_characters(conn, rows)


def _save_characters(conn: sqlite3.Connection, rows: list[dict[str, Any]]) -> None:
    conn.executemany(
        "UPDATE characters SET level=:level, xp=:xp, region=:region, pos_x=:pos_x, pos_z=:pos_z, pos_fy=:pos_fy, "
        "yaw=:yaw, hp=:hp, last_city=:last_city, free_points=:free_points, gold=:gold, waypoints=:waypoints, alloc_str=:alloc_str, "
        "alloc_dex=:alloc_dex, alloc_int=:alloc_int, alloc_vit=:alloc_vit, pvp_kills=:pvp_kills, "
        "arena_1v1=:arena_1v1, arena_3v3=:arena_3v3, entered=1 WHERE id=:char_id",
        rows,
    )


def find_character_by_name(conn: sqlite3.Connection, name: str) -> dict[str, Any] | None:
    return _row(conn.execute("SELECT id, name, class, level FROM characters WHERE name = ?", (name,)).fetchone())


def friend_entries(conn: sqlite3.Connection, char_id: int) -> list[dict[str, Any]]:
    """Every friend row touching `char_id`, with the other character's info and its role: accepted, pending_out
    (we asked) or pending_in (they asked)."""
    rows = conn.execute(
        "SELECT c.id AS char_id, c.name, c.class, c.level, f.status, f.char_id = ?1 AS mine "
        "FROM friends f JOIN characters c ON c.id = CASE WHEN f.char_id = ?1 THEN f.friend_char_id ELSE f.char_id END "
        "WHERE f.char_id = ?1 OR f.friend_char_id = ?1 ORDER BY c.name COLLATE NOCASE", (char_id,))
    out = []
    for r in rows:
        d = dict(r)
        if d.pop("mine") and d["status"] == "pending":
            d["status"] = "pending_out"
        elif d["status"] == "pending":
            d["status"] = "pending_in"
        out.append(d)
    return out


def friend_row(conn: sqlite3.Connection, a: int, b: int) -> dict[str, Any] | None:
    return _row(conn.execute("SELECT * FROM friends WHERE (char_id = ?1 AND friend_char_id = ?2) "
                             "OR (char_id = ?2 AND friend_char_id = ?1)", (a, b)).fetchone())


def friend_count(conn: sqlite3.Connection, char_id: int) -> int:
    return conn.execute("SELECT COUNT(*) FROM friends WHERE char_id = ?1 OR friend_char_id = ?1", (char_id,)).fetchone()[0]


def friend_add(conn: sqlite3.Connection, requester: int, target: int) -> None:
    with conn:
        conn.execute("INSERT INTO friends (char_id, friend_char_id, status) VALUES (?, ?, 'pending')", (requester, target))


def friend_accept(conn: sqlite3.Connection, requester: int, accepter: int) -> bool:
    with conn:
        return conn.execute("UPDATE friends SET status = 'accepted' WHERE char_id = ? AND friend_char_id = ? "
                            "AND status = 'pending'", (requester, accepter)).rowcount == 1


def friend_remove(conn: sqlite3.Connection, a: int, b: int) -> bool:
    with conn:
        return conn.execute("DELETE FROM friends WHERE (char_id = ?1 AND friend_char_id = ?2) "
                            "OR (char_id = ?2 AND friend_char_id = ?1)", (a, b)).rowcount > 0


class TradeConflict(Exception):
    """A traded row is no longer owned as expected; the whole transaction is rolled back."""


def _trade_log(conn: sqlite3.Connection, log: dict[str, Any]) -> None:
    conn.execute("INSERT INTO trade_log (ts, char_a, char_b, items_a, items_b, gold_a, gold_b) VALUES (?, ?, ?, ?, ?, ?, ?)",
                 (int(time.time()), log["a"], log["b"], json.dumps(log["items_a"]), json.dumps(log["items_b"]),
                  log["gold_a"], log["gold_b"]))


def _owned(cur: sqlite3.Cursor) -> None:
    if cur.rowcount != 1:
        raise TradeConflict("item not owned as expected")


def trade_commit(conn: sqlite3.Connection, ops: list[tuple], gold: dict[int, int], log: dict[str, Any]) -> list[int]:
    """One transaction for a completed trade: item ops, both gold totals and the log row. Ops:
    ("set", uid, owner, qty), ("del", uid, owner), ("xfer", uid, old_owner, new_owner, bag_idx) (keeps the uid),
    ("new", owner, Item, bag_idx). Every row is checked against its expected owner. Returns the new uids in order."""
    uids: list[int] = []
    with conn:
        for op in ops:
            if op[0] == "set":
                _owned(conn.execute("UPDATE items SET qty=? WHERE uid=? AND char_id=?", (op[3], op[1], op[2])))
            elif op[0] == "del":
                _owned(conn.execute("DELETE FROM items WHERE uid=? AND char_id=?", (op[1], op[2])))
            elif op[0] == "xfer":
                _owned(conn.execute("UPDATE items SET char_id=?, bag_idx=NULL, equip_slot=NULL WHERE uid=? AND char_id=? "
                                    "AND equip_slot IS NULL", (op[3], op[1], op[2])))
        for op in ops:
            if op[0] == "xfer":
                conn.execute("UPDATE items SET bag_idx=? WHERE uid=?", (op[4], op[1]))
            elif op[0] == "new":
                uids.append(_insert_item(conn, op[1], op[2].to_row(), op[3], None))
        for char_id, g in gold.items():
            _owned(conn.execute("UPDATE characters SET gold=? WHERE id=?", (g, char_id)))
        _trade_log(conn, log)
    return uids


def find_account(conn: sqlite3.Connection, target: str) -> dict[str, Any] | None:
    """Resolve an account by username, else by the name of one of its characters (names are case-insensitive)."""
    row = conn.execute("SELECT * FROM accounts WHERE username = ?", (target,)).fetchone()
    if row is None:
        row = conn.execute("SELECT a.* FROM accounts a JOIN characters c ON c.account_id = a.id WHERE c.name = ?",
                           (target,)).fetchone()
    return _row(row)


def ban_account(conn: sqlite3.Connection, account_id: int, until: int | None, reason: str) -> None:
    with conn:
        conn.execute("INSERT OR REPLACE INTO bans (account_id, until, reason, created_at) VALUES (?, ?, ?, ?)",
                     (account_id, until, reason, int(time.time())))


def unban_account(conn: sqlite3.Connection, account_id: int) -> bool:
    with conn:
        return conn.execute("DELETE FROM bans WHERE account_id = ?", (account_id,)).rowcount > 0


def active_ban(conn: sqlite3.Connection, account_id: int) -> dict[str, Any] | None:
    """The account's ban if it is still in force (permanent when `until` is NULL); expired rows are dropped."""
    row = _row(conn.execute("SELECT * FROM bans WHERE account_id = ?", (account_id,)).fetchone())
    if row is None:
        return None
    if row["until"] is not None and row["until"] <= time.time():
        unban_account(conn, account_id)
        return None
    return row
