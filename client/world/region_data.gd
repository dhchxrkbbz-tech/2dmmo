class_name RegionData
extends RefCounted
## Reads game data copied from shared/data into res://data (see sync_data.bat).


static func read_json(path: String) -> Dictionary:
	var f := FileAccess.open(path, FileAccess.READ)
	if f == null:
		return {}
	var v: Variant = JSON.parse_string(f.get_as_text())
	return v if typeof(v) == TYPE_DICTIONARY else {}


static func load_region(id: String) -> Dictionary:
	return read_json("res://data/regions/%s.json" % id)


static func player_speed() -> float:
	var b := read_json("res://data/balance.json")
	return float(b.get("player", {}).get("move_speed_mps", 5.0))


## True when `pos` (x, z) lies inside the region's city zone (where respec, sell and enhance work).
static func in_city(region: Dictionary, pos: Vector2) -> bool:
	var zone: Dictionary = region.get("city_zone", {})
	if zone.is_empty():
		return false
	var c: Array = zone.pos
	return pos.distance_to(Vector2(float(c[0]), float(c[1]))) <= float(zone.radius)
