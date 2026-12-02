"""Deterministic gold economy model for a solo player, level 1-20 (S-039). Expected values, no RNG.

    python server/tools/economy.py [data_dir]

Time per level comes from the pacing model (pacing.simulate); what the player kills in that time from its activity mix
(pacing._options). Assumptions (all tunable below):
- Income: mob gold, quest gold (every solo quest once, dailies once per pacing.DAILY_PERIOD_S), vendor sales of
  SELL_SHARE of the dropped gear (the rest is kept as upgrades or salvaged; bound uniques are never sold) and of the
  materials the plans below do not need.
- Sinks: SHOPPING at the vendor, the CRAFT_PLAN recipes (gold fee), enhancing ENHANCE_SLOTS pieces to +ENHANCE_TO
  (expected cost: every failed attempt still pays, so each step costs gold / success), and buying the shortfall of
  shards and dust from the vendor at its price. Respec is free (no price in balance.json), so it is not a sink.
- Plan materials come from drops first; a shortfall of anything but shards/dust makes the plan unaffordable.
"""
import sys

import pacing
from haelion_server.data import RARITIES, GameData, drop_pool, load_game_data

DATA_DIR = pacing.DATA_DIR
SELL_SHARE = 0.8
ENHANCE_SLOTS = 7
ENHANCE_TO = 5
CRAFT_PLAN = ("bandit_hood", "silver_signet", "knights_cuirass", "rangers_jerkin")
SHOPPING = (("merchant_brenna", "boots_t1_b"), ("merchant_brenna", "chest_t1_b"), ("merchant_brenna", "helmet_t2_a"))
VENDOR_MATERIALS = ("enhance_shard", "arcane_dust")


def _avg(span: list[int]) -> float:
    return sum(span) / 2


def _mean_sell(data: GameData, pool: list[str], weights: dict[str, float]) -> float:
    """Vendor value of one random drop: uniform base from the pool, rarity by weight."""
    items = data.items
    if not pool:
        return 0.0
    total = sum(weights.get(r, 0) for r in RARITIES)
    mult = sum(weights.get(r, 0) * items["rarities"][r]["sell_mult"] for r in RARITIES) / total
    return sum(items["bases"][b]["sell_value"] for b in pool) / len(pool) * mult


def kill_yield(data: GameData, mob_id: str) -> dict[str, float]:
    """Expected result of one solo kill: {'gold', 'gear_value', <material base>: qty}."""
    m = data.mobs[mob_id]
    table = data.loot.get(m.get("loot_table"))
    if table is None:
        return {"gold": 0.0, "gear_value": 0.0}
    mult = m.get("elite", {}).get("loot_mult", 1)
    pool = drop_pool(data.items, m["level"], table.get("slots"))
    weights = table.get("rarity_weights") or {r: data.items["rarities"][r]["weight"] for r in RARITIES}
    out = {"gold": _avg(table["gold"]) * mult if "gold" in table else 0.0,
           "gear_value": table.get("item_chance", 0) * mult * _mean_sell(data, pool, weights)}
    if "guaranteed" in table:
        g = table["guaranteed"]
        out["gear_value"] += g["count"] * _mean_sell(data, pool, g["rarity_weights"])
    for mat in table.get("materials", ()):
        out[mat["base"]] = out.get(mat["base"], 0.0) + mat["chance"] * mult * _avg(mat["qty"])
    return out


def level_income(data: GameData, class_id: str, level: int) -> dict[str, float]:
    """Expected yield per hour at `level` (activity mix as in the pacing model, kills only)."""
    total: dict[str, float] = {}
    left = 1.0
    for _, share, kills in pacing._options(data, class_id, level, "greenvale"):
        take = min(share, left)
        for mob_id, per_s in kills.items():
            for k, v in kill_yield(data, mob_id).items():
                total[k] = total.get(k, 0.0) + v * per_s * take * 3600
        left -= take
        if left <= 0:
            break
    return total


