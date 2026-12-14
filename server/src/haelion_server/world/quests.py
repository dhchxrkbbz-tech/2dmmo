import json
from typing import Any

from ..items import roll_item
from . import inventory, npcs, progression
from .entities import Entity, Player
from .inventory import InvError, Op

MAX_ACTIVE = 20
DAY_S = 86400


def _def(world: Any, qid: Any) -> Any:
    q = world.data.quests.get(qid) if isinstance(qid, str) else None
    if q is None:
        raise InvError("QUEST_UNAVAILABLE", "unknown quest")
    return q


def _need(o: Any) -> int:
    return o.get("count", 1)


def load(world: Any, rows: Any) -> dict[str, dict]:
    out: dict[str, dict] = {}
    for r in rows:
        q = world.data.quests.get(r["quest"])
        if q is None:
            continue
        prog = [int(n) for n in json.loads(r["progress"])][:len(q["objectives"])]
        prog += [0] * (len(q["objectives"]) - len(prog))
        out[r["quest"]] = {"status": r["status"], "progress": prog, "completed_at": r["completed_at"]}
    return out


def is_completed(world: Any, p: Player, qid: str) -> bool:
    s = p.quests.get(qid)
    if s is None or s["status"] != "completed":
        return False
    if world.data.quests[qid]["type"] == "daily":
        return int(s["completed_at"] // DAY_S) >= int(world.clock() // DAY_S)
    return True


def active(p: Player) -> dict[str, dict]:
    return {qid: s for qid, s in p.quests.items() if s["status"] == "active"}


def progress(world: Any, p: Player, qid: str) -> list[int]:
    objs = world.data.quests[qid]["objectives"]
    return [min(inventory.count(p, o["item"]), _need(o)) if o["type"] == "collect" else n
            for o, n in zip(objs, p.quests[qid]["progress"])]


def ready(world: Any, p: Player, qid: str) -> bool:
    return all(n >= _need(o) for o, n in zip(world.data.quests[qid]["objectives"], progress(world, p, qid)))


def log_view(world: Any, p: Player) -> dict[str, Any]:
    return {"active": [{"id": q, "progress": progress(world, p, q)} for q in active(p)],
            "completed": [q for q in p.quests if is_completed(world, p, q)]}


def _emit(world: Any, p: Player, qid: str, status: str | None = None) -> None:
    if status is None:
        status = "ready" if ready(world, p, qid) else "active"
    world.combat._emit_own(p, {"k": "quest", "id": qid, "status": status,
                               "progress": progress(world, p, qid) if qid in p.quests else []})


def _advance(world: Any, p: Player, kind: str, hit: Any) -> None:
    for qid, s in active(p).items():
        changed = False
        for i, o in enumerate(world.data.quests[qid]["objectives"]):
            if o["type"] == kind and hit(o) and s["progress"][i] < _need(o):
                s["progress"][i] += 1
                changed = True
        if changed:
            p.quest_dirty.add(qid)
            _emit(world, p, qid)


def on_kill(world: Any, mob: Entity) -> None:
    """Credit every player credited with the kill (same set as XP)."""
    for pid in progression.credited(world, mob):
        p = world.players[pid]
        if p.quests:
            _advance(world, p, "kill", lambda o: o["mob"] == mob.proto)


def on_talk(world: Any, p: Player, npc_id: str) -> None:
    _advance(world, p, "talk", lambda o: o["npc"] == npc_id)


def on_dungeon_clear(world: Any, p: Player, dungeon: str) -> None:
    _advance(world, p, "clear_dungeon", lambda o: o["dungeon"] == dungeon)


def on_pvp_kill(world: Any, p: Player) -> None:
    areas = p.spot.areas if p.spot is not None else ()
    _advance(world, p, "pvp_kill", lambda o: o["zone"] in areas)


def on_tick(world: Any, p: Player) -> None:
    if p.spot is not None:
        _advance(world, p, "explore", lambda o: o["zone"] in p.spot.areas)


def on_item(world: Any, p: Player, base: str) -> None:
    for qid in active(p):
        if any(o["type"] == "collect" and o["item"] == base for o in world.data.quests[qid]["objectives"]):
            _emit(world, p, qid)


def quest_drops(world: Any, p: Player, mob_proto: str) -> list[str]:
    """Quest item bases that `p` still needs and that this mob drops (rolled against the data chance)."""
    out = []
    for qid in active(p):
        for o in world.data.quests[qid]["objectives"]:
            if o["type"] == "collect" and inventory.count(p, o["item"]) < _need(o):
                out += [o["item"] for s in o["from"] if s["mob"] == mob_proto and world.item_rng.random() < s["chance"]]
    return out


def _unavailable(world: Any, p: Player, qid: str) -> str | None:
    q = world.data.quests[qid]
    if q.get("parked"):
        return "quest is not available"
    if p.level < q["min_level"]:
        return f"requires level {q['min_level']}"
    if any(not is_completed(world, p, r) for r in q.get("prerequisites", ())):
        return "prerequisite quest not completed"
    if qid in active(p) or is_completed(world, p, qid):
        return "quest already active or completed"
    return None


def npc_lists(world: Any, p: Player, npc_id: str) -> dict[str, list[str]]:
    available = [qid for qid, q in world.data.quests.items() if q["giver"] == npc_id and _unavailable(world, p, qid) is None]
    turn_in, act = [], []
    for qid in active(p):
        q = world.data.quests[qid]
        if q.get("turn_in", q["giver"]) == npc_id:
            (turn_in if ready(world, p, qid) else act).append(qid)
        elif q["giver"] == npc_id:
            act.append(qid)
    return {"available": available, "turn_in": turn_in, "active": act}


def accept(world: Any, p: Player, qid: Any) -> list[Op]:
    q = _def(world, qid)
    if not npcs.near_npc(world, p, q["giver"]):
        raise InvError("NOT_NEAR_NPC", "the quest giver is not nearby")
    if (why := _unavailable(world, p, qid)) is not None:
        raise InvError("QUEST_UNAVAILABLE", why)
    if len(active(p)) >= MAX_ACTIVE:
        raise InvError("QUEST_LOG_FULL", f"at most {MAX_ACTIVE} active quests")
    p.quests[qid] = {"status": "active", "progress": [0] * len(q["objectives"]), "completed_at": 0}
    p.quest_dirty.add(qid)
    _emit(world, p, qid)
    return []


def abandon(world: Any, p: Player, qid: Any) -> list[Op]:
    if not isinstance(qid, str) or qid not in active(p):
        raise InvError("QUEST_NOT_ACTIVE", "quest is not active")
    del p.quests[qid]
    p.quest_dirty.add(qid)
    _emit(world, p, qid, "abandoned")
    return []


def turn_in(world: Any, p: Player, qid: Any, choice: Any = None) -> list[Op]:
    if not isinstance(qid, str) or qid not in active(p):
        raise InvError("QUEST_NOT_ACTIVE", "quest is not active")
    q = world.data.quests[qid]
    if not npcs.near_npc(world, p, q.get("turn_in", q["giver"])):
        raise InvError("NOT_NEAR_NPC", "the turn-in npc is not nearby")
    if not ready(world, p, qid):
        raise InvError("QUEST_INCOMPLETE", "objectives are not complete")
    rw = q["rewards"]
    given = list(rw.get("items", ()))
    if rw.get("choices"):
        if isinstance(choice, bool) or not isinstance(choice, int) or not 0 <= choice < len(rw["choices"]):
            raise InvError("INVALID_INPUT", "choose one of the reward choices by index")
        given.append(rw["choices"][choice])
    bag, qtys = list(p.bag), [(b, b.qty) for b in p.bag if b is not None]
    ops: list[Op] = []
    freed: set[int] = set()
    for o in q["objectives"]:
        if o["type"] == "collect":
            more, idxs = inventory.take(p, o["item"], o["count"])
            ops += more
            freed |= idxs
    items = [roll_item(world.data, g["base"], world.data.items["bases"][g["base"]]["req_level"], g["rarity"], world.item_rng)
             for g in given]
    if sum(inventory.slots_needed(world.data, p, it.base, it.qty) for it in items) > inventory.free_slots(p):
        p.bag[:] = bag
        for b, n in qtys:
            b.qty = n
        raise InvError("BAG_FULL", "not enough bag space for the rewards")
    if freed:
        inventory._done(world, p, freed, set())
    for it in items:
        ops += inventory.add(world, p, it)
    if rw["gold"]:
        p.gold += rw["gold"]
        world.combat._emit_own(p, {"k": "gold", "gold": p.gold})
    s = p.quests[qid]
    s["status"], s["completed_at"] = "completed", int(world.clock())
    p.quest_dirty.add(qid)
    _emit(world, p, qid, "completed")
    if rw["xp"]:
        progression.grant_xp(world, world.combat, p, rw["xp"])
    return ops
