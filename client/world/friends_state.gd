class_name FriendsState
extends RefCounted
## Friend list mirrored from the `friends` message and `friend` events (docs/PROTOCOL.md 6.13).

signal changed
signal request_received(name: String)  ## somebody asked to be our friend
signal became_friend(name: String)

var friends := {}  ## char_id -> {char_id, name, class, level, online, status}

var _net: Node


func attach(net: Node) -> void:
	_net = net
	net.on("friends", apply_list)
	net.on("ev", _on_ev)


func detach() -> void:
	if _net != null:
		_net.off("friends", apply_list)
		_net.off("ev", _on_ev)
		_net = null


func apply_list(d: Dictionary) -> void:
	friends.clear()
	for e in d.get("list", []):
		friends[int(e.char_id)] = _entry(e, {})
	changed.emit()


func apply_event(ev: Dictionary) -> void:
	if str(ev.get("k", "")) != "friend":
		return
	var id := int(ev.get("char_id", -1))
	if str(ev.get("status", "")) == "removed":
		if friends.erase(id):
			changed.emit()
		return
	var old: Dictionary = friends.get(id, {})
	if old.is_empty() and not ev.has("name"):
		return
	var e := _entry(ev, old)
	friends[id] = e
	if e.status == "pending_in" and old.get("status", "") != "pending_in":
		request_received.emit(e.name)
	elif e.status == "accepted" and old.get("status", "accepted") != "accepted":
		became_friend.emit(e.name)
	changed.emit()


## Display order: incoming requests, online friends, offline friends, outgoing requests.
func sorted() -> Array:
	var out: Array = friends.values()
	out.sort_custom(func(a: Dictionary, b: Dictionary) -> bool:
		var ra := _rank(a)
		var rb := _rank(b)
		return ra < rb if ra != rb else str(a.name).to_lower() < str(b.name).to_lower())
	return out


func find_by_name(name: String) -> Dictionary:
	for f in friends.values():
		if str(f.name).to_lower() == name.to_lower():
			return f
	return {}


func pending_in_count() -> int:
	var n := 0
	for f in friends.values():
		if f.status == "pending_in":
			n += 1
	return n


static func _rank(f: Dictionary) -> int:
	if f.status == "pending_in":
		return 0
	if f.status == "pending_out":
		return 3
	return 1 if f.online else 2


static func _entry(src: Dictionary, base: Dictionary) -> Dictionary:
	return {
		"char_id": int(src.get("char_id", base.get("char_id", -1))),
		"name": str(src.get("name", base.get("name", ""))),
		"class": str(src.get("class", base.get("class", ""))),
		"level": int(src.get("level", base.get("level", 1))),
		"online": bool(src.get("online", base.get("online", false))),
		"status": str(src.get("status", base.get("status", "accepted"))),
	}


func _on_ev(d: Dictionary) -> void:
	for ev in d.get("list", []):
		apply_event(ev)
