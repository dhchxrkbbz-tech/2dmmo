class_name PlayerState
extends RefCounted
## Own character state mirrored from the server: progression, stats, inventory, gold (docs/PROTOCOL.md).
## Fed by world_enter.self, the `inventory` message and `ev` events; UI listens to the signals.

signal stats_changed
signal xp_changed
signal level_changed(level: int)
signal inventory_changed
signal gold_changed
signal enhance_done(uid: String, ok: bool, level: int)
signal craft_done(recipe: String, uids: Array)
signal waypoints_changed
signal waypoint_discovered(id: String)

const BAG_SIZE := 30

var my_id := 0
var level := 1
var xp := 0
var xp_next := 0
var free_points := 0
var attributes := {"str": 0, "dex": 0, "int": 0, "vit": 0}
var derived := {}
var hp_max := 1
var sets: Array = []
var waypoints: Array = []  ## discovered waypoint ids
var gold := 0
var bag: Array = []
var equip := {}

var _net: Node


func _init() -> void:
	bag.resize(BAG_SIZE)
	bag.fill(null)


## Subscribes to the connection; call `detach` before the owner goes away.
func attach(net: Node) -> void:
	_net = net
	net.on("inventory", apply_inventory)
	net.on("ev", _on_ev)


func detach() -> void:
	if _net != null:
		_net.off("inventory", apply_inventory)
		_net.off("ev", _on_ev)
		_net = null


## Initial state from world_enter (`you` entity id and the CharState `self`).
func apply_enter(data: Dictionary) -> void:
	my_id = int(data.get("you", 0))
	var me: Dictionary = data.get("self", {})
	level = int(me.get("level", 1))
	xp = int(me.get("xp", 0))
	xp_next = int(me.get("xp_next", 0))
	hp_max = int(me.get("hp_max", 1))
	waypoints = me.get("waypoints", []).duplicate()
	_apply_stats(me)
	waypoints_changed.emit()
	xp_changed.emit()
	level_changed.emit(level)


func apply_inventory(d: Dictionary) -> void:
	gold = int(d.get("gold", 0))
	bag.fill(null)
	var src: Array = d.get("bag", [])
	for i in mini(src.size(), BAG_SIZE):
		bag[i] = src[i]
	equip = {}
	for slot in d.get("equip", {}):
		if d.equip[slot] != null:
			equip[slot] = d.equip[slot]
	gold_changed.emit()
	inventory_changed.emit()


func apply_event(ev: Dictionary) -> void:
	match str(ev.get("k", "")):
		"inv":
			_apply_inv(ev)
		"gold":
			gold = int(ev.get("gold", gold))
			gold_changed.emit()
		"stats":
			hp_max = int(ev.get("hp_max", hp_max))
			_apply_stats(ev)
		"xp":
			xp = int(ev.get("xp", xp))
			xp_next = int(ev.get("xp_next", xp_next))
			xp_changed.emit()
		"level":
			if int(ev.get("id", -1)) == my_id:
				level = int(ev.level)
				level_changed.emit(level)
		"waypoint":
			var wid := str(ev.get("id", ""))
			if wid != "" and not waypoints.has(wid):
				waypoints.append(wid)
				waypoints_changed.emit()
				waypoint_discovered.emit(wid)
		"craft":
			craft_done.emit(str(ev.get("recipe", "")), ev.get("uids", []))
		"enhance":
			enhance_done.emit(str(ev.get("uid", "")), bool(ev.get("ok", false)), int(ev.get("level", 0)))


func xp_fraction() -> float:
	return 1.0 if xp_next <= 0 else clampf(float(xp) / float(xp_next), 0.0, 1.0)


## Item dict by uid in the bag or equipment, or {} if unknown.
func find_item(uid: Variant) -> Dictionary:
	var key := _uid_key(uid)
	for it in bag:
		if it != null and _uid_key(it.get("uid", "")) == key:
			return it
	for slot in equip:
		if _uid_key(equip[slot].get("uid", "")) == key:
			return equip[slot]
	return {}


## JSON numbers arrive as floats; "5" and 5.0 name the same uid.
func _uid_key(uid: Variant) -> String:
	return str(int(uid)) if typeof(uid) in [TYPE_INT, TYPE_FLOAT] else str(uid)


func _apply_stats(d: Dictionary) -> void:
	if d.has("attributes"):
		attributes = d.attributes
	if d.has("derived"):
		derived = d.derived
	if d.has("free_points"):
		free_points = int(d.free_points)
	if d.has("sets"):
		sets = d.sets
	stats_changed.emit()


func _apply_inv(ev: Dictionary) -> void:
	for k in ev.get("bag", {}):
		var i := int(k)
		if i >= 0 and i < BAG_SIZE:
			bag[i] = ev.bag[k]
	for slot in ev.get("equip", {}):
		if ev.equip[slot] == null:
			equip.erase(slot)
		else:
			equip[slot] = ev.equip[slot]
	inventory_changed.emit()


func _on_ev(d: Dictionary) -> void:
	for ev in d.get("list", []):
		apply_event(ev)