def quest_gold(data: GameData, hours: float, level: int) -> float:
    gold = 0.0
    for q in data.quests.values():
        if q["min_level"] > level or any(
                o["type"] == "pvp_kill" or o["type"] == "clear_dungeon" and data.dungeons[o["dungeon"]]["max_players"] > 1
                for o in q["objectives"]):
            continue
        claims = 1 + int(hours * 3600 // pacing.DAILY_PERIOD_S) if q["type"] == "daily" else 1
        gold += q["rewards"].get("gold", 0) * claims
    return gold


def enhance_cost(data: GameData, to: int = ENHANCE_TO) -> dict[str, float]:
    """Expected cost of +0 -> +to on one piece; every attempt pays, success chance s means 1/s attempts per step."""
    cost: dict[str, float] = {"gold": 0.0}
    for step in data.balance["enhance"]["levels"][:to]:
        cost["gold"] += step["gold"] / step["success"]
        for mat, n in step["materials"].items():
            cost[mat] = cost.get(mat, 0.0) + n / step["success"]
    return cost


def vendor_price(data: GameData, base: str) -> int:
    return next(s["price"] for n in data.npcs.values() for s in n.get("stock", ()) if s["base"] == base)


def plan_needs(data: GameData) -> dict[str, float]:
    """Gold sinks and material needs of the whole plan."""
    needs: dict[str, float] = {"shopping": float(sum(vendor_price(data, b) for _, b in SHOPPING)), "craft": 0.0}
    for rid in CRAFT_PLAN:
        r = data.recipes[rid]
        needs["craft"] += r["gold"]
        for i in r["inputs"]:
            needs[i["base"]] = needs.get(i["base"], 0.0) + i["qty"]
    one = enhance_cost(data)
    needs["enhance"] = one["gold"] * ENHANCE_SLOTS
    for mat, n in one.items():
        if mat != "gold":
            needs[mat] = needs.get(mat, 0.0) + n * ENHANCE_SLOTS
    return needs


def economy(data: GameData, class_id: str, target: int = 20) -> dict[str, object]:
    reached = pacing.simulate(data, class_id, target)
    income: dict[str, float] = {}
    by_level: dict[int, float] = {}
    gold_cum = 0.0
    for lv in range(1, target):
        hours = reached[lv + 1] - reached[lv]
        for k, v in level_income(data, class_id, lv).items():
            income[k] = income.get(k, 0.0) + v * hours
        gold_cum = income.get("gold", 0.0) + SELL_SHARE * income.get("gear_value", 0.0)
        by_level[lv + 1] = gold_cum + quest_gold(data, reached[lv + 1], lv + 1)
    hours = reached[target]
    needs = plan_needs(data)
    sinks = needs["shopping"] + needs["craft"] + needs["enhance"]
    sell_mats = 0.0
    short_gold = 0.0
    for mat in sorted(k for k in needs if k not in ("shopping", "craft", "enhance")):
        have = income.get(mat, 0.0)
        sold = data.items["bases"][mat]["sell_value"]
        if mat in VENDOR_MATERIALS:
            short_gold += max(0.0, needs[mat] - have) * vendor_price(data, mat)
        sell_mats += max(0.0, have - needs[mat]) * sold
    for mat in income:
        if mat not in ("gold", "gear_value") and mat not in needs:
            sell_mats += income[mat] * data.items["bases"][mat]["sell_value"]
    missing = {m: needs[m] - income.get(m, 0.0) for m in needs
               if m not in ("shopping", "craft", "enhance") and m not in VENDOR_MATERIALS and needs[m] > income.get(m, 0.0)}
    total_income = income.get("gold", 0.0) + SELL_SHARE * income.get("gear_value", 0.0) + quest_gold(
        data, hours, target) + sell_mats
    return {"hours": hours, "mob_gold": income.get("gold", 0.0), "gear_sales": SELL_SHARE * income.get("gear_value", 0.0),
            "quest_gold": quest_gold(data, hours, target), "material_sales": sell_mats, "income": total_income,
            "shopping": needs["shopping"], "craft": needs["craft"], "enhance": needs["enhance"],
            "material_purchases": short_gold, "sinks": sinks + short_gold, "missing": missing, "by_level": by_level,
            "ratio": total_income / (sinks + short_gold)}


def main(argv: list[str]) -> None:
    data = load_game_data(argv[1] if len(argv) > 1 else DATA_DIR)
    cols = ("hours", "mob_gold", "gear_sales", "quest_gold", "material_sales", "income", "shopping", "craft", "enhance",
            "material_purchases", "sinks", "ratio")
    print(f"{'class':<9}" + "".join(f"{c:>15}" for c in cols))
    for c in data.classes:
        e = economy(data, c)
        print(f"{c:<9}" + "".join(f"{e[k]:15.1f}" for k in cols), "missing:", e["missing"])
    e = economy(data, "ranger")
    print("\ncumulative gold income by level (ranger): " + " ".join(f"L{lv}:{g:.0f}" for lv, g in e["by_level"].items()))


if __name__ == "__main__":
    main(sys.argv)
