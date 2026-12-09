class_name Crosshair
extends Control
## Centre-of-screen aiming mark of the third-person camera (C-050): the aim ray starts here.

const ARM := 7.0
const GAP := 4.0


func _init() -> void:
	set_anchors_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_IGNORE


func _ready() -> void:
	resized.connect(queue_redraw)


func _draw() -> void:
	var c := size * 0.5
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
