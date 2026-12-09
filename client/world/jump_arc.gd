class_name JumpArc
extends RefCounted
## Predicted jump (S-050): a parabola of `height_m` over `duration_s` (balance.jump), offset above the terrain.
## Started by the local Space press; the server `jump` event (start tick `t`) phase-corrects it. No server event
## within CONFIRM_S means the jump was refused and the prediction is dropped.

const CONFIRM_S := 0.5

var height_m := 1.2
var duration_s := 0.6
var cooldown_s := 0.15
var stamina_cost := 6.0
var start := -1.0e9  ## local clock of the take-off
var confirmed := false
var _end := -1.0e9


static func from_balance(b: Dictionary) -> JumpArc:
	var j := JumpArc.new()
	var d: Dictionary = b.get("jump", {})
	j.height_m = float(d.get("height_m", 1.2))
	j.duration_s = float(d.get("duration_s", 0.6))
	j.cooldown_s = float(d.get("cooldown_s", 0.15))
	j.stamina_cost = float(d.get("stamina_cost", 6))
	return j


static func height_at(elapsed: float, h: float, dur: float) -> float:
	if elapsed < 0.0 or elapsed > dur:
		return 0.0
	var k := elapsed / dur
	return 4.0 * h * k * (1.0 - k)


func airborne(now: float) -> bool:
	return now - start <= duration_s


## A jump can start when not airborne and the landing cooldown has passed.
func ready(now: float) -> bool:
	return now >= _end + cooldown_s and not airborne(now)


func begin(now: float) -> void:
	start = now
	_end = now + duration_s
	confirmed = false


## Server confirmation: take-off was `age_s` seconds before `now`. A running local arc keeps its (earlier) phase;
## otherwise the arc starts at the server phase.
func confirm(now: float, age_s: float) -> void:
	confirmed = true
	if not airborne(now):
		start = now - age_s
		_end = start + duration_s


func height(now: float) -> float:
	if not confirmed and now - start > CONFIRM_S:
		start = -1.0e9
		return 0.0
	return height_at(now - start, height_m, duration_s)
