extends SceneTree
## Headless integration test against a running server started with HAELION_DEV_CHEATS=1:
## godot --headless --path client -s res://tests/travel_smoke.gd
## A walker discovers the plaza and the Greenvale gate waypoints; the World scene then opens the
## teleport panel and travels inside the single world region (no region_change, no rebuild).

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


func _wait_pos(world: World, target: Vector2) -> bool:
	var deadline := Time.get_ticks_msec() + 5000
	while Time.get_ticks_msec() < deadline:
		if world.predictor.pos.distance_to(target) < 5.0:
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
	var seen := []
	walker.on("ev", func(d: Dictionary) -> void:
		for ev in d.get("list", []):
			if str(ev.get("k", "")) == "waypoint":
				seen.append(str(ev.id)))
	walker.send("dev_goto", {"region": "haelion", "x": 758.0, "z": 1345.0})
	await _wait(1.0)
	walker.send("dev_goto", {"region": "haelion", "x": 700.0, "z": 1134.0})
	await _wait(1.0)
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
	_check(world.zone_state.id != "", "zone event names the entry zone: %s" % world.zone_state.id)
	var key := InputEventKey.new()
	key.physical_keycode = KEY_M
	key.pressed = true
	world._unhandled_input(key)
	_check(panel.visible and panel._rows.get_child_count() >= 3, "M opens the panel with the world header and buttons")
	_check(panel.mouse_filter == Control.MOUSE_FILTER_STOP, "panel consumes mouse input")
	panel.close()

	var fails := []
	panel.failed.connect(func(t: String) -> void: fails.append(t))
	panel.travel("greenvale_ruins")
	await _wait(0.8)
	_check(fails.size() == 1 and fails[0].contains("not discovered"), "undiscovered waypoint error is readable: %s" % str(fails))

	var evs := []
	net.on("ev", func(d: Dictionary) -> void: evs.append_array(d.list))
	var region_node: Variant = world._region
	panel.travel("haelion_plaza")
	_check(await _wait_pos(world, Vector2(758, 1345)), "teleport moved the player to the plaza: %s %s" % [str(world.predictor.pos), str(fails)])
	await _wait(0.6)
	_check(world._region == region_node and not hud.is_loading(), "no world rebuild on teleport")
	_check(world.zone_state.kind == "safe" and hud.zone_text() == "Safe zone", "safe-zone indicator in the city")
	_check(hud.banner_text().contains("Haelion"), "zone banner shown: %s %s" % [hud.banner_text(), str(evs.slice(0, 6))])
	_check(not panel.visible, "panel closed after travel")

	panel.travel("greenvale_gate")
	_check(await _wait_pos(world, Vector2(700, 1134)), "teleport to the gate waypoint")
	await _wait(0.6)
	_check(world._region == region_node and str(world.enter_data.region) == "haelion", "still the same region")
	_check(hud.zone_text() == "", "no safe indicator in the wild")
	world.queue_free()
	await process_frame
	net.close()
	await _wait(0.5)
	print("travel smoke: %d failure(s)" % _fails)
	quit(_fails)
