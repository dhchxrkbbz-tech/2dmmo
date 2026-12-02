import json
import re
from dataclasses import dataclass
from typing import Any, Protocol

from ..wire import Shared, dumps, ev_json, snap_json


class CodecError(Exception):
    pass


@dataclass(frozen=True)
class Envelope:
    t: str
    d: dict[str, Any]
    rid: Any = None


class Codec(Protocol):
    def decode(self, raw: str | bytes) -> Envelope: ...

    def encode(self, t: str, d: dict[str, Any], rid: Any = None) -> str | bytes: ...


_SURROGATE_ESCAPE = re.compile(r"\\u[dD][89a-fA-F][0-9a-fA-F]{2}")


def _has_lone_surrogate(v: Any) -> bool:
    """A lone surrogate (from a \\ud83d escape) cannot be encoded as UTF-8, so it would crash the DB layer."""
    if isinstance(v, str):
        try:
            v.encode("utf-8")
        except UnicodeEncodeError:
            return True
        return False
    if isinstance(v, dict):
        return any(_has_lone_surrogate(k) or _has_lone_surrogate(x) for k, x in v.items())
    if isinstance(v, list):
        return any(_has_lone_surrogate(x) for x in v)
    return False


class JsonCodec:
    def decode(self, raw: str | bytes) -> Envelope:
        if not isinstance(raw, str):
            raise CodecError("text frames only")
        try:
            obj = json.loads(raw)
        except (ValueError, RecursionError) as e:
            raise CodecError("invalid JSON") from e
        if not isinstance(obj, dict):
            raise CodecError("envelope must be an object")
        if _SURROGATE_ESCAPE.search(raw) and _has_lone_surrogate(obj):
            raise CodecError("invalid unicode")
        t = obj.get("t")
        if not isinstance(t, str) or not t:
            raise CodecError("missing message type")
        d = obj.get("d", {})
        if not isinstance(d, dict):
            raise CodecError("d must be an object")
        return Envelope(t, d, obj.get("rid"))

    def encode(self, t: str, d: dict[str, Any], rid: Any = None) -> str:
        if type(d) is Shared:
            body = d.json()
        elif t == "snap" and len(d) == 4:
            body = snap_json(d)
        elif t == "ev" and len(d) == 2:
            body = ev_json(d)
        else:
            body = dumps(d)
        return '{"t":%s%s,"d":%s}' % (dumps(t), "" if rid is None else ',"rid":' + dumps(rid), body)
