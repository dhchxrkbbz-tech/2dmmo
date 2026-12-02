from collections.abc import Mapping
from typing import Any, Protocol


class Rng(Protocol):
    def random(self) -> float: ...
    def uniform(self, a: float, b: float) -> float: ...


def roll_damage(
    atk: float, skill_pct: float, defense: float, level: int, crit_chance: float, cfg: Mapping[str, Any], rng: Rng
) -> tuple[int, bool]:
    """D-28: ATK x skill% x (1 - DEF / (DEF + K * lvl)) x crit x variance; at least 1."""
    crit = rng.random() < crit_chance
    variance = rng.uniform(cfg["variance_min"], cfg["variance_max"])
    dmg = atk * skill_pct * (1 - defense / (defense + cfg["k"] * level)) * variance
    if crit:
        dmg *= cfg["crit_multiplier"]
    return max(1, round(dmg)), crit
