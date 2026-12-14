import copy
import json
import math
import re
from dataclasses import dataclass, field
from pathlib import Path
from types import MappingProxyType
from typing import Any, Mapping

from ..world.environment import KINDS as WEATHER_KINDS, SEASONS
from ..world.terrain import Terrain, TerrainError, TerrainRules

ATTRS = ("str", "dex", "int", "vit")
SHAPES = ("melee_arc", "projectile", "circle", "self")
MOB_SHAPES = ("circle", "cone", "line", "projectile")
EFFECTS = {"stun": "duration_s", "knockback": "distance_m"}
DERIVED = ("attack", "defense", "crit", "atk_speed", "hp", "resist")
DODGE_STYLES = ("leap", "roll", "blink")
SKILL_SLOTS = 4  # ab1..ab4; the right mouse button (`rmb`) is a fifth, separate ability
SLOTS = ("weapon", "offhand", "helmet", "chest", "gloves", "boots", "ring")
RARITIES = ("common", "rare", "epic", "legendary")
ITEM_STATS = DERIVED + ATTRS


class DataError(Exception):
    pass


@dataclass(frozen=True)
class GameData:
    balance: Mapping[str, Any]
    classes: Mapping[str, Any]
    abilities: Mapping[str, Any]
    mobs: Mapping[str, Any]
    regions: Mapping[str, Any]
    items: Mapping[str, Any]
    loot: Mapping[str, Any]
    sets: Mapping[str, Any]
    npcs: Mapping[str, Any]
    quests: Mapping[str, Any]
    recipes: Mapping[str, Any]
    dungeons: Mapping[str, Any]
    bosses: Mapping[str, Any]
    terrains: Mapping[str, Terrain] = field(default_factory=dict)
    weather: Mapping[str, Any] = field(default_factory=dict)
    camps: Mapping[str, Any] = field(default_factory=dict)

    def xp_to_next(self, level: int) -> int:
        """XP needed to advance from `level` to `level + 1` (D-29)."""
        xp = self.balance["xp"]
        return round(xp["base"] * xp["g"] ** level)


def _freeze(v: Any) -> Any:
    if isinstance(v, dict):
        return MappingProxyType({k: _freeze(x) for k, x in v.items()})
    if isinstance(v, list):
        return tuple(_freeze(x) for x in v)
    return v


class _Checker:
    def __init__(self, file: str, ident: str) -> None:
        self.where = f"{file}: {ident}" if ident else file

    def fail(self, msg: str) -> None:
        raise DataError(f"{self.where}: {msg}")

    def obj(self, d: Any, key: str) -> dict[str, Any]:
        v = d.get(key) if isinstance(d, dict) else None
        if not isinstance(v, dict):
            self.fail(f"'{key}' must be an object")
        return v

    def num(self, d: dict[str, Any], key: str, *, min_: float | None = None, positive: bool = False) -> float:
        v = d.get(key)
        if key not in d:
            self.fail(f"missing field '{key}'")
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            self.fail(f"'{key}' must be a number")
        if positive and v <= 0:
            self.fail(f"'{key}' must be > 0 (got {v})")
        if min_ is not None and v < min_:
            self.fail(f"'{key}' must be >= {min_} (got {v})")
        return v

    def text(self, d: dict[str, Any], key: str) -> str:
        v = d.get(key)
        if key not in d:
            self.fail(f"missing field '{key}'")
        if not isinstance(v, str) or not v:
            self.fail(f"'{key}' must be a non-empty string")
        return v

    def attr_map(self, d: dict[str, Any], key: str) -> dict[str, Any]:
        m = self.obj(d, key)
        if set(m) != set(ATTRS):
            self.fail(f"'{key}' must have exactly {list(ATTRS)}")
        for a in ATTRS:
            self.num(m, a, min_=0)
        return m


def _check_parked(c: "_Checker", d: dict[str, Any]) -> None:
    """`parked: true` keeps content in the data but out of the game (not on the current map)."""
    if not isinstance(d.get("parked", False), bool):
        c.fail("'parked' must be true or false")


def _check_environment(c: "_Checker", d: dict[str, Any], where: str) -> None:
    """`fixed_time` / `weather_enabled` of `balance.world` and of a region's `environment` object."""
    if "fixed_time" in d and not 0 <= c.num(d, "fixed_time") < 1:
        c.fail(f"{where}.fixed_time must be in [0, 1)")
    if "weather_enabled" in d and not isinstance(d["weather_enabled"], bool):
        c.fail(f"{where}.weather_enabled must be true or false")


