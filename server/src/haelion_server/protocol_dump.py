"""Machine-readable protocol inventory for the docs owner: `python -m haelion_server.protocol_dump [out.json]`.

Everything is derived from the code, so it cannot drift: C->S types and their payload fields come from the dispatcher
registry and the handler sources, S->C types and event kinds from the send/emit call sites, error codes from `net.errors`.
"""
import ast
import dataclasses
import inspect
import json
import sys
import textwrap
from pathlib import Path
from typing import Any

from .config import Config
from .data import ATTRS, load_game_data
from .net import errors
from .net.handlers import PROTO_VERSION
from .net.server import build_dispatcher
from .world.realm import Realm

PKG = Path(__file__).resolve().parent
SEND_NAMES = {"send", "send_nowait", "_send"}
EXTRA_FIELDS = {"alloc_points": list(ATTRS), "hello": ["client"]}
INTERNAL_DEV = "dev_"


def _is_payload(node: ast.AST) -> bool:
    return (isinstance(node, ast.Name) and node.id == "d") or (isinstance(node, ast.Attribute) and node.attr == "d")


def _strs(tree: ast.AST) -> set[str]:
    out: set[str] = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Call):
            if isinstance(n.func, ast.Attribute) and n.func.attr in ("get", "pop") and _is_payload(n.func.value) and n.args:
                a = n.args[0]
                if isinstance(a, ast.Constant) and isinstance(a.value, str):
                    out.add(a.value)
            elif any(_is_payload(a) for a in n.args):
                out |= {a.value for a in n.args if isinstance(a, ast.Constant) and isinstance(a.value, str)}
        elif isinstance(n, ast.Subscript) and _is_payload(n.value) and isinstance(n.slice, ast.Constant):
            if isinstance(n.slice.value, str):
                out.add(n.slice.value)
    return out


def handler_fields(handler: Any) -> list[str]:
    """Payload keys a registered handler reads: from its own source, the callables it closes over, and key tuples."""
    found: set[str] = set()
    callables = [handler]
    for cell in handler.__closure__ or ():
        try:
            v = cell.cell_contents
        except ValueError:
            continue
        if inspect.isfunction(v) and v.__name__ == "<lambda>":
            callables.append(v)
        elif isinstance(v, tuple) and v and all(isinstance(k, str) for k in v):
            found.update(v)
    for fn in callables:
        try:
            src = textwrap.dedent(inspect.getsource(fn))
            tree = ast.parse(src)
        except (OSError, TypeError, SyntaxError, IndentationError):
            continue
        found |= _strs(tree)
    return sorted(found)


def client_to_server(dispatcher_handlers: dict[str, Any]) -> dict[str, dict[str, Any]]:
    out = {}
    for t, h in sorted(dispatcher_handlers.items()):
        fields = sorted(set(handler_fields(h)) | set(EXTRA_FIELDS.get(t, ())))
        out[t] = {"fields": fields, "dev_only": t.startswith(INTERNAL_DEV)}
    return out


def _scan_sources() -> tuple[set[str], set[str], set[str]]:
    server_types: set[str] = set()
    kinds: set[str] = set()
    codes: set[str] = set()
    for path in PKG.rglob("*.py"):
        if path.name in ("bot.py", "protocol_dump.py"):
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for n in ast.walk(tree):
            if isinstance(n, ast.Call):
                name = n.func.attr if isinstance(n.func, ast.Attribute) else getattr(n.func, "id", "")
                consts = [a.value for a in n.args[:2] if isinstance(a, ast.Constant) and isinstance(a.value, str)]
                if name in SEND_NAMES and consts:
                    server_types.add(consts[0])
                if name.endswith("Error") or name == "send_error":
                    if n.args and isinstance(n.args[0], ast.Constant) and isinstance(n.args[0].value, str):
                        code = n.args[0].value
                        if code.isupper():
                            codes.add(code)
            elif isinstance(n, ast.Dict):
                for k, v in zip(n.keys, n.values):
                    if isinstance(k, ast.Constant) and k.value == "k" and isinstance(v, ast.Constant) and isinstance(v.value, str):
                        kinds.add(v.value)
    return server_types, kinds, codes


def source_error_codes() -> set[str]:
    return _scan_sources()[2]


def build() -> dict[str, Any]:
    config = dataclasses.replace(Config.from_env(), dev_cheats=True)
    data_dir = Path(config.data_dir)
    if not data_dir.is_dir():
        data_dir = PKG.parents[2] / "shared" / "data"
    realm = Realm(load_game_data(data_dir))
    dispatcher = build_dispatcher(config, None, realm)  # type: ignore[arg-type]
    server_types, kinds, _ = _scan_sources()
    server_types -= {"error"}
    return {
        "proto": PROTO_VERSION,
        "envelope": {"c2s": {"t": "string", "d": "object", "rid": "any, optional, echoed in the reply"},
                     "s2c": {"t": "string", "d": "object", "rid": "echo of the request rid, when the frame answers one"}},
        "c2s": client_to_server(dispatcher.handlers()),
        "s2c": sorted(server_types | {"error"}),
        "event_kinds": sorted(kinds),
        "error_codes": sorted(errors.ALL),
        "rate_limits": realm.data.balance.get("net", {}).get("rate_limits", {}),
    }


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    text = json.dumps(build(), indent=2, sort_keys=True, default=dict) + "\n"
    if argv:
        Path(argv[0]).write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
