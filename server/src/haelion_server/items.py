import json
import random
from dataclasses import dataclass
from typing import Any

from .data import GameData, RARITIES


@dataclass
class Item:
    uid: int
    base: str
    rarity: str
    ilvl: int
    affixes: tuple[tuple[str, float], ...] = ()
    enhance: int = 0
    bound: bool = False
    qty: int = 1

    def to_row(self) -> dict[str, Any]:
        return {"base": self.base, "rarity": self.rarity, "ilvl": self.ilvl,
                "affixes": json.dumps([list(a) for a in self.affixes]), "enhance": self.enhance,
                "bound": int(self.bound), "qty": self.qty}

    @classmethod
    def from_row(cls, r: Any) -> "Item":
        return cls(r["uid"], r["base"], r["rarity"], r["ilvl"], tuple((s, v) for s, v in json.loads(r["affixes"])),
                   r["enhance"], bool(r["bound"]), r["qty"])


def roll_rarity(data: GameData, rng: Any) -> str:
    return rng.choices(RARITIES, [data.items["rarities"][r]["weight"] for r in RARITIES])[0]


def roll_item(data: GameData, base_id: str, ilvl: int, rarity: str, rng: Any = None) -> Item:
    """Roll an item instance (uid 0 until stored). Unique bases ignore `rarity`: fixed affixes, legendary, bound."""
    rng = rng or random.Random()
    items = data.items
    base = items["bases"][base_id]
    if base.get("unique"):
        return Item(0, base_id, "legendary", ilvl, tuple((a["stat"], a["value"]) for a in base["affixes"]), 0, True)
    if rarity not in items["rarities"]:
        raise ValueError(f"unknown rarity '{rarity}'")
    scale = 1 + items["ilvl_scale"] * max(0, ilvl - base["req_level"])
    pool = sorted(items["affixes"])
    rolled = []
    for stat in rng.sample(pool, items["rarities"][rarity]["affixes"]):
        a = items["affixes"][stat]
        lo, hi = a["tiers"][str(base["tier"])]
        v = round(rng.uniform(lo, hi) * scale, a["decimals"])
        rolled.append((stat, int(v) if a["decimals"] == 0 else v))
    return Item(0, base_id, rarity, ilvl, tuple(rolled))
