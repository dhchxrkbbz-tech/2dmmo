extends SceneTree
## Unit test: camera height damping and occluder fade geometry (V-007).
## godot --headless --path client -s res://tests/camera_test.gd

var _fails := 0


func _init() -> void:
	_run.call_deferred()


func _check(ok: bool, what: String) -> void:
	print(("PASS " if ok else "FAIL ") + what)
	if not ok:
		_fails += 1


func _run() -> void:
	var root := Node3D.new()
	get_root().add_child(root)
	var y := 0.0
	for i in 20:
		y = IsoCamera.smooth_y(y, 1.0, 0.05)
	_check(y > 0.5 and y < 1.0, "damped approach, no overshoot")
	_check(IsoCamera.smooth_y(0.0, 100.0, 0.05) == 100.0, "large jump snaps")
	_check(absf(IsoCamera.smooth_y(0.0, 10.0, 0.05)) <= IsoCamera.Y_MAX_SPEED * 0.05 + 0.0001, "speed capped on steps")
	_check(IsoCamera.smooth_y(2.0, 2.0, 0.05) == 2.0, "stable at goal")
	var cam := IsoCamera.new()
	root.add_child(cam)
	cam.ground_fn = func(_p: Vector2) -> float: return 3.0
	cam.follow(Vector3(5, 0, 5))
	_check(is_equal_approx(cam.global_position.y - 3.0, sin(IsoCamera.PITCH) * cam.distance), "first follow snaps to terrain height")
	root.free()
	var box := AABB(Vector3(-1, 0, -1), Vector3(2, 4, 2))
	_check(OccluderFade.segment_hits_aabb(Vector3(10, 10, 10), Vector3(0, 1, 0), box), "segment into box hits")
	_check(not OccluderFade.segment_hits_aabb(Vector3(10, 10, 10), Vector3(5, 1, 5), box), "segment stopping short misses")
	_check(not OccluderFade.segment_hits_aabb(Vector3(10, 10, 0), Vector3(10, 10, 5), box), "parallel segment outside misses")
	_check(OccluderFade.segment_hits_aabb(Vector3(0, 5, 0), Vector3(0, -5, 0), box), "axis-parallel segment through hits")
	var v := 0.0
	for i in 60:
		v = OccluderFade.step_fade(v, true, 0.05)
	_check(v > 0.8 and v <= OccluderFade.MAX_FADE, "fades toward max")
	for i in 120:
		v = OccluderFade.step_fade(v, false, 0.05)
	_check(v == 0.0, "restores to opaque")
	_check(OccluderFade.is_occluder("wall_plaster") and OccluderFade.is_occluder("tree_oak") and not OccluderFade.is_occluder("barrel"), "occluder keywords")
	var root2 := Node3D.new()
	var tagged := Node3D.new()
	tagged.set_meta(OccluderFade.META, true)
	tagged.add_child(MeshInstance3D.new())
	root2.add_child(tagged)
	root2.add_child(MeshInstance3D.new())
	var of := OccluderFade.new()
	of.bind(root2)
	_check(of.count() == 1, "bind collects only tagged geometry")
	root2.free()
	print("FAILS: %d" % _fails)
	quit(1 if _fails > 0 else 0)
