from typing import Any

from ..data import ATTRS
from .entities import Entity, Player
from .stats import active_sets, player_stats, xp_next


def refresh_stats(world: Any, combat: Any, p: Player, heal: bool = False) -> None:
    """Recompute derived stats from level and attributes, then tell the owner."""
    attrs, stats = player_stats(world.data, p)
    p.hp_max, p.atk, p.defense, p.crit, p.atk_speed, p.dodge = (
        stats["hp"], stats["attack"], stats["defense"], stats["crit"], stats["atk_speed"], stats["dodge"])
    p.hp = p.hp_max if heal and p.state != "dead" else min(p.hp, p.hp_max)
    combat._touch(p)
    combat._emit_own(p, {"k": "stats", "attributes": attrs, "derived": stats, "hp_max": p.hp_max,
                         "free_points": p.free_points, "sets": active_sets(world.data, p.equip)})


def xp_factor(world: Any, player_lvl: int, mob_lvl: int) -> float:
    cfg = world.data.balance["xp"]
    over = max(0, player_lvl - mob_lvl - cfg["level_diff_free"])
    return min(1.0, max(cfg["min_factor"], 1 - cfg["level_diff_penalty"] * over))


def grant_xp(world: Any, combat: Any, p: Player, amount: int) -> None:
    cfg, free = world.data.balance["xp"], world.data.balance["growth"]["free_points_per_level"]
    p.xp += amount
    start = p.level
    while p.level < cfg["max_level"] and p.xp >= (need := world.data.xp_to_next(p.level)):
        p.xp -= need
        p.level += 1
        p.free_points += free
    if p.level >= cfg["max_level"]:
        p.xp = 0
    combat._emit_own(p, {"k": "xp", "amt": amount, "xp": p.xp, "xp_next": xp_next(world.data, p.level)})
    if p.level > start:
        combat._emit(p.x, p.z, {"k": "level", "id": p.id, "level": p.level})
        refresh_stats(world, combat, p, heal=True)
        save_soon(world, p)


def save_soon(world: Any, p: Player) -> None:
    """A level change must survive a crash, so it is saved on the next tick instead of the periodic batch."""
    if world.realm is not None:
        world.realm.urgent_saves[p.id] = p


def credited(world: Any, mob: Entity) -> dict[int, float]:
    """Entity id -> XP share of every player credited with this kill (threat map plus nearby party members)."""
    if world.realm is None:
        return {pid: 1.0 for pid in mob.threat if pid in world.players}
    return world.realm.parties.credit(world, mob)


def award_xp(world: Any, combat: Any, mob: Entity) -> None:
    d = world.data.mobs[mob.proto]
    reward = d["xp_reward"] * d.get("elite", {}).get("xp_mult", 1) * mob.xp_mult * world.data.regions.get(world.region.id, {}).get("xp_mult", 1)
    for pid, share in credited(world, mob).items():
        p = world.players[pid]
        grant_xp(world, combat, p, round(reward * share * xp_factor(world, p.level, mob.level)))
    mob.threat.clear()


def alloc_points(world: Any, p: Player, wanted: dict[str, int]) -> None:
    for a in ATTRS:
        p.alloc[a] += wanted[a]
    p.free_points -= sum(wanted.values())
    refresh_stats(world, world.combat, p)


def respec(world: Any, p: Player) -> None:
    p.free_points += sum(p.alloc.values())
    p.alloc = dict.fromkeys(ATTRS, 0)
    refresh_stats(world, world.combat, p)
