extends SceneTree
## Unit test: cosmetic prop physics budget, selection, topple, sleep, reset (V-008).
## godot --headless --path client -s res://tests/prop_physics_test.gd

var _fails := 0


func _init() -> void:
	_run.call_deferred()


func _check(ok: bool, what: String) -> void:
	print(("PASS " if ok else "FAIL ") + what)
	if not ok:
		_fails += 1


func _body(kind: String, at: Vector3) -> Dictionary:
	var n := Node3D.new()
	n.position = at
	return PropPhysics.new_body(n, kind)


func _run() -> void:
	var pts := PackedVector2Array([Vector2(1, 0), Vector2(30, 0), Vector2(3, 0), Vector2(2, 0), Vector2(5, 0)])
	var sel := PropPhysics.select(pts, Vector2.ZERO, 3)
	_check(Array(sel) == [0, 3, 2], "select: nearest first, capped by budget, culled by radius")
	_check(PropPhysics.select(pts, Vector2.ZERO, 0).is_empty(), "select: zero budget selects nothing")
	var budgets := []
	for p in Quality.PRESETS:
		budgets.append(int(p.props))
	var mono := true
	for i in budgets.size() - 1:
		mono = mono and budgets[i] <= budgets[i + 1]
	_check(budgets[0] == 0 and mono, "quality preset budgets are monotonic, Low is off")
	_check(PropPhysics.kind_of("bush_green_02") == "bush" and PropPhysics.kind_of("crate") == "crate" and PropPhysics.kind_of("rock_large") == "", "kind_of")
	var b := _body("barrel", Vector3(4, 0, 4))
	PropPhysics.impulse(b, Vector2.RIGHT, 3.0)
	for i in 120:
		b.awake = PropPhysics.step(b, 0.02)
	_check(b.toppled and absf(b.tilt - PropPhysics.LYING_TILT) < 0.05, "strong push topples a barrel")
	_check(b.off.x > 0.0 and b.off.length() <= PropPhysics.MAX_DRIFT + 0.001, "drift is positive and capped")
	for i in 200:
		b.awake = PropPhysics.step(b, 0.02)
	_check(not b.awake, "settled body falls asleep")
	PropPhysics.reset_body(b)
	_check(b.tilt == 0.0 and b.off == Vector2.ZERO and not b.toppled, "reset restores the home pose")
	var c := _body("crate", Vector3.ZERO)
	PropPhysics.impulse(c, Vector2.RIGHT, 0.2)
	for i in 300:
		c.awake = PropPhysics.step(c, 0.02)
	_check(not c.toppled and not c.awake and c.tilt == 0.0, "gentle nudge wobbles back upright and sleeps")
	var bush := _body("bush", Vector3.ZERO)
	PropPhysics.impulse(bush, Vector2.UP, 3.0)
	for i in 300:
		bush.awake = PropPhysics.step(bush, 0.02)
	_check(not bush.toppled and bush.off == Vector2.ZERO, "bushes sway but never move or topple")
	var root := Node3D.new()
	var crate := Node3D.new()
	crate.position = Vector3(2, 0, 0)
	crate.set_meta(PropPhysics.META, "crate")
	root.add_child(crate)
	var far := Node3D.new()
	far.position = Vector3(90, 0, 0)
	far.set_meta(PropPhysics.META, "barrel")
	root.add_child(far)
	var pp := PropPhysics.new()
	pp.budget = 4
	pp.bind(root)
	_check(pp.bodies.size() == 2, "bind collects tagged props")
	pp.tick(0.02, Vector2.ZERO, {})
	_check(pp.active.size() == 1, "far prop is culled from the active set")
	pp.push(Vector2(1.5, 0), 2.0, 4.0)
	pp.tick(0.02, Vector2.ZERO, {})
	_check(pp.bodies[0].awake and crate.position.x > 2.0, "push wakes and moves a prop in range")
	pp.tick(0.02, Vector2(60, 0), {})
	pp.tick(0.6, Vector2(60, 0), {})
	_check(not PropPhysics.displaced(pp.bodies[0]) and is_equal_approx(crate.position.x, 2.0), "displaced prop resets when the player is far")
	root.free()
	print("FAILS: %d" % _fails)
	quit(1 if _fails > 0 else 0)