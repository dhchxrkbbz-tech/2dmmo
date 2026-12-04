class_name PartyState
extends RefCounted
## Party / raid mirrored from `party`, `party_update` and `party_invite` (docs/PROTOCOL.md 6.12, 6.10).

signal changed  ## membership, leader or raid flag changed (rebuild the frames)
signal updated  ## HP / position refresh only
signal invited(party: int, from_name: String)
signal invite_cleared

const INVITE_TTL_MS := 60000

var id := -1  ## -1 when not in a party
var leader := -1  ## char_id
var raid := false
var members: Array = []  ## [{char_id, name, class, level, online, hp, hp_max, region, pos?, group?}] in server order
var invite := {}  ## {party, from, expires_ms} of the pending invitation, or {}
var my_char_id := -1

var _net: Node


func attach(net: Node) -> void:
	_net = net
	net.on("party", apply_party)
	net.on("party_update", apply_update)
	net.on("party_invite", on_invite)


func detach() -> void:
	if _net != null:
		_net.off("party", apply_party)
		_net.off("party_update", apply_update)
		_net.off("party_invite", on_invite)
		_net = null


func apply_party(d: Dictionary) -> void:
	if d.get("id") == null:
		id = -1
		leader = -1
		raid = false
		members = []
	else:
		id = int(d.id)
		leader = int(d.get("leader", -1))
		raid = bool(d.get("raid", false))
		members = []
		for m in d.get("members", []):
			members.append(_member(m))
		if not invite.is_empty() and int(invite.party) == id:
			clear_invite()
	changed.emit()


## Merges the twice-a-second refresh; a missing `pos` means the member is elsewhere.
func apply_update(d: Dictionary) -> void:
	if d.get("id") == null or int(d.id) != id:
		return
	for u in d.get("members", []):
		var m := member(int(u.get("char_id", -1)))
		if m.is_empty():
			continue
		m.hp = int(u.get("hp", m.hp))
		m.hp_max = int(u.get("hp_max", m.hp_max))
		m.region = str(u.get("region", m.region))
		if u.has("pos"):
			m["pos"] = Vector2(float(u.pos[0]), float(u.pos[1]))
		else:
			m.erase("pos")
	updated.emit()


func on_invite(d: Dictionary) -> void:
	invite = {"party": int(d.get("party", -1)), "from": str(d.get("from", "")), "expires_ms": Time.get_ticks_msec() + INVITE_TTL_MS}
	invited.emit(int(invite.party), str(invite.from))


func clear_invite() -> void:
	invite = {}
	invite_cleared.emit()


func invite_expired() -> bool:
	return not invite.is_empty() and Time.get_ticks_msec() >= int(invite.expires_ms)


func in_party() -> bool:
	return id >= 0


func is_leader() -> bool:
	return in_party() and leader == my_char_id


func is_member(char_id: int) -> bool:
	return not member(char_id).is_empty()


func is_member_name(char_name: String) -> bool:
	for m in members:
		if str(m.name).to_lower() == char_name.to_lower():
			return true
	return false


## The live member dictionary (edit in place), or {} for a stranger.
func member(char_id: int) -> Dictionary:
	for m in members:
		if int(m.char_id) == char_id:
			return m
	return {}


## Raid groups: group number -> members. A plain party is one group 1.
func groups() -> Dictionary:
	var out := {}
	for m in members:
		var g := int(m.get("group", 1))
		if not out.has(g):
			out[g] = []
		out[g].append(m)
	return out


## Positions (Vector2) of members that are in the player's own region, excluding the player.
func positions(skip: Array = []) -> Array:
	var out := []
	for m in members:
		if m.has("pos") and int(m.char_id) != my_char_id and not skip.has(int(m.char_id)):
			out.append(m.pos)
	return out


static func hp_fraction(m: Dictionary) -> float:
	return clampf(float(m.get("hp", 0)) / float(maxi(int(m.get("hp_max", 1)), 1)), 0.0, 1.0)


static func _member(m: Dictionary) -> Dictionary:
	var out := {
		"char_id": int(m.char_id), "name": str(m.get("name", "")), "class": str(m.get("class", "")),
		"level": int(m.get("level", 1)), "online": bool(m.get("online", true)),
		"hp": int(m.get("hp", 0)), "hp_max": int(m.get("hp_max", 1)), "region": str(m.get("region", "")),
	}
	if m.has("pos"):
		out["pos"] = Vector2(float(m.pos[0]), float(m.pos[1]))
	if m.has("group"):
		out["group"] = int(m.group)
	return out
