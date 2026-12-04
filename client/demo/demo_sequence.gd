class_name DemoSequence
extends RefCounted
## Timeline of scripted demo actions (V-009): events {"at": seconds, "do": name, ...} fire once, in order.

var events: Array = []
var elapsed := 0.0
var _next := 0


func _init(list: Array = []) -> void:
	events = list.duplicate()
	events.sort_custom(func(a: Dictionary, b: Dictionary) -> bool: return float(a.get("at", 0.0)) < float(b.get("at", 0.0)))


## Advances the clock and returns the events that became due.
func step(dt: float) -> Array:
	elapsed += maxf(dt, 0.0)
	var due := []
	while _next < events.size() and float(events[_next].get("at", 0.0)) <= elapsed:
		due.append(events[_next])
		_next += 1
	return due


func finished() -> bool:
	return _next >= events.size()


func duration() -> float:
	return float(events.back().get("at", 0.0)) if not events.is_empty() else 0.0
