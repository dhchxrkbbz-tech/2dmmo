class_name CooldownPie
extends Control
## Radial cooldown wipe over a hotbar slot: a dark pie that covers the part of the cooldown still to run, starting at the
## top and shrinking clockwise as it ends.

const COLOR := Color(0.0, 0.0, 0.0, 0.62)
const EDGE := Color(1.0, 0.95, 0.7, 0.55)
const STEPS := 48

var frac := 0.0:  ## 1 = just used, 0 = ready
	set(v):
		if not is_equal_approx(v, frac):
			frac = v
			queue_redraw()


func _init() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	clip_contents = true


func _draw() -> void:
	if frac <= 0.0:
		return
	var c := size * 0.5
	var r := size.length()
	var a0 := -PI * 0.5 + TAU * (1.0 - frac)
	var a1 := -PI * 0.5 + TAU
	var poly := PackedVector2Array([c])
	var n := maxi(2, int(ceil(STEPS * frac)))
	for i in n + 1:
		var a := lerpf(a0, a1, float(i) / n)
		poly.append(c + Vector2(cos(a), sin(a)) * r)
	draw_colored_polygon(poly, COLOR)
	draw_line(c, c + Vector2(cos(a0), sin(a0)) * r, EDGE, 1.5)
