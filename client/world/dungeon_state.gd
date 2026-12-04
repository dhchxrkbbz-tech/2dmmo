class_name DungeonState
extends RefCounted
## Dungeon entrances of the current region and the instance the character is in.

var instance := ""  ## "crypt_of_whispers#3" inside a dungeon, "" outside
var expel_at := -1.0  ## clock time of the forced exit after `expelled`
var cleared := false


func set_instance(inst: String) -> void:
	instance = inst
	expel_at = -1.0
	cleared = false


func in_dungeon() -> bool:
	return instance != ""


func dungeon_id() -> String:
	return instance.split("#")[0]


func apply_event(ev: Dictionary, clock: float) -> void:
	match str(ev.get("status", "")):
		"cleared":
			cleared = true
		"expelled":
			expel_at = clock + float(ev.get("in_s", 30))


func expel_left(clock: float) -> float:
	return maxf(expel_at - clock, 0.0) if expel_at >= 0.0 else -1.0


## Dungeon id whose portal contains `pos` in `region_id`, or "".
static func nearby(region_id: String, pos: Vector2) -> String:
	for id in GameData.dungeons():
		var d: Variant = GameData.dungeons()[id]
		if not d is Dictionary or not d.has("entrance"):
			continue
		var e: Dictionary = d.entrance
		if str(e.get("region", "")) != region_id:
			continue
		var c: Array = e.pos
		if pos.distance_to(Vector2(float(c[0]), float(c[1]))) <= float(e.radius):
			return str(id)
	return ""


static func title(id: String) -> String:
	return str(GameData.dungeons().get(id, {}).get("name", Travel.pretty(id)))


## "Solo" / "Party of up to 3" plus the level requirement.
static func info(id: String) -> String:
	var d: Dictionary = GameData.dungeons().get(id, {})
	var n := int(d.get("max_players", 1))
	var size := "Solo" if n <= 1 else ("Party up to %d" % n if n <= 5 else "Raid up to %d" % n)
	return "%s  -  Level %d+" % [size, int(d.get("min_level", 1))]


static func is_raid(id: String) -> bool:
	return bool(GameData.dungeons().get(id, {}).get("raid", false))


## Group requirement line for the portal prompt; "" for solo dungeons.
static func group_status(id: String, party: PartyState) -> String:
	var d: Dictionary = GameData.dungeons().get(id, {})
	if int(d.get("max_players", 1)) <= 1:
		return ""
	if not party.in_party():
		return "Raid required: you are not in a party" if is_raid(id) else "Party required: you are not in a party"
	if not is_raid(id):
		return "Party: %d online" % _online(party)
	if not party.raid:
		return "Raid required: leader must convert the party"
	var need := int(d.get("min_players", 1))
	return "Raid: %d/%d online (%d needed to start)" % [_online(party), int(d.max_players), need]


static func _online(party: PartyState) -> int:
	var n := 0
	for m in party.members:
		if bool(m.online):
			n += 1
	return n
