import asyncio
import logging
import re
import secrets
import time
from collections import defaultdict, deque
from collections.abc import Callable
from typing import Any

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from ..db import Database
from ..db import repository as repo
from ..world.inventory import starter_kit
from ..logging_setup import ctx
from . import errors
from .codec import Envelope
from .dispatcher import Dispatcher, ProtocolError
from .session import Session

log = logging.getLogger(__name__)

CLASSES = ("warrior", "ranger", "cleric")
MAX_CHARS_PER_ACCOUNT = 4
MAX_FAILED_LOGINS = 5
LOGIN_WINDOW_S = 60.0
MAX_CONCURRENT_HASHES = 4  # argon2 default is 64 MiB per hash: bounds peak memory and CPU of a login/register flood

_USERNAME = re.compile(r"[A-Za-z0-9_]{3,20}")
_CHAR_NAME = re.compile(r"[A-Za-z][A-Za-z0-9]{2,15}")


class LoginRateLimiter:
    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._failures: defaultdict[str, deque[float]] = defaultdict(deque)

    def _recent(self, key: str) -> deque[float]:
        q = self._failures[key]
        cutoff = self._clock() - LOGIN_WINDOW_S
        while q and q[0] <= cutoff:
            q.popleft()
        if not q:
            del self._failures[key]
        return q

    def blocked(self, username: str) -> bool:
        return len(self._recent(username.lower())) >= MAX_FAILED_LOGINS

    def fail(self, username: str) -> None:
        self._failures[username.lower()].append(self._clock())

    def reset(self, username: str) -> None:
        self._failures.pop(username.lower(), None)


def _text(d: dict[str, Any], key: str) -> str:
    v = d.get(key)
    if not isinstance(v, str):
        raise ProtocolError("INVALID_INPUT", f"{key} must be a string")
    return v


def _char_view(c: dict[str, Any]) -> dict[str, Any]:
    return {"id": c["id"], "name": c["name"], "class": c["class"], "level": c["level"]}


def register_auth_handlers(dispatcher: Dispatcher, db: Database, limiter: LoginRateLimiter | None = None,
                           data: Any = None) -> None:
    hasher = PasswordHasher()
    limiter = limiter or LoginRateLimiter()
    dummy_hash = hasher.hash("dummy-password")
    hash_slots = asyncio.Semaphore(MAX_CONCURRENT_HASHES)

    async def run_hash(fn: Callable[..., Any], *args: Any) -> Any:
        async with hash_slots:
            return await asyncio.to_thread(fn, *args)

    async def login_ok(session: Session, account_id: int, rid: Any) -> None:
        session.account_id = account_id
        session.token = secrets.token_urlsafe(32)
        log.info("login ok", extra={"event": "login_ok", **ctx(session)})
        await session.send("login_ok", {"account_id": account_id, "token": session.token}, rid)

    def require_auth(session: Session) -> int:
        if session.account_id is None:
            raise ProtocolError("NOT_AUTHENTICATED", "login required")
        return session.account_id

    async def register(session: Session, env: Envelope) -> None:
        user, password = _text(env.d, "user"), _text(env.d, "pass")
        if not _USERNAME.fullmatch(user):
            raise ProtocolError("INVALID_INPUT", "user must be 3-20 chars of A-Z a-z 0-9 _")
        if not 8 <= len(password) <= 128:
            raise ProtocolError("INVALID_INPUT", "pass must be 8-128 chars")
        pass_hash = await run_hash(hasher.hash, password)
        try:
            account_id = await db.run(repo.create_account, user, pass_hash)
        except repo.NameTaken:
            raise ProtocolError("NAME_TAKEN", "username already taken") from None
        await login_ok(session, account_id, env.rid)

    async def login(session: Session, env: Envelope) -> None:
        user, password = _text(env.d, "user"), _text(env.d, "pass")
        async with hash_slots:
            # Checked while holding a slot: guesses queued behind earlier failures see those failures.
            if limiter.blocked(user):
                raise ProtocolError("RATE_LIMITED", "too many failed attempts, try again later")
            limiter.fail(user)  # provisional: attempts in flight count against the limit; success resets it
            account = await db.run(repo.get_account_by_username, user)
            ok = False
            if len(password) <= 128:
                try:
                    ok = await asyncio.to_thread(hasher.verify, account["pass_hash"] if account else dummy_hash, password)
                except (VerificationError, InvalidHashError):
                    ok = False
            if not (ok and account):
                log.info("login failed", extra={"event": "login_failed", **ctx(session)})
                raise ProtocolError("BAD_CREDENTIALS", "wrong username or password")
        limiter.reset(user)
        if (ban := await db.run(repo.active_ban, account["id"])) is not None:
            log.info("login refused: banned", extra={"event": "login_banned", "account": account["id"], "ip": session.ip})
            until = ban["until"]
            raise ProtocolError(errors.BANNED, "this account is banned" + ("" if until is None else f" until {until} (unix time)"))
        await login_ok(session, account["id"], env.rid)

    async def char_list(session: Session, env: Envelope) -> None:
        chars = await db.run(repo.list_characters, require_auth(session))
        await session.send("char_list_ok", {"chars": [_char_view(c) for c in chars]}, env.rid)

    async def char_create(session: Session, env: Envelope) -> None:
        account_id = require_auth(session)
        name, char_class = _text(env.d, "name"), _text(env.d, "class")
        if not _CHAR_NAME.fullmatch(name):
            raise ProtocolError("INVALID_INPUT", "name must be 3-16 chars, letter first, then A-Z a-z 0-9")
        if char_class not in CLASSES:
            raise ProtocolError("INVALID_INPUT", "unknown class")
        try:
            char = await db.run(repo.create_character, account_id, name, char_class, MAX_CHARS_PER_ACCOUNT)
        except repo.NameTaken:
            raise ProtocolError("NAME_TAKEN", "character name already taken") from None
        except repo.CharLimit:
            raise ProtocolError("CHAR_LIMIT", f"max {MAX_CHARS_PER_ACCOUNT} characters per account") from None
        if data is not None:
            kit = starter_kit(data, char_class)
            await db.run(repo.insert_items, char["id"], [(it.to_row(), idx, slot) for it, idx, slot in kit])
        await session.send("char_create_ok", {"char": _char_view(char)}, env.rid)

    dispatcher.register("register", register)
    dispatcher.register("login", login)
    dispatcher.register("char_list", char_list)
    dispatcher.register("char_create", char_create)
