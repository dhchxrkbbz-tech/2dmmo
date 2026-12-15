"""MVP acceptance loop (docs/MVP_ACCEPTANCE.md): real WebSocket clients play the whole server-side MVP end to end.

Dev cheats (HAELION_DEV_CHEATS) only shortcut what is not under test: levels, gold, teleports and spawn packs.
Every action itself (fights, loot, quests, crafting, trade, ...) goes through the normal protocol. A client fails the
test on any error frame it did not explicitly expect.
"""
import asyncio
import json
import math
import time

import pytest
from websockets.asyncio.client import connect
from websockets.exceptions import ConnectionClosed

from conftest import DATA, WILD

pytestmark = pytest.mark.acceptance
PW = "password123"


class Client:
    def __init__(self, ws, name: str) -> None:
        self.ws, self.name, self.log, self.rid, self.seq = ws, name, [], 0, 0
        self.you, self.pos, self.ents, self.bag, self.equip, self.proto_of = None, (0.0, 0.0), {}, {}, {}, {}
        self.reader = asyncio.create_task(self._read())

    async def _read(self) -> None:
        try:
            async for raw in self.ws:
                msg = json.loads(raw)
                if msg["t"] == "snap":
                    self._snap(msg["d"])
                    continue
                self._track(msg)
                self.log.append(msg)
        except ConnectionClosed:
            pass

    def _snap(self, d: dict) -> None:
        for e in d["ents"]:
            ent = self.ents.setdefault(e["id"], {})
            ent.update(e)
            if "proto" in e:
                self.proto_of[e["id"]] = e["proto"]
            if e["id"] == self.you and "pos" in e:
                self.pos = tuple(e["pos"])
        for gone in d["gone"]:
            self.ents.pop(gone, None)

    def _track(self, msg: dict) -> None:
        t, d = msg["t"], msg.get("d", {})
        if t in ("world_enter", "region_change"):
            self.you, self.pos, self.ents = d["you"], tuple(d["self"]["pos"]), {}
        elif t == "inventory":
            self.bag, self.equip = dict(enumerate(d["bag"])), dict(d["equip"])
        elif t == "ev":
            for e in d["list"]:
                if e["k"] == "inv":
                    self.bag.update({int(i): v for i, v in e["bag"].items()})
                    self.equip.update(e["equip"])

    async def send(self, t: str, d: dict | None = None, rid: int | None = None) -> None:
        msg = {"t": t, "d": d or {}}
        if rid is not None:
            msg["rid"] = rid
        await self.ws.send(json.dumps(msg))

    async def wait(self, pred, since: int = 0, timeout: float = 10.0) -> dict:
        async def scan():
            i = since
            while True:
                while i < len(self.log):
                    if pred(self.log[i]):
                        return self.log[i]
                    i += 1
                await asyncio.sleep(0.01)
        try:
            return await asyncio.wait_for(scan(), timeout)
        except asyncio.TimeoutError:
            tail = [m["t"] for m in self.log[-6:]]
            raise AssertionError(f"{self.name}: timed out waiting for a message; errors={self.errors()} tail={tail}") from None

    async def call(self, t: str, d: dict | None = None, want=None, err: str | None = None, timeout: float = 10.0) -> dict:
        """Send a request and wait for `want` (a message predicate); `err` = the error code this call must produce."""
        self.rid += 1
        rid, since = self.rid, len(self.log)
        await self.send(t, d, rid)
        want = want or (lambda m: m["t"] != "ev" and m.get("rid") == rid)
        msg = await self.wait(lambda m: (m["t"] == "error" and m.get("rid") == rid) or want(m), since, timeout)
        if msg["t"] == "error":
            msg["expected"] = err is not None
            assert msg["d"]["code"] == err, (self.name, t, msg["d"])
        else:
            assert err is None, (self.name, t, "expected error", err)
        return msg

    def mark(self) -> int:
        return len(self.log)

    async def event(self, kind: str, since: int = 0, timeout: float = 10.0, **match) -> dict:
        def pred(m):
            return m["t"] == "ev" and any(e["k"] == kind and all(e.get(k) == v for k, v in match.items())
                                          for e in m["d"]["list"])
        m = await self.wait(pred, since, timeout)
        return next(e for e in m["d"]["list"] if e["k"] == kind and all(e.get(k) == v for k, v in match.items()))

    def count(self, kind: str) -> int:
        return sum(e["k"] == kind for m in self.log if m["t"] == "ev" for e in m["d"]["list"])

    def errors(self) -> list[dict]:
        return [m["d"] for m in self.log if m["t"] == "error" and not m.get("expected")]

    async def until(self, cond, timeout: float = 10.0):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            if (v := cond()):
                return v
            await asyncio.sleep(0.02)
        raise AssertionError(f"{self.name}: condition not met in {timeout}s; errors={self.errors()}")

    # -- account and world -------------------------------------------------------------------------------------------

    async def register(self, user: str) -> dict:
        return await self.call("register", {"user": user, "pass": PW})

    async def create_and_enter(self, name: str, cls: str) -> dict:
        char = (await self.call("char_create", {"name": name, "class": cls}))["d"]["char"]
        return await self.enter(char["id"])

    async def enter(self, char_id: int) -> dict:
        since = self.mark()
        await self.send("enter_world", {"char_id": char_id})
        entered = await self.wait(lambda m: m["t"] in ("world_enter", "error"), since)
        assert entered["t"] == "world_enter", entered
        await self.wait(lambda m: m["t"] == "friends", since)
        return entered

    async def cheat_level(self, level: int, gold: int = 5000) -> None:
        since = self.mark()
        await self.send("dev_set_level", {"level": level, "gold": gold})
        await self.event("stats", since)

    async def goto(self, region: str, x: float, z: float) -> dict:
        since = self.mark()
        await self.send("dev_goto", {"region": region, "x": x, "z": z})
        return await self.wait(lambda m: m["t"] in ("region_change", "error"), since)

    async def warp(self, dungeon: str) -> None:
        since = self.mark()
        await self.send("dev_warp", {"id": dungeon})
        await self.wait(lambda m: m["t"] == "region_change", since)

    async def stand_by_npc(self, npc: str) -> int:
        """Teleport next to a city/greenvale NPC and return its entity id."""
        info = DATA.npcs[npc]
        await self.goto(info["region"], info["pos"][0], info["pos"][1] - 1.5)
        return await self.until(lambda: next((i for i, e in self.ents.items() if e.get("proto") == npc), None))

    # -- movement and combat -----------------------------------------------------------------------------------------

    async def step(self, move=(0.0, 0.0), act=None, foe=None) -> None:
        """One input; with `foe` (an entity dict) it is selected and the camera yaw faces it."""
        self.seq += 1
        yaw = math.atan2(move[0], move[1]) if any(move) else 0.0
        d = {"seq": self.seq, "move": list(move), "act": act}
        if foe is not None:
            yaw = math.atan2(foe["pos"][0] - self.pos[0], foe["pos"][1] - self.pos[1])
            d["select"] = foe["id"]
        await self.send("input", {**d, "yaw": yaw})
        await asyncio.sleep(0.05)

    async def walk_to(self, pos, reach: float = 1.5, timeout: float = 10.0) -> None:
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            dx, dz = pos[0] - self.pos[0], pos[1] - self.pos[1]
            dist = math.hypot(dx, dz)
            if dist <= reach:
                return await self.step()
            await self.step((dx / dist, dz / dist))
        raise AssertionError(f"{self.name}: could not reach {pos} from {self.pos}")

    async def fight(self, select, timeout: float = 40.0) -> None:
        """Melee `select()` (an entity dict or None = done) until it returns None."""
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            foe = select()
            if foe is None:
                return await self.step()
            dx, dz = foe["pos"][0] - self.pos[0], foe["pos"][1] - self.pos[1]
            dist = math.hypot(dx, dz)
            if dist > 1.8:
                await self.step((dx / dist, dz / dist), foe=foe)
            else:
                await self.step(foe=foe)
        raise AssertionError(f"{self.name}: fight did not finish; errors={self.errors()}")

    def mobs(self, proto: str, near: tuple[float, float], radius: float = 15.0) -> list[dict]:
        return [e for e in self.ents.values() if e.get("kind") == "mob" and e.get("proto") == proto
                and e.get("state") != "dead" and math.dist(e["pos"], near) <= radius]

    async def clear(self, proto: str, count: int, radius: float = 3.0) -> int:
        """Spawn `count` mobs next to the player and kill every `proto` mob around; returns the number of deaths seen."""
        anchor, before = self.pos, self.count("death")
        await self.call("dev_spawn", {"mob": proto, "count": count, "radius": radius}, lambda m: m["t"] == "dev_spawn")
        await self.until(lambda: len(self.mobs(proto, anchor)) >= count)
        await self.fight(lambda: min(self.mobs(proto, anchor), key=lambda e: math.dist(e["pos"], self.pos), default=None))
        return self.count("death") - before

    async def pickup_all(self) -> int:
        picked = 0
        for _ in range(60):
            loot = next((e for e in self.ents.values() if e.get("kind") == "loot"), None)
            if loot is None:
                break
            await self.walk_to(loot["pos"], 1.5)
            await self.call("pickup", {"id": loot["id"]}, lambda m: m["t"] == "ev" and any(e["k"] in ("inv", "gold") for e in m["d"]["list"]))
            await self.until(lambda: loot["id"] not in self.ents, 3)
            picked += 1
        return picked

    async def give(self, **loot) -> dict:
        """dev_loot + pickup; returns the new bag item (by base)."""
        await self.call("dev_loot", loot, lambda m: m["t"] == "dev_loot")
        loot_ent = await self.until(lambda: next((e for e in self.ents.values() if e.get("kind") == "loot"), None))
        await self.call("pickup", {"id": loot_ent["id"]}, lambda m: m["t"] == "ev" and any(e["k"] in ("inv", "gold") for e in m["d"]["list"]))
        await self.until(lambda: loot_ent["id"] not in self.ents, 3)
        return self.item(loot["base"])

    def item(self, base: str) -> dict | None:
        return next((i for i in self.bag.values() if i and i["base"] == base), None)

    async def close(self) -> None:
        self.reader.cancel()
        await self.ws.close()


