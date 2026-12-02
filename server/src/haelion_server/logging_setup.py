"""Logging setup. HAELION_LOG_FORMAT=json emits one JSON object per line; event fields (event, account, char, ip, ...)
are passed as `extra=` and appear as keys (json) or `key=value` suffixes (text). Never pass passwords or tokens."""
import json
import logging
import time
from typing import Any

_STD = set(vars(logging.LogRecord("", 0, "", 0, "", (), None))) | {"message", "asctime", "taskName"}


def _extras(record: logging.LogRecord) -> dict[str, Any]:
    return {k: v for k, v in record.__dict__.items() if k not in _STD}


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        out: dict[str, Any] = {
            "ts": time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(record.created)) + f".{int(record.msecs):03d}Z",
            "level": record.levelname, "logger": record.name, "msg": record.getMessage(), **_extras(record)}
        if record.exc_info:
            out["exc"] = self.formatException(record.exc_info)
        return json.dumps(out, default=str, ensure_ascii=False)


class TextFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        line = super().format(record)
        extra = " ".join(f"{k}={v}" for k, v in _extras(record).items())
        return f"{line} [{extra}]" if extra else line


def setup_logging(fmt: str = "text", level: int = logging.INFO) -> None:
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter() if fmt == "json" else TextFormatter("%(asctime)s %(levelname)s %(message)s"))
    logging.basicConfig(level=level, handlers=[handler], force=True)
    logging.getLogger("websockets").setLevel(max(level, logging.WARNING))  # our own events cover connects/disconnects


def ctx(session: Any) -> dict[str, Any]:
    """Per-event context of a connection: account id, character name and peer IP (None fields are omitted)."""
    player = getattr(session, "player", None)
    fields = {"account": getattr(session, "account_id", None), "char": getattr(player, "name", None) or None,
              "ip": getattr(session, "ip", None)}
    return {k: v for k, v in fields.items() if v is not None}
