extends SceneTree
## Headless integration test against a running server:
## godot --headless --path client -s res://tests/progression_smoke.gd
## Kills skeletons until a level-up (fast only if new characters start at xp 100, e.g. via a DB trigger on the test DB), then allocates the free points through the character panel.
## A walker client moves next to the skeleton spawn and logs out; the same character then
## enters through the World scene and fights using only its real input path.

const NetClient := preload("res://net/net_client.gd")
const WAYPOINTS := [[-5.0, 0.0], [-26.0, -22.0]]

var _fails := 0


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


func _mouse(button: MouseButton, down: bool) -> void:
	var e := InputEventMouseButton.new()
	e.button_index = button
	e.pressed = down
	Input.parse_input_event(e)


func _key(code: Key) -> void:
	for down in [true, false]:
		var e := InputEventKey.new()
		e.physical_keycode = code
		e.pressed = down
		Input.parse_input_event(e)


func _nearest_mob(world: World) -> EntityView:
	var best: EntityView = null
	for id in world.views:
		var v: EntityView = world.views[id]
		if v.proto == "skeleton_warrior" and v.state != "dead":
			if best == null or v.position.distance_to(world.views[world.my_id].position) < best.position.distance_to(world.views[world.my_id].position):
				best = v
	return best


func _run() -> void:
	var user := "cs%d" % (randi() % 100000000)
	var walker: Node = NetClient.new()
	root.add_child(walker)
	await _connect(walker)
	await _req(walker, "register", {"user": user, "pass": "secret123"})
	var r: Array = await _req(walker, "char_create", {"name": "Cs%d" % (randi() % 1000000), "class": "warrior"})
	var char_id := int(r[1].char.id)
	r = await _req(walker, "enter_world", {"char_id": char_id})
	var enter0: Dictionary = r[1]
	var region := RegionData.load_region(str(enter0.region))
	var shadow := Predictor.new(MoveStep.build(region), RegionData.player_speed(), float(enter0.self.pos[0]), float(enter0.self.pos[1]))
	for wp in WAYPOINTS:
		for i in 400:
			var d := Vector2(wp[0], wp[1]) - shadow.pos
			if d.length() < 1.0:
				break
			d = d.normalized()
			var inp := shadow.input(d.x, d.y)
			walker.send("input", {"seq": inp.seq, "move": [inp.mx, inp.mz], "yaw": 0.0, "act": null, "target": null})
			await _wait(0.05)
	await _wait(0.3)
	walker.close()
	await _wait(1.0)

	var net: Node = root.get_node("Net")
	await _connect(net)
	await _req(net, "login", {"user": user, "pass": "secret123"})
	var inv_msgs := []
	net.on("inventory", func(d: Dictionary) -> void: inv_msgs.append(d))
	r = await _req(net, "enter_world", {"char_id": char_id})
	await process_frame
	var enter: Dictionary = r[1]
	var world := preload("res://world/world.tscn").instantiate() as World
	world.setup(enter)
	world.net = net
	root.add_child(world)
	await _wait(1.0)
	var st: PlayerState = world.state
	if not inv_msgs.is_empty():
		st.apply_inventory(inv_msgs[0])
	_check(st.gold == 0 and st.bag.size() == 30 and st.equip.has("weapon"), "inventory message applied (starter weapon equipped)")
	_check(st.level == 1 and st.xp >= 0 and st.xp_next > 0 and st.free_points == 0, "initial progression state")
	var str0 := int(st.attributes.str)
	var leveled := []
	st.level_changed.connect(func(l: int) -> void: leveled.append(l))
	var panel: CharacterPanel = world.char_panel
	_key(KEY_C)
	await process_frame
	_check(panel.visible, "C opens the character panel")
	panel._on_respec()
	await _wait(0.5)
	_check(panel._msg.text == ErrorText.readable("NOT_IN_CITY"), "respec outside the city shows readable error: '%s'" % panel._msg.text)
	_check(panel._respec.disabled, "respec button disabled outside the city")
	_mouse(MOUSE_BUTTON_LEFT, true)
	var deadline := Time.get_ticks_msec() + 360000
	while Time.get_ticks_msec() < deadline and leveled.is_empty():
		var mob := _nearest_mob(world)
		if mob != null:
			world.set_aim(Vector2(mob.position.x, mob.position.z))
		await process_frame
	_mouse(MOUSE_BUTTON_LEFT, false)
	_check(st.xp > 0 or not leveled.is_empty(), "xp received")
	_check(not leveled.is_empty() and st.level == 2, "level-up reached (level %d)" % st.level)
	await _wait(0.3)
	_check(st.free_points == 2 and int(st.attributes.str) >= str0, "stats event: free_points 2")
	_check(world.hud._xp_text.text.begins_with("Lv 2"), "hud xp text '%s'" % world.hud._xp_text.text)
	panel._pending["str"] = 2
	panel._on_apply()
	await _wait(0.5)
	_check(st.free_points == 0 and int(st.attributes.str) >= str0 + 2, "alloc_points applied: str %d -> %d" % [str0, int(st.attributes.str)])
	_check(panel._apply.disabled and panel._attr_vals["str"].text == str(int(st.attributes.str)), "panel refreshed after alloc")
	net.close()
	quit(1 if _fails > 0 else 0)
