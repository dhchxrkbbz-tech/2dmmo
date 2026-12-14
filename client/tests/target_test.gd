extends SceneTree
## Unit tests: click picking and the sticky select / auto input fields (protocol 2).
## godot --headless --path client -s res://tests/target_test.gd

var _fails := 0


func _check(ok: bool, what: String) -> void:
	print(("PASS " if ok else "FAIL ") + what)
	if not ok:
		_fails += 1


func _init() -> void:
	_pick()
	_state()
	quit(1 if _fails > 0 else 0)


func _ent(x: float, y: float, z: float, r: float = 0.4, h: float = 1.8) -> Dictionary:
	return {"feet": Vector3(x, y, z), "radius": r, "height": h}


func _pick() -> void:
	var origin := Vector3(0, 1.6, 0)
	var fwd := Vector3(0, 0, 1)
	_check(TargetPick.capsule_hit(origin, fwd, Vector3(0, 0, 10), 0.4, 1.8) > 0.0, "a ray through the body hits the capsule")
	_check(absf(TargetPick.capsule_hit(origin, fwd, Vector3(0, 0, 10), 0.4, 1.8) - 9.65) < 0.1, "hit distance is the front surface")
	_check(TargetPick.capsule_hit(origin, fwd, Vector3(1.0, 0, 10), 0.4, 1.8) < 0.0, "a ray 1 m beside the body misses")
	_check(TargetPick.capsule_hit(origin, fwd, Vector3(0.5, 0, 10), 0.4, 1.8) < 0.0, "a ray 0.5 m beside misses the bare capsule")
	_check(TargetPick.capsule_hit(origin, fwd, Vector3(0, 0, -10), 0.4, 1.8) < 0.0, "a body behind the origin is not hit")
	_check(TargetPick.capsule_hit(Vector3(0, 6, 0), Vector3(0, 0, 1), Vector3(0, 0, 10), 0.4, 1.8) < 0.0, "a ray passing above the head misses")
	var down := Vector3(0, -0.5, 1).normalized()
	_check(TargetPick.capsule_hit(Vector3(0, 6, 0), down, Vector3(0, 0, 10), 0.4, 1.8) > 0.0, "a camera above the player picks along a downward ray")

	var ents := {1: _ent(0.3, 0, 10), 2: _ent(0, 0, 20), 3: _ent(5, 0, 6)}
	_check(TargetPick.pick(origin, fwd, ents) == 1, "generous pick: 0.3 m off the ray still selects, nearest first")
	_check(TargetPick.pick(origin, fwd, {2: _ent(0, 0, 20), 3: _ent(5, 0, 6)}) == 2, "the far one when the near one is not on the ray")
	_check(TargetPick.pick(origin, fwd, {3: _ent(5, 0, 6)}) == -1, "empty space picks nothing")
	var hill := func(p: Vector2) -> float: return 6.0 if p.y > 5.0 and p.y < 8.0 else 0.0
	_check(TargetPick.pick(origin, fwd, {1: _ent(0, 0, 10)}, hill) == -1, "terrain between camera and entity hides it")
	_check(TargetPick.pick(origin, fwd, {1: _ent(0, 0, 10)}, Callable(), func(p: Vector3) -> bool: return p.z > 4.0 and p.z < 5.0) == -1, "a solid prop footprint hides it")
	_check(TargetPick.pick(origin, fwd, {1: _ent(0, 0, 10)}, func(_p: Vector2) -> float: return 0.0, func(_p: Vector3) -> bool: return false) == 1, "open ground does not hide")
	_check(TargetPick.pick(origin, fwd, {1: _ent(0, 0, 90)}) == -1, "beyond the pick range nothing")


func _state() -> void:
	var t := TargetState.new()
	_check(not t.locked_on() and t.fields().is_empty(), "nothing selected, nothing sent")
	t.select(7)
	_check(t.locked_on() and t.id == 7, "a click selects at once")
	var sent := 0
	for i in 6:
		var f := t.fields()
		if f.has("select"):
			sent += 1
			_check(f.select == 7, "select repeats the id")
	_check(sent == TargetState.RESEND, "the select is sent on %d consecutive inputs, then stops (sticky on the server)" % TargetState.RESEND)

	t.apply({"target": 7, "auto": true, "pause": "range"})
	_check(t.id == 7 and t.auto and t.pause == "range", "server state: target, auto, pause")
	t.apply({"target": 7, "auto": true, "pause": null})
	_check(t.pause == "", "pause cleared by null")
	t.toggle_auto()
	_check(not t.auto, "key 1 flips the switch at once")
	var f := t.fields()
	_check(f.get("auto", true) == false and not f.has("select"), "auto is sent as a sticky field")
	t.apply({"target": 7, "auto": true})
	_check(not t.auto, "a snapshot during the resend window does not undo the key press")
	t.fields()
	t.fields()
	t.apply({"target": 7, "auto": true})
	_check(t.auto, "after the resend window the server value rules again")

	_check(t.clear() and t.id == 0 and t.fields().get("select", 1) == null, "Esc clears the selection and sends select null")
	_check(not t.clear(), "Esc with nothing selected clears nothing (opens the menu)")
	t.apply({"target": null, "auto": false})
	_check(t.id == 0, "the confirming snapshot for the clear")
	t.apply({"target": 9, "auto": false})
	_check(t.id == 9 and not t.auto, "a server-side selection (no pending click) is adopted")
	t.select(12)
	t.apply({"target": 9, "auto": false, "pause": null})
	_check(t.id == 12, "an older snapshot does not undo a click still in flight")
	t.apply({"target": 12, "auto": true})
	_check(t.id == 12 and t.auto, "the confirming snapshot settles it")
	t.select(13)
	for i in TargetState.CONFIRM_INPUTS + 1:
		t.fields()
	_check(t.id == 12, "a select the server never confirmed falls back to its target")
	t.forget(12)
	_check(not t.locked_on(), "a vanished target drops the lock-on")
	t.select(5)
	t.reset()
	_check(not t.locked_on() and not t.auto and t.fields().is_empty(), "reset (region change / death) clears everything")
	t.select(0)
	_check(not t.locked_on(), "select(0) is ignored")