PVP_AT = (1330.0, 300.0)  # inside the Ember Wastes pvp zone


class Clients:
    def __init__(self, url: str) -> None:
        self.url, self.clients = url, []

    async def new(self, name: str, user: str | None = None) -> Client:
        c = Client(await connect(self.url), name)
        self.clients.append(c)
        await c.call("hello", {"proto": 2})
        if user:
            await c.register(user)
        return c

    async def __aenter__(self) -> "Clients":
        return self

    async def __aexit__(self, *exc) -> None:
        for c in self.clients:
            await c.close()
        if exc[0] is None:
            for c in self.clients:
                assert c.errors() == [], (c.name, c.errors())


async def player(group: Clients, name: str, cls: str, level: int = 20) -> Client:
    c = await group.new(name, f"u{name}")
    await c.create_and_enter(name, cls)
    await c.cheat_level(level)
    return c


# ---------------------------------------------------------------------------------------------------------------------


async def test_account_and_three_characters(cheat_url):
    async with Clients(cheat_url) as g:
        c = await g.new("acct")
        hello = await c.call("hello", {"proto": 2}, lambda m: m["t"] == "hello_ok")
        assert hello["d"]["proto"] == 2 and hello["d"]["tick_rate"] == 20
        await c.call("char_list", err="NOT_AUTHENTICATED")
        await c.register("acctuser")
        await c.call("register", {"user": "acctuser", "pass": PW}, err="NAME_TAKEN")
        await c.call("login", {"user": "acctuser", "pass": "wrong-password"}, err="BAD_CREDENTIALS")
        ids = {}
        for name, cls in (("AccWar", "warrior"), ("AccRan", "ranger"), ("AccClr", "mage")):
            ids[cls] = (await c.call("char_create", {"name": name, "class": cls}))["d"]["char"]["id"]
        await c.call("char_create", {"name": "AccWar", "class": "ranger"}, err="NAME_TAKEN")
        chars = (await c.call("char_list"))["d"]["chars"]
        assert {x["class"] for x in chars} == {"warrior", "ranger", "mage"}
        for cls, base in (("ranger", "bow_t1"), ("mage", "wand_t1")):
            entered = await c.enter(ids[cls])
            assert entered["d"]["region"] == "forest_isle" and entered["d"]["self"]["class"] == cls
            await c.wait(lambda m: m["t"] == "quest_log")
            assert c.equip["weapon"]["base"] == base
            await c.ws.close()
            c = await g.new("acct")
            await c.call("login", {"user": "acctuser", "pass": PW})


