class_name EntityInterp
extends RefCounted
## Snapshot interpolation: renders `DELAY` seconds in the past from received samples.

const DELAY := 0.1
const MAX_SAMPLES := 24

var _samples: Array = []  ## [time, pos, yaw, jy]


func add(t: float, pos: Variant, yaw: Variant, jy: Variant = null) -> void:
	var last: Array = _samples.back() if not _samples.is_empty() else [0.0, Vector2.ZERO, 0.0, 0.0]
	_samples.append([t, pos if pos != null else last[1], yaw if yaw != null else last[2], jy if jy != null else last[3]])
	if _samples.size() > MAX_SAMPLES:
		_samples.pop_front()


## Teleport: drop the history so the entity does not glide across the jump.
func snap(t: float, pos: Vector2) -> void:
	var yaw: float = _samples.back()[2] if not _samples.is_empty() else 0.0
	_samples.clear()
	_samples.append([t, pos, yaw, 0.0])


func is_empty() -> bool:
	return _samples.is_empty()


## Returns [pos: Vector2, yaw: float, jy: float] for time `now` (no extrapolation).
func sample(now: float) -> Array:
	var rt := now - DELAY
	if _samples.size() == 1 or rt <= _samples[0][0]:
		return [_samples[0][1], _samples[0][2], _samples[0][3]]
	for i in range(1, _samples.size()):
		var b: Array = _samples[i]
		if rt <= b[0]:
			var a: Array = _samples[i - 1]
			var k := inverse_lerp(a[0], b[0], rt)
			return [a[1].lerp(b[1], k), lerp_angle(a[2], b[2], k), lerpf(a[3], b[3], k)]
	var l: Array = _samples.back()
	return [l[1], l[2], l[3]]
