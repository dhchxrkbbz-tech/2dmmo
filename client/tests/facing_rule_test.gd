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
	_check(r.step(Vector2(0, 1), false, true, 0.0, 1.5), "action tick still moves")
	_check(is_equal_approx(r.body_yaw, 1.5) and r.rooted(), "action: yaw snaps to target, roots")
	var dropped := 0
	var yaw_kept := true
	while r.rooted():
		if not r.step(Vector2(-1, 0), false, false, 0.0, 0.0):
			dropped += 1
		yaw_kept = yaw_kept and is_equal_approx(r.body_yaw, 1.5)
	_check(dropped == 4 and yaw_kept, "4 following inputs ignore move and keep yaw")
	_check(r.step(Vector2(-1, 0), false, false, 0.0, 0.0) and is_equal_approx(r.body_yaw, -PI / 2), "after root: moves and turns again")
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
