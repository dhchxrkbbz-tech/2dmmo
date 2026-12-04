extends SceneTree
## Unit test: demo script loading, camera path, sequence stepping, dev-command fallback, look tuning.
## godot --headless --path client -s res://tests/demo_test.gd

var _fails := 0


class FakeNet extends Node:
	var sent := []
	var reply_error := true

	func request_errors(t: String, d: Dictionary, on_error: Callable, _ttl: int = 0) -> void:
		sent.append([t, d])
		if reply_error:
			on_error.call({"code": "UNKNOWN_TYPE", "msg": "x"})


func _init() -> void:
	_run.call_deferred()


func _check(ok: bool, what: String) -> void:
	print(("PASS " if ok else "FAIL ") + what)
	if not ok:
		_fails += 1


func _run() -> void:
	var r := DemoScript.load_file()
	_check(r.ok, "demo_script.json loads: %s" % r.err)
	_check(not DemoScript.parse("[]").ok and not DemoScript.parse("{\"region\":\"x\"}").ok, "invalid scripts rejected")
	var bad := {"region": "s", "start": [0, 0], "camera": [{"pos": [0, 0]}, {"pos": [1, 1]}], "route": [], "timeline": [{"do": "nope"}]}
	_check(not DemoScript.parse(JSON.stringify(bad)).ok, "unknown action rejected")
	var keys: Array = r.script.camera
	var flat := func(_p: Vector2) -> float: return 2.0
	var s0 := DemoPath.sample(keys, 0.0, flat)
	_check(is_equal_approx(s0.pos.x, float(keys[0].pos[0])) and is_equal_approx(s0.pos.y, 2.0 + float(keys[0].h)), "path starts at key 0 above ground")
	var s1 := DemoPath.sample(keys, float(keys[1].dur), flat)
	_check(is_equal_approx(s1.pos.x, float(keys[1].pos[0])) and is_equal_approx(s1.pos.z, float(keys[1].pos[1])), "path passes key 1 at its time")
	var send := DemoPath.sample(keys, 9999.0, flat, Vector3(5, 0, 6))
	_check(is_equal_approx(send.look.x, 5.0) and is_equal_approx(send.look.z, 6.0), "end clamps; look 'player' resolves to the player")
	_check(DemoPath.sample([keys[0]], 1.0, flat).is_empty(), "single key gives no path")

	var seq := DemoSequence.new([{"at": 5.0, "do": "end"}, {"at": 0.0, "do": "hud"}, {"at": 2.0, "do": "time"}])
	_check(seq.step(0.0).size() == 1 and not seq.finished(), "t=0 event fires first")
	_check(seq.step(1.0).is_empty() and seq.step(1.5).size() == 1, "event fires once when due")
	_check(seq.step(10.0).size() == 1 and seq.finished() and is_equal_approx(seq.duration(), 5.0), "sorted; finishes")

	var net := FakeNet.new()
	var got := []
	DevCommands.send(net, "dev_time", DevCommands.time_args(2.0), func(e: Dictionary) -> void: got.append(e.code))
	_check(net.sent[0][1].t == 1.0 and got == ["UNKNOWN_TYPE"], "error reply triggers the local fallback; t clamped")
	net.reply_error = false
	DevCommands.send(net, "dev_weather", {}, func(e: Dictionary) -> void: got.append(e.code))
	_check(got.size() == 1, "no error means no fallback")
	DevCommands.send(null, "dev_time", {}, func(e: Dictionary) -> void: got.append(e.code))
	_check(got.back() == "NO_NET", "missing net falls back")
	net.free()
	var w := DevCommands.Watch.new("weather", {}, 1000, 1500)
	_check(not w.expired(2000) and w.expired(2500), "watch expires after the timeout")
	var w2 := DevCommands.Watch.new("weather", {}, 1000, 1500)
	_check(not w2.arrive("world_time") and w2.arrive("weather") and not w2.expired(9999), "arrival satisfies the watch")
	var wa := DevCommands.weather_args({"kind": "rain", "intensity": 3, "fade_s": 4, "wind": {"dir": [1, 0], "strength": 0.5}})
	_check(wa.intensity == 1.0 and wa.fade_s == 4.0 and wa.has("wind") and not DevCommands.weather_args({}).has("wind"), "weather args")

	var base := DayCycle.sample(0.5)
	var tun := LookTuning.parse('{"keys":{"noon":{"sun_energy":2.0,"exposure":1.3,"fog":"#ff0000"}},"mul":{"saturation":1.2}}')
	DayCycle.tuning = tun
	var tuned := DayCycle.sample(0.5)
	DayCycle.tuning = {}
	_check(is_equal_approx(tuned.sun_energy, 2.0) and is_equal_approx(tuned.brightness, 1.3) and is_equal_approx(tuned.saturation, 1.2), "tuning overrides noon (exposure alias, mul)")
	_check(tuned.fog.is_equal_approx(Color.RED), "color override")
	_check(DayCycle.sample(0.5) == base and LookTuning.parse("nope").is_empty(), "defaults unchanged after clearing; bad JSON is empty")
	_check(LookTuning.load_file().get("keys", {}).is_empty(), "shipped look.json keeps defaults")
	var c := DayCycle.new()
	c.hold = true
	c.sync({"t": 0.9}, 0)
	_check(c.t0 == 0.5, "hold ignores server sync")
	c.set_time(0.25, 0)
	_check(is_equal_approx(c.now(0), 0.25), "set_time")
	var ws := WeatherState.new()
	ws.hold = true
	ws.on_weather({"kind": "rain", "fade_s": 0})
	_check(ws.kind == "clear", "weather hold ignores server")
	ws.on_weather({"kind": "rain", "fade_s": 0}, true)
	_check(ws.kind == "rain", "forced weather applies")
	print("demo test: %d failure(s)" % _fails)
	quit(_fails)
