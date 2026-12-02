class_name LootPick
extends RefCounted
## Pure ground-loot helpers: entity parsing, hover and pickup target selection.

const HOVER_RADIUS := 0.9
const DEFAULT_RANGE := 3.0


## Returns {"proto", "rarity", "pos"} for a loot EntState (rarity/pos may be absent in deltas).
static func parse(e: Dictionary) -> Dictionary:
	var out := {"proto": str(e.get("proto", "")), "rarity": str(e.get("rarity", "common"))}
	if e.has("pos"):
		out["pos"] = Vector2(float(e.pos[0]), float(e.pos[1]))
	return out


## Loot id under the ground point `at` (closest within `radius`), or -1. `loots`: id -> Vector2.
static func hover_id(loots: Dictionary, at: Vector2, radius: float = HOVER_RADIUS) -> int:
	return _closest(loots, at, radius)


## Nearest loot id within `reach` of the player, or -1.
static func nearest_in_range(loots: Dictionary, player: Vector2, reach: float = DEFAULT_RANGE) -> int:
	return _closest(loots, player, reach)


static func pickup_range() -> float:
	return float(GameData.balance().get("loot", {}).get("pickup_range_m", DEFAULT_RANGE))


static func _closest(loots: Dictionary, at: Vector2, radius: float) -> int:
	var best := -1
	var best_d := radius
	for id in loots:
		var d: float = (loots[id] as Vector2).distance_to(at)
		if d <= best_d:
			best_d = d
			best = int(id)
	return best
