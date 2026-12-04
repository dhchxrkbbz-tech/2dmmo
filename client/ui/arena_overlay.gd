class_name ArenaOverlay
extends Control
## Arena / PvP overlays: match-found popup with countdown, round countdown, team indicator with the
## round timer, result screen (auto-closes), PvP zone banner and the cancelled / kill toasts.

const FIGHT_FLASH_MS := 1200
const ZONE_HOLD := 2.5
const CANCEL_TEXTS := {
	"declined": "Arena match cancelled: a player declined.",
	"timeout": "Arena match cancelled: not everyone accepted in time.",
	"unavailable": "Arena match cancelled: a player was unavailable.",
}
const OUTCOME_TEXTS := {1: "Victory!", 0: "Draw", -1: "Defeat"}
const OUTCOME_COLORS := {1: Color(0.45, 0.95, 0.5), 0: Color(0.85, 0.85, 0.85), -1: Color(1.0, 0.35, 0.3)}

var toast: Callable  ## (text) -> void
var _arena: ArenaState
var _net: Node
var _now_tick: Callable  ## () -> float, estimated server tick
var _found: PanelContainer
var _found_label: Label
var _countdown: Label
var _team: Label
var _result: PanelContainer
var _result_title: Label
var _result_rating: Label
var _zone: Label
var _zone_tween: Tween


func setup(arena: ArenaState, net: Node, now_tick: Callable) -> void:
	_arena = arena
	_net = net
	_now_tick = now_tick
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	set_anchors_preset(Control.PRESET_FULL_RECT)
	_build_found()
	_countdown = _big_label(72, -150.0)
	_team = _big_label(16, 0.0)
	_team.set_anchors_and_offsets_preset(Control.PRESET_CENTER_TOP, Control.PRESET_MODE_MINSIZE, 12)
	_zone = _big_label(26, 0.0)
	_zone.set_anchors_and_offsets_preset(Control.PRESET_CENTER_TOP, Control.PRESET_MODE_MINSIZE, 190)
	_zone.visible = true
	_zone.modulate.a = 0.0
	_build_result()
	arena.cancelled.connect(func(reason: String) -> void: _say(CANCEL_TEXTS.get(reason, "Arena match cancelled.")))
	arena.killed.connect(func(gold: int, kills: int) -> void: _say("PvP kill! +%d gold (%d kills)" % [gold, kills]))
	arena.zone_changed.connect(show_zone)
	arena.changed.connect(_on_changed)


func accept() -> void:
	_answer("arena_accept")
	_arena.accepted = true
	_refresh_found()


func decline() -> void:
	_answer("arena_decline")


func _answer(t: String) -> void:
	if _arena.found.is_empty():
		return
	Sfx.play("ui_click")
	_net.request_errors(t, {"match": _arena.found.match}, func(e: Dictionary) -> void:
		var code := str(e.get("code", ""))
		_say(ArenaPanel.ERRORS.get(code, ErrorText.readable(code, str(e.get("msg", ""))))))


## Round countdown text for the current server tick: the seconds left, "FIGHT!" briefly, else "".
func countdown_text() -> String:
	if _arena.phase == "countdown":
		return str(maxi(1, ceili((_arena.until_tick - float(_now_tick.call())) / CombatState.TICK_RATE)))
	if _arena.phase == "fight" and Time.get_ticks_msec() - _arena.phase_ms < FIGHT_FLASH_MS:
		return "FIGHT!"
	return ""


func team_text() -> String:
	if not _arena.in_match or _arena.team < 0 or _arena.phase == "ended":
		return ""
	var s := "Arena %s - Team %d" % [_arena.mode, _arena.team + 1]
	if _arena.phase == "fight":
		var left := maxi(0, int((_arena.until_tick - float(_now_tick.call())) / CombatState.TICK_RATE))
		s += "   %d:%02d" % [floori(left / 60.0), left % 60]
	return s


