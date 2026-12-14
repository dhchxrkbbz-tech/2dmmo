import math
from typing import Any

from ..data import ATTRS, GameData


def attributes(data: GameData, class_id: str, level: int, alloc: dict[str, int] | None = None) -> dict[str, int]:
    """Base + auto growth + allocated points. Each level hands out exactly `auto_points_per_level` points:
    weight shares accumulate and whole points go out, leftovers to the largest remainders (ties: ATTRS order)."""
    cls = data.classes[class_id]
    auto = data.balance["growth"]["auto_points_per_level"]
    acc = dict.fromkeys(ATTRS, 0.0)
    gained = dict.fromkeys(ATTRS, 0)
    for _ in range(level - 1):
        whole = {}
        for a in ATTRS:
            acc[a] += auto * cls["growth_weights"][a]
            whole[a] = math.floor(acc[a] + 1e-9)
        left = auto - sum(whole.values())
        for a in sorted(ATTRS, key=lambda a: (whole[a] - acc[a], ATTRS.index(a)))[:max(0, left)]:
            whole[a] += 1
        for a in ATTRS:
            acc[a] -= whole[a]
            gained[a] += whole[a]
    return {a: cls["base_attributes"][a] + gained[a] + (alloc[a] if alloc else 0) for a in ATTRS}


def item_stats(data: GameData, item: Any) -> dict[str, float]:
    mult = 1 + data.balance["enhance"]["stat_pct_per_level"] * item.enhance
    out = {s: v * mult if item.enhance else v for s, v in data.items["bases"][item.base]["stats"].items()}
    for stat, v in item.affixes:
        out[stat] = out.get(stat, 0) + v
    return out


def active_sets(data: GameData, equip: dict[str, Any]) -> list[dict[str, Any]]:
    """Sets with at least one equipped piece: {"id", "count", "active": [reached thresholds]}."""
    bases = {it.base for it in equip.values()}
    out = []
    for sid, s in data.sets.items():
        count = len(bases.intersection(s["pieces"]))
        if count:
            out.append({"id": sid, "count": count, "active": sorted(int(n) for n in s["bonuses"] if int(n) <= count)})
    return out


def stats_for(data: GameData, class_id: str, level: int, alloc: dict[str, int],
              equip: dict[str, Any]) -> tuple[dict[str, int], dict[str, float]]:
    """Attributes and derived stats including equipped items (flat bonuses; attribute bonuses feed the formulas)."""
    bonus: dict[str, float] = {}
    for it in equip.values():
        for stat, v in item_stats(data, it).items():
            bonus[stat] = bonus.get(stat, 0) + v
    for st in active_sets(data, equip):
        for n in st["active"]:
            for stat, v in data.sets[st["id"]]["bonuses"][str(n)].items():
                bonus[stat] = bonus.get(stat, 0) + v
    return _with_bonus(data, class_id, attributes(data, class_id, level, alloc), bonus)


def _with_bonus(data: GameData, class_id: str, attrs: dict[str, int],
                bonus: dict[str, float]) -> tuple[dict[str, int], dict[str, float]]:
    attrs = {a: attrs[a] + round(bonus.get(a, 0)) for a in ATTRS}
    out = derived(data, class_id, attrs)
    for name in out:
        out[name] = round(out[name] + bonus.get(name, 0), 4)
    out["hp"] = round(out["hp"])
    cfg = data.balance["dodge_stat"]
    out["dodge"] = round(min(cfg["cap"], cfg["base"] + cfg["dex_per_point"] * attrs["dex"] + bonus.get("dodge", 0)), 4)
    return attrs, out


def arena_stats(data: GameData, class_id: str) -> tuple[dict[str, int], dict[str, float]]:
    """Normalized arena stats (D-22): class baseline at the arena level, no allocation, one fixed gear profile."""
    cfg = data.balance["arena"]
    return _with_bonus(data, class_id, attributes(data, class_id, cfg["level"]), dict(cfg["gear"]))


def player_stats(data: GameData, p: Any) -> tuple[dict[str, int], dict[str, float]]:
    """The stats a player fights with: normalized inside an arena match, otherwise from level, points and gear."""
    if p.arena is not None:
        return arena_stats(data, p.proto)
    return stats_for(data, p.proto, p.level, p.alloc, p.equip)


def derived(data: GameData, class_id: str, attrs: dict[str, int]) -> dict[str, float]:
    main = attrs[data.classes[class_id]["attack_attribute"]]
    out: dict[str, float] = {}
    for name, coeffs in data.balance["derived"].items():
        v = coeffs["base"] + coeffs.get("main", 0) * main
        v += sum(coeffs.get(a, 0) * attrs[a] for a in ATTRS)
        out[name] = round(v, 4)
    out["hp"] = round(out["hp"])
    return out


def char_state(data: GameData, char: dict[str, Any], entity: Any) -> dict[str, Any]:
    attrs, stats = player_stats(data, entity)
    return {
        "id": char["id"], "name": char["name"], "class": char["class"], "level": char["level"],
        "hp": entity.hp, "hp_max": entity.hp_max,
        "stamina": round(entity.stamina), "stamina_max": round(entity.stamina_max), "pos": [entity.x, entity.z], "yaw": entity.yaw,
        "attributes": attrs, "derived": stats,
        "abilities": list(data.classes[char["class"]]["loadout"]["bar"]),
        "loadout": {"bar": list(data.classes[char["class"]]["loadout"]["bar"])},
        "xp": entity.xp, "xp_next": xp_next(data, char["level"]), "free_points": entity.free_points,
        "sets": active_sets(data, entity.equip), "waypoints": sorted(entity.waypoints),
        "lockouts": [{"raid": r, "until": u} for r, u in sorted(entity.lockouts.items())],
        "arena": dict(entity.arena_rating),
    }


def xp_next(data: GameData, level: int) -> int:
    """XP needed for the next level; 0 at the level cap."""
    return 0 if level >= data.balance["xp"]["max_level"] else data.xp_to_next(level)
