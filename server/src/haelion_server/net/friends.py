import logging
from typing import Any

from ..db import Database
from ..db import repository as repo
from ..world.entities import Player
from ..world.realm import Realm
from .codec import Envelope
from .dispatcher import Dispatcher, ProtocolError
from .session import Session

log = logging.getLogger(__name__)
MAX_FRIENDS = 50


def _online(realm: Realm) -> dict[int, Player]:
    return {p.char_id: p for p in realm.all_players()}


def _entry(e: dict[str, Any], online: dict[int, Player]) -> dict[str, Any]:
    q = online.get(e["char_id"])
    return {"char_id": e["char_id"], "name": e["name"], "class": e["class"],
            "level": q.level if q is not None else e["level"], "online": q is not None, "status": e["status"]}


def _event(realm: Realm, p: Player | None, ev: dict[str, Any]) -> None:
    if p is not None:
        p.session.send_nowait("ev", {"tick": realm.tick_no, "list": [{"k": "friend", **ev}]})


async def on_enter(db: Database, realm: Realm, p: Player) -> None:
    """Send the friend list to the entering player and tell its online friends it is here."""
    entries = await db.run(repo.friend_entries, p.char_id)
    online = _online(realm)
    p.session.send_nowait("friends", {"list": [_entry(e, online) for e in entries]})
    for e in entries:
        if e["status"] == "accepted":
            _event(realm, online.get(e["char_id"]), {"char_id": p.char_id, "online": True})


async def on_leave(db: Database, realm: Realm, p: Player) -> None:
    try:
        entries = await db.run(repo.friend_entries, p.char_id)
    except Exception:
        log.exception("friend presence lookup failed")
        return
    online = _online(realm)
    for e in entries:
        if e["status"] == "accepted":
            _event(realm, online.get(e["char_id"]), {"char_id": p.char_id, "online": False})


def register_friend_handlers(dispatcher: Dispatcher, db: Database, realm: Realm) -> None:
    def me(session: Session) -> Player:
        if session.player is None:
            raise ProtocolError("NOT_IN_WORLD", "enter the world first")
        return session.player

    def char_id(env: Envelope) -> int:
        v = env.d.get("char_id")
        if isinstance(v, bool) or not isinstance(v, int) or not 0 <= v < 2**62:
            raise ProtocolError("INVALID_INPUT", "char_id must be an integer")
        return v

    def info(p: Player, status: str, online: dict[int, Player]) -> dict[str, Any]:
        return _entry({"char_id": p.char_id, "name": p.name, "class": p.proto, "level": p.level, "status": status}, online)

    async def accept(p: Player, other: dict[str, Any]) -> None:
        if not await db.run(repo.friend_accept, other["id"], p.char_id):
            raise ProtocolError("PLAYER_NOT_FOUND", "no pending request from that player")
        online = _online(realm)
        _event(realm, p, _entry({"char_id": other["id"], **{k: other[k] for k in ("name", "class", "level")},
                                 "status": "accepted"}, online))
        if (q := online.get(other["id"])) is not None:
            _event(realm, q, info(p, "accepted", online))

    async def friend_add(session: Session, env: Envelope) -> None:
        p = me(session)
        name = env.d.get("name")
        if not isinstance(name, str) or not name.strip():
            raise ProtocolError("INVALID_INPUT", "name must be a non-empty string")
        other = await db.run(repo.find_character_by_name, name.strip())
        if other is None:
            raise ProtocolError("PLAYER_NOT_FOUND", "no such character")
        if other["id"] == p.char_id:
            raise ProtocolError("INVALID_INPUT", "cannot add yourself")
        row = await db.run(repo.friend_row, p.char_id, other["id"])
        if row is not None:
            if row["status"] == "accepted":
                raise ProtocolError("ALREADY_FRIENDS", "already friends")
            if row["char_id"] == p.char_id:
                raise ProtocolError("INVALID_INPUT", "request already sent")
            await accept(p, other)
            return
        if await db.run(repo.friend_count, p.char_id) >= MAX_FRIENDS or await db.run(repo.friend_count, other["id"]) >= MAX_FRIENDS:
            raise ProtocolError("FRIEND_LIST_FULL", "friend list is full")
        await db.run(repo.friend_add, p.char_id, other["id"])
        online = _online(realm)
        _event(realm, p, _entry({"char_id": other["id"], **{k: other[k] for k in ("name", "class", "level")},
                                 "status": "pending_out"}, online))
        _event(realm, online.get(other["id"]), info(p, "pending_in", online))

    async def friend_accept(session: Session, env: Envelope) -> None:
        p = me(session)
        other = await db.run(repo.get_character, char_id(env))
        if other is None:
            raise ProtocolError("PLAYER_NOT_FOUND", "no such character")
        await accept(p, other)

    async def friend_remove(session: Session, env: Envelope) -> None:
        p = me(session)
        other = char_id(env)
        if not await db.run(repo.friend_remove, p.char_id, other):
            raise ProtocolError("PLAYER_NOT_FOUND", "not in your friend list")
        _event(realm, p, {"char_id": other, "status": "removed"})
        _event(realm, _online(realm).get(other), {"char_id": p.char_id, "status": "removed"})

    dispatcher.register("friend_add", friend_add)
    dispatcher.register("friend_accept", friend_accept)
    dispatcher.register("friend_remove", friend_remove)