def _check_balance(b: dict[str, Any]) -> None:
    c = _Checker("balance.json", "")
    dmg = c.obj(b, "damage")
    c.num(dmg, "k", positive=True)
    c.num(dmg, "crit_multiplier", min_=1)
    lo, hi = c.num(dmg, "variance_min", positive=True), c.num(dmg, "variance_max", positive=True)
    if lo > hi:
        c.fail("damage.variance_min must be <= variance_max")
    xp = c.obj(b, "xp")
    c.num(xp, "base", positive=True)
    if c.num(xp, "g", positive=True) <= 1:
        c.fail("xp.g must be > 1")
    if c.num(xp, "max_level", positive=True) != int(xp["max_level"]):
        c.fail("xp.max_level must be an integer")
    c.num(xp, "level_diff_free", min_=0)
    c.num(xp, "level_diff_penalty", min_=0)
    if not 0 < c.num(xp, "min_factor", min_=0) <= 1:
        c.fail("xp.min_factor must be in (0, 1]")
    derived = c.obj(b, "derived")
    if set(derived) != set(DERIVED):
        c.fail(f"'derived' must have exactly {list(DERIVED)}")
    for name, coeffs in derived.items():
        cc = _Checker("balance.json", f"derived.{name}")
        c.obj(derived, name)
        cc.num(coeffs, "base", min_=0)
        for k, v in coeffs.items():
            if k != "base" and (k not in (*ATTRS, "main") or isinstance(v, bool) or not isinstance(v, (int, float)) or v < 0):
                cc.fail(f"bad coefficient '{k}'")
    g = c.obj(b, "growth")
    c.num(g, "auto_points_per_level", min_=0)
    c.num(g, "free_points_per_level", min_=0)
    d = c.obj(b, "dodge")
    for k in ("charges", "recharge_s", "iframe_s", "duration_s", "distance_m"):
        c.num(d, k, positive=True)
    if d["iframe_s"] > d["duration_s"]:
        c.fail("dodge.iframe_s must be <= duration_s")
    c.num(d, "blink_distance_m", positive=True)
    c.num(d, "stamina_cost", min_=0)
    pl = c.obj(b, "player")
    c.num(pl, "move_speed_mps", positive=True)
    if c.num(pl, "sprint_mult", positive=True) < 1:
        c.fail("player.sprint_mult must be >= 1")
    st = c.obj(b, "stamina")
    for k in ("max", "regen_per_s", "sprint_drain_per_s"):
        c.num(st, k, positive=True)
    c.num(st, "regen_delay_s", min_=0)
    if not 0 <= c.num(st, "sprint_resume", min_=0) <= st["max"] or d["stamina_cost"] > st["max"]:
        c.fail("stamina.sprint_resume and dodge.stamina_cost must be <= stamina.max")
    jp = c.obj(b, "jump")
    for k in ("height_m", "duration_s"):
        c.num(jp, k, positive=True)
    c.num(jp, "cooldown_s", min_=0)
    if c.num(jp, "stamina_cost", min_=0) > st["max"]:
        c.fail("jump.stamina_cost must be <= stamina.max")
    if "combat" in b and not 0 <= c.num(c.obj(b, "combat"), "action_root_ms", min_=0) <= 1000:
        c.fail("combat.action_root_ms must be in 0..1000")
    if "aim_min_dist_m" in b.get("combat", {}) and not 0 <= c.num(b["combat"], "aim_min_dist_m", min_=0) <= 5:
        c.fail("combat.aim_min_dist_m must be in 0..5")
    ai = c.obj(b, "ai")
    for k in ("chase_speed_mult", "attack_interval_mult", "leash_min_m", "give_up_m", "noise_radius_m"):
        c.num(ai, k, positive=True)
    for k in ("attack_windup_s", "noise_delay_s"):
        c.num(ai, k, min_=0)
    cb = c.obj(b, "combat")
    if not 0 < c.num(cb, "attack_move_mult", positive=True) <= 1:
        c.fail("combat.attack_move_mult must be in (0, 1]")
    if c.num(cb, "melee_max_targets", positive=True) != int(cb["melee_max_targets"]):
        c.fail("combat.melee_max_targets must be an integer")
    if not 0 < c.num(cb, "melee_extra_target_mult", positive=True) <= 1:
        c.fail("combat.melee_extra_target_mult must be in (0, 1]")
    tn = c.obj(b, "terrain")
    c.num(tn, "max_slope_deg", positive=True)
    c.num(tn, "edge_margin_m", min_=0)
    for k in ("shore_depth_m", "wade_depth_m", "swim_depth_m"):
        c.num(tn, k, positive=True)
    if not tn["shore_depth_m"] < tn["wade_depth_m"] < tn["swim_depth_m"]:
        c.fail("terrain depths must satisfy shore_depth_m < wade_depth_m < swim_depth_m")
    for k in ("wade_mult", "swim_mult"):
        if not 0 < c.num(tn, k, positive=True) <= 1:
            c.fail(f"terrain.{k} must be in (0, 1]")
    bd = c.obj(b, "body")
    c.num(bd, "player_radius_m", positive=True)
    c.num(bd, "mob_radius_m", positive=True)
    wd = c.obj(b, "world")
    c.num(wd, "day_s", positive=True)
    c.num(wd, "time_sync_s", positive=True)
    ph = c.obj(wd, "phases")
    if set(ph) != {"dawn", "day", "dusk", "night"}:
        c.fail("world.phases must have exactly dawn, day, dusk, night")
    if not 0 < c.num(ph, "dawn", min_=0) < c.num(ph, "day", min_=0) < c.num(ph, "dusk", min_=0) < c.num(ph, "night") < 1:
        c.fail("world.phases must satisfy 0 < dawn < day < dusk < night < 1 (night wraps midnight)")
    dk = c.obj(b, "deck")
    c.num(dk, "level_band_m", positive=True)
    if not 0 < c.num(dk, "max_slope_deg") < 90:
        c.fail("deck.max_slope_deg must be in (0, 90)")
    fl = c.obj(b, "fall")
    for k in ("safe_m", "gravity", "terminal_mps"):
        c.num(fl, k, positive=True)
    for k in ("per_m_pct", "immune_s"):
        c.num(fl, k, min_=0)
    if not 0 <= c.num(fl, "cap_pct") <= 1:
        c.fail("fall.cap_pct must be in [0, 1]")
    if c.num(fl, "min_hp", min_=1) != int(fl["min_hp"]):
        c.fail("fall.min_hp must be an integer")
    if not 0 < c.num(fl, "air_control") <= 1:
        c.fail("fall.air_control must be in (0, 1]")
    _check_environment(c, wd, "world")
    lc = c.obj(b, "loot")
    c.num(lc, "despawn_s", positive=True)
    c.num(lc, "pickup_range_m", positive=True)
    if c.num(lc, "max_piles", positive=True) != int(lc["max_piles"]):
        c.fail("loot.max_piles must be an integer")
    ch = c.obj(b, "chat")
    for k in ("say_range_m", "max_len", "rate_count", "rate_window_s"):
        c.num(ch, k, positive=True)
    pt = c.obj(b, "party")
    for k in ("size", "invite_ttl_s", "offline_grace_s", "share_range_m", "update_hz", "dungeon_expel_s"):
        c.num(pt, k, positive=True)
    c.num(pt, "xp_bonus_per_member", min_=0)
    rd = c.obj(b, "raid")
    for k in ("size", "group_size"):
        if c.num(rd, k, positive=True) != int(rd[k]):
            c.fail(f"raid.{k} must be an integer")
    if rd["size"] <= pt["size"] or rd["group_size"] > rd["size"]:
        c.fail("raid.size must exceed party.size and be at least raid.group_size")
    tr = c.obj(b, "trade")
    for k in ("request_range_m", "cancel_range_m", "request_ttl_s", "max_items"):
        c.num(tr, k, positive=True)
    if tr["cancel_range_m"] < tr["request_range_m"]:
        c.fail("trade.cancel_range_m must be >= request_range_m")
    pv = c.obj(b, "pvp")
    c.num(pv, "damage_mult", positive=True)
    c.num(pv, "kill_gold", min_=0)
    c.num(pv, "same_victim_cooldown_s", min_=0)
    c.num(pv, "max_level_diff", min_=0)
    ar = c.obj(b, "arena")
    c.text(ar, "region")
    modes = c.obj(ar, "modes")
    if not modes or any(isinstance(v, bool) or not isinstance(v, int) or v < 1 for v in modes.values()):
        c.fail("arena.modes must map mode names to team sizes >= 1")
    for k in ("start_rating", "k", "level", "window_start", "window_max", "window_grow_s", "accept_s", "countdown_s",
              "round_s", "return_s"):
        c.num(ar, k, positive=True)
    if ar["window_max"] < ar["window_start"]:
        c.fail("arena.window_max must be >= window_start")
    c.obj(ar, "gear")
    c.num(b, "aoi_radius_m", positive=True)


def _check_attack_shape(c: _Checker, d: dict[str, Any]) -> None:
    shape = c.text(d, "shape")
    if shape not in SHAPES:
        c.fail(f"unknown shape '{shape}'")
    c.num(d, "range", min_=0)
    if "move_mult" in d and not 0 < c.num(d, "move_mult", positive=True) <= 1:
        c.fail("'move_mult' must be in (0, 1]")
    if shape == "melee_arc":
        c.num(d, "range", positive=True)
        if not 0 < c.num(d, "angle_deg", positive=True) <= 360:
            c.fail("'angle_deg' must be in (0, 360]")
        if "max_targets" in d and c.num(d, "max_targets", positive=True) != int(d["max_targets"]):
            c.fail("'max_targets' must be an integer")
    elif shape == "projectile":
        c.num(d, "range", positive=True)
        c.num(d, "speed", positive=True)
        if "pierce" in d and c.num(d, "pierce", positive=True) != int(d["pierce"]):
            c.fail("'pierce' must be an integer")
    elif shape == "circle":
        c.num(d, "radius", positive=True)


def _check_classes(classes: dict[str, Any], abilities: dict[str, Any]) -> None:
    for cid, cls in classes.items():
        c = _Checker("classes.json", cid)
        if not isinstance(cls, dict):
            c.fail("must be an object")
        c.text(cls, "role")
        c.text(cls, "weapon")
        if c.text(cls, "attack_attribute") not in ATTRS:
            c.fail(f"'attack_attribute' must be one of {list(ATTRS)}")
        c.attr_map(cls, "base_attributes")
        weights = c.attr_map(cls, "growth_weights")
        if abs(sum(weights.values()) - 1.0) > 1e-6:
            c.fail("'growth_weights' must sum to 1")
        if cls.get("dodge_style") not in DODGE_STYLES:
            c.fail(f"'dodge_style' must be one of {list(DODGE_STYLES)}")
        ba = c.obj(cls, "basic_attack")
        _check_attack_shape(c, ba)
        c.num(ba, "interval_s", positive=True)
        c.num(ba, "skill_pct", positive=True)
        for wtype, wb in (cls.get("weapon_basic") or {}).items():
            wc = _Checker("classes.json", f"{cid}.weapon_basic.{wtype}")
            _check_attack_shape(wc, wb)
            wc.num(wb, "interval_s", positive=True)
            wc.num(wb, "skill_pct", positive=True)
        ids = cls.get("abilities")
        if not isinstance(ids, list) or len(ids) != SKILL_SLOTS:
            c.fail(f"'abilities' must list exactly {SKILL_SLOTS} ability ids (ab1..ab{SKILL_SLOTS})")
        slots = [*ids, cls.get("rmb")]
        if len(set(slots)) != len(slots):
            c.fail("'rmb' and 'abilities' must be distinct ability ids")
        for aid in slots:
            if aid not in abilities:
                c.fail(f"unknown ability '{aid}'")
            if abilities[aid].get("class") != cid:
                c.fail(f"ability '{aid}' belongs to class '{abilities[aid].get('class')}'")


def _check_effects(c: _Checker, effects: Any) -> None:
    if not isinstance(effects, list):
        c.fail("'effects' must be a list")
    for e in effects:
        if not isinstance(e, dict) or e.get("type") not in EFFECTS:
            c.fail(f"effect type must be one of {list(EFFECTS)}")
        c.num(e, EFFECTS[e["type"]], positive=True)


def _check_mob_ability(c: _Checker, ab: dict[str, Any]) -> None:
    """Mob abilities (S-022): telegraphed circle/cone/line (windup 'telegraph_s', then resolve) or a projectile."""
    if ab["owner"] != "mob":
        c.fail("'owner' must be 'mob'")
    c.num(ab, "cooldown_s", positive=True)
    c.num(ab, "range", positive=True)
    c.num(ab, "skill_pct", positive=True)
    _check_effects(c, ab.get("effects"))
    shape = c.text(ab, "shape")
    if shape not in MOB_SHAPES:
        c.fail(f"mob ability shape must be one of {list(MOB_SHAPES)}")
    if shape == "projectile":
        c.num(ab, "speed", positive=True)
        c.num(ab, "cast_time_s", min_=0)
        return
    c.num(ab, "telegraph_s", positive=True)
    if shape == "circle":
        c.num(ab, "radius", positive=True)
        if ab.get("center", "target") not in ("target", "self"):
            c.fail("'center' must be 'target' or 'self'")
    elif shape == "cone":
        if not 0 < c.num(ab, "angle_deg", positive=True) <= 360:
            c.fail("'angle_deg' must be in (0, 360]")
    else:
        c.num(ab, "width", positive=True)