## PvP zone banner: red on entering, green on leaving; fades out by itself.
func show_zone(on: bool) -> void:
	_zone.text = "PvP zone - other players can attack you!" if on else "You left the PvP zone."
	_zone.add_theme_color_override("font_color", Color(1, 0.3, 0.25) if on else Color(0.5, 0.9, 0.5))
	_zone.modulate.a = 1.0
	if _zone_tween != null:
		_zone_tween.kill()
	_zone_tween = create_tween()
	_zone_tween.tween_interval(ZONE_HOLD)
	_zone_tween.tween_property(_zone, "modulate:a", 0.0, 1.0)
	if on:
		Sfx.play("ui_open")


func zone_text() -> String:
	return _zone.text if _zone.modulate.a > 0.0 else ""


func result_shown() -> bool:
	return _result.visible


func found_shown() -> bool:
	return _found.visible


func _say(text: String) -> void:
	if toast.is_valid():
		toast.call(text)


func _on_changed() -> void:
	var was := _found.visible
	_refresh_found()
	if _found.visible and not was:
		Sfx.play("ui_open")
	if not _arena.result.is_empty():
		var r: Dictionary = _arena.result
		_result_title.text = OUTCOME_TEXTS.get(int(r.outcome), "")
		_result_title.add_theme_color_override("font_color", OUTCOME_COLORS.get(int(r.outcome), Color.WHITE))
		var diff := int(r.new) - int(r.old)
		_result_rating.text = "%s rating  %d -> %d (%+d)" % [r.mode, int(r.old), int(r.new), diff]


func _refresh_found() -> void:
	_found.visible = not _arena.found.is_empty() and not _arena.found_stale()
	if _found.visible:
		var mode: String = _arena.found.mode
		_found_label.text = "Arena %s match found!  %d s%s" % [mode, ceili(_arena.found_remaining()), "  (waiting for the others)" if _arena.accepted else ""]
		for b in _found.find_children("*", "Button", true, false):
			if b.text == "Accept":
				b.disabled = _arena.accepted


func _process(_delta: float) -> void:
	if _found.visible or not _arena.found.is_empty():
		_refresh_found()
	var c := countdown_text()
	_countdown.text = c
	_countdown.visible = c != ""
	var t := team_text()
	_team.text = t
	_team.visible = t != ""
	_result.visible = _arena.result_visible()


func _build_found() -> void:
	_found = PanelContainer.new()
	_found.visible = false
	_found.mouse_filter = Control.MOUSE_FILTER_STOP
	var box := VBoxContainer.new()
	_found.add_child(box)
	_found_label = Label.new()
	box.add_child(_found_label)
	var row := HBoxContainer.new()
	row.alignment = BoxContainer.ALIGNMENT_CENTER
	box.add_child(row)
	var yes := Button.new()
	yes.text = "Accept"
	yes.pressed.connect(accept)
	row.add_child(yes)
	var no := Button.new()
	no.text = "Decline"
	no.pressed.connect(decline)
	row.add_child(no)
	add_child(_found)
	_found.set_anchors_and_offsets_preset(Control.PRESET_CENTER_TOP, Control.PRESET_MODE_MINSIZE, 210)


func _build_result() -> void:
	_result = PanelContainer.new()
	_result.visible = false
	_result.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var box := VBoxContainer.new()
	_result.add_child(box)
	_result_title = Label.new()
	_result_title.add_theme_font_size_override("font_size", 40)
	_result_title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	box.add_child(_result_title)
	_result_rating = Label.new()
	_result_rating.add_theme_font_size_override("font_size", 18)
	_result_rating.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	box.add_child(_result_rating)
	add_child(_result)
	_result.set_anchors_and_offsets_preset(Control.PRESET_CENTER, Control.PRESET_MODE_MINSIZE)
	_result.grow_horizontal = Control.GROW_DIRECTION_BOTH


func _big_label(size_px: int, y: float) -> Label:
	var l := Label.new()
	l.add_theme_font_size_override("font_size", size_px)
	l.add_theme_color_override("font_outline_color", Color.BLACK)
	l.add_theme_constant_override("outline_size", 8)
	l.mouse_filter = Control.MOUSE_FILTER_IGNORE
	l.set_anchors_and_offsets_preset(Control.PRESET_CENTER, Control.PRESET_MODE_MINSIZE)
	l.offset_top = y
	l.grow_horizontal = Control.GROW_DIRECTION_BOTH
	l.visible = false
	add_child(l)
	return l
