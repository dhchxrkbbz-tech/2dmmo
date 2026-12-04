extends SceneTree
## Unit test: godot --headless --path client -s res://tests/snap_buffer_test.gd

var _fails := 0


func _check(ok: bool, what: String) -> void:
	print(("PASS " if ok else "FAIL ") + what)
	if not ok:
		_fails += 1


## Mimics World: entities without kind/proto are ignored unless already known.
func _apply(known: Dictionary, snap: Dictionary) -> void:
	for e in snap.ents:
		if not known.has(e.id) and not e.has("kind"):
			continue
		known[e.id] = true


func _init() -> void:
	var loading := true
	var buf := SnapBuffer.new()
	var snaps := [
		{"tick": 1, "ents": [{"id": 5, "kind": "mob", "proto": "x"}, {"id": 1, "kind": "player"}]},
		{"tick": 2, "ents": [{"id": 5, "pos": [1, 1]}]},
		{"tick": 3, "ents": [{"id": 6, "kind": "mob", "proto": "y"}]},
	]
	var known := {}
	for s in snaps:
		if loading:
			buf.push(s)
		else:
			_apply(known, s)
	_check(known.is_empty() and buf.held.size() == 3, "snaps held while loading")
	loading = false
	for s in buf.drain():
		_apply(known, s)
	_check(known.has(1) and known.has(5) and known.has(6), "first-appearance entities survive loading")
	_check(buf.held.is_empty() and buf.drain().is_empty(), "drain empties")
	for i in range(SnapBuffer.MAX_HELD + 10):
		buf.push({"tick": i, "ents": []})
	var out := buf.drain()
	_check(out.size() == SnapBuffer.MAX_HELD and int(out[0].tick) == 10 and int(out[-1].tick) == SnapBuffer.MAX_HELD + 9, "bounded, oldest dropped, order kept")
	quit(1 if _fails > 0 else 0)