async def test_solo_loop_city_greenvale_quest_craft_crypt_persistence(cheat_url):
    async with Clients(cheat_url) as g:
        c = await g.new("Solo", "usolo")
        char = (await c.call("char_create", {"name": "SoloHero", "class": "warrior"}))["d"]["char"]
        await c.enter(char["id"])
        assert c.equip["weapon"]["base"] == "sword_t1" and c.equip["offhand"]["base"] == "shield_t1"
        await c.cheat_level(12, 2000)

        # city: vendor dialog, buy, sell
        brenna = await c.stand_by_npc("merchant_brenna")
        dialog = (await c.call("npc_interact", {"id": brenna}, lambda m: m["t"] == "npc_dialog"))["d"]
        stock = dialog["stock"]
        shard = next(i for i, s in enumerate(stock) if s["base"] == "enhance_shard")
        await c.call("buy", {"npc": brenna, "index": shard, "qty": 2}, lambda m: m["t"] == "ev" and any(e["k"] == "gold" for e in m["d"]["list"]))
        assert c.item("enhance_shard")["qty"] == 2
        await c.call("buy", {"npc": brenna, "index": 999}, err="INVALID_INPUT")
        helmet = await c.give(base="helmet_t1_a")
        await c.call("sell", {"uid": helmet["uid"]}, lambda m: m["t"] == "ev" and any(e["k"] == "gold" for e in m["d"]["list"]))

        # solo crypt: enter, leave
        await c.warp("crypt_of_whispers")
        entered = await c.call("dungeon_enter", {"id": "crypt_of_whispers"}, lambda m: m["t"] == "region_change")
        assert entered["d"]["instance"].startswith("crypt_of_whispers#")
        left = await c.call("dungeon_leave", want=lambda m: m["t"] == "region_change")
        assert left["d"]["region"] == "haelion" and "instance" not in left["d"]

        # quest chain: talk quest, then a kill quest
        maren = await c.stand_by_npc("elder_maren")
        await c.call("npc_interact", {"id": maren}, lambda m: m["t"] == "npc_dialog")
        await c.call("quest_accept", {"quest": "main_road_warning"}, lambda m: m["t"] == "ev" and any(e["k"] == "quest" and e["status"] == "active" for e in m["d"]["list"]))
        tavian = await c.stand_by_npc("scout_tavian")
        since = c.mark()
        await c.call("npc_interact", {"id": tavian}, lambda m: m["t"] == "npc_dialog")
        await c.event("quest", since, id="main_road_warning", status="ready")
        await c.call("quest_turn_in", {"quest": "main_road_warning"}, lambda m: m["t"] == "ev" and any(e["k"] == "quest" and e["status"] == "completed" for e in m["d"]["list"]))
        await c.call("quest_accept", {"quest": "main_bones_in_the_grass"}, lambda m: m["t"] == "ev" and any(e["k"] == "quest" and e["status"] == "active" for e in m["d"]["list"]))
        await c.call("quest_accept", {"quest": "main_bones_in_the_grass"}, err="QUEST_UNAVAILABLE")

        # greenvale: kill the skeletons, pick up what drops, equip a better weapon
        await c.goto("haelion", *WILD)
        since = c.mark()
        assert await c.clear("skeleton_warrior", 5) >= 5
        await c.event("quest", since, id="main_bones_in_the_grass", status="ready")
        await c.pickup_all()
        sword = await c.give(base="sword_t2", rarity="rare")
        await c.call("equip", {"uid": sword["uid"]}, lambda m: m["t"] == "ev" and any(e["k"] == "stats" for e in m["d"]["list"]))
        assert c.equip["weapon"]["base"] == "sword_t2"
        await c.stand_by_npc("scout_tavian")
        await c.call("quest_turn_in", {"quest": "main_bones_in_the_grass"}, lambda m: m["t"] == "ev" and any(e["k"] == "quest" and e["status"] == "completed" for e in m["d"]["list"]))

        # blacksmith: craft, then enhance the equipped sword
        doran = await c.stand_by_npc("blacksmith_doran")
        recipes = (await c.call("npc_interact", {"id": doran}, lambda m: m["t"] == "npc_dialog"))["d"]["recipes"]
        assert "bone_to_dust" in recipes
        await c.call("craft", {"recipe": "steel_sword"}, err="NOT_ENOUGH_MATERIALS")
        await c.give(base="bone_dust", qty=10)
        await c.call("craft", {"recipe": "bone_to_dust"}, lambda m: m["t"] == "ev" and any(e["k"] == "craft" for e in m["d"]["list"]))
        assert c.item("arcane_dust") is not None
        since = c.mark()
        await c.call("enhance", {"uid": c.equip["weapon"]["uid"]}, lambda m: m["t"] == "ev" and any(e["k"] == "enhance" for e in m["d"]["list"]))
        assert (await c.event("enhance", since))["ok"] is True
        await c.until(lambda: c.equip["weapon"]["enhance"] == 1)

        # persistence: log out, log in, everything is still there
        await c.ws.close()
        c2 = await g.new("Solo2")
        await c2.call("login", {"user": "usolo", "pass": PW})
        for _ in range(40):
            since = c2.mark()
            await c2.send("enter_world", {"char_id": char["id"]})
            back = await c2.wait(lambda m: m["t"] in ("world_enter", "error"), since)
            if back["t"] == "world_enter":
                break
            back["expected"] = True
            await asyncio.sleep(0.05)
        assert back["t"] == "world_enter" and back["d"]["self"]["level"] == 12
        await c2.wait(lambda m: m["t"] == "quest_log")
        log = next(m for m in c2.log if m["t"] == "quest_log")["d"]
        assert {"main_road_warning", "main_bones_in_the_grass"} <= set(log["completed"])
        assert c2.equip["weapon"]["base"] == "sword_t2" and c2.equip["weapon"]["enhance"] == 1
        assert c2.item("arcane_dust") is not None


