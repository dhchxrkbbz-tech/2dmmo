class_name BossBar
extends Control
## Top-centre boss HP bar: name, phase marks, current phase, enrage countdown, reset notice.

const W := 460.0
const H := 20.0
const RESET_SHOW_S := 3.0

var _name: Label
var _fill: ColorRect
var _hp_text: Label
var _phase: Label
var _enrage: Label
var _marks: Array = []
var _marks_root: Control
var _proto := ""
var _reset_until := -1.0

var shown := false
var phase := 0
var enraged := false
var reset_shown := false


func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	set_anchors_preset(Control.PRESET_FULL_RECT)
	var back := ColorRect.new()
	back.name = "Back"
	back.color = Color(0.08, 0.06, 0.06, 0.9)
	back.size = Vector2(W, H)
	back.mouse_filter = Control.MOUSE_FILTER_IGNORE
	back.anchor_left = 0.5
	back.anchor_right = 0.5
	back.offset_left = -W / 2.0
	back.offset_right = W / 2.0
	back.offset_top = 40.0
	back.offset_bottom = 40.0 + H
	add_child(back)
	_fill = ColorRect.new()
	_fill.color = Color(0.7, 0.1, 0.1)
	_fill.size = Vector2(W, H)
	_fill.mouse_filter = Control.MOUSE_FILTER_IGNORE
	back.add_child(_fill)
	_marks_root = Control.new()
	_marks_root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	back.add_child(_marks_root)
	_hp_text = _label(back, 12, Vector2(W, H), HORIZONTAL_ALIGNMENT_CENTER)
	_name = _label(back, 18, Vector2(W, 22), HORIZONTAL_ALIGNMENT_CENTER)
	_name.position.y = -26
	_name.add_theme_color_override("font_color", Color("#F0DDA0"))
	_phase = _label(back, 13, Vector2(W / 2.0, 20), HORIZONTAL_ALIGNMENT_LEFT)
	_phase.position.y = H + 2
	_enrage = _label(back, 13, Vector2(W / 2.0, 20), HORIZONTAL_ALIGNMENT_RIGHT)
	_enrage.position = Vector2(W / 2.0, H + 2)
	visible = false


func _label(parent: Control, size: int, box: Vector2, align: HorizontalAlignment) -> Label:
	var l := Label.new()
	l.size = box
	l.horizontal_alignment = align
	l.add_theme_font_size_override("font_size", size)
	l.add_theme_color_override("font_outline_color", Color.BLACK)
	l.add_theme_constant_override("outline_size", 5)
	l.mouse_filter = Control.MOUSE_FILTER_IGNORE
	parent.add_child(l)
	return l


## Engage: `proto` is the boss mob id (name and phase marks come from game data).
func show_boss(proto: String) -> void:
	_proto = proto
	shown = true
	reset_shown = false
	visible = true
	_name.text = Travel.pretty(proto)
	for m in _marks:
		m.queue_free()
	_marks.clear()
	for f in BossState.phase_marks(proto):
		var m := ColorRect.new()
		m.color = Color(1, 1, 1, 0.85)
		m.size = Vector2(2, H)
		m.position.x = W * float(f)
		m.mouse_filter = Control.MOUSE_FILTER_IGNORE
		_marks_root.add_child(m)
		_marks.append(m)


func hide_boss() -> void:
	shown = false
	reset_shown = false
	visible = false


## Boss went back to full HP (phase 0): bar stays briefly with a notice, then hides.
func show_reset(clock: float) -> void:
	phase = 0
	enraged = false
	reset_shown = true
	_reset_until = clock + RESET_SHOW_S
	_phase.text = "Boss reset"
	_enrage.text = ""
	_fill.size.x = W


func update(hp: int, hp_max: int, state: BossState, now_tick: float, clock: float) -> void:
	if reset_shown:
		if clock >= _reset_until:
			hide_boss()
		return
	_fill.size.x = W * clampf(float(hp) / float(maxi(hp_max, 1)), 0.0, 1.0)
	_hp_text.text = "%d / %d" % [hp, hp_max]
	phase = state.phase
	_phase.text = "Phase %d" % phase
	enraged = state.enraged(now_tick)
	var left := state.enrage_left(now_tick)
	if enraged:
		_enrage.text = "ENRAGED"
		_enrage.add_theme_color_override("font_color", Color(1, 0.3, 0.2))
		_fill.color = Color(0.9, 0.25, 0.05)
	else:
		_enrage.text = "" if left < 0.0 else "Enrage %s" % BossState.clock_text(left)
		_enrage.add_theme_color_override("font_color", Color(1, 0.85, 0.4) if left > 30.0 or left < 0.0 else Color(1, 0.5, 0.3))
		_fill.color = Color(0.7, 0.1, 0.1)


func mark_count() -> int:
	return _marks.size()


func enrage_text() -> String:
	return _enrage.text


func phase_text() -> String:
	return _phase.text


func name_text() -> String:
	return _name.text
