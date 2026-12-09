extends SceneTree
## Headless unit test: godot --headless --path client -s res://tests/move_step_test.gd

var _fails := 0


func _init() -> void:
	_run.call_deferred()


func _check(ok: bool, what: String) -> void:
	print(("PASS " if ok else "FAIL ") + what)
	if not ok:
		_fails += 1


func _near(a: Array, x: float, z: float) -> bool:
	return absf(a[0] - x) < 1e-9 and absf(a[1] - z) < 1e-9


func _run() -> void:
	var col := MoveStep.build({
		"bounds": {"min": [-10, -10], "max": [10, 10]},
		"obstacles": [
			{"shape": "circle", "pos": [3, 0], "radius": 1.0},
			{"shape": "box", "pos": [-3, 0], "size": [2, 2]},
		],
	})
	var sp := 5.0
	_check(_near(MoveStep.step(col, 0, 0, 1, 0, sp), 0.25, 0), "free move 0.25 m/tick")
	_check(_near(MoveStep.step(col, 0, 0, 3, 4, sp), 0.15, 0.2), "over-length move clamped to 1")
	_check(_near(MoveStep.step(col, 0, 0, 0, 0, sp), 0, 0), "zero move keeps position")
	_check(_near(MoveStep.step(col, 1.55, 0, 1, 0, sp), 1.6, 0), "circle push-out")
	_check(_near(MoveStep.step(col, -1.55, 0, -1, 0, sp), -1.6, 0), "box push-out")
	_check(_near(MoveStep.resolve(col, -3.0, 0.3, 0.4), -3, 1.4), "inside box: nearest face exit")
	_check(_near(MoveStep.step(col, 9.5, 0, 1, 0, sp), 9.6, 0), "bounds clamp")
	var region := RegionData.load_region("haelion")
	_check(not region.is_empty() and RegionData.player_speed() == 5.0, "res://data region + balance load")
	for id in ["haelion", "ashen_sanctum", "sunken_bastion", "crypt_of_whispers"]:
		var shared := RegionData.read_json(ProjectSettings.globalize_path("res://").path_join("../shared/data/regions/%s.json" % id))
		_check(shared.is_empty() or shared == RegionData.load_region(id), "client/data matches shared/data: %s (run sync_data.bat if not)" % id)
	var p := Predictor.new(col, sp, 0.0, 0.0)
	p.input(1, 0)
	p.input(1, 0)
	p.input(0, 1)
	_check(_near([p.x, p.z], 0.5, 0.25), "predictor applies inputs")
	p.reconcile(1, [0.25, 0.0])
	_check(_near([p.x, p.z], 0.5, 0.25) and p.pending.size() == 2, "reconcile replays unacked inputs")
	p.reconcile(3, [0.5, 0.25])
	_check(p.pending.is_empty() and _near([p.x, p.z], 0.5, 0.25), "reconcile drops acked inputs")
	var q := Predictor.new(col, sp, 0.0, 0.0)
	q.input(0.1961, -0.9806)
	_check(absf(q.x - 0.1961 / 1.0000166 * 0.25) < 1e-4, "wire-rounded move is what gets simulated")
	var b := Predictor.new(col, sp, 0.0, 5.0)
	b.input(0.0, 0.0, false)
	b.blink(0.0, 1.0, 6.0)
	_check(absf(b.z - 9.6) < 0.3 and b.pending.back()[3] < 0.0, "blink clamps at the bounds")
	b.reconcile(0, [0.0, 5.0])
	_check(absf(b.z - 9.6) < 0.3, "unacked blink is replayed on reconcile")
	var b2 := Predictor.new(col, sp, 0.0, 6.0)
	b2.input(0.0, 0.0, false)
	b2.blink(0.0, -1.0, 6.0)
	_check(absf(b2.z - 0.0) < 0.01 and absf(b2.x) < 0.01, "free blink travels 6 m")
	var ip := EntityInterp.new()
	ip.add(1.0, Vector2(0, 0), 0.0)
	ip.add(1.1, Vector2(1, 0), 0.0)
	ip.add(1.2, null, null)
	_check(ip.sample(1.05 + EntityInterp.DELAY)[0].distance_to(Vector2(0.5, 0)) < 1e-6, "interpolates between samples")
	_check(ip.sample(9.0)[0].distance_to(Vector2(1, 0)) < 1e-6, "no extrapolation past last sample")
	quit(1 if _fails > 0 else 0)