def _check_abilities(abilities: dict[str, Any], classes: dict[str, Any]) -> None:
    for aid, ab in abilities.items():
        c = _Checker("abilities.json", aid)
        if not isinstance(ab, dict):
            c.fail("must be an object")
        if "owner" in ab:
            _check_mob_ability(c, ab)
            continue
        if c.text(ab, "class") not in classes:
            c.fail(f"unknown class '{ab['class']}'")
        c.text(ab, "slot_hint")
        c.num(ab, "cooldown_s", positive=True)
        c.num(ab, "cast_time_s", min_=0)
        _check_attack_shape(c, ab)
        if ("skill_pct" in ab) == ("heal_pct" in ab):
            c.fail("exactly one of 'skill_pct' or 'heal_pct' is required")
        c.num(ab, "skill_pct" if "skill_pct" in ab else "heal_pct", positive=True)
        _check_effects(c, ab.get("effects"))


def _check_mobs(mobs: dict[str, Any], abilities: dict[str, Any]) -> None:
    for mid, mob in mobs.items():
        c = _Checker("mobs.json", mid)
        if not isinstance(mob, dict):
            c.fail("must be an object")
        c.text(mob, "rig")
        c.text(mob, "model")
        if mob.get("rank") not in ("normal", "elite", "boss"):
            c.fail("'rank' must be 'normal', 'elite' or 'boss'")
        if "scale" in mob:
            c.num(mob, "scale", positive=True)
        for k in ("keep_range_m", "pack_radius_m", "give_up_m"):
            if k in mob:
                c.num(mob, k, positive=True)
        if "attack_windup_s" in mob:
            c.num(mob, "attack_windup_s", min_=0)
        ids = mob.get("abilities")
        if not isinstance(ids, list):
            c.fail("'abilities' must be a list")
        for aid in ids:
            if abilities.get(aid, {}).get("owner") != "mob":
                c.fail(f"'{aid}' is not a mob ability")
        if (mob["rank"] == "elite") != ("elite" in mob):
            c.fail("exactly the elite rank carries an 'elite' object")
        if "elite" in mob:
            ec = _Checker("mobs.json", f"{mid}: elite")
            el = ec.obj(mob, "elite")
            for k in ("hp_mult", "dmg_mult", "xp_mult", "loot_mult"):
                if ec.num(el, k, positive=True) < 1:
                    ec.fail(f"'{k}' must be >= 1")
        for k in ("level", "hp", "attack", "move_speed_mps", "aggro_radius_m", "leash_radius_m",
                  "attack_range_m", "attack_interval_s", "respawn_s"):
            c.num(mob, k, positive=True)
        c.num(mob, "defense", min_=0)
        c.num(mob, "xp_reward", min_=0)
        if "loot_table" in mob:
            c.text(mob, "loot_table")
        if mob["leash_radius_m"] < mob["aggro_radius_m"]:
            c.fail("'leash_radius_m' must be >= 'aggro_radius_m'")
        if "variant_of" in mob:
            base = mobs.get(mob["variant_of"])
            if base is None or "variant_of" in base:
                c.fail("'variant_of' must name a mob that is not itself a variant")
            if any(mob.get(k) != base.get(k) for k in ("model", "rig", "rank", "abilities")):
                c.fail("a variant keeps its base mob's model, rig, rank and abilities")


def _span(c: _Checker, v: Any, what: str) -> tuple[float, float]:
    ok = isinstance(v, list) and len(v) == 2 and all(isinstance(n, (int, float)) and not isinstance(n, bool) and n >= 0 for n in v)
    if not ok or v[0] > v[1]:
        c.fail(f"{what} must be [min, max] with 0 <= min <= max")
    return v[0], v[1]


