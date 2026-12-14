extends SceneTree
## Headless unit test: godot --headless --path client -s res://tests/facing_rule_test.gd
## The rules mirror server World._step (protocol 2): backpedal, sprint limits, facing, instant-ability slow window.

var _fails := 0


func _init() -> void:
	_run.call_deferred()


func _check(ok: bool, what: String) -> void:
	print(("PASS " if ok else "FAIL ") + what)
	if not ok:
		_fails += 1


func _run() -> void:
	var balance := RegionData.read_json("res://data/balance.json")
	var r := FacingRule.from_balance(balance)
	_check(r.action_root_ticks == 4 and is_equal_approx(r.swim_mult, 0.7), "balance: root 200 ms = 4 ticks, swim 0.7")
	_check(is_equal_approx(r.backpedal_mult, 0.6) and is_equal_approx(r.front_rad, PI), "balance: backpedal 0.6, front 180 degrees")
	r.step(Vector2(1, 0), 2.0, false, false, false)
	_check(is_equal_approx(r.body_yaw, PI / 2), "no target: faces the move direction")
	r.step(Vector2(0, 0), 2.0, false, false, false)
	_check(is_equal_approx(r.body_yaw, PI / 2), "no target, idle: yaw unchanged")
	r.step(Vector2(1, 0), 2.0, true, false, false)
	_check(is_equal_approx(r.body_yaw, 2.0), "target: the body follows the camera yaw while moving")
	r.step(Vector2(0, 0), -1.0, true, false, false)
	_check(is_equal_approx(r.body_yaw, -1.0), "target, idle: still follows the camera yaw")
	r.step(Vector2(1, 0), 0.0, true, true, false)
	_check(is_equal_approx(r.body_yaw, -1.0), "locked input (cast / stun / dead) changes no yaw")

	_check(not FacingRule.is_backpedal(Vector2(0, 1), 0.0, true), "forward is no backpedal")
	_check(not FacingRule.is_backpedal(Vector2(1, 0), 0.0, true) and not FacingRule.is_backpedal(Vector2(-1, 0), 0.0, true), "strafe (90 degrees) is full speed")
	_check(not FacingRule.is_backpedal(Vector2(sin(deg_to_rad(99.0)), cos(deg_to_rad(99.0))), 0.0, true), "99 degrees still strafes")
	_check(FacingRule.is_backpedal(Vector2(sin(deg_to_rad(101.0)), cos(deg_to_rad(101.0))), 0.0, true), "101 degrees backpedals")
	_check(FacingRule.is_backpedal(Vector2(0, -1), 0.0, true) and FacingRule.is_backpedal(Vector2(0, -1), TAU, true), "straight back, the camera yaw wraps")
	_check(not FacingRule.is_backpedal(Vector2(0, -1), 0.0, false), "no target: no backpedal rule")
	var f := FacingRule.from_balance(balance)
	_check(is_equal_approx(f.move_mult(Vector2(0, -1), 0.0, true), 0.6) and f.move_mult(Vector2(0, 1), 0.0, true) == 1.0, "backpedal speed x0.6")
	_check(not f.sprint_allowed(Vector2(0, -1), 0.0, true) and f.sprint_allowed(Vector2(1, 0), 0.0, true) and f.sprint_allowed(Vector2(0, -1), 0.0, false), "sprint: not while backpedalling, allowed strafing / without target")

	r = FacingRule.from_balance(balance)
	r.step(Vector2(0, 1), 0.0, false, false, true)
	_check(r.slowed() and r.move_mult(Vector2(0, 1), 0.0, false) == 0.5 and not r.sprint_allowed(Vector2(0, 1), 0.0, false), "instant ability: 0.5 slow window, no sprint")
	_check(is_equal_approx(r.move_mult(Vector2(0, -1), 0.0, true), 0.3), "slow window multiplies with the backpedal factor (0.6 x 0.5)")
	var slowed_ticks := 0
	var yaw_kept := true
	var yaw_before := r.body_yaw
	while r.slowed():
		r.step(Vector2(-1, 0), 0.0, false, false, false)
		slowed_ticks += 1
		yaw_kept = yaw_kept and is_equal_approx(r.body_yaw, yaw_before)
	_check(slowed_ticks == 4 and yaw_kept, "4 following inputs are slowed and keep the yaw without a target")
	_check(r.move_mult(Vector2(-1, 0), 0.0, false) == 1.0, "after the window: full speed")
	r.step(Vector2(-1, 0), 0.0, false, false, false)
	_check(is_equal_approx(r.body_yaw, -PI / 2), "after the window: turns with the move again")
	r.step(Vector2(0, 1), 0.0, false, false, true, 0.8)
	_check(r.move_mult(Vector2(0, 1), 0.0, false) == 0.8, "per-ability move_mult")
	r.step(Vector2(0, 0), 0.0, false, true, false)
	_check(r.slow_left == 3, "the window keeps counting while locked")

	r = FacingRule.from_balance(balance)
	r.body_yaw = 0.0
	_check(r.in_front(Vector2.ZERO, Vector2(0, 5)) and r.in_front(Vector2.ZERO, Vector2(5, 0)) and not r.in_front(Vector2.ZERO, Vector2(0, -5)), "front arc is 180 degrees (+-90)")
	_check(is_equal_approx(r.next_yaw(Vector2(1, 0), 1.2, true), 1.2) and is_equal_approx(r.next_yaw(Vector2(1, 0), 1.2, false), PI / 2) and r.next_yaw(Vector2.ZERO, 1.2, false) == 0.0, "next_yaw: camera with a target, move direction without")

	_check(FacingRule.blocked_in("swim", "ab1") and FacingRule.blocked_in("swim", "ab8"), "swim blocks every ability key")
	_check(not FacingRule.blocked_in("swim", "") and not FacingRule.blocked_in("move", "ab1"), "swim blocks only actions; other states free")
	_check(is_equal_approx(r.speed_mult("swim"), 0.7) and r.speed_mult("move") == 1.0, "swim speed x0.7")
	var col := MoveStep.build({"bounds": {"min": [-10, -10], "max": [10, 10]}, "obstacles": []})
	var p := Predictor.new(col, 5.0, 0, 0)
	p.input(1, 0, true, 0.6)
	_check(absf(p.x - 0.15) < 1e-9, "predictor: backpedal step 0.15 m")
	p.reconcile(0, [0.0, 0.0])
	_check(absf(p.x - 0.15) < 1e-9, "reconcile replays pending with its own speed mult")
	quit(1 if _fails > 0 else 0)
