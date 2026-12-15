class_name Travel
extends RefCounted
## Pure helpers for regions and waypoints: display names, area shapes, teleport list model.

const REGION_DIR := "res://data/regions"
const ERRORS := {
	"NOT_AT_WAYPOINT": "You must be in a city or at a discovered waypoint to travel.",
	"NOT_DISCOVERED": "You have not discovered that waypoint yet.",
	"IN_COMBAT": "You cannot travel while in combat.",
}


static func pretty(id: String) -> String:
	return id.split("#")[0].replace("_", " ").capitalize()


static func region_name(region: Dictionary) -> String:
	return pretty(str(region.get("id", "")))


## Banner shown on entering an instance or the dev region; instance ids ("crypt#3") show the template name.
static func banner_text(region: Dictionary) -> String:
	return region_name(region)


## Discovered waypoints of the given regions, grouped by region then sorted by id:
## [{region, id, name, pos}]. `regions` maps region id -> region JSON (non-instance only).
static func waypoint_list(regions: Dictionary, discovered: Array) -> Array:
	var out: Array = []
	var rids: Array = regions.keys()
	rids.sort()
	for rid in rids:
		var r: Dictionary = regions[rid]
		if bool(r.get("instance", false)):
			continue
		for w in r.get("waypoints", []):
			if discovered.has(str(w.id)) and w.has("pos"):
				out.append({"region": rid, "id": str(w.id), "name": pretty(str(w.id)), "pos": Vector2(float(w.pos[0]), float(w.pos[1]))})
	out.sort_custom(func(a: Dictionary, b: Dictionary) -> bool:
		return a.region < b.region or (a.region == b.region and a.id < b.id))
	return out


## Named `area` zones of a world map (data/world/<terrain>/features.json) as id -> {pos, radius}:
## circles as given, polygons by centroid and farthest vertex.
static func area_shapes(terrain: String) -> Dictionary:
	var out := {}
	var features := RegionData.read_json("res://data/world/%s/features.json" % terrain)
	for z in features.get("zones", []):
		if str(z.get("type", "")) != "area" or not z.has("id"):
			continue
		if str(z.get("shape", "")) == "circle":
			out[str(z.id)] = {"pos": Vector2(float(z.center[0]), float(z.center[1])), "radius": float(z.radius)}
		elif z.has("points") and not z.points.is_empty():
			var c := Vector2.ZERO
			for p in z.points:
				c += Vector2(float(p[0]), float(p[1]))
			c /= float(z.points.size())
			var r := 0.0
			for p in z.points:
				r = maxf(r, c.distance_to(Vector2(float(p[0]), float(p[1]))))
			out[str(z.id)] = {"pos": c, "radius": r}
	return out


static func all_regions()-> Dictionary:
	var out := {}
	for f in DirAccess.get_files_at(REGION_DIR):
		if f.ends_with(".json"):
			var r := RegionData.load_region(f.get_basename())
			if not r.is_empty():
				out[f.get_basename()] = r
	return out


static func error_text(code: String, msg: String = "") -> String:
	return ERRORS[code] if ERRORS.has(code) else ErrorText.readable(code, msg)
