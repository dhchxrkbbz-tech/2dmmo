class_name Travel
extends RefCounted
## Pure helpers for regions and waypoints: display names, safe-zone checks, teleport list model.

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


## Banner shown on entering a region; instance ids ("crypt#3") show the template name.
static func banner_text(region: Dictionary) -> String:
	var text := region_name(region)
	if bool(region.get("pvp", false)):
		text += "  (PvP zone)"
	elif bool(region.get("safe", false)):
		text += "  (Safe zone)"
	return text


static func in_safe_zone(region: Dictionary, pos: Vector2) -> bool:
	if bool(region.get("safe", false)):
		return true
	for z in region.get("safe_zones", []):
		var c: Array = z.pos
		if pos.distance_to(Vector2(float(c[0]), float(c[1]))) <= float(z.radius):
			return true
	return false


## Short HUD label for the current spot: "Safe zone", "PvP zone" or "".
static func zone_label(region: Dictionary, pos: Vector2) -> String:
	if in_safe_zone(region, pos):
		return "Safe zone"
	return "PvP zone - players can attack you!" if bool(region.get("pvp", false)) else ""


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
			if discovered.has(str(w.id)):
				out.append({"region": rid, "id": str(w.id), "name": pretty(str(w.id)), "pos": Vector2(float(w.pos[0]), float(w.pos[1]))})
	out.sort_custom(func(a: Dictionary, b: Dictionary) -> bool:
		return a.region < b.region or (a.region == b.region and a.id < b.id))
	return out


static func all_regions() -> Dictionary:
	var out := {}
	for f in DirAccess.get_files_at(REGION_DIR):
		if f.ends_with(".json"):
			var r := RegionData.read_json("%s/%s" % [REGION_DIR, f])
			if not r.is_empty():
				out[f.get_basename()] = r
	return out


static func error_text(code: String, msg: String = "") -> String:
	return ERRORS[code] if ERRORS.has(code) else ErrorText.readable(code, msg)
