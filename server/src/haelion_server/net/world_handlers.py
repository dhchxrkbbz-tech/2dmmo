import asyncio
import logging
import math
from typing import Any

from ..db import Database
from ..db import repository as repo
from ..data import ATTRS
from ..persist import char_row
from ..world import crafting, enhance, inventory, loot, npcs, progression, quests
from ..world.realm import Realm, TravelError
from ..logging_setup import ctx
from ..world.snapshot import save_sig
from . import friends
from .codec import Envelope
from .dispatcher import Dispatcher, ProtocolError
from .session import Session

log = logging.getLogger(__name__)

MAX_COORD = 1e6  # an aim point farther than this from the origin is nonsense (and overflows distance maths)
ACTS = ("attack", "attack2", "dodge", "ab1", "ab2", "ab3", "ab4")


def _number(v: Any) -> float:
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        raise ProtocolError("INVALID_INPUT", "expected a finite number")
    return float(v)


def register_world_handlers(dispatcher: Dispatcher, db: Database, realm: Realm) -> None:
    async def enter_world(session: Session, env: Envelope) -> None:
        if session.account_id is None:
            raise ProtocolError("NOT_AUTHENTICATED", "login required")
        char_id = env.d.get("char_id")
        if isinstance(char_id, bool) or not isinstance(char_id, int) or not 0 <= char_id < 2**62:
            raise ProtocolError("INVALID_INPUT", "char_id must be an integer")
        if (saving := realm.leaving.get(char_id)) is not None:
            await asyncio.wait_for(saving.wait(), 10)  # a quick reconnect must not load state older than the last save
        char = await db.run(repo.get_character, char_id)
        if char is None or char["account_id"] != session.account_id:
            raise ProtocolError("INVALID_INPUT", "no such character")
        if session.player is not None or realm.has_char(char_id):
            raise ProtocolError("ALREADY_IN_WORLD", "character or connection already in the world")
        char["items"] = await db.run(repo.load_items, char_id)
        char["quests"] = await db.run(repo.load_quests, char_id)
        char["lockouts"] = await db.run(repo.load_lockouts, char_id)
        if session.player is not None or realm.has_char(char_id):
            raise ProtocolError("ALREADY_IN_WORLD", "character or connection already in the world")
        player, state = realm.enter(session, char)
        log.info("enter world", extra={"event": "enter_world", **ctx(session)})
        enter_msg = {"you": player.id, "region": player.region, "tick": realm.tick_no, "self": state}
        if player.instance:
            enter_msg["instance"] = player.instance
        session.send_nowait("world_enter", enter_msg, env.rid)
        session.send_nowait("inventory", inventory.full_view(player))
        session.send_nowait("quest_log", quests.log_view(realm.of(player), player))
        realm.env.enter(player)
        await friends.on_enter(db, realm, player)

    async def player_input(session: Session, env: Envelope) -> None:
        player = session.player
        if player is None:
            raise ProtocolError("NOT_IN_WORLD", "enter the world first")
        seq = env.d.get("seq")
        move = env.d.get("move")
        if isinstance(seq, bool) or not isinstance(seq, int) or seq < 0:
            raise ProtocolError("INVALID_INPUT", "seq must be a non-negative integer")
        if not isinstance(move, list) or len(move) != 2:
            raise ProtocolError("INVALID_INPUT", "move must be [x, z]")
        mv = (_number(move[0]), _number(move[1]))
        yaw = _number(env.d.get("yaw", 0))
        act, target = env.d.get("act"), env.d.get("target")
        if act is not None and act not in ACTS:
            raise ProtocolError("INVALID_INPUT", "unknown act")
        if target is not None:
            if not isinstance(target, list) or len(target) != 2:
                raise ProtocolError("INVALID_INPUT", "target must be [x, z]")
            target = (_number(target[0]), _number(target[1]))
            if max(abs(target[0]), abs(target[1])) > MAX_COORD:
                raise ProtocolError("INVALID_INPUT", "target out of range")
        strafe = env.d.get("strafe", False)
        if not isinstance(strafe, bool):
            raise ProtocolError("INVALID_INPUT", "strafe must be a boolean")
        sprint = env.d.get("sprint", False)
        if not isinstance(sprint, bool):
            raise ProtocolError("INVALID_INPUT", "sprint must be a boolean")
        jump = env.d.get("jump")
        if jump is not None and (isinstance(jump, bool) or not isinstance(jump, int) or jump < 0):
            raise ProtocolError("INVALID_INPUT", "jump must be a non-negative integer")
        dodge_dir = env.d.get("dodge_dir")
        if dodge_dir is not None:
            if not isinstance(dodge_dir, list) or len(dodge_dir) != 2:
                raise ProtocolError("INVALID_INPUT", "dodge_dir must be [x, z]")
            dodge_dir = (_number(dodge_dir[0]), _number(dodge_dir[1]))
        if not realm.of(player).queue_input(player, seq, mv, yaw, act, target, strafe, sprint, jump, dodge_dir):
            await session.ws.close(1008, "input flood")

    async def alloc_points(session: Session, env: Envelope) -> None:
        player = session.player
        if player is None:
            raise ProtocolError("NOT_IN_WORLD", "enter the world first")
        d = env.d
        if set(d) - set(ATTRS):
            raise ProtocolError("INVALID_INPUT", "unknown attribute")
        wanted = {a: d.get(a, 0) for a in ATTRS}
        if any(isinstance(v, bool) or not isinstance(v, int) or v < 0 for v in wanted.values()):
            raise ProtocolError("INVALID_INPUT", "points must be non-negative integers")
        if sum(wanted.values()) > player.free_points:
            raise ProtocolError("INVALID_INPUT", "not enough free points")
        progression.alloc_points(realm.of(player), player, wanted)

    async def respec(session: Session, env: Envelope) -> None:
        player = session.player
        if player is None:
            raise ProtocolError("NOT_IN_WORLD", "enter the world first")
        world = realm.of(player)
        try:
            npcs.require(world, player, "trainer", "respec")
        except inventory.InvError as e:
            raise ProtocolError(e.code, e.msg) from None
        progression.respec(world, player)

    async def npc_interact(session: Session, env: Envelope) -> None:
        player = session.player
        if player is None:
            raise ProtocolError("NOT_IN_WORLD", "enter the world first")
        try:
            out = npcs.dialog(realm.of(player), player, env.d.get("id"))
        except inventory.InvError as e:
            raise ProtocolError(e.code, e.msg) from None
        session.send_nowait("npc_dialog", out, env.rid)

    async def teleport(session: Session, env: Envelope) -> None:
        player = session.player
        if player is None:
            raise ProtocolError("NOT_IN_WORLD", "enter the world first")
        try:
            realm.teleport(player, env.d.get("id"))
        except TravelError as e:
            raise ProtocolError(e.code, e.msg) from None

    async def dungeon_enter(session: Session, env: Envelope) -> None:
        player = session.player
        if player is None:
            raise ProtocolError("NOT_IN_WORLD", "enter the world first")
        try:
            realm.dungeon_enter(player, env.d.get("id"))
        except TravelError as e:
            raise ProtocolError(e.code, e.msg) from None

    async def dungeon_leave(session: Session, env: Envelope) -> None:
        player = session.player
        if player is None:
            raise ProtocolError("NOT_IN_WORLD", "enter the world first")
        try:
            realm.dungeon_leave(player)
        except TravelError as e:
            raise ProtocolError(e.code, e.msg) from None

    def inv_handler(fn: Any, *keys: str, after: Any = None) -> Any:
        async def handler(session: Session, env: Envelope) -> None:
            player = session.player
            if player is None:
                raise ProtocolError("NOT_IN_WORLD", "enter the world first")
            async with player.lock:
                before = (player.gold, player.level, player.xp)
                try:
                    world = realm.of(player)
                    ops = fn(world, player, *(env.d.get(k) for k in keys))
                except inventory.InvError as e:
                    raise ProtocolError(e.code, e.msg) from None
                # Gold, xp and quest state that changed with the items commit in the same transaction.
                qids = set(player.quest_dirty)
                sig = save_sig(player, player.region) if (player.gold, player.level, player.xp) != before else None
                if not ops and sig is None and not qids:
                    return
                new = [op for op in ops if op[0] == "new"]
                try:
                    uids = await db.run(
                        repo.apply_item_ops, ops, player.char_id,
                        char_row(player, sig) if sig is not None else None,
                        [(player.char_id, q, player.quests.get(q)) for q in qids])
                except Exception:
                    for _, _, idx in new:
                        player.bag[idx] = None
                    raise
                if sig is not None:
                    player.saved_sig = sig
                player.quest_dirty -= qids
                for (_, item, _), uid in zip(new, uids):
                    item.uid = uid
                inventory.announce(world, player, ops)
                if after is not None:
                    after(world, player, ops, env.d)
        return handler

    dispatcher.register("equip", inv_handler(inventory.equip, "uid"))
    dispatcher.register("unequip", inv_handler(inventory.unequip, "slot"))
    dispatcher.register("move_item", inv_handler(inventory.move_item, "uid", "to"))
    dispatcher.register("drop_item", inv_handler(inventory.drop_item, "uid"))
    dispatcher.register("pickup", inv_handler(loot.pickup, "id"))
    dispatcher.register("sell", inv_handler(loot.sell, "uid"))
    dispatcher.register("salvage", inv_handler(enhance.salvage, "uid"))
    dispatcher.register("enhance", inv_handler(enhance.enhance, "uid"))
    dispatcher.register("quest_accept", inv_handler(quests.accept, "quest"))
    dispatcher.register("quest_turn_in", inv_handler(quests.turn_in, "quest", "choice"))
    dispatcher.register("quest_abandon", inv_handler(quests.abandon, "quest"))
    dispatcher.register("craft", inv_handler(crafting.craft, "recipe", "qty", after=crafting.announce))
    dispatcher.register("buy",inv_handler(npcs.buy, "npc", "index", "qty"))
    dispatcher.register("npc_interact", npc_interact)
    dispatcher.register("enter_world", enter_world)
    dispatcher.register("input", player_input)
    dispatcher.register("alloc_points", alloc_points)
    dispatcher.register("respec", respec)
    dispatcher.register("teleport", teleport)
    dispatcher.register("dungeon_enter", dungeon_enter)
    dispatcher.register("dungeon_leave", dungeon_leave)
