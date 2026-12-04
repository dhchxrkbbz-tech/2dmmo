class_name TipState
extends RefCounted
## Onboarding tips: each trigger fires once per character; seen triggers and the global
## "don't show tips" switch persist in a small ConfigFile (user://tips.cfg).

const PATH := "user://tips.cfg"

var disabled := false
var _by_trigger := {}  ## trigger -> Array of tip texts
var _seen := {}  ## trigger -> true
var _path := PATH
var _section := ""


## Loads the persisted state for `char_id`; `tips` is the tips.json array.
func setup(tips: Array, char_id: int, path: String = PATH) -> void:
	_path = path
	_section = "char_%d" % char_id
	_by_trigger.clear()
	for t in tips:
		if t is Dictionary and t.has("trigger") and t.has("text"):
			var list: Array = _by_trigger.get(str(t.trigger), [])
			list.append(str(t.text))
			_by_trigger[str(t.trigger)] = list
	_seen.clear()
	disabled = false
	var cfg := ConfigFile.new()
	if cfg.load(_path) != OK:
		return
	disabled = bool(cfg.get_value("tips", "disabled", false))
	for s in cfg.get_value(_section, "seen", []):
		_seen[str(s)] = true


## Tip texts to show for `trigger`: empty when disabled, unknown or already seen. Marks it seen.
func fire(trigger: String) -> Array:
	if disabled or _seen.has(trigger) or not _by_trigger.has(trigger):
		return []
	_seen[trigger] = true
	_save()
	return _by_trigger[trigger].duplicate()


func has_seen(trigger: String) -> bool:
	return _seen.has(trigger)


func set_disabled(on: bool) -> void:
	disabled = on
	_save()


func _save() -> void:
	var cfg := ConfigFile.new()
	cfg.load(_path)
	cfg.set_value("tips", "disabled", disabled)
	cfg.set_value(_section, "seen", _seen.keys())
	cfg.save(_path)
