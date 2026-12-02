class_name ActionBuffer
extends RefCounted
## Holds the latest unsent action press until the next 50 ms input takes it (one act per input).

var _pending := ""


func press(act: String) -> void:
	_pending = act


func has_pending() -> bool:
	return _pending != ""


## Returns the buffered act (cleared), else `held` (e.g. "attack" while LMB is down), else "".
func take(held: String = "") -> String:
	var a := _pending
	_pending = ""
	return a if a != "" else held