def _check_items(items: dict[str, Any], classes: dict[str, Any]) -> None:
    c = _Checker("items.json", "")
    c.num(items, "ilvl_scale", min_=0)
    tiers = c.obj(items, "tiers")
    prev_hi = 0
    for tid, tier in tiers.items():
        tc = _Checker("items.json", f"tiers.{tid}")
        lo, hi = _span(tc, tier.get("levels") if isinstance(tier, dict) else None, "'levels'")
        if lo < 1 or lo <= prev_hi:
            tc.fail("'levels' must start at 1 or above and not overlap the previous tier")
        prev_hi = hi
    if not tiers:
        c.fail("'tiers' must not be empty")
    types = c.obj(items, "types")
    for tid, t in types.items():
        tc = _Checker("items.json", f"types.{tid}")
        if tc.text(t, "slot") not in SLOTS:
            tc.fail(f"unknown slot '{t['slot']}'")
        if "class" in t and t["class"] not in classes:
            tc.fail(f"unknown class '{t['class']}'")
        if "two_handed" in t and (t["two_handed"] is not True or t["slot"] != "weapon"):
            tc.fail("'two_handed' must be true and only on a weapon type")
    rarities = c.obj(items, "rarities")
    if list(rarities) != list(RARITIES):
        c.fail(f"'rarities' must be exactly {list(RARITIES)} in that order")
    for i, (rid, r) in enumerate(rarities.items()):
        rc = _Checker("items.json", f"rarities.{rid}")
        if rc.num(r, "affixes", min_=0) != i:
            rc.fail(f"'affixes' must be {i}")
        rc.num(r, "weight", min_=0)
        rc.num(r, "sell_mult", positive=True)
        if not isinstance(r.get("color"), str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", r["color"]):
            rc.fail("'color' must be '#rrggbb'")
    if not any(r["weight"] > 0 for r in rarities.values()):
        c.fail("at least one rarity needs a positive weight")
    pool = c.obj(items, "affixes")
    if len(pool) < rarities["legendary"]["affixes"]:
        c.fail("affix pool is smaller than the legendary affix count")
    for stat, a in pool.items():
        ac = _Checker("items.json", f"affixes.{stat}")
        if stat not in ITEM_STATS:
            ac.fail(f"unknown stat '{stat}'")
        if ac.num(a, "decimals", min_=0) != int(a["decimals"]):
            ac.fail("'decimals' must be an integer")
        ranges = ac.obj(a, "tiers")
        if set(ranges) != set(tiers):
            ac.fail("'tiers' must have a range for every tier")
        prev = -1.0
        for tid in tiers:
            lo, hi = _span(ac, ranges[tid], f"tier {tid} range")
            if lo <= prev:
                ac.fail(f"tier {tid} range overlaps the previous tier")
            prev = hi
    for bid, b in c.obj(items, "bases").items():
        bc = _Checker("items.json", f"bases.{bid}")
        if not isinstance(b, dict):
            bc.fail("must be an object")
        bc.text(b, "name")
        if "kind" in b:
            if b["kind"] != "material":
                bc.fail("'kind' must be 'material'")
            if bc.num(b, "stack", positive=True) != int(b["stack"]) or b["stack"] < 2:
                bc.fail("'stack' must be an integer >= 2")
            bc.text(b, "model")
            bc.num(b, "sell_value", min_=0)
            if b.get("quest_item", True) is not True:
                bc.fail("'quest_item' must be true")
            continue
        slot, typ = bc.text(b, "slot"), bc.text(b, "type")
        if slot not in SLOTS:
            bc.fail(f"unknown slot '{slot}'")
        if typ not in types or types[typ]["slot"] != slot:
            bc.fail(f"type '{typ}' is unknown or does not fit slot '{slot}'")
        if str(b.get("tier")) not in tiers:
            bc.fail("unknown tier")
        lo, hi = tiers[str(b["tier"])]["levels"]
        if bc.num(b, "req_level", positive=True) != int(b["req_level"]) or not lo <= b["req_level"] <= hi:
            bc.fail(f"'req_level' must be an integer within tier levels [{lo}, {hi}]")
        stats = bc.obj(b, "stats")
        if not stats:
            bc.fail("'stats' must not be empty")
        for s in stats:
            if s not in ITEM_STATS:
                bc.fail(f"unknown stat '{s}'")
            bc.num(stats, s, positive=True)
        bc.text(b, "model")
        bc.num(b, "sell_value", min_=0)
        if b.get("unique", False) is True:
            fixed = b.get("affixes")
            if not isinstance(fixed, list) or not fixed:
                bc.fail("unique items need a non-empty 'affixes' list")
            for fx in fixed:
                if not isinstance(fx, dict) or fx.get("stat") not in ITEM_STATS:
                    bc.fail("fixed affix needs a known 'stat'")
                bc.num(fx, "value", positive=True)
        elif "unique" in b or "affixes" in b:
            bc.fail("'unique' must be true and is required for fixed 'affixes'")


def drop_pool(items: Mapping[str, Any], level: int, slots: Any = None) -> list[str]:
    """Gear bases a mob of `level` can drop: non-unique, tier covers the level, req_level <= level, optional slot filter."""
    return sorted(
        bid for bid, b in items["bases"].items()
        if b.get("kind") != "material" and not b.get("unique") and b["req_level"] <= level
        and items["tiers"][str(b["tier"])]["levels"][0] <= level <= items["tiers"][str(b["tier"])]["levels"][1]
        and (not slots or b["slot"] in slots))


def _check_loot(loot: dict[str, Any], mobs: dict[str, Any], items: dict[str, Any]) -> None:
    for tid, t in loot.items():
        c = _Checker("loot.json", tid)
        if not isinstance(t, dict):
            c.fail("must be an object")
        if "gold" in t:
            _span(c, t["gold"], "'gold'")
        if "item_chance" in t and not 0 <= c.num(t, "item_chance", min_=0) <= 1:
            c.fail("'item_chance' must be in [0, 1]")
        gr = t.get("guaranteed")
        for w in (t.get("rarity_weights"), *([gr.get("rarity_weights")] if isinstance(gr, dict) else [])):
            if w is not None:
                if not isinstance(w, dict) or not set(w) <= set(RARITIES) or any(
                        isinstance(v, bool) or not isinstance(v, (int, float)) or v < 0 for v in w.values()) or not any(w.values()):
                    c.fail(f"'rarity_weights' must map rarities {list(RARITIES)} to non-negative numbers, at least one positive")
        if gr is not None:
            if not isinstance(gr, dict) or "rarity_weights" not in gr:
                c.fail("'guaranteed' needs 'rarity_weights'")
            if c.num(gr, "count", positive=True) != int(gr["count"]):
                c.fail("guaranteed 'count' must be an integer")
        uq = t.get("unique")
        if uq is not None:
            if not isinstance(uq, dict) or not 0 < c.num(uq, "chance", positive=True) <= 1:
                c.fail("unique 'chance' must be in (0, 1]")
            ub = uq.get("bases")
            if not isinstance(ub, list) or not ub or not all(items["bases"].get(b, {}).get("unique") is True for b in ub):
                c.fail("unique 'bases' must be a non-empty list of unique item bases")
        slots = t.get("slots")
        if slots is not None and (not isinstance(slots, list) or not set(slots) <= set(SLOTS)):
            c.fail(f"'slots' must be a list of {list(SLOTS)}")
        mats = t.get("materials", [])
        if not isinstance(mats, list):
            c.fail("'materials' must be a list")
        for m in mats:
            mb = items["bases"].get(m.get("base")) if isinstance(m, dict) else None
            if mb is None or mb.get("kind") != "material" or mb.get("quest_item"):
                c.fail("every 'materials' entry needs a known, non-quest material 'base'")
            if not 0 < c.num(m, "chance", positive=True) <= 1:
                c.fail("material 'chance' must be in (0, 1]")
            lo, hi = _span(c, m.get("qty"), "material 'qty'")
            if lo < 1 or lo != int(lo) or hi != int(hi):
                c.fail("material 'qty' must be integers >= 1")
    for mid, mob in mobs.items():
        t = mob.get("loot_table")
        if t is None:
            continue
        c = _Checker("mobs.json", mid)
        if t not in loot:
            c.fail(f"unknown loot_table '{t}'")
        if (loot[t].get("item_chance", 0) > 0 or "guaranteed" in loot[t]) and not drop_pool(items, mob["level"], loot[t].get("slots")):
            c.fail(f"loot_table '{t}' has no eligible items for level {mob['level']}")


def _check_economy(balance: dict[str, Any], items: dict[str, Any]) -> None:
    mats = {bid for bid, b in items["bases"].items() if b.get("kind") == "material"}
    c = _Checker("balance.json", "enhance")
    cfg = c.obj(balance, "enhance")
    max_level = c.num(cfg, "max_level", positive=True)
    c.num(cfg, "stat_pct_per_level", min_=0)
    levels = cfg.get("levels")
    if max_level != int(max_level) or not isinstance(levels, list) or len(levels) != max_level:
        c.fail("'levels' must be a list with exactly 'max_level' entries")
    prev = 1.0
    for i, lv in enumerate(levels):
        lc = _Checker("balance.json", f"enhance.levels[{i}]")
        if not isinstance(lv, dict):
            lc.fail("must be an object")
        s = lc.num(lv, "success", positive=True)
        if s > prev or s > 1:
            lc.fail("'success' must be <= 1 and must not rise above the previous level")
        prev = s
        if lc.num(lv, "gold", min_=0) != int(lv["gold"]):
            lc.fail("'gold' must be an integer")
        m = lc.obj(lv, "materials")
        for mid, n in m.items():
            if mid not in mats or isinstance(n, bool) or not isinstance(n, int) or n <= 0:
                lc.fail(f"'materials' must map material ids {sorted(mats)} to positive integers")
    sc = _Checker("balance.json", "salvage")
    sal = sc.obj(balance, "salvage")
    for mid, t in sal.items():
        mc = _Checker("balance.json", f"salvage.{mid}")
        if mid not in mats:
            mc.fail("unknown material")
        for key, ids in (("tier", items["tiers"]), ("rarity", items["rarities"])):
            m = mc.obj(t, key)
            if set(m) != set(ids):
                mc.fail(f"'{key}' must have exactly {list(ids)}")
            for k in m:
                if mc.num(m, k, min_=0) != int(m[k]):
                    mc.fail(f"'{key}.{k}' must be an integer")


NPC_ROLES = ("vendor", "crafter", "enhancer", "trainer", "quest_giver")


def _check_npcs(npcs: dict[str, Any], regions: dict[str, Any], items: dict[str, Any]) -> None:
    for nid, n in npcs.items():
        c = _Checker("npcs.json", nid)
        if not isinstance(n, dict):
            c.fail("must be an object")
        c.text(n, "name")
        c.text(n, "model")
        reg = regions.get(c.text(n, "region"))
        if reg is None:
            c.fail(f"unknown region '{n['region']}'")
        x, z = _pair(c, n, "pos")
        (x0, z0), (x1, z1) = reg["bounds"]["min"], reg["bounds"]["max"]
        if not (x0 <= x <= x1 and z0 <= z <= z1):
            c.fail("'pos' must be inside the region bounds")
        c.num(n, "yaw")
        roles = n.get("roles")
        if not isinstance(roles, list) or not roles or len(set(roles)) != len(roles) or not set(roles) <= set(NPC_ROLES):
            c.fail(f"'roles' must be a non-empty list of distinct values from {list(NPC_ROLES)}")
        if "radius" in n:
            c.num(n, "radius", positive=True)
        if "dialog" in n:
            c.text(n, "dialog")
        stock = n.get("stock", [])
        if stock and "vendor" not in roles:
            c.fail("only vendors can have 'stock'")
        if not isinstance(stock, list):
            c.fail("'stock' must be a list")
        for i, s in enumerate(stock):
            sc = _Checker("npcs.json", f"{nid}: stock[{i}]")
            if not isinstance(s, dict):
                sc.fail("must be an object")
            base = items["bases"].get(sc.text(s, "base"))
            if base is None:
                sc.fail(f"unknown base '{s['base']}'")
            if s.get("rarity") not in items["rarities"]:
                sc.fail("unknown rarity")
            if base.get("kind") == "material" and s["rarity"] != "common":
                sc.fail("materials are sold as 'common'")
            if base.get("unique"):
                sc.fail("unique items cannot be sold")
            if sc.num(s, "price", positive=True) != int(s["price"]):
                sc.fail("'price' must be an integer")


QUEST_TYPES = ("main", "side", "daily")


def _int(c: _Checker, d: dict[str, Any], key: str, *, min_: int) -> int:
    if c.num(d, key, min_=min_) != int(d[key]):
        c.fail(f"'{key}' must be an integer")
    return d[key]


def _check_quest_objective(c: _Checker, o: Any, npcs: dict[str, Any], mobs: dict[str, Any],
                           areas: frozenset[str], items: dict[str, Any]) -> None:
    if not isinstance(o, dict):
        c.fail("must be an object")
    t = o.get("type")
    if t == "kill":
        if c.text(o, "mob") not in mobs:
            c.fail(f"unknown mob '{o['mob']}'")
        _int(c, o, "count", min_=1)
    elif t == "collect":
        base = items["bases"].get(c.text(o, "item"))
        if base is None or not base.get("quest_item"):
            c.fail(f"'{o['item']}' is not a quest item base")
        _int(c, o, "count", min_=1)
        sources = o.get("from")
        if not isinstance(sources, list) or not sources:
            c.fail("'from' must be a non-empty list of {mob, chance}")
        for s in sources:
            if not isinstance(s, dict) or s.get("mob") not in mobs:
                c.fail("'from' entries need a known 'mob'")
            if not 0 < c.num(s, "chance") <= 1:
                c.fail("'chance' must be in (0, 1]")
    elif t == "talk":
        if c.text(o, "npc") not in npcs:
            c.fail(f"unknown npc '{o['npc']}'")
    elif t == "explore":
        if c.text(o, "zone") not in areas:
            c.fail(f"unknown area zone '{o['zone']}'")
    elif t == "clear_dungeon":
        c.text(o, "dungeon")
    elif t == "pvp_kill":
        if c.text(o, "zone") not in areas:
            c.fail(f"unknown area zone '{o['zone']}'")
        _int(c, o, "count", min_=1)
    else:
        c.fail("objective 'type' must be kill, collect, talk, explore, clear_dungeon or pvp_kill")


def _check_reward_items(c: _Checker, lst: Any, key: str, items: dict[str, Any]) -> None:
    if not isinstance(lst, list):
        c.fail(f"'{key}' must be a list")
    for it in lst:
        base = items["bases"].get(it.get("base")) if isinstance(it, dict) else None
        if base is None or base.get("kind") == "material":
            c.fail(f"'{key}' entries need a known gear 'base'")
        if it.get("rarity") not in items["rarities"]:
            c.fail(f"'{key}' entries need a known 'rarity'")


def _check_quests(quests: dict[str, Any], npcs: dict[str, Any], mobs: dict[str, Any],
                  areas: frozenset[str], items: dict[str, Any]) -> None:
    for qid, q in quests.items():
        c = _Checker("quests.json", qid)
        if not isinstance(q, dict):
            c.fail("must be an object")
        c.text(q, "name")
        _check_parked(c, q)
        if q.get("type") not in QUEST_TYPES:
            c.fail(f"'type' must be one of {list(QUEST_TYPES)}")
        for key in ("giver", "turn_in"):
            if key in q or key == "giver":
                n = npcs.get(c.text(q, key))
                if n is None or "quest_giver" not in n["roles"]:
                    c.fail(f"'{key}' must be a quest_giver npc")
        _int(c, q, "min_level", min_=1)
        pre = q.get("prerequisites", [])
        if not isinstance(pre, list) or any(p not in quests or p == qid for p in pre):
            c.fail("'prerequisites' must list other known quest ids")
        objs = q.get("objectives")
        if not isinstance(objs, list) or not objs:
            c.fail("'objectives' must be a non-empty list")
        for i, o in enumerate(objs):
            _check_quest_objective(_Checker("quests.json", f"{qid}: objectives[{i}]"), o, npcs, mobs, areas, items)
        rw = c.obj(q, "rewards")
        c.num(rw, "xp", min_=0)
        c.num(rw, "gold", min_=0)
        _check_reward_items(c, rw.get("items", []), "items", items)
        _check_reward_items(c, rw.get("choices", []), "choices", items)
        d = c.obj(q, "dialog")
        for k in ("offer", "progress", "complete"):
            c.text(d, k)
    for qid in quests:
        seen, stack = set(), [qid]
        while stack:
            cur = stack.pop()
            for p in quests[cur].get("prerequisites", []):
                if p == qid:
                    raise DataError(f"quests.json: {qid}: prerequisite cycle")
                if p not in seen:
                    seen.add(p)
                    stack.append(p)


def _check_recipes(recipes: dict[str, Any], items: dict[str, Any]) -> None:
    for rid, r in recipes.items():
        c = _Checker("recipes.json", rid)
        if not isinstance(r, dict):
            c.fail("must be an object")
        c.text(r, "name")
        if r.get("station") != "crafter":
            c.fail("'station' must be 'crafter'")
        _int(c, r, "level", min_=1)
        _int(c, r, "gold", min_=0)
        res = c.obj(r, "result")
        base = items["bases"].get(c.text(res, "base"))
        if base is None:
            c.fail(f"unknown result base '{res['base']}'")
        if base.get("quest_item") or base.get("unique"):
            c.fail("quest items and unique items cannot be crafted")
        _int(c, res, "qty", min_=1)
        if base.get("kind") == "material":
            if "rarity" in res or "rarity_weights" in res:
                c.fail("a material result has no rarity")
        else:
            if res["qty"] != 1:
                c.fail("gear results must have qty 1")
            if ("rarity" in res) == ("rarity_weights" in res):
                c.fail("gear needs exactly one of 'rarity' or 'rarity_weights'")
            if "rarity" in res and res["rarity"] not in items["rarities"]:
                c.fail("unknown rarity")
            w = res.get("rarity_weights")
            if w is not None and (not isinstance(w, dict) or not w or not set(w) <= set(RARITIES) or any(
                    isinstance(v, bool) or not isinstance(v, (int, float)) or v <= 0 for v in w.values())):
                c.fail(f"'rarity_weights' must map rarities {list(RARITIES)} to positive numbers")
            if base["req_level"] > r["level"]:
                c.fail("recipe level must be >= the result's req_level")
        inputs = r.get("inputs")
        if not isinstance(inputs, list) or not inputs:
            c.fail("'inputs' must be a non-empty list")
        seen = set()
        for i in inputs:
            ib = items["bases"].get(i.get("base")) if isinstance(i, dict) else None
            if ib is None or ib.get("kind") != "material" or ib.get("quest_item"):
                c.fail("every input must be a known, non-quest material")
            _int(c, i, "qty", min_=1)
            if i["base"] in seen or i["base"] == res["base"]:
                c.fail("inputs must be distinct and differ from the result")
            seen.add(i["base"])


def _check_sets(sets: dict[str, Any], items: dict[str, Any]) -> None:
    owner: dict[str, str] = {}
    for sid, s in sets.items():
        c = _Checker("sets.json", sid)
        if not isinstance(s, dict):
            c.fail("must be an object")
        c.text(s, "name")
        pieces = s.get("pieces")
        if not isinstance(pieces, list) or len(pieces) < 2:
            c.fail("'pieces' must be a list of at least 2 base ids")
        slots = []
        for bid in pieces:
            b = items["bases"].get(bid) if isinstance(bid, str) else None
            if b is None or "slot" not in b:
                c.fail(f"unknown gear base '{bid}'")
            if bid in owner:
                c.fail(f"base '{bid}' is already in set '{owner[bid]}'")
            owner[bid] = sid
            slots.append(b["slot"])
        if len(set(slots)) != len(slots):
            c.fail("'pieces' must occupy distinct slots")
        bonuses = c.obj(s, "bonuses")
        if not bonuses:
            c.fail("'bonuses' must not be empty")
        for n, bonus in bonuses.items():
            if not n.isdigit() or not 2 <= int(n) <= len(pieces):
                c.fail(f"bonus threshold '{n}' must be an integer in [2, {len(pieces)}]")
            if not isinstance(bonus, dict) or not bonus:
                c.fail(f"bonus '{n}' must be a non-empty object")
            for stat in bonus:
                if stat not in ITEM_STATS:
                    c.fail(f"bonus '{n}': unknown stat '{stat}'")
                c.num(bonus, stat, positive=True)


def _load_json(path: Path) -> dict[str, Any]:
    try:
        obj = json.loads(path.read_text(encoding="utf-8"))
    except OSError as e:
        raise DataError(f"{path.name}: cannot read ({e.strerror})") from e
    except ValueError as e:
        raise DataError(f"{path.name}: invalid JSON ({e})") from e
    if not isinstance(obj, dict):
        raise DataError(f"{path.name}: top level must be an object")
    return {k: v for k, v in obj.items() if not k.startswith("_")}


def _pair(c: _Checker, d: dict[str, Any], key: str, *, positive: bool = False) -> tuple[float, float]:
    v = d.get(key)
    if key not in d:
        c.fail(f"missing field '{key}'")
    ok = (
        isinstance(v, list) and len(v) == 2
        and all(isinstance(n, (int, float)) and not isinstance(n, bool) for n in v)
    )
    if not ok or (positive and min(v) <= 0):
        c.fail(f"'{key}' must be a pair of {'positive ' if positive else ''}numbers")
    return v[0], v[1]


GROUND_TILES = frozenset({
    "terrain_grass_01", "terrain_grass_02", "terrain_cobble_01", "terrain_dirt_road_01",
    "terrain_dirt_01", "terrain_path_01", "terrain_crypt_floor_01", "terrain_bastion_floor_01",
    "terrain_sanctum_floor_01", "terrain_arena_sand_01", "terrain_ember_ground_01",
})


def _check_regions(regions: dict[str, Any], mobs: dict[str, Any]) -> None:
    for rid, reg in regions.items():
        c = _Checker("regions", rid)
        if reg.get("id") != rid:
            c.fail(f"'id' must equal the file name '{rid}'")
        b = c.obj(reg, "bounds")
        (x0, z0), (x1, z1) = _pair(c, b, "min"), _pair(c, b, "max")
        if x0 >= x1 or z0 >= z1:
            c.fail("bounds.min must be below bounds.max")

        def inside(p: tuple[float, float]) -> bool:
            return x0 <= p[0] <= x1 and z0 <= p[1] <= z1

        spawn, respawn = _pair(c, reg, "spawn"), _pair(c, reg, "respawn")
        if not inside(spawn) or not inside(respawn):
            c.fail("spawn and respawn must be inside bounds")
        if "ground" in reg and reg["ground"] not in GROUND_TILES:
            c.fail(f"'ground' must be one of {sorted(GROUND_TILES)}")
        roads = reg.get("roads", [])
        if not isinstance(roads, list):
            c.fail("'roads' must be a list")
        for i, rd in enumerate(roads):
            rc = _Checker("regions", f"{rid}: roads[{i}]")
            if not isinstance(rd, dict):
                rc.fail("must be an object")
            if rd.get("tile") not in GROUND_TILES:
                rc.fail(f"'tile' must be one of {sorted(GROUND_TILES)}")
            if not inside(_pair(rc, rd, "from")) or not inside(_pair(rc, rd, "to")):
                rc.fail("'from' and 'to' must be inside bounds")
            rc.num(rd, "width", positive=True)
        decor = reg.get("decor", [])
        if not isinstance(decor, list):
            c.fail("'decor' must be a list")
        for i, dc in enumerate(decor):
            dcc = _Checker("regions", f"{rid}: decor[{i}]")
            if not isinstance(dc, dict):
                dcc.fail("must be an object")
            dcc.text(dc, "prop")
            dcc.num(dc, "yaw")
            dcc.num(dc, "scale", positive=True)
            if not inside(_pair(dcc, dc, "pos")):
                dcc.fail("'pos' must be inside bounds")
        if not isinstance(reg.get("dev", False), bool):
            c.fail("'dev' must be true or false")
        if not isinstance(reg.get("requires_world", False), bool):
            c.fail("'requires_world' must be true or false")
        env = reg.get("environment", {})
        if not isinstance(env, dict) or set(env) - {"fixed_time", "weather_enabled"}:
            c.fail("'environment' must be an object with only fixed_time / weather_enabled")
        _check_environment(c, env, "environment")
        if "terrain" in reg and (not isinstance(reg["terrain"], str) or not re.fullmatch(r"[a-z0-9_]+", reg["terrain"])):
            c.fail("'terrain' must name a folder under shared/world/")
        if "terrain" in reg and reg.get("instance"):
            c.fail("a terrain region must be a normal region")
        obstacles = reg.get("obstacles")
        if not isinstance(obstacles, list):
            c.fail("'obstacles' must be a list")
        for i, ob in enumerate(obstacles):
            oc = _Checker("regions", f"{rid}: obstacles[{i}]")
            if not isinstance(ob, dict):
                oc.fail("must be an object")
            oc.text(ob, "prop")
            oc.num(ob, "yaw")
            oc.num(ob, "scale", positive=True)
            if not isinstance(ob.get("visual", True), bool):
                oc.fail("'visual' must be true or false")
            if not inside(_pair(oc, ob, "pos")):
                oc.fail("'pos' must be inside bounds")
            if ob.get("shape") == "circle":
                oc.num(ob, "radius", positive=True)
            elif ob.get("shape") == "box":
                _pair(oc, ob, "size", positive=True)
            else:
                oc.fail("'shape' must be 'circle' or 'box'")
        spawns = reg.get("mob_spawns")
        if not isinstance(spawns, list):
            c.fail("'mob_spawns' must be a list")
        for i, sp in enumerate(spawns):
            sc = _Checker("regions", f"{rid}: mob_spawns[{i}]")
            if not isinstance(sp, dict):
                sc.fail("must be an object")
            if sc.text(sp, "mob") not in mobs:
                sc.fail(f"unknown mob '{sp['mob']}'")
            if not inside(_pair(sc, sp, "pos")):
                sc.fail("'pos' must be inside bounds")
            if sc.num(sp, "count", positive=True) != int(sp["count"]):
                sc.fail("'count' must be an integer")
            sc.num(sp, "radius", min_=0)
            _check_parked(sc, sp)
        if "boss_spawn" in reg:
            bs = c.obj(reg, "boss_spawn")
            c.text(bs, "boss")
            if not reg.get("instance") or not inside(_pair(c, bs, "pos")):
                c.fail("'boss_spawn' belongs in an instance template, with 'pos' inside bounds")
        inst = reg.get("instance", False)
        if not isinstance(inst, bool):
            c.fail("'instance' must be true or false")
        if inst and reg.get("waypoints"):
            c.fail("an instance template cannot have waypoints")
        if "arena" in reg:
            if not inst or spawns:
                c.fail("an arena template must be an instance without mob_spawns")
            starts = c.obj(reg, "arena").get("team_starts")
            if not isinstance(starts, list) or len(starts) != 2 or len(starts[0]) != len(starts[1]) or not starts[0]:
                c.fail("arena.team_starts must be two equally long, non-empty lists of [x, z]")
            for team in starts:
                for st in team:
                    if not inside(_pair(c, {"s": st}, "s")):
                        c.fail("arena start points must be inside bounds")
        if inst and not reg.get("exits") and "arena" not in reg:
            c.fail("an instance template needs at least one exit (leaving the dungeon)")
        if reg.get("exits") and not inst:
            c.fail("only an instance template has exits (leaving the dungeon)")
        for key in ("exits", "waypoints"):
            items = reg.get(key, [])
            if not isinstance(items, list):
                c.fail(f"'{key}' must be a list")
            for i, it in enumerate(items):
                ic = _Checker("regions", f"{rid}: {key}[{i}]")
                if not isinstance(it, dict):
                    ic.fail("must be an object")
                ic.text(it, "id")
                if not inside(_pair(ic, it, "pos")):
                    ic.fail("'pos' must be inside bounds")
                ic.num(it, "radius", positive=True)
            if len({it["id"] for it in items}) != len(items):
                c.fail(f"duplicate {key} id")
    wp_ids = [w["id"] for reg in regions.values() for w in reg.get("waypoints", [])]
    if len(set(wp_ids)) != len(wp_ids):
        raise DataError("regions: waypoint ids must be unique across all regions")
    if "haelion" not in regions or regions["haelion"].get("dev"):
        raise DataError("regions: 'haelion' (the world, the default entry region) is required and not dev-only")
    for rid, reg in regions.items():
        if reg.get("dev") and reg.get("instance"):
            raise DataError(f"regions: {rid}: an instance template cannot be dev-only")


def _check_weather(w: dict[str, Any], regions: dict[str, Any], areas_of: dict[str, frozenset[str]]) -> None:
    c = _Checker("weather.json", "")
    c.num(w, "transition_s", min_=0)
    kinds = c.obj(w, "kinds")
    if set(kinds) != set(WEATHER_KINDS):
        c.fail(f"'kinds' must be exactly {list(WEATHER_KINDS)}")
    for k, spec in kinds.items():
        kc = _Checker("weather.json", f"kinds.{k}")
        for key, lo, hi in (("duration_s", 1e-9, math.inf), ("intensity", 0, 1), ("wind", 0, 1)):
            rng = spec.get(key) if isinstance(spec, dict) else None
            if not isinstance(rng, list) or len(rng) != 2 or any(isinstance(v, bool) or not isinstance(v, (int, float)) for v in rng)                     or not lo <= rng[0] <= rng[1] <= hi:
                kc.fail(f"'{key}' must be [min, max] within {max(lo, 0)}..{hi if hi != math.inf else 'inf'}")

    def weights(wc: _Checker, d: Any) -> None:
        if not isinstance(d, dict) or set(d) - set(WEATHER_KINDS) or any(
                isinstance(v, bool) or not isinstance(v, (int, float)) or v < 0 for v in d.values()):
            wc.fail("weights must map weather kinds to numbers >= 0")

    seasons = c.obj(w, "seasons")
    if set(seasons) != set(SEASONS):
        c.fail(f"'seasons' must be exactly {list(SEASONS)}")
    for s, d in seasons.items():
        weights(_Checker("weather.json", f"seasons.{s}"), d)
    zones = c.obj(w, "zones")
    for zone, spec in zones.items():
        zc = _Checker("weather.json", f"zones.{zone}")
        if not isinstance(spec, dict) or spec.get("season") not in SEASONS:
            zc.fail(f"'season' must be one of {list(SEASONS)}")
        weights(zc, spec.get("weights", {}))
        if sum({**seasons[spec["season"]], **spec.get("weights", {})}.values()) <= 0:
            zc.fail("the weights must not all be 0")
    for rid, cfg in c.obj(w, "regions").items():
        rc = _Checker("weather.json", f"regions.{rid}")
        reg = regions.get(rid)
        if reg is None or reg.get("instance") or "terrain" not in reg:
            rc.fail("must be a normal region with a terrain")
        if rc.text(cfg, "default") not in zones:
            rc.fail("'default' must be a weather zone")
        areas = areas_of.get(reg["terrain"], frozenset())
        for area, zone in rc.obj(cfg, "areas").items():
            if area not in areas or zone not in zones:
                rc.fail(f"'areas.{area}': needs an area zone of the terrain and a weather zone")
    for rid, reg in regions.items():
        if not reg.get("instance") and rid not in w["regions"]:
            raise DataError(f"weather.json: region '{rid}' has no weather zones")


def _load_terrains(root: Path, regions: dict[str, Any], balance: dict[str, Any]) -> dict[str, Terrain]:
    """Terrain folders named by region JSON: next to the data folder (shared/world), else the repo's own copy."""
    tn = balance["terrain"]
    rules = TerrainRules(tn["max_slope_deg"], tn["shore_depth_m"], tn["wade_depth_m"], tn["swim_depth_m"],
                         tn["wade_mult"], tn["swim_mult"], tn["edge_margin_m"])
    out: dict[str, Terrain] = {}
    for rid, reg in regions.items():
        name = reg.get("terrain")
        if name is None or name in out:
            continue
        folder = next((p for p in (root.parent / "world" / name, Path(__file__).resolve().parents[4] / "shared" / "world" / name)
                       if p.is_dir()), None)
        if folder is None:
            raise DataError(f"regions: {rid}: terrain folder 'shared/world/{name}' not found")
        try:
            out[name] = Terrain.load(folder, rules)
        except TerrainError as e:
            raise DataError(f"regions: {rid}: {e}") from None
        decks, cap = out[name].decks, balance["deck"]["max_slope_deg"]
        if decks is not None and (steep := decks.steepest_deg()) > cap + 1e-6:
            raise DataError(f"regions: {rid}: decks.json has a surface of {steep:.1f} deg, above deck.max_slope_deg {cap}")
        b = reg["bounds"]
        if b["min"][0] < 0 or b["min"][1] < 0 or b["max"][0] > out[name].w * out[name].res                 or b["max"][1] > out[name].h * out[name].res:
            raise DataError(f"regions: {rid}: bounds exceed the terrain map")
    return out


BIOMES = ("meadow", "fields", "forest", "hills", "mountain", "volcanic", "city")


def _check_camps(camps: dict[str, Any], regions: dict[str, Any], mobs: dict[str, Any]) -> None:
    if not camps:
        return
    c = _Checker("camps.json", "")
    if bad := [r for r in camps.get("regions", ()) if r not in regions]:
        c.fail(f"unknown regions {bad}")
    for k in ("respawn_s", "level_tolerance"):
        c.num(camps, k, positive=True)
    for sec, keys in (("placement", ("cell_m", "wildlife_cell_m", "road_buffer_m", "safe_buffer_m", "poi_buffer_m",
                                     "mob_spawn_buffer_m", "water_buffer_m", "max_slope_deg")),
                      ("activation", ("activate_m", "deactivate_m", "check_ticks", "in_combat_s", "dawn_grace_s")),
                      ("elite", ("hp_mult", "dmg_mult", "xp_mult", "loot_mult")),
                      ("night", ("hp_mult", "dmg_mult", "loot_mult", "rarity_mult"))):
        o = c.obj(camps, sec)
        for k in keys:
            c.num(o, k, positive=True)
    pl, ac, el = camps["placement"], camps["activation"], camps["elite"]
    for k in ("jitter", "fill_chance", "night_extra_chance", "wildlife_fill_chance"):
        if not 0 <= c.num(pl, k, min_=0) <= 1:
            c.fail(f"placement.{k} must be in [0, 1]")
    if not 0 <= c.num(el, "chance", min_=0) <= 1:
        c.fail("elite.chance must be in [0, 1]")
    if ac["deactivate_m"] <= ac["activate_m"]:
        c.fail("activation.deactivate_m must exceed activate_m")
    gw = c.obj(el, "guaranteed_rarity_weights")
    if not set(gw) <= set(RARITIES) or not any(gw.values()):
        c.fail("elite.guaranteed_rarity_weights must map rarities to weights, one positive")
    if c.num(camps["night"], "tier_bonus", min_=0) != int(camps["night"]["tier_bonus"]):
        c.fail("night.tier_bonus must be an integer")
    tpls = c.obj(camps, "templates")
    for tid, t in tpls.items():
        tc = _Checker("camps.json", tid)
        _check_parked(tc, t)
        if t.get("kind") not in ("camp", "wildlife"):
            tc.fail("'kind' must be 'camp' or 'wildlife'")
        if not t.get("biomes") or not set(t["biomes"]) <= set(BIOMES):
            tc.fail(f"'biomes' must be a non-empty list of {list(BIOMES)}")
        lo, hi = _span(tc, t.get("size"), "'size'")
        if lo < 1 or hi != int(hi) or lo != int(lo):
            tc.fail("'size' must be integers >= 1")
        tiers = t.get("tiers")
        if not isinstance(tiers, list) or not tiers or any(m not in mobs for m in tiers):
            tc.fail("'tiers' must be a non-empty list of known mobs")
        if any(mobs[a]["level"] > mobs[b]["level"] for a, b in zip(tiers, tiers[1:])):
            tc.fail("'tiers' must rise in level")
        if t["kind"] == "wildlife" and not all("wildlife" in mobs[m] for m in tiers):
            tc.fail("wildlife tiers must be mobs with a 'wildlife' behaviour")
        if t["kind"] == "camp":
            if any("wildlife" in mobs[m] for m in tiers):
                tc.fail("camp tiers must not be wildlife")
            names = tc.obj(t, "elite_names")
            if not names.get("first") or not names.get("epithet"):
                tc.fail("'elite_names' needs non-empty 'first' and 'epithet' lists")
        if "weight" in t:
            tc.num(t, "weight", positive=True)
        if "respawn_s" in t:
            tc.num(t, "respawn_s", positive=True)
        if not isinstance(t.get("fixed_only", False), bool):
            tc.fail("'fixed_only' must be true or false")
    for mid, m in mobs.items():
        if m.get("wildlife", "flee") not in ("flee", "retaliate"):
            _Checker("mobs.json", mid).fail("'wildlife' must be 'flee' or 'retaliate'")


def _check_fixed_camps(camps: dict[str, Any], regions: dict[str, Any], mobs: dict[str, Any]) -> None:
    """Hand-placed camps of a region (`camps` list, world/camps.py `fixed_sites`): a camp template, one of its mobs, a size."""
    for rid, reg in regions.items():
        for i, cp in enumerate(reg.get("camps", ())):
            c = _Checker("regions", f"{rid}: camps[{i}]")
            t = camps.get("templates", {}).get(c.text(cp, "template"))
            if t is None or t["kind"] != "camp":
                c.fail(f"unknown camp template '{cp['template']}'")
            if c.text(cp, "mob") not in t["tiers"]:
                c.fail(f"mob '{cp['mob']}' is not a tier of template '{cp['template']}'")
            x0, z0, x1, z1 = *reg["bounds"]["min"], *reg["bounds"]["max"]
            px, pz = _pair(c, cp, "pos")
            if not (x0 <= px <= x1 and z0 <= pz <= z1):
                c.fail("'pos' must be inside bounds")
            if c.num(cp, "size", positive=True) != int(cp["size"]):
                c.fail("'size' must be an integer")
            if not isinstance(cp.get("elite", False), bool):
                c.fail("'elite' must be true or false")
            if "respawn_s" in cp:
                c.num(cp, "respawn_s", positive=True)


MECHANIC_KINDS = ("spread", "stack", "fixate")


def _check_mechanic(c: _Checker, m: Any, mobs: dict[str, Any]) -> None:
    """Team mechanics (S-031): spread / stack mark players, fixate sends an add after one; all repeat every_s."""
    if not isinstance(m, dict):
        c.fail("must be an object")
    if m.get("kind") not in MECHANIC_KINDS:
        c.fail(f"'kind' must be one of {list(MECHANIC_KINDS)}")
    for k in ("first_s", "every_s", "radius", "skill_pct"):
        c.num(m, k, positive=True)
    if m["kind"] == "fixate":
        if mobs.get(c.text(m, "mob"), {}).get("rank") != "normal":
            c.fail("'mob' must be a known normal mob")
        for k in ("count", "max_s", "contact_m"):
            c.num(m, k, positive=True)
        if m["count"] != int(m["count"]):
            c.fail("'count' must be an integer")
        return
    c.num(m, "delay_s", positive=True)
    if m["kind"] == "spread" and c.num(m, "per_players", positive=True) != int(m["per_players"]):
        c.fail("'per_players' must be an integer")


def _check_bosses(bosses: dict[str, Any], mobs: dict[str, Any], abilities: dict[str, Any]) -> None:
    for bid, b in bosses.items():
        c = _Checker("bosses.json", bid)
        if not isinstance(b, dict):
            c.fail("must be an object")
        if mobs.get(bid, {}).get("rank") != "boss":
            c.fail("needs a mob of the same id with rank 'boss'")
        c.num(b, "enrage_s", positive=True)
        if c.num(b, "enrage_dmg_mult", positive=True) < 1:
            c.fail("'enrage_dmg_mult' must be >= 1")
        if "scaling" in b:
            sc = c.obj(b, "scaling")
            for k in ("hp_per_extra_player", "dmg_per_extra_player"):
                c.num(sc, k, min_=0)
        phases = b.get("phases")
        if not isinstance(phases, list) or not phases:
            c.fail("'phases' must be a non-empty list")
        prev = 101.0
        for i, ph in enumerate(phases):
            pc = _Checker("bosses.json", f"{bid}: phases[{i}]")
            if not isinstance(ph, dict):
                pc.fail("must be an object")
            pct = pc.num(ph, "hp_pct", positive=True)
            if pct > 100 or pct >= prev or (i == 0 and pct != 100):
                pc.fail("'hp_pct' must start at 100 and strictly decrease")
            prev = pct
            ids = ph.get("abilities")
            if not isinstance(ids, list) or not ids or any(abilities.get(a, {}).get("owner") != "mob" for a in ids):
                pc.fail("'abilities' must be a non-empty list of mob abilities")
            for k in ("speed_mult", "dmg_mult", "cooldown_mult"):
                if k in ph:
                    pc.num(ph, k, positive=True)
            mechs = ph.get("mechanics", [])
            if not isinstance(mechs, list):
                pc.fail("'mechanics' must be a list")
            for j, mc in enumerate(mechs):
                _check_mechanic(_Checker("bosses.json", f"{bid}: phases[{i}].mechanics[{j}]"), mc, mobs)
            if "adds" in ph:
                ac = _Checker("bosses.json", f"{bid}: phases[{i}].adds")
                adds = ac.obj(ph, "adds")
                if mobs.get(ac.text(adds, "mob"), {}).get("rank") != "normal":
                    ac.fail("'mob' must be a known normal mob")
                if ac.num(adds, "count", positive=True) != int(adds["count"]):
                    ac.fail("'count' must be an integer")
                pos = adds.get("positions")
                if not isinstance(pos, list) or not pos:
                    ac.fail("'positions' must be a non-empty list of [x, z]")
                for p in pos:
                    _pair(ac, {"p": p}, "p")


def _check_dungeons(dungeons: dict[str, Any], regions: dict[str, Any], mobs: dict[str, Any],
                    bosses: dict[str, Any]) -> None:
    used: set[str] = set()
    for did, d in dungeons.items():
        c = _Checker("dungeons.json", did)
        if not isinstance(d, dict):
            c.fail("must be an object")
        c.text(d, "name")
        _check_parked(c, d)
        tpl = regions.get(c.text(d, "region"))
        if tpl is None or not tpl.get("instance"):
            c.fail(f"'region' must name an instance template region (got '{d['region']}')")
        if d["region"] in used:
            c.fail(f"region template '{d['region']}' is used by another dungeon")
        used.add(d["region"])
        for k in ("min_level", "max_players"):
            if c.num(d, k, positive=True) != int(d[k]):
                c.fail(f"'{k}' must be an integer")
        c.num(d, "empty_timeout_s", positive=True)
        if not isinstance(d.get("raid", False), bool):
            c.fail("'raid' must be true or false")
        if "min_players" in d and (c.num(d, "min_players", positive=True) != int(d["min_players"])
                                   or d["min_players"] > d["max_players"]):
            c.fail("'min_players' must be an integer between 1 and max_players")
        if d.get("raid") and ("boss" not in d or d["max_players"] <= 1):
            c.fail("a raid needs a boss and max_players above 1")
        if "trash_hp_mult" in d:
            mult = c.obj(d, "trash_hp_mult")
            if not mult or not set(mult) <= {"normal", "elite"}:
                c.fail("'trash_hp_mult' must map 'normal' and/or 'elite' to a multiplier")
            for rank in mult:
                c.num(mult, rank, min_=1)
        ent = c.obj(d, "entrance")
        reg = regions.get(c.text(ent, "region"))
        if reg is None or reg.get("instance"):
            c.fail(f"entrance region '{ent['region']}' must be a normal region")
        (x0, z0), (x1, z1) = reg["bounds"]["min"], reg["bounds"]["max"]
        pos, arrive = _pair(c, ent, "pos"), _pair(c, ent, "arrive")
        c.num(ent, "radius", positive=True)
        for p in (pos, arrive):
            if not (x0 <= p[0] <= x1 and z0 <= p[1] <= z1):
                c.fail("entrance 'pos' and 'arrive' must be inside the entrance region")
        if math.hypot(arrive[0] - pos[0], arrive[1] - pos[1]) <= ent["radius"]:
            c.fail("entrance 'arrive' must lie outside the entrance radius")
        if not tpl["mob_spawns"] and "boss" not in d:
            c.fail("a dungeon needs mob spawns or a boss to be clearable")
        spawned = tpl.get("boss_spawn", {}).get("boss")
        if d.get("boss") != spawned:
            c.fail(f"'boss' ({d.get('boss')}) must match the template's boss_spawn ({spawned})")
        if "boss" in d and d["boss"] not in bosses:
            c.fail(f"unknown boss '{d['boss']}'")
    unused = {rid for rid, r in regions.items() if r.get("instance") and "arena" not in r} - used
    if unused:
        raise DataError(f"regions: instance template(s) {sorted(unused)} are not used by any dungeon")


def load_game_data(data_dir: str | Path) -> GameData:
    from .sites import finish_sites, resolve_sites  # sites.py raises DataError, so it cannot be imported above its definition
    root = Path(data_dir)
    balance, classes, abilities, mobs, items, loot, sets, npcs, quests, recipes, dungeons, bosses = (
        _load_json(root / f"{n}.json")
        for n in ("balance", "classes", "abilities", "mobs", "items", "loot", "sets", "npcs", "quests", "recipes",
                  "dungeons", "bosses"))
    regions = {p.stem: _load_json(p) for p in sorted((root / "regions").glob("*.json"))}
    if not regions:
        raise DataError("regions: no region files found")
    for mid, m in mobs.items():  # a boss variant (`variant_of`) fights with the script of the boss it derives from
        if m.get("variant_of") in bosses and mid not in bosses:
            bosses[mid] = copy.deepcopy(bosses[m["variant_of"]])
    skipped = resolve_sites(root, regions, npcs, dungeons)
    _check_balance(balance)
    _check_abilities(abilities, classes)
    _check_classes(classes, abilities)
    _check_mobs(mobs, abilities)
    _check_regions(regions, mobs)
    _check_items(items, classes)
    _check_loot(loot, mobs, items)
    _check_economy(balance, items)
    _check_sets(sets, items)
    _check_npcs(npcs, regions, items)
    terrains = _load_terrains(root, regions, balance)
    finish_sites(regions, terrains, mobs)
    areas_of ={name: t.zones.area_ids for name, t in terrains.items()}
    for rid, reg in regions.items():
        if bad := set(reg.get("zone_names", ())) - areas_of.get(reg.get("terrain"), frozenset()):
            raise DataError(f"regions: {rid}: zone_names for unknown area zones {sorted(bad)}")
    _check_quests(quests, npcs, mobs, frozenset().union(*areas_of.values()), items)
    _check_recipes(recipes, items)
    _check_bosses(bosses, mobs, abilities)
    _check_dungeons(dungeons, regions, mobs, bosses)
    weather = _load_json(root / "weather.json")
    if isinstance(weather.get("regions"), dict):
        weather["regions"] = {r: v for r, v in weather["regions"].items() if r not in skipped}
    _check_weather(weather, regions, areas_of)
    camps = _load_json(root / "camps.json") if (root / "camps.json").is_file() else {}
    _check_camps(camps, regions, mobs)
    _check_fixed_camps(camps, regions, mobs)
    return GameData(*(_freeze(x) for x in (balance, classes, abilities, mobs, regions, items, loot, sets, npcs, quests,
                                           recipes, dungeons, bosses)), terrains=terrains,
                    weather=_freeze(weather), camps=_freeze(camps))
