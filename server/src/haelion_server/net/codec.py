import json
from dataclasses import dataclass
from typing import Any, Protocol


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
        t = obj.get("t")
        if not isinstance(t, str) or not t:
            raise CodecError("missing message type")
        d = obj.get("d", {})
        if not isinstance(d, dict):
            raise CodecError("d must be an object")
        return Envelope(t, d, obj.get("rid"))

    def encode(self, t: str, d: dict[str, Any], rid: Any = None) -> str:
        msg: dict[str, Any] = {"t": t}
        if rid is not None:
            msg["rid"] = rid
        msg["d"] = d
        return json.dumps(msg, separators=(",", ":"))
