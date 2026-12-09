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
		y = ThirdCamera.smooth_y(y, 1.0, 0.05)
	_check(y > 0.5 and y < 1.0, "damped approach, no overshoot")
	_check(ThirdCamera.smooth_y(0.0, 100.0, 0.05) == 100.0, "large jump snaps")
	_check(absf(ThirdCamera.smooth_y(0.0, 10.0, 0.05)) <= ThirdCamera.Y_MAX_SPEED * 0.05 + 0.0001, "speed capped on steps")
	_check(ThirdCamera.smooth_y(2.0, 2.0, 0.05) == 2.0, "stable at goal")
	var cam := ThirdCamera.new()
	root.add_child(cam)
	cam.ground_fn = func(_p: Vector2) -> float: return 3.0
	cam.follow(Vector3(5, 0, 5))
	var want_y := 3.0 + ThirdCamera.PIVOT_H + sin(ThirdCamera.DEFAULT_PITCH) * cam.distance
	_check(absf(cam.global_position.y - want_y) < 0.01, "first follow snaps to terrain height, behind the pivot")
	var fwd := -cam.global_transform.basis.z
	_check(absf(fwd.x - ThirdCamera.forward_of(cam.yaw, cam.pitch).x) < 0.001 and fwd.y < 0.0, "camera looks along the heading, downward")
	cam.rotate_by(100.0, 1.0e6)
	_check(is_equal_approx(cam.pitch, ThirdCamera.MAX_PITCH), "pitch clamps")
	cam.rotate_by(0.0, -1.0e6)
	_check(is_equal_approx(cam.pitch, ThirdCamera.MIN_PITCH), "pitch clamps low")
	cam.zoom(-100)
	_check(cam.distance == ThirdCamera.MIN_DIST, "zoom clamps near")
	cam.zoom(100)
	_check(cam.distance == ThirdCamera.MAX_DIST, "zoom clamps far")
	root.free()
	var flat := func(_p: Vector2) -> float: return 0.0
	var pivot := Vector3(0, ThirdCamera.PIVOT_H, 0)
	var f_lvl := ThirdCamera.forward_of(0.0, deg_to_rad(10.0))
	_check(ThirdCamera.arm_length(pivot, f_lvl, 6.0, flat, Callable()) == 6.0, "free arm keeps full length")
	var low_fwd := ThirdCamera.forward_of(0.0, deg_to_rad(-30.0))
	var arm := ThirdCamera.arm_length(pivot, low_fwd, 6.0, flat, Callable())
	_check(arm < 6.0 and arm >= ThirdCamera.ARM_MIN, "arm shortens before the camera enters the ground")
	var wall := func(p: Vector2) -> bool: return p.y < -2.0
	var arm_w := ThirdCamera.arm_length(pivot, ThirdCamera.forward_of(0.0, 0.0), 6.0, flat, wall)
	_check(arm_w < 3.0 and arm_w > 1.0, "arm shortens in front of a solid prop (%.2f)" % arm_w)
	var hit := ThirdCamera.aim_target(Vector3(0, 5, 0), Vector3(0, -1, 1).normalized(), flat)
	_check(absf(hit.y) < 0.05 and absf(hit.z - 5.0) < 0.1, "aim ray hits flat ground")
	var far_hit := ThirdCamera.aim_target(Vector3(0, 5, 0), Vector3(0, 0.2, 1).normalized(), flat)
	_check(is_equal_approx(far_hit.distance_to(Vector3(0, 5, 0)), ThirdCamera.AIM_RANGE), "aim ray into the sky ends at max range")
	_check(ThirdCamera.aim_hit(Vector3(0, 5, 0), Vector3(0, 0.2, 1).normalized(), flat) == null and ThirdCamera.aim_hit(Vector3(0, 5, 0), Vector3(0, -1, 1).normalized(), flat) != null, "aim_hit is null for sky / out of range")
	var ents := {7: Vector3(0, 0, 10), 8: Vector3(5, 0, 10)}
	var ae: Variant = ThirdCamera.aim_entity(Vector3(0, 1, 0), Vector3(0, 0, 1), ents)
	_check(ae != null and ae[0] == 7 and ae[1].is_equal_approx(Vector2(0, 10)), "crosshair on an entity targets it")
	_check(ThirdCamera.aim_entity(Vector3(0, 1, 0), Vector3(0, 0, -1), ents) == null, "entities behind the camera are ignored")
	var ax := ThirdCamera.ground_axes(0.0)
	_check(ax[0].is_equal_approx(Vector2(0, 1)) and ax[1].is_equal_approx(Vector2(-1, 0)), "ground axes follow the heading")
	_check(is_equal_approx(JumpArc.height_at(0.3, 1.2, 0.6), 1.2) and JumpArc.height_at(0.0, 1.2, 0.6) == 0.0 and JumpArc.height_at(0.7, 1.2, 0.6) == 0.0, "jump arc peaks at mid-duration, zero outside")
	var ja := JumpArc.new()
	_check(ja.ready(0.0), "jump ready initially")
	ja.begin(1.0)
	_check(not ja.ready(1.3) and ja.height(1.3) > 1.1, "airborne, no second jump")
	ja.confirm(1.3, 0.1)
	_check(ja.height(1.55) > 0.0 and not ja.ready(1.62) and ja.ready(1.8), "confirmed arc runs to its end, then cooldown")
	var ja2 := JumpArc.new()
	ja2.begin(0.0)
	_check(ja2.height(0.7) == 0.0 and ja2.ready(0.8), "unconfirmed jump is dropped")
	var ip := EntityInterp.new()
	ip.add(1.0, Vector2.ZERO, 0.0)
	ip.add(2.0, Vector2.ZERO, 0.0, 1.0)
	_check(is_equal_approx(float(ip.sample(1.5 + EntityInterp.DELAY)[2]), 0.5), "jy interpolates with the position")
	_check(AimPreview.clamp_point(Vector2.ZERO, Vector2(3, 4), 10.0) == Vector2(3, 4) and AimPreview.clamp_point(Vector2.ZERO, Vector2(0, 20), 8.0).is_equal_approx(Vector2(0, 8)), "circle point is clamped to the ability range")
	var arc := AimPreview.fan(2.5, deg_to_rad(100.0))
	var av: PackedVector3Array = arc.surface_get_arrays(0)[Mesh.ARRAY_VERTEX]
	_check(av.size() == AimPreview.STEPS + 2 and absf(av[1].length() - 2.5) < 0.001 and av[av.size() / 2].z > 2.4, "arc fan: radius and forward (+z) centre")
	var dt := DoubleTap.new()
	_check(not dt.press(KEY_W, 0.0), "first tap is not a dodge")
	_check(dt.press(KEY_W, 0.2), "second tap inside the window dodges")
	_check(not dt.press(KEY_W, 0.3), "pair is consumed")
	dt.press(KEY_A, 1.0)
	_check(not dt.press(KEY_D, 1.1), "different key does not pair")
	dt.press(KEY_S, 2.0)
	_check(not dt.press(KEY_S, 2.0 + DoubleTap.WINDOW + 0.05), "too slow does not pair")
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