async def test_social_chat_friends_trade(cheat_url):
    async with Clients(cheat_url) as g:
        a = await player(g, "SocAnn", "warrior", 10)
        b = await player(g, "SocBob", "ranger", 10)
        z = await player(g, "SocZed", "mage", 10)
        await z.goto("haelion", *WILD)

        since = b.mark()
        await a.call("chat", {"ch": "say", "text": "hello nearby"}, lambda m: m["t"] == "chat")
        assert (await b.wait(lambda m: m["t"] == "chat" and m["d"]["ch"] == "say", since))["d"]["from"] == "SocAnn"
        await a.call("chat", {"ch": "global", "text": "gg all"}, lambda m: m["t"] == "chat" and m["d"]["ch"] == "global")
        assert (await z.wait(lambda m: m["t"] == "chat" and m["d"]["ch"] == "global"))["d"]["text"] == "gg all"
        await a.call("chat", {"ch": "whisper", "to": "SocZed", "text": "psst"}, lambda m: m["t"] == "chat" and m["d"]["ch"] == "whisper")
        assert (await z.wait(lambda m: m["t"] == "chat" and m["d"]["ch"] == "whisper"))["d"]["text"] == "psst"
        await a.call("chat", {"ch": "party", "text": "solo"}, err="NOT_IN_PARTY")

        await a.send("friend_add", {"name": "SocBob"})
        pending = await b.event("friend", status="pending_in")
        await b.call("friend_accept", {"char_id": pending["char_id"]}, lambda m: m["t"] == "ev" and any(e["k"] == "friend" and e.get("status") == "accepted" for e in m["d"]["list"]))
        await a.event("friend", status="accepted")

        await a.give(base="enhance_shard", qty=3)
        bob_id = (await b.call("char_list"))["d"]["chars"][0]["id"]
        await a.send("trade_request", {"char_id": bob_id})
        asked = await b.wait(lambda m: m["t"] == "trade_request")
        await b.call("trade_accept", {"from_id": asked["d"]["from_id"]}, lambda m: m["t"] == "trade" and m["d"]["id"] is not None)
        shards = a.item("enhance_shard")
        await a.send("trade_offer", {"items": [{"uid": shards["uid"], "qty": 3}], "gold": 30})
        await b.send("trade_offer", {"items": [], "gold": 5})
        await asyncio.sleep(0.2)
        await a.send("trade_lock")
        await b.send("trade_lock")
        await asyncio.sleep(0.2)
        await a.send("trade_confirm")
        await b.send("trade_confirm")
        for c in (a, b):
            end = await c.wait(lambda m: m["t"] == "trade" and m["d"]["id"] is None)
            assert end["d"]["reason"] == "completed"
        await b.until(lambda: b.item("enhance_shard") and b.item("enhance_shard")["qty"] == 3)
        await a.until(lambda: a.item("enhance_shard") is None)


