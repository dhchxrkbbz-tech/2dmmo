class_name StreamBudget
extends RefCounted
## Per-frame build budget shared by all streaming layers: `ms` of wall time (a chunk build is not interruptible, so
## the last one may overshoot) or, for tests, a fixed number of builds (`items`).

const DEFAULT_MS := 4.0

var items := -1  ## >= 0: allow exactly that many more builds this frame (deterministic, for tests)
var used := 0  ## builds this frame
var _end_usec := 0


func start(ms: float = DEFAULT_MS, max_items: int = -1) -> void:
	_end_usec = Time.get_ticks_usec() + int(ms * 1000.0)
	items = max_items
	used = 0


## May another build start? The first one of a frame is always allowed.
func allow() -> bool:
	if used == 0:
		return items != 0
	if items >= 0:
		return used < items
	return Time.get_ticks_usec() < _end_usec


func spent() -> void:
	used += 1
