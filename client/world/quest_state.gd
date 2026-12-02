class_name QuestState
extends RefCounted
## Own quest log mirrored from the server (`quest_log` + `quest` events) plus pure quest helpers:
## NPC marker selection, objective/reward text, tracker formatting, world objective points.

signal changed
signal status_changed(id: String, status: String)

const MAX_TRACKED := 5
const COLOR_READY := "#80E080"
const COLOR_TITLE := "#F0DDA0"
const COLOR_DONE := "#80E080"

var data := {}
var active := {}  ## quest id -> progress [n,...]
var order := []  ## active ids in accept order
var completed := {}  ## quest id -> true
var tracked := []

var _net: Node


func _init(quest_data: Dictionary = {}) -> void:
	data = quest_data if not quest_data.is_empty() else GameData.quests()


func attach(net: Node) -> void:
	_net = net
	net.on("quest_log", apply_log)
	net.on("ev", _on_ev)


func detach() -> void:
	if _net != null:
		_net.off("quest_log", apply_log)
		_net.off("ev", _on_ev)
		_net = null


func apply_log(d: Dictionary) -> void:
	active.clear()
	order.clear()
	completed.clear()
	tracked.clear()
	for q in d.get("active", []):
		var id := str(q.id)
		if not data.get(id) is Dictionary:
			continue
		active[id] = _ints(q.get("progress", []))
		order.append(id)
		if tracked.size() < MAX_TRACKED:
			tracked.append(id)
	for id in d.get("completed", []):
		completed[str(id)] = true
	changed.emit()


func apply_event(ev: Dictionary) -> void:
	if str(ev.get("k", "")) != "quest":
		return
	var id := str(ev.get("id", ""))
	if not data.get(id) is Dictionary:
		return
	var status := str(ev.get("status", ""))
	var was_ready := active.has(id) and is_ready(id)
	var was_active := active.has(id)
	match status:
		"active", "ready":
			active[id] = _ints(ev.get("progress", []))
			if not was_active:
				order.append(id)
				if tracked.size() < MAX_TRACKED:
					tracked.append(id)
		"completed":
			_drop(id)
			completed[id] = true
		"abandoned":
			_drop(id)
		_:
			return
	changed.emit()
	if status in ["completed", "abandoned"] or not was_active or was_ready != (active.has(id) and is_ready(id)):
		status_changed.emit(id, status)


func is_ready(id: String) -> bool:
	if not active.has(id):
		return false
	var objs: Array = data[id].objectives
	var prog: Array = active[id]
	for i in objs.size():
		if (prog[i] if i < prog.size() else 0) < need(objs[i]):
			return false
	return true


func toggle_track(id: String) -> void:
	if tracked.has(id):
		tracked.erase(id)
	elif active.has(id) and tracked.size() < MAX_TRACKED:
		tracked.append(id)
	changed.emit()


## Whether `id` can be offered now (level, prerequisites, not active/completed).
func available(id: String, level: int) -> bool:
	var q: Variant = data.get(id)
	if not q is Dictionary or active.has(id) or completed.has(id) or level < int(q.min_level):
		return false
	for pre in q.get("prerequisites", []):
		if not completed.has(str(pre)):
			return false
	return true


## Marker above the NPC `proto`: "ready" (turn in), "available", "active" (in progress) or "".
func marker(proto: String, level: int) -> String:
	var best := ""
	for id in active:
		var q: Dictionary = data[id]
		if str(q.get("turn_in", q.giver)) == proto and is_ready(id):
			return "ready"
		if str(q.get("turn_in", q.giver)) == proto or str(q.giver) == proto or _awaits_talk(id, proto):
			best = "active"
	for id in data:
		if data[id] is Dictionary and str(data[id].giver) == proto and available(id, level):
			return "available"
	return best


## Ground points of unfinished explore objectives in `region`: [{"pos": Vector2, "radius": float}].
func objective_points(region: String) -> Array:
	var out := []
	for id in active:
		var objs: Array = data[id].objectives
		for i in objs.size():
			var o: Dictionary = objs[i]
			if str(o.type) == "explore" and str(o.region) == region and active[id][i] < need(o):
				out.append({"pos": Vector2(float(o.pos[0]), float(o.pos[1])), "radius": float(o.radius)})
	return out


func progress_of(id: String, index: int) -> int:
	var prog: Array = active.get(id, [])
	return int(prog[index]) if index < prog.size() else 0


## BBCode block for the tracker: title then one line per objective.
func tracker_bbcode(id: String) -> String:
	var q: Dictionary = data[id]
	var ready := is_ready(id)
	var out := "[color=%s]%s[/color]" % [COLOR_READY if ready else COLOR_TITLE, q.name]
	if ready:
		out += " [color=%s](turn in)[/color]" % COLOR_READY
	var objs: Array = q.objectives
	for i in objs.size():
		var n := progress_of(id, i)
		var line := objective_text(objs[i], n)
		out += "\n  " + ("[color=%s]%s[/color]" % [COLOR_DONE, line] if n >= need(objs[i]) else line)
	return out


func _awaits_talk(id: String, proto: String) -> bool:
	var objs: Array = data[id].objectives
	for i in objs.size():
		if str(objs[i].type) == "talk" and str(objs[i].npc) == proto and progress_of(id, i) < 1:
			return true
	return false


func _drop(id: String) -> void:
	active.erase(id)
	order.erase(id)
	tracked.erase(id)


func _on_ev(d: Dictionary) -> void:
	for ev in d.get("list", []):
		apply_event(ev)


static func need(o: Dictionary) -> int:
	return int(o.get("count", 1))


static func _ints(a: Array) -> Array:
	var out := []
	for n in a:
		out.append(int(n))
	return out


static func item_name(base: String) -> String:
	return str(GameData.items().get("bases", {}).get(base, {}).get("name", Travel.pretty(base)))


## "Kill Skeleton Warrior: 3/8"; single-step objectives have no counter.
static func objective_text(o: Dictionary, n: int) -> String:
	var c := need(o)
	var count := "%d/%d" % [mini(n, c), c]
	match str(o.type):
		"kill":
			return "Kill %s: %s" % [Travel.pretty(str(o.mob)), count]
		"collect":
			return "Collect %s: %s" % [item_name(str(o.item)), count]
		"talk":
			return "Speak to %s" % NpcDialog.display_name(str(o.npc))
		"explore":
			return "Explore %s" % Travel.pretty(str(o.region))
		"clear_dungeon":
			return "Clear %s" % Travel.pretty(str(o.dungeon))
		"pvp_kill":
			return "Defeat players in %s: %s" % [Travel.pretty(str(o.region)), count]
	return str(o.type)


## [{"text", "rarity"?}] for xp/gold/guaranteed items, then `choices` flagged as such.
static func reward_lines(rw: Dictionary) -> Array:
	var out := []
	if int(rw.get("xp", 0)) > 0:
		out.append({"text": "%d XP" % int(rw.xp)})
	if int(rw.get("gold", 0)) > 0:
		out.append({"text": "%d gold" % int(rw.gold)})
	for it in rw.get("items", []):
		out.append({"text": item_name(str(it.base)), "rarity": str(it.rarity)})
	return out


static func choice_lines(rw: Dictionary) -> Array:
	var out := []
	for it in rw.get("choices", []):
		out.append({"text": item_name(str(it.base)), "rarity": str(it.rarity)})
	return out
