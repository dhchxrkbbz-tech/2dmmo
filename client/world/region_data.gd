class_name RegionData
extends RefCounted
## Reads game data copied from shared/data into res://data (see sync_data.bat).


## `res://data/<rel>`, or `<HAELION_DATA_ROOT>/<rel>` when that exists (tests/deck_world.py output: world/<map>/, regions/<id>.json).
static func data_path(rel: String) -> String:
	var o := OS.get_environment("HAELION_DATA_ROOT")
	if not o.is_empty() and (FileAccess.file_exists(o + "/" + rel) or DirAccess.dir_exists_absolute(o + "/" + rel)):
		return o + "/" + rel
	return "res://data/" + rel


static func read_json(path: String) -> Dictionary:
	var f := FileAccess.open(path, FileAccess.READ)
	if f == null:
		return {}
	var v: Variant = JSON.parse_string(f.get_as_text())
	return v if typeof(v) == TYPE_DICTIONARY else {}


static func load_region(id: String) -> Dictionary:
	return read_json(data_path("regions/%s.json" % id))


static func player_speed() -> float:
	var b := read_json("res://data/balance.json")
	return float(b.get("player", {}).get("move_speed_mps", 5.0))

