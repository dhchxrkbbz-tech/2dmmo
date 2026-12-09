class_name DoubleTap
extends RefCounted
## Double-tap detection for the dodge (C-050): the same direction key pressed twice within WINDOW seconds.
## Only fresh presses count (no key-repeat echoes). A third quick press starts a new pair.

const WINDOW := 0.28
const NONE := -1

var _last_key := NONE
var _last_t := -1.0e9


## Registers a fresh press of `key` at time `now` (seconds). True when it completes a double tap.
func press(key: int, now: float) -> bool:
	if key == _last_key and now - _last_t <= WINDOW:
		_last_key = NONE
		_last_t = -1.0e9
		return true
	_last_key = key
	_last_t = now
	return false


func reset() -> void:
	_last_key = NONE
	_last_t = -1.0e9
