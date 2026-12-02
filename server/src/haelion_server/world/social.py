import math
import unicodedata
from typing import Any

from ..wire import Shared
from .entities import Player

CHANNELS = ("say", "party", "global", "whisper")
_STRIP = {"Cc", "Cf", "Cs", "Zl", "Zp"}


class SocialError(Exception):
    def __init__(self, code: str, msg: str) -> None:
        super().__init__(msg)
        self.code, self.msg = code, msg


def clean(text: Any, max_len: int) -> str:
    if not isinstance(text, str):
        raise SocialError("INVALID_INPUT", "text must be a string")
    text = "".join(c for c in text if unicodedata.category(c) not in _STRIP).strip()
    if not 1 <= len(text) <= max_len:
        raise SocialError("INVALID_INPUT", f"text must be 1-{max_len} characters")
    return text


def system(p: Player, text: str) -> None:
    p.session.send_nowait("chat", {"ch": "system", "text": text})


def find_online(realm: Any, name: Any) -> Player | None:
    if not isinstance(name, str):
        return None
    low = name.strip().lower()
    return next((p for p in realm.all_players() if p.name.lower() == low), None)


def _rate_limit(realm: Any, p: Player, cfg: Any) -> None:
    now, window = realm.clock(), cfg["rate_window_s"]
    q = p.chat_times
    while q and now - q[0] >= window:
        q.popleft()
    if len(q) >= cfg["rate_count"]:
        raise SocialError("RATE_LIMITED", "you are sending messages too fast")
    q.append(now)


def mute_remaining(realm: Any, account_id: Any) -> float:
    until = realm.mutes.get(account_id)
    if until is None:
        return 0.0
    left = until - realm.utc()
    if left <= 0:
        del realm.mutes[account_id]
        return 0.0
    return left


def chat(realm: Any, p: Player, ch: Any, text: Any, to: Any = None) -> None:
    if mute_remaining(realm, getattr(p.session, "account_id", None)):
        raise SocialError("MUTED", "you are muted")
    cfg = realm.data.balance["chat"]
    if ch not in CHANNELS:
        raise SocialError("INVALID_INPUT", "unknown channel")
    text = clean(text, cfg["max_len"])
    target = None
    if ch == "whisper":
        target = find_online(realm, to)
        if target is None:
            raise SocialError("PLAYER_OFFLINE", "no such player online")
        if target is p:
            raise SocialError("INVALID_INPUT", "cannot whisper yourself")
    elif ch == "party":
        party = realm.parties.of(p)
        if party is None:
            raise SocialError("NOT_IN_PARTY", "you are not in a party")
    _rate_limit(realm, p, cfg)
    msg = Shared(ch=ch, **{"from": p.name}, from_id=p.char_id, text=text)  # one message, encoded once for all recipients
    if ch == "say":
        r = cfg["say_range_m"]
        recipients = [q for q in realm.of(p).players.values() if math.hypot(q.x - p.x, q.z - p.z) <= r]
    elif ch == "global":
        recipients = realm.all_players()
    elif ch == "party":
        recipients = realm.parties.online(party)
    else:
        recipients = [target]
        p.session.send_nowait("chat", {**msg, "to": target.name})
    for q in recipients:
        q.session.send_nowait("chat", msg)
