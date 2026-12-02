"""Local admin channel: a second WebSocket endpoint inside the server process, bound to loopback only and gated by the
shared secret HAELION_ADMIN_TOKEN (disabled when unset). One request per connection:
`{"token": ..., "cmd": ..., "args": {...}}` -> `{"ok": true, "data": ...}` or `{"ok": false, "error": "..."}`.
Every command, accepted or refused, is logged with event `admin_*`; the token is never logged."""
import asyncio
import hmac
import json
import logging
import math
import time
from collections.abc import Awaitable, Callable
from typing import Any

from websockets.asyncio.server import Server, ServerConnection, serve
from websockets.exceptions import ConnectionClosed

from ..config import Config
from ..db import Database
from ..db import repository as repo
from ..world import social
from ..world.realm import Realm

log = logging.getLogger(__name__)

LOOPBACK = ("127.0.0.1", "::1", "localhost")
KICK_CLOSE_CODE = 4001
MAX_ANNOUNCE_LEN = 300
MAX_HOURS = 24 * 365 * 10
MAX_MUTE_MINUTES = 60 * 24 * 365


class AdminCmdError(Exception):
    pass


def _name(args: dict[str, Any], key: str) -> str:
    v = args.get(key)
    if not isinstance(v, str) or not 1 <= len(v) <= 64:
        raise AdminCmdError(f"{key} must be a string of 1-64 characters")
    return v.strip()


def _amount(args: dict[str, Any], key: str, hi: float, required: bool) -> float | None:
    v = args.get(key)
    if v is None and not required:
        return None
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or not 0 < v <= hi:
        raise AdminCmdError(f"{key} must be a number in (0, {hi:g}]")
    return float(v)


def build_commands(db: Database, realm: Realm) -> dict[str, Callable[[dict[str, Any]], Awaitable[Any]]]:
    async def account_of(target: str) -> dict[str, Any]:
        acct = await db.run(repo.find_account, target)
        if acct is None:
            raise AdminCmdError(f"no account or character named {target!r}")
        return acct

    def online_of_account(account_id: int) -> list[Any]:
        return [p for p in realm.all_players() if p.session.account_id == account_id]

    async def kick_players(players: list[Any], text: str) -> int:
        for p in players:
            social.system(p, text)
            try:
                await p.session.ws.close(KICK_CLOSE_CODE, "kicked by admin")
            except ConnectionClosed:
                pass
        return len(players)

    async def who(args: dict[str, Any]) -> Any:
        return sorted(({"name": p.name, "account": p.session.account_id, "level": p.level, "region": p.region,
                        "ip": p.session.ip} for p in realm.all_players()), key=lambda r: r["name"].lower())

    async def kick(args: dict[str, Any]) -> Any:
        player = social.find_online(realm, _name(args, "name"))
        if player is None:
            raise AdminCmdError("no such player online")
        await kick_players([player], "You were kicked by an administrator.")
        return {"kicked": player.name}

    async def ban(args: dict[str, Any]) -> Any:
        acct = await account_of(_name(args, "target"))
        hours = _amount(args, "hours", MAX_HOURS, required=False)
        until = None if hours is None else int(time.time() + hours * 3600)
        reason = args.get("reason", "")
        if not isinstance(reason, str) or len(reason) > 200:
            raise AdminCmdError("reason must be a string of at most 200 characters")
        await db.run(repo.ban_account, acct["id"], until, reason)
        kicked = await kick_players(online_of_account(acct["id"]), "Your account has been banned.")
        return {"account": acct["id"], "username": acct["username"], "until": until, "kicked": kicked}

    async def unban(args: dict[str, Any]) -> Any:
        acct = await account_of(_name(args, "target"))
        return {"account": acct["id"], "unbanned": await db.run(repo.unban_account, acct["id"])}

    async def mute(args: dict[str, Any]) -> Any:
        acct = await account_of(_name(args, "name"))
        minutes = _amount(args, "minutes", MAX_MUTE_MINUTES, required=True)
        realm.mutes[acct["id"]] = realm.utc() + minutes * 60
        for p in online_of_account(acct["id"]):
            social.system(p, f"You have been muted for {minutes:g} minutes.")
        return {"account": acct["id"], "minutes": minutes}

    async def unmute(args: dict[str, Any]) -> Any:
        acct = await account_of(_name(args, "name"))
        return {"account": acct["id"], "unmuted": realm.mutes.pop(acct["id"], None) is not None}

    async def announce(args: dict[str, Any]) -> Any:
        try:
            text = social.clean(args.get("text"), MAX_ANNOUNCE_LEN)
        except social.SocialError as e:
            raise AdminCmdError(e.msg) from None
        players = realm.all_players()
        for p in players:
            social.system(p, text)
        return {"recipients": len(players)}

    return {"who": who, "kick": kick, "ban": ban, "unban": unban, "mute": mute, "unmute": unmute, "announce": announce}


async def start_admin_server(config: Config, db: Database, realm: Realm) -> Server | None:
    if not config.admin_token:
        log.info("admin channel disabled (HAELION_ADMIN_TOKEN not set)")
        return None
    if config.admin_host not in LOOPBACK:
        raise ValueError("the admin channel may only bind to a loopback address")
    commands = build_commands(db, realm)
    token = config.admin_token.encode()

    async def reply(ws: ServerConnection, ok: bool, **body: Any) -> None:
        await ws.send(json.dumps({"ok": ok, **body}, default=str))

    async def on_connection(ws: ServerConnection) -> None:
        ip = (ws.remote_address or ("?",))[0]
        try:
            req = json.loads(await asyncio.wait_for(ws.recv(), 5))
            supplied = req.get("token") if isinstance(req, dict) else None
            if not isinstance(supplied, str) or not hmac.compare_digest(supplied.encode(), token):
                log.warning("admin auth failed", extra={"event": "admin_auth_failed", "ip": ip})
                await reply(ws, False, error="bad token")
                return
            cmd, args = req.get("cmd"), req.get("args", {})
            if not isinstance(cmd, str) or cmd not in commands or not isinstance(args, dict):
                await reply(ws, False, error="unknown command or bad arguments")
                return
            try:
                data = await commands[cmd](args)
            except AdminCmdError as e:
                log.info("admin command refused", extra={"event": f"admin_{cmd}", "ok": False, "error": str(e), "params": _loggable(args)})
                await reply(ws, False, error=str(e))
                return
            log.info("admin command", extra={"event": f"admin_{cmd}", "ok": True, "params": _loggable(args)})
            await reply(ws, True, data=data)
        except (asyncio.TimeoutError, ValueError, ConnectionClosed):
            pass
        except Exception:
            log.exception("admin command failed")
            try:
                await reply(ws, False, error="internal error")
            except ConnectionClosed:
                pass

    return await serve(on_connection, config.admin_host, config.admin_port, max_size=4096)


def _loggable(args: dict[str, Any]) -> dict[str, Any]:
    return {k: (v[:100] if isinstance(v, str) else v) for k, v in args.items()}
