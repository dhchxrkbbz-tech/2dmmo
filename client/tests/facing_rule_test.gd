extends SceneTree
## Headless unit test: godot --headless --path client -s res://tests/facing_rule_test.gd

var _fails := 0


func _init() -> void:
	_run.call_deferred()


func _check(ok: bool, what: String) -> void:
	print(("PASS " if ok else "FAIL ") + what)
	if not ok:
		_fails += 1


func _run() -> void:
	var r := FacingRule.from_balance(RegionData.read_json("res://data/balance.json"))
	_check(r.action_root_ticks == 4 and is_equal_approx(r.swim_mult, 0.7), "balance: root 200 ms = 4 ticks, swim 0.7")
	r.step(Vector2(1, 0), false, false, 2.0, 0.0)
	_check(is_equal_approx(r.body_yaw, PI / 2), "moving: faces movement dir")
	r.step(Vector2(0, 0), false, false, 2.0, 0.0)
	_check(is_equal_approx(r.body_yaw, PI / 2), "idle: yaw unchanged")
	r.step(Vector2(1, 0), true, false, 2.0, 0.0)
	_check(is_equal_approx(r.body_yaw, 2.0), "strafe: faces aim while moving")
	r.step(Vector2(0, 0), true, false, -1.0, 0.0)
	_check(is_equal_approx(r.body_yaw, -1.0), "strafe idle: faces aim")
	r.step(Vector2(0, 1), false, true, 0.0, 1.5)
	_check(is_equal_approx(r.body_yaw, 1.5) and r.slowed() and r.move_mult() == 0.5, "action: yaw snaps to target, opens the 0.5 slow window")
	var slowed_ticks := 0
	var yaw_kept := true
	while r.slowed():
		_check(r.move_mult() == 0.5, "window inputs move at half speed")
		r.step(Vector2(-1, 0), false, false, 0.0, 0.0)
		slowed_ticks += 1
		yaw_kept = yaw_kept and is_equal_approx(r.body_yaw, 1.5)
	_check(slowed_ticks == 4 and yaw_kept, "4 following inputs are slowed and keep the yaw")
	_check(r.move_mult() == 1.0, "after the window: full speed")
	r.step(Vector2(-1, 0), false, false, 0.0, 0.0)
	_check(is_equal_approx(r.body_yaw, -PI / 2), "after the window: turns with the move again")
	r.step(Vector2(0, 1), false, true, 0.0, 0.3, 0.8)
	r.step(Vector2(1, 0), true, false, 2.0, 0.0)
	_check(r.move_mult() == 0.8 and is_equal_approx(r.body_yaw, 2.0), "per-ability move_mult; strafe faces the aim inside the window")
	r.slow_left = 0
	_check(FacingRule.blocked_in("swim", "attack") and FacingRule.blocked_in("swim", "ab3") and FacingRule.blocked_in("swim", "dodge"), "swim blocks attack/ability/dodge")
	_check(not FacingRule.blocked_in("swim", "") and not FacingRule.blocked_in("move", "attack"), "swim blocks only actions; other states free")
	_check(is_equal_approx(r.speed_mult("swim"), 0.7) and r.speed_mult("move") == 1.0, "swim speed x0.7")
	var col := MoveStep.build({"bounds": {"min": [-10, -10], "max": [10, 10]}, "obstacles": []})
	var p := Predictor.new(col, 5.0, 0, 0)
	p.input(1, 0, true, 0.7)
	_check(absf(p.x - 0.175) < 1e-9, "predictor: swim step 0.175 m")
	p.reconcile(0, [0.0, 0.0])
	_check(absf(p.x - 0.175) < 1e-9, "reconcile replays pending with its own speed mult")
	quit(1 if _fails > 0 else 0)
