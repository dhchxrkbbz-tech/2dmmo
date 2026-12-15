class_name GameData
extends RefCounted
## Cached game data copied from shared/data into res://data (see sync_data.bat).

static var _cache := {}


static func _load(name: String) -> Dictionary:
	if not _cache.has(name):
		_cache[name] = RegionData.read_json("res://data/%s.json" % name)
		RegionData.resolve_region_sites(_cache[name])
	return _cache[name]


static func classes() -> Dictionary:
	return _load("classes")


static func abilities() -> Dictionary:
	return _load("abilities")


static func balance() -> Dictionary:
	return _load("balance")


static func items() -> Dictionary:
	return _load("items")


static func sets() -> Dictionary:
	return _load("sets")


static func mobs() -> Dictionary:
	return _load("mobs")


static func npcs() -> Dictionary:
	return _load("npcs")


static func dungeons() -> Dictionary:
	return _load("dungeons")


static func bosses() -> Dictionary:
	return _load("bosses")


static func recipes() -> Dictionary:
	return _load("recipes")


static func quests() -> Dictionary:
	return _load("quests")


static func tips() -> Array:
	return _load("tips").get("tips", [])


## Display name for an ability id ("shield_bash" -> "Shield Bash").
static func ability_name(id: String) -> String:
	return id.replace("_", " ").capitalize()
