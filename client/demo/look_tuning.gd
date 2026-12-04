class_name LookTuning
extends RefCounted
## Visual tuning table for the day cycle (V-009): per-keyframe absolute overrides plus global multipliers,
## loaded from look.json. Keys are DayCycle.KEYS ids; `exposure` is an alias of `brightness`.
## An empty table leaves every keyframe untouched.

const PATH := "res://demo/look.json"
const ALIAS := {"exposure": "brightness"}


## look.json text -> tuning table {"keys": {id: {field: value}}, "mul": {field: factor}}; {} when invalid.
static func parse(text: String) -> Dictionary:
	var j: Variant = JSON.parse_string(text)
	if not j is Dictionary:
		return {}
	var out := {"keys": {}, "mul": {}}
	var keys: Dictionary = j.get("keys", {})
	for id in keys:
		var row := {}
		for f in (keys[id] as Dictionary):
			var field := str(ALIAS.get(f, f))
			if field in DayCycle.COLOR_FIELDS:
				row[field] = Color.html(str(keys[id][f]))
			elif field in DayCycle.FLOAT_FIELDS:
				row[field] = float(keys[id][f])
		out.keys[str(id)] = row
	var mul: Dictionary = j.get("mul", {})
	for f in mul:
		var field := str(ALIAS.get(f, f))
		if field in DayCycle.FLOAT_FIELDS:
			out.mul[field] = float(mul[f])
	return out


static func load_file(path: String = PATH) -> Dictionary:
	var f := FileAccess.open(path, FileAccess.READ)
	return parse(f.get_as_text()) if f != null else {}


## The keyframe with the overrides applied (same object when there is nothing to change).
static func apply(key: Dictionary, tuning: Dictionary) -> Dictionary:
	if tuning.is_empty():
		return key
	var out := key.duplicate()
	var row: Dictionary = tuning.get("keys", {}).get(str(key.get("id", "")), {})
	for f in row:
		out[f] = row[f]
	var mul: Dictionary = tuning.get("mul", {})
	for f in mul:
		out[f] = float(out[f]) * float(mul[f])
	return out
