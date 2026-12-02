extends SceneTree
## Headless integration test against a running server:
## godot --headless --path client -s res://tests/travel_smoke.gd
## A walker discovers the city plaza and the greenvale gate waypoints; the World scene then
## opens the teleport panel, travels across regions and checks the region_change polish.

const NetClient := preload("res://net/net_client.gd")

var _fails := 0
var _user := ""
var _char_id := 0


func _init() -> void:
	_run.call_deferred()


func _check(ok: bool, what: String) -> void:
	print(("PASS " if ok else "FAIL ") + what)
	if not ok:
		_fails += 1


func _wait(sec: float) -> void:
	await create_timer(sec).timeout


func _req(net: Node, t: String, d: Dictionary) -> Array:
	var box := []
	net.request(t, d, func(rt: String, rd: Dictionary) -> void: box.append([rt, rd]))
	var deadline := Time.get_ticks_msec() + 5000
	while box.is_empty() and Time.get_ticks_msec() < deadline:
		await process_frame
	return box[0] if not box.is_empty() else ["timeout", {}]


func _connect(net: Node) -> void:
	net.connect_to_server()
	var deadline := Time.get_ticks_msec() + 5000
	while not net.is_ready() and Time.get_ticks_msec() < deadline:
		await process_frame


func _walk(walker: Node, st: Dictionary, shadow: Predictor, target: Vector2, stop_on_change: bool) -> void:
	for i in 1200:
		if st.changed:
			st.changed = false
			shadow.reset(MoveStep.build(RegionData.load_region(st.region)), float(st.pos[0]), float(st.pos[1]))
			if stop_on_change:
				return
		var d := target - shadow.pos
		if d.length() < 0.5 and not stop_on_change:
			return
		d = d.normalized() if d.length() > 0.001 else Vector2.DOWN
		var inp := shadow.input(d.x, d.y)
		walker.send("input", {"seq": inp.seq, "move": [inp.mx, inp.mz], "yaw": 0.0, "act": null, "target": null})
		await create_timer(0.05).timeout


func _wait_region(world: World, region: String) -> bool:
	var deadline := Time.get_ticks_msec() + 5000
	while Time.get_ticks_msec() < deadline:
		if str(world.enter_data.region) == region and not world.hud.is_loading() and world._region.get("id", "") == region:
			return true
		await process_frame
	return false


func _run() -> void:
	_user = "tr%d" % (randi() % 100000000)
	var walker: Node = NetClient.new()
	root.add_child(walker)
	await _connect(walker)
	await _req(walker, "register", {"user": _user, "pass": "secret123"})
	var r: Array = await _req(walker, "char_create", {"name": "Tr%d" % (randi() % 1000000), "class": "warrior"})
	_char_id = int(r[1].char.id)
	r = await _req(walker, "enter_world", {"char_id": _char_id})
	var enter: Dictionary = r[1]
	var seen := []
	walker.on("ev", func(d: Dictionary) -> void:
		for ev in d.get("list", []):
			if str(ev.get("k", "")) == "waypoint":
				seen.append(str(ev.id)))
	var st := {"region": str(enter.region), "pos": enter.self.pos, "changed": false}
	walker.on("region_change", func(d: Dictionary) -> void:
		st.region = str(d.region)
		st.pos = d.self.pos
		st.changed = true)
	var shadow := Predictor.new(MoveStep.build(RegionData.load_region(st.region)), RegionData.player_speed(), float(st.pos[0]), float(st.pos[1]))
	await _walk(walker, st, shadow, Vector2(0, 8), false)
	await _walk(walker, st, shadow, Vector2(0, -36), true)
	_check(st.region == "greenvale", "walked through the south gate into greenvale")
	await _walk(walker, st, shadow, Vector2(0, 78), false)
	await _wait(0.4)
	_check(seen.has("haelion_plaza") and seen.has("greenvale_gate"), "waypoint events for plaza and gate: %s" % str(seen))
	walker.close()
	walker.queue_free()
	await _wait(1.0)

	var net: Node = root.get_node("Net")
	await _connect(net)
	await _req(net, "login", {"user": _user, "pass": "secret123"})
	r = await _req(net, "enter_world", {"char_id": _char_id})
	var world := preload("res://world/world.tscn").instantiate() as World
	world.setup(r[1])
	world.net = net
	root.add_child(world)
	await _wait(1.0)
	var panel: TeleportPanel = world.teleport_panel
	var hud: Hud = world.hud
	_check(world.state.waypoints.has("haelion_plaza") and world.state.waypoints.has("greenvale_gate"), "state has both waypoints")
	_check(hud.banner_text() == "Greenvale" or hud.banner_text() == "", "entry banner uses the region name")
	var key := InputEventKey.new()
	key.physical_keycode = KEY_M
	key.pressed = true
	world._unhandled_input(key)
	_check(panel.visible and panel._rows.get_child_count() >= 4, "M opens the panel with region headers and buttons")
	_check(panel.mouse_filter == Control.MOUSE_FILTER_STOP, "panel consumes mouse input")
	panel.close()

	var fails := []
	panel.failed.connect(func(t: String) -> void: fails.append(t))
	panel.travel("greenvale_ruins")
	await _wait(0.8)
	_check(fails.size() == 1 and fails[0].contains("not discovered"), "undiscovered waypoint error is readable: %s" % str(fails))

	panel.travel("haelion_plaza")
	_check(await _wait_region(world, "haelion_city"), "region_change to haelion_city applied")
	var pos := world.predictor.pos
	_check(pos.distance_to(Vector2(0, 8)) < 5.0, "predictor reset near the plaza: %s" % str(pos))
	_check(hud.banner_text() == "Haelion City  (Safe zone)", "region banner shown")
	await _wait(0.3)
	_check(hud.zone_text() == "Safe zone", "safe-zone indicator in the city")
	_check(not panel.visible, "panel closed after travel")

	panel.travel("greenvale_gate")
	_check(await _wait_region(world, "greenvale"), "teleport back to greenvale")
	_check(world.predictor.pos.distance_to(Vector2(0, 78)) < 5.0, "arrived at the gate waypoint")
	world.queue_free()
	await process_frame
	net.close()
	await _wait(0.5)
	print("travel smoke: %d failure(s)" % _fails)
	quit(_fails)
