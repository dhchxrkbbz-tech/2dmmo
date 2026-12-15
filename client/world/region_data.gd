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
	var r := read_json(data_path("regions/%s.json" % id))
	if r.has("terrain"):
		var feats := read_json(data_path("world/%s/features.json" % str(r.terrain)))
		var pois := {}
		for p in feats.get("pois", []):
			pois[str(p.id)] = p.pos
		_resolve_sites(r, pois)
		if r.get("spawn") is Dictionary:
			r.spawn = r.spawn.get("pos", [0.0, 0.0])
		if r.get("respawn") is Dictionary:
			r.respawn = r.respawn.get("pos", r.spawn)
	return r


## Gives every {"site": <poi id>, "offset"?: [dx, dz]} entry a "pos" from the map's features.json POIs.
static func _resolve_sites(v: Variant, pois: Dictionary) -> void:
	if v is Dictionary:
		if v.has("site") and not v.has("pos") and pois.has(str(v.site)):
			var p: Array = pois[str(v.site)]
			var o: Array = v.get("offset", [0, 0])
			v.pos = [float(p[0]) + float(o[0]), float(p[1]) + float(o[1])]
		for k in v:
			_resolve_sites(v[k], pois)
	elif v is Array:
		for e in v:
			_resolve_sites(e, pois)


static func player_speed() -> float:
	var b := read_json("res://data/balance.json")
	return float(b.get("player", {}).get("move_speed_mps", 5.0))



## Resolves {"region": <id>, "site": <poi>, "offset"?} entries anywhere in `v` (npcs.json, dungeons.json)
## against that region's map POIs; `region` is inherited from the enclosing entry when missing.
static func resolve_region_sites(v: Variant, region: String = "") -> void:
	if v is Dictionary:
		var rid := str(v.get("region", region))
		if v.has("site") and not v.has("pos") and not rid.is_empty():
			var r := read_json(data_path("regions/%s.json" % rid))
			if r.has("terrain"):
				var pois := {}
				for p in read_json(data_path("world/%s/features.json" % str(r.terrain))).get("pois", []):
					pois[str(p.id)] = p.pos
				_resolve_sites(v, pois)
		for k in v:
			resolve_region_sites(v[k], rid)
	elif v is Array:
		for e in v:
			resolve_region_sites(e, region)
