class_name Stamina
extends RefCounted
## Own stamina: server value wins; between snapshots the sprint drain and the regeneration are predicted.

var value := 100.0
var max_value := 100.0
var exhausted := false
var _since_use := 99.0
var _drain := 20.0
var _regen := 15.0
var _delay := 1.0
var _resume := 20.0
var dodge_cost := 25.0
var sprint_mult := 1.6


static func from_balance(b: Dictionary) -> Stamina:
	var s := Stamina.new()
	var st: Dictionary = b.get("stamina", {})
	s.max_value = float(st.get("max", 100))
	s.value = s.max_value
	s._drain = float(st.get("sprint_drain_per_s", 20))
	s._regen = float(st.get("regen_per_s", 15))
	s._delay = float(st.get("regen_delay_s", 1.0))
	s._resume = float(st.get("sprint_resume", 20))
	s.dodge_cost = float(b.get("dodge", {}).get("stamina_cost", 25))
	s.sprint_mult = float(b.get("player", {}).get("sprint_mult", 1.6))
	return s


## Server value (snapshot or CharState); a missing key leaves the prediction alone.
func apply(d: Dictionary) -> void:
	if d.has("stamina_max"):
		max_value = float(d.stamina_max)
	if d.has("stamina"):
		value = clampf(float(d.stamina), 0.0, max_value)
		_update_exhausted()


func can_sprint() -> bool:
	return not exhausted and value > 0.0


func can_dodge() -> bool:
	return value >= dodge_cost


func spend_dodge() -> void:
	value = maxf(value - dodge_cost, 0.0)
	_since_use = 0.0


func can_jump(cost: float) -> bool:
	return value >= cost


func spend_jump(cost: float) -> void:
	value = maxf(value - cost, 0.0)
	_since_use = 0.0


func tick(dt: float, sprinting: bool) -> void:
	if sprinting:
		value = maxf(value - _drain * dt, 0.0)
		_since_use = 0.0
	else:
		_since_use += dt
		if _since_use >= _delay:
			value = minf(value + _regen * dt, max_value)
	_update_exhausted()


func fraction() -> float:
	return clampf(value / maxf(max_value, 1.0), 0.0, 1.0)


func _update_exhausted() -> void:
	if value <= 0.0:
		exhausted = true
	elif exhausted and value >= _resume:
		exhausted = false
