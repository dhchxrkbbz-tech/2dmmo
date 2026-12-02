from typing import Any

from . import quests
from .entities import Entity, Player


def on_kill(world: Any, killer: Entity, victim: Player) -> None:
    """Open-world pvp kill (S-033). Death itself follows D-18 (respawn in the last city, nothing dropped); the killer
    earns a counter point, gold and quest credit unless the victim is a repeat target (10 min) or too far apart in level."""
    if world.arena is not None or not world.region.pvp or not isinstance(killer, Player):
        return
    cfg, now = world.data.balance["pvp"], world.clock()
    last = killer.pvp_recent.get(victim.char_id)
    if abs(killer.level - victim.level) > cfg["max_level_diff"] or (
            last is not None and now - last < cfg["same_victim_cooldown_s"]):
        return
    killer.pvp_recent = {c: t for c, t in killer.pvp_recent.items() if now - t < cfg["same_victim_cooldown_s"]}
    killer.pvp_recent[victim.char_id] = now
    killer.pvp_kills += 1
    killer.gold += cfg["kill_gold"]
    world.combat._emit_own(killer, {"k": "pvp_kill", "id": victim.id, "gold": cfg["kill_gold"], "kills": killer.pvp_kills})
    world.combat._emit_own(killer, {"k": "gold", "gold": killer.gold})
    if killer.quests:
        quests.on_pvp_kill(world, killer)
