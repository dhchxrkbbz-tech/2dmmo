class_name ZoneState
extends RefCounted
## Own current named zone (`zone` event) and PvP flag (`pvp_zone` event) in the seamless world.

var id := ""
var zone_name := ""
var kind := "wild"
var level: Array = []
var pvp_on := false


func reset() -> void:
	id = ""
	zone_name = ""
	kind = "wild"
	level = []
	pvp_on = false


## Applies a `zone` event; true when the zone changed (a banner is due).
func apply_zone(ev: Dictionary) -> bool:
	var new_id := str(ev.get("id", "")) if ev.get("id") != null else ""
	var new_kind := str(ev.get("kind", "wild"))
	var changed := new_id != id or new_kind != kind
	id = new_id
	zone_name = str(ev.get("name", ""))
	kind = new_kind
	level = ev.get("level", []) if ev.get("level") is Array else []
	return changed


func apply_pvp(on: bool) -> void:
	pvp_on = on


func banner_text() -> String:
	var text := zone_name if zone_name != "" else Travel.pretty(id)
	if text == "":
		return ""
	if kind == "pvp":
		text += "  (PvP zone)"
	elif kind == "safe":
		text += "  (Safe zone)"
	if level.size() == 2:
		text += "  Lv %d-%d" % [int(level[0]), int(level[1])]
	return text


## Short HUD label: "Safe zone", "PvP zone - ..." or "".
func label() -> String:
	if pvp_on:
		return "PvP zone - players can attack you!"
	if kind == "safe" or kind == "pvp":
		return "Safe zone"
	return ""
