"""Six real clients against one server: chat, trade, party -> group dungeon -> leave, arena 1v1 to its end."""
import asyncio
import json

from websockets.asyncio.client import connect

from conftest import join

CLASSES = ("warrior", "ranger", "cleric")


class Client:
    def __init__(self, ws) -> None:
        self.ws, self.log, self.cursor = ws, [], 0
        self.fresh = asyncio.Event()
        self.reader = asyncio.create_task(self._read())

    async def _read(self) -> None:
        async for raw in self.ws:
            msg = json.loads(raw)
            if msg["t"] != "snap":
                self.log.append(msg)
                self.fresh.set()

    async def send(self, t: str, d: dict | None = None) -> None:
        await self.ws.send(json.dumps({"t": t, "d": d or {}}))

    async def wait(self, pred, timeout: float = 8.0) -> dict:
        async def scan():
            while True:
                for i in range(self.cursor, len(self.log)):
                    if pred(self.log[i]):
                        self.cursor = i + 1
                        return self.log[i]
                self.cursor = len(self.log)
                self.fresh.clear()
                await self.fresh.wait()
        return await asyncio.wait_for(scan(), timeout)

    async def event(self, kind: str, **match):
        def pred(m):
            return m["t"] == "ev" and any(e["k"] == kind and all(e.get(k) == v for k, v in match.items())
                                          for e in m["d"]["list"])
        return await self.wait(pred)

    async def ev_of(self, kind: str, **match) -> dict:
        m = await self.event(kind, **match)
        return next(e for e in m["d"]["list"] if e["k"] == kind and all(e.get(k) == v for k, v in match.items()))

    def errors(self) -> list[str]:
        return [m["d"]["code"] for m in self.log if m["t"] == "error"]


async def test_six_bots_party_dungeon_chat_trade_arena(cheat_url):
    clients: dict[str, Client] = {}
    sockets, char_ids = [], {}
    for i, name in enumerate(("Ann", "Bob", "Cid", "Dee", "Eve", "Fay")):
        ws = await connect(cheat_url)
        sockets.append(ws)
        entered = await join(ws, f"integ{name}", f"Integ{name}", CLASSES[i % 3])
        char_ids[name] = entered["d"]["self"]["id"]
        clients[name] = Client(ws)
    a, b, c, d, e, f = clients.values()
    try:
        for cl in clients.values():
            await cl.send("dev_set_level", {"level": 15, "gold": 100})
            await cl.event("stats")

        await a.send("chat", {"ch": "say", "text": "hello nearby"})
        heard = await b.wait(lambda m: m["t"] == "chat" and m["d"]["ch"] == "say")
        assert heard["d"]["from"] == "IntegAnn"
        await f.send("chat", {"ch": "whisper", "to": "IntegAnn", "text": "psst"})
        assert (await a.wait(lambda m: m["t"] == "chat" and m["d"]["ch"] == "whisper"))["d"]["text"] == "psst"

        await d.send("friend_add", {"name": "IntegEve"})
        req = await e.ev_of("friend", status="pending_in")
        await e.send("friend_accept", {"char_id": req["char_id"]})
        await d.event("friend", status="accepted")

        await d.send("trade_request", {"char_id": char_ids["Eve"]})
        asked = await e.wait(lambda m: m["t"] == "trade_request")
        await e.send("trade_accept", {"from_id": asked["d"]["from_id"]})
        await d.wait(lambda m: m["t"] == "trade" and m["d"]["id"] is not None)
        await d.send("trade_offer", {"items": [], "gold": 30})
        await e.send("trade_offer", {"items": [], "gold": 5})
        await asyncio.sleep(0.2)
        for cl in (d, e):
            await cl.send("trade_lock")
        await asyncio.sleep(0.2)
        for cl in (d, e):
            await cl.send("trade_confirm")
        for cl in (d, e):
            end = await cl.wait(lambda m: m["t"] == "trade" and m["d"]["id"] is None)
            assert end["d"]["reason"] == "completed"

        await a.send("party_invite", {"name": "IntegBob"})
        await a.send("party_invite", {"name": "IntegCid"})
        for cl in (b, c):
            inv = await cl.wait(lambda m: m["t"] == "party_invite")
            await cl.send("party_accept", {"party": inv["d"]["party"]})
        for cl in (a, b, c):
            await cl.wait(lambda m: m["t"] == "party" and m["d"]["id"] and len(m["d"]["members"]) == 3)
        for cl in (a, b, c):
            await cl.send("dev_warp", {"id": "sunken_bastion"})
            await cl.wait(lambda m: m["t"] == "region_change")
        for cl in (a, b, c):
            await cl.send("dungeon_enter", {"id": "sunken_bastion"})
        instances = set()
        for cl in (a, b, c):
            rc = await cl.wait(lambda m: m["t"] == "region_change" and m["d"].get("instance"))
            instances.add(rc["d"]["instance"])
            assert rc["d"]["region"] == "sunken_bastion"
        assert len(instances) == 1
        for cl in (a, b, c):
            await cl.send("dungeon_leave")
            out = await cl.wait(lambda m: m["t"] == "region_change" and not m["d"].get("instance"))
            assert out["d"]["region"] == "greenvale"

        await d.send("arena_queue", {"mode": "1v1"})
        await e.send("arena_queue", {"mode": "1v1"})
        for cl in (d, e):
            found = await cl.wait(lambda m: m["t"] == "arena_found")
            await cl.send("arena_accept", {"match": found["d"]["match"]})
        for cl in (d, e):
            rc = await cl.wait(lambda m: m["t"] == "region_change" and m["d"].get("arena"))
            assert rc["d"]["arena"]["mode"] == "1v1"
        await d.event("arena", state="fight")
        await e.ws.close()
        won = await d.ev_of("arena", state="ended")
        assert won["winner"] is not None and won["rating"]["new"] > won["rating"]["old"]
    finally:
        for cl in clients.values():
            cl.reader.cancel()
        for ws in sockets:
            await ws.close()

    for n, cl in clients.items():
        assert cl.errors() == [], (n, cl.errors())

