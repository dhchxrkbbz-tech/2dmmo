class_name SnapBuffer
extends RefCounted
## Holds snapshots that arrive while a region swap is loading. Entity kind/proto is sent only on
## first appearance, so a dropped snapshot would lose entities; they are replayed in order instead.

const MAX_HELD := 200

var held: Array = []


func push(snap: Dictionary) -> void:
	if held.size() >= MAX_HELD:
		held.pop_front()
	held.append(snap)


## Returns the held snapshots oldest first and empties the buffer.
func drain() -> Array:
	var out := held
	held = []
	return out
