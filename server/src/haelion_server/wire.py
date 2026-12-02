"""JSON text building shared by the world (which marks payloads) and the codec (which encodes them)."""
import json
from typing import Any

dumps = json.JSONEncoder(separators=(",", ":")).encode


class Shared(dict):
    """A payload that goes to several recipients and is never modified once built: its JSON is encoded only once."""

    __slots__ = ("_json",)

    def json(self) -> str:
        try:
            return self._json
        except AttributeError:
            self._json = dumps(self)
            return self._json


def _part(v: Any) -> str:
    return v.json() if type(v) is Shared else dumps(v)


def snap_json(d: dict[str, Any]) -> str:
    """`dumps(d)` for a snapshot, with the (mostly shared) entity entries encoded once per tick."""
    return '{"tick":%d,"ack":%d,"ents":[%s],"gone":%s}' % (
        d["tick"], d["ack"], ",".join([_part(e) for e in d["ents"]]), dumps(d["gone"]))


def ev_json(d: dict[str, Any]) -> str:
    """`dumps(d)` for an event batch, with the shared (area) events encoded once per tick."""
    return '{"tick":%d,"list":[%s]}' % (d["tick"], ",".join([_part(e) for e in d["list"]]))
