class_name Crosshair
extends Control
## Aiming mark of the third-person camera (C-050): the aim ray goes through it. Centred while the mouse is captured,
## at the cursor while it is free (the aim follows the same point), plus a small hint to capture the mouse again.

const ARM := 7.0
const GAP := 4.0
const HINT := "Click / Tab: mouse look"

var free_cursor := false:
	set(v):
		free_cursor = v
		if _hint != null:
			_hint.visible = v
		queue_redraw()
var _hint: Label


func _init() -> void:
	set_anchors_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_IGNORE


func _ready() -> void:
	resized.connect(queue_redraw)
	_hint = Label.new()
	_hint.text = HINT
	_hint.add_theme_font_size_override("font_size", 13)
	_hint.add_theme_color_override("font_color", Color(1, 1, 1, 0.75))
	_hint.add_theme_color_override("font_shadow_color", Color(0, 0, 0, 0.8))
	_hint.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_hint.set_anchors_preset(Control.PRESET_CENTER_BOTTOM)
	_hint.grow_horizontal = Control.GROW_DIRECTION_BOTH
	_hint.position.y = -150.0
	_hint.visible = free_cursor
	add_child(_hint)


func _process(_delta: float) -> void:
	if free_cursor:
		queue_redraw()


## Screen point of the mark.
func point() -> Vector2:
	return get_local_mouse_position() if free_cursor else size * 0.5


func _draw() -> void:
	var c := point()
	var dark := Color(0, 0, 0, 0.7)
	var light := Color(1, 1, 1, 0.9)
	for w in [[3.0, dark], [1.5, light]]:
		var width: float = w[0]
		var col: Color = w[1]
		draw_line(c + Vector2(GAP, 0), c + Vector2(GAP + ARM, 0), col, width)
		draw_line(c - Vector2(GAP, 0), c - Vector2(GAP + ARM, 0), col, width)
		draw_line(c + Vector2(0, GAP), c + Vector2(0, GAP + ARM), col, width)
		draw_line(c - Vector2(0, GAP), c - Vector2(0, GAP + ARM), col, width)
	draw_circle(c, 1.5, light)
