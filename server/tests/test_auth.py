import pytest

from conftest import rpc
from haelion_server.net.auth import LoginRateLimiter

CREDS = {"user": "Alice_1", "pass": "correct horse"}


def code(msg):
    assert msg["t"] == "error", msg
    return msg["d"]["code"]


async def test_register_then_login_happy_path(url):
    from websockets.asyncio.client import connect

    async with connect(url) as ws:
        r = await rpc(ws, "register", CREDS, rid=5)
        assert r["t"] == "login_ok" and r["rid"] == 5
        assert isinstance(r["d"]["account_id"], int) and len(r["d"]["token"]) >= 32
    async with connect(url) as ws:
        r = await rpc(ws, "login", {"user": "alice_1", "pass": CREDS["pass"]})
        assert r["t"] == "login_ok"
        assert (await rpc(ws, "char_list"))["d"] == {"chars": []}
        c = await rpc(ws, "char_create", {"name": "Hero", "class": "ranger"})
        assert c["t"] == "char_create_ok" and c["d"]["char"]["level"] == 1
        lst = await rpc(ws, "char_list")
        assert lst["t"] == "char_list_ok"
        assert lst["d"]["chars"] == [{"id": c["d"]["char"]["id"], "name": "Hero", "class": "ranger", "level": 1}]


@pytest.mark.parametrize("t", ["char_list", "char_create"])
async def test_not_authenticated(ws, t):
    assert code(await rpc(ws, t, {"name": "Hero", "class": "ranger"})) == "NOT_AUTHENTICATED"


@pytest.mark.parametrize("d", [
    {"user": "ab", "pass": "correct horse"},
    {"user": "bad name", "pass": "correct horse"},
    {"user": "x" * 21, "pass": "correct horse"},
    {"user": "okname", "pass": "short"},
    {"user": "okname", "pass": "p" * 129},
    {"user": "okname"},
    {"user": 5, "pass": "correct horse"},
])
async def test_register_invalid_input(ws, d):
    assert code(await rpc(ws, "register", d)) == "INVALID_INPUT"


async def test_register_name_taken_case_insensitive(ws):
    await rpc(ws, "register", CREDS)
    assert code(await rpc(ws, "register", {"user": "ALICE_1", "pass": "another pass"})) == "NAME_TAKEN"


async def test_bad_credentials(ws):
    await rpc(ws, "register", CREDS)
    assert code(await rpc(ws, "login", {"user": "Alice_1", "pass": "wrong pass!"})) == "BAD_CREDENTIALS"
    assert code(await rpc(ws, "login", {"user": "nobody", "pass": "whatever1"})) == "BAD_CREDENTIALS"


async def test_login_rate_limited(ws):
    await rpc(ws, "register", CREDS)
    for _ in range(5):
        assert code(await rpc(ws, "login", {"user": "Alice_1", "pass": "wrong pass!"})) == "BAD_CREDENTIALS"
    assert code(await rpc(ws, "login", {"user": "ALICE_1", "pass": CREDS["pass"]})) == "RATE_LIMITED"


def test_rate_limiter_window_expires():
    now = [0.0]
    lim = LoginRateLimiter(clock=lambda: now[0])
    for _ in range(5):
        lim.fail("u")
    assert lim.blocked("U")
    now[0] = 61.0
    assert not lim.blocked("u")


async def test_char_create_validation_and_limits(ws):
    await rpc(ws, "register", CREDS)
    for d in ({"name": "ab", "class": "warrior"}, {"name": "1abc", "class": "warrior"},
              {"name": "a" * 17, "class": "warrior"}, {"name": "Good", "class": "mage"},
              {"name": "Good"}, {"name": "Ab_c", "class": "cleric"}):
        assert code(await rpc(ws, "char_create", d)) == "INVALID_INPUT"
    for i in range(4):
        assert (await rpc(ws, "char_create", {"name": f"Hero{i}", "class": "warrior"}))["t"] == "char_create_ok"
    assert code(await rpc(ws, "char_create", {"name": "Hero9", "class": "warrior"})) == "CHAR_LIMIT"
    assert code(await rpc(ws, "char_create", {"name": "hero0", "class": "warrior"})) == "CHAR_LIMIT"


async def test_char_name_taken_across_accounts(url):
    from websockets.asyncio.client import connect

    async with connect(url) as a, connect(url) as b:
        await rpc(a, "register", CREDS)
        await rpc(b, "register", {"user": "Bob", "pass": "bobs password"})
        assert (await rpc(a, "char_create", {"name": "Hero", "class": "cleric"}))["t"] == "char_create_ok"
        assert code(await rpc(b, "char_create", {"name": "HERO", "class": "cleric"})) == "NAME_TAKEN"