async def test_party_group_dungeon_and_raid(cheat_url):
    async with Clients(cheat_url) as g:
        cl = [await player(g, f"Grp{n}", cls) for n, cls in zip("ABCDE", ("warrior", "ranger", "mage", "warrior", "ranger"))]
        a, b, c, d, e = cl

        await a.send("party_invite", {"name": "GrpB"})
        await a.send("party_invite", {"name": "GrpC"})
        for m in (b, c):
            inv = await m.wait(lambda x: x["t"] == "party_invite")
            await m.call("party_accept", {"party": inv["d"]["party"]}, lambda x: x["t"] == "party" and x["d"]["id"])
        for m in (a, b, c):
            await m.wait(lambda x: x["t"] == "party" and x["d"]["id"] and len(x["d"]["members"]) == 3)
        await d.call("party_accept", {"party": 999}, err="INVITE_EXPIRED")
        await a.call("party_invite", {"name": "GrpD"}, err="PARTY_FULL")
        since = c.mark()
        await a.call("chat", {"ch": "party", "text": "pull on my mark"}, lambda x: x["t"] == "chat" and x["d"]["ch"] == "party")
        assert (await c.wait(lambda x: x["t"] == "chat" and x["d"]["ch"] == "party", since))["d"]["text"] == "pull on my mark"

        for m in (a, b, c):
            await m.warp("sunken_bastion")
        instances = set()
        for m in (b, a, c):
            instances.add((await m.call("dungeon_enter", {"id": "sunken_bastion"}, lambda x: x["t"] == "region_change"))["d"]["instance"])
        assert len(instances) == 1
        await d.warp("sunken_bastion")
        await d.call("dungeon_enter", {"id": "sunken_bastion"}, err="NOT_IN_PARTY")
        for m in (a, b, c):
            left = await m.call("dungeon_leave", want=lambda x: x["t"] == "region_change")
            assert left["d"]["region"] == "haelion"

        # raid: five need a raid-converted party; below five the entry is refused
        await a.call("raid_convert", err=None, want=lambda x: x["t"] == "party" and x["d"].get("raid"))
        for m in (d, e):
            await a.send("party_invite", {"name": m.name})
            inv = await m.wait(lambda x: x["t"] == "party_invite")
            await m.call("party_accept", {"party": inv["d"]["party"]}, lambda x: x["t"] == "party" and x["d"]["id"])
        await a.wait(lambda x: x["t"] == "party" and len(x["d"]["members"]) == 5)
        for m in cl:
            await m.warp("ashen_sanctum")
        instances = set()
        for m in cl:
            entered = await m.call("dungeon_enter", {"id": "ashen_sanctum"}, lambda x: x["t"] == "region_change")
            assert entered["d"]["region"] == "ashen_sanctum"
            instances.add(entered["d"]["instance"])
        assert len(instances) == 1
        for m in cl:
            left = await m.call("dungeon_leave", want=lambda x: x["t"] == "region_change")
            assert left["d"]["region"] == "haelion"


