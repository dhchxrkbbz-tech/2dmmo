extends SceneTree
## Windowed perf probe against a server started with HAELION_DEV_CHEATS=1 (needs a real renderer, not --headless):
## HAELION_URL=ws://127.0.0.1:7797 godot --path client -s res://tests/perf_probe.gd -- [x z]
## Logs in, dev_goto a forested haelion spot, then prints FPS / frame ms for the arrival window and a 30 s walk.

const NetClient := preload("res://net/net_client.gd")
const WALK_S := 30.0
const ARRIVE_S := 6.0

var _user := "pf%d" % (randi() % 100000000)


func _init() -> void:
	_run.call_deferred()


func _until(cond: Callable, ms: int = 8000) -> bool:
	var end := Time.get_ticks_msec() + ms
	while not cond.call() and Time.get_ticks_msec() < end:
		await process_frame
	return cond.call()


func _req(net: Node, t: String, d: Dictionary) -> Array:
	var box := []
	net.request(t, d, func(rt: String, rd: Dictionary) -> void: box.append([rt, rd]))
	await _until(func() -> bool: return not box.is_empty())
	return box[0] if not box.is_empty() else ["timeout", {}]


func _sample(seconds: float, label: String, world: World, walk: bool) -> void:
	var ms: Array = []
	var end := Time.get_ticks_usec() + int(seconds * 1e6)
	var last := Time.get_ticks_usec()
	while Time.get_ticks_usec() < end:
		await process_frame
		var now := Time.get_ticks_usec()
		ms.append((now - last) / 1000.0)
		if (now - last) > 100000:
			var vp := root.get_viewport_rid()
			print("SPIKE %s +%.1fs %.0f ms render cpu %.0f gpu %.0f" % [label, (now - (end - int(seconds * 1e6))) / 1e6, (now - last) / 1000.0, RenderingServer.viewport_get_measured_render_time_cpu(vp) + RenderingServer.get_frame_setup_time_cpu(), RenderingServer.viewport_get_measured_render_time_gpu(vp)])
		last = now
		if walk:
			var ph := float(now - (end - int(seconds * 1e6))) / 1e6
			world.move_override = Vector2(cos(ph * 0.5), sin(ph * 0.5))
	ms.sort()
	var total := 0.0
	for m: float in ms:
		total += m
	print("PERF %s frames %d fps %.1f avg_ms %.1f p99_ms %.1f max_ms %.1f" % [label, ms.size(), ms.size() / (total / 1000.0), total / ms.size(), ms[int(ms.size() * 0.99)], ms[-1]])


func _run() -> void:
	var args := OS.get_cmdline_user_args()
	var x := float(args[0]) if args.size() > 1 else 300.0
	var z := float(args[1]) if args.size() > 1 else 860.0
	RenderingServer.viewport_set_measure_render_time(root.get_viewport_rid(), true)
	var main: Node = load("res://main.tscn").instantiate()
	root.add_child(main)
	var net: Node = root.get_node("Net")
	await _until(func() -> bool: return net.is_ready() and main.screen != null and main.screen.get_script() != null and main.screen.get_script().get_global_name() == "LoginScreen")
	await _req(net, "register", {"user": _user, "pass": "secret123"})
	main.screen.submit(false, _user, "secret123")
	await _until(func() -> bool: return main.screen.get_script().get_global_name() == "CharSelect")
	var cs = main.screen
	await _until(func() -> bool: return cs.chars.size() >= 0)
	var r: Array = await _req(net, "char_create", {"name": "Pf%d" % (randi() % 1000000), "class": "warrior"})
	cs.enter(int(r[1].char.id))
	await _until(func() -> bool: return main.screen.get_script().get_global_name() == "World")
	var world: World = main.screen
	await create_timer(2.0).timeout
	await _req(net, "dev_goto", {"region": "haelion", "x": x, "z": z})
	await _sample(ARRIVE_S, "arrive", world, false)
	await _sample(WALK_S, "walk", world, true)
	world.move_override = Vector2.INF
	net.close()
	quit(0)