async def test_arena_1v1_match_to_the_end(haelion_cheat_url):
    async with Clients(haelion_cheat_url) as g:
        a = await player(g, "ArenaA", "warrior", 20)
        b = await player(g, "ArenaB", "ranger", 20)
        for m in (a, b):
            await m.send("arena_queue", {"mode": "1v1"})
        for m in (a, b):
            found = await m.wait(lambda x: x["t"] == "arena_found")
            await m.send("arena_accept", {"match": found["d"]["match"]})
        for m in (a, b):
            entered = await m.wait(lambda x: x["t"] == "region_change" and x["d"].get("arena"))
            assert entered["d"]["arena"]["mode"] == "1v1"
        await a.event("arena", state="fight")
        await b.ws.close()
        won = await a.event("arena", state="ended")
        assert won["winner"] is not None and won["rating"]["new"] > won["rating"]["old"]
        back = await a.wait(lambda x: x["t"] == "region_change" and not x["d"].get("arena"))
        assert back["d"]["region"] == "haelion"


async def test_ember_wastes_pvp_kill(cheat_url):
    async with Clients(cheat_url) as g:
        killer = await player(g, "PvpKiller", "warrior", 20)
        victim = await player(g, "PvpVictim", "mage", 17)
        since = killer.mark()
        for m in (killer, victim):
            await m.goto("haelion", PVP_AT[0], PVP_AT[1] + (0 if m is killer else 1))
        await killer.event("pvp_zone", since, on=True)
        rival = await killer.until(lambda: next((e for e in killer.ents.values() if e.get("kind") == "player" and e["id"] != killer.you and e.get("pvp")), None))
        since = killer.mark()
        vsince = victim.mark()
        await killer.fight(lambda: None if killer.count("pvp_kill") else killer.ents.get(rival["id"]), timeout=60)
        kill = await killer.event("pvp_kill", since)
        assert kill["kills"] == 1
        await victim.event("respawn", vsince, timeout=15, id=victim.you)  # D-18: back at the city respawn spot
        assert tuple(victim.pos) == tuple(DATA.regions["haelion"]["respawn"])
