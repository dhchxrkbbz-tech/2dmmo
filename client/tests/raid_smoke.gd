extends SceneTree
## Integration test against a running server started with HAELION_DEV_CHEATS=1:
## godot --headless --path client -s res://tests/raid_smoke.gd
## Five clients form a party, convert it to a raid, enter the Ashen Sanctum and check raid frames,
## the portal prompt, mark markers and the lockout line.

const NetClient := preload("res://net/net_client.gd")

var _fails := 0
var _bots: Array = []


func _init() -> void:
	_run.call_deferred()


func _check(ok: bool, what: String) -> void:
	print(("PASS " if ok else "FAIL ") + what)
	if not ok:
		_fails += 1


func _wait(sec: float) -> void:
	await create_timer(sec).timeout


func _wait_for(cond: Callable, sec: float) -> bool:
	var deadline := Time.get_ticks_msec() + int(sec * 1000.0)
	while Time.get_ticks_msec() < deadline:
		if cond.call():
			return true
		await process_frame
	return false


func _req(net: Node, t: String, d: Dictionary) -> Array:
	var box := []
	net.request(t, d, func(rt: String, rd: Dictionary) -> void: box.append([rt, rd]))
	var deadline := Time.get_ticks_msec() + 5000
	while box.is_empty() and Time.get_ticks_msec() < deadline:
		await process_frame
	return box[0] if not box.is_empty() else ["timeout", {}]


func _key(code: Key, down: bool) -> void:
	var e := InputEventKey.new()
	e.physical_keycode = code
	e.pressed = down
	Input.parse_input_event(e)


func _steer(dir: Vector2) -> void:
	var axes := ThirdCamera.ground_axes()
	var best := 0
	var best_dot := -2.0
	for mask in range(1, 16):
		var fwd := float(bool(mask & 1)) - float(bool(mask & 2))
		var right := float(bool(mask & 4)) - float(bool(mask & 8))
		var m: Vector2 = axes[0] * fwd + axes[1] * right
		if m.length() < 0.01:
			continue
		var dot := m.normalized().dot(dir)
		if dot > best_dot:
			best_dot = dot
			best = mask
	_key(KEY_W, bool(best & 1))
	_key(KEY_S, bool(best & 2))
	_key(KEY_D, bool(best & 4))
	_key(KEY_A, bool(best & 8))


func _bot(nm: String) -> Node:
	var net: Node = NetClient.new()
	root.add_child(net)
	net.connect_to_server()
	await _wait_for(func() -> bool: return net.is_ready(), 5.0)
	await _req(net, "register", {"user": "rb" + nm, "pass": "secret123"})
	var r: Array = await _req(net, "char_create", {"name": nm, "class": "ranger"})
	await _req(net, "enter_world", {"char_id": int(r[1].char.id)})
	net.on("party_invite", func(d: Dictionary) -> void: net.send("party_accept", {"party": int(d.party)}))
	net.send("dev_set_level", {"level": 20})
	_bots.append(net)
	return net


func _run() -> void:
	var tag := str(randi() % 100000)
	var net: Node = root.get_node("Net")
	net.connect_to_server()
	await _wait_for(func() -> bool: return net.is_ready(), 5.0)
	await _req(net, "register", {"user": "rl" + tag, "pass": "secret123"})
	var r: Array = await _req(net, "char_create", {"name": "Rl" + tag, "class": "warrior"})
	r = await _req(net, "enter_world", {"char_id": int(r[1].char.id)})
	net.send("dev_set_level", {"level": 60})
	var world := preload("res://world/world.tscn").instantiate() as World
	world.setup(r[1])
	world.net = net
	root.add_child(world)
	var names := ["Ra%s" % tag, "Rb%s" % tag, "Rc%s" % tag, "Rd%s" % tag]
	for n in names:
		await _bot(n)
	await _wait(1.0)

	net.send("party_invite", {"name": names[0]})
	await _wait(0.5)
	net.send("party_invite", {"name": names[1]})
	_check(await _wait_for(func() -> bool: return world.party.members.size() == 3, 5.0), "party of 3 formed")
	net.send("dev_warp", {"id": "ashen_sanctum"})
	_check(await _wait_for(func() -> bool: return world.dungeon_panel.is_active() and DungeonState.nearby(str(world._region.get("id", "")), world._vis_pos) == "ashen_sanctum", 5.0), "raid portal prompt")
	await _wait(0.3)
	_check("convert" in world.dungeon_panel.status_text(), "panel asks the leader to convert: " + world.dungeon_panel.status_text())
	world.party_frames.raid_convert()
	_check(await _wait_for(func() -> bool: return world.party.raid, 5.0), "party converted to raid")
	net.send("party_invite", {"name": names[2]})
	await _wait(0.5)
	net.send("party_invite", {"name": names[3]})
	_check(await _wait_for(func() -> bool: return world.party.members.size() == 5, 5.0), "raid of 5 formed")
	await _wait(0.5)
	_check(world.party_frames.visible and world.party_frames.shown_names().size() == 5, "raid frames show 5 members")
	_check(world.dungeon_panel.status_text().begins_with("Raid: "), "raid status: " + world.dungeon_panel.status_text())

	for b in _bots:
		b.send("dev_warp", {"id": "ashen_sanctum"})
	await _wait(1.0)
	world.dungeon_panel.press()
	_check(await _wait_for(func() -> bool: return world.dungeon_state.in_dungeon() and not world.hud.is_loading(), 8.0), "leader entered the raid instance")
	for b in _bots:
		b.send("dungeon_enter", {"id": "ashen_sanctum"})
	await _wait(2.0)
	_check(world.party_frames.shown_names().size() == 5, "frames kept inside the instance")

	var seen := {"marks": 0, "fx": 0}
	var t0 := Time.get_ticks_msec()
	var run_ms := int(maxf(0.0, 92.0 - 25.0 - world.predictor.pos.y) / RegionData.player_speed() * 1000.0)
	var bot_seq := 0
	var bot_next := 0
	var deadline := t0 + 90000
	while Time.get_ticks_msec() < deadline and seen.marks == 0 and world._my_state != "dead":
		if Time.get_ticks_msec() - t0 < run_ms and Time.get_ticks_msec() >= bot_next:
			bot_next = Time.get_ticks_msec() + 50
			bot_seq += 1
			for b in _bots:
				b.send("input", {"seq": bot_seq, "move": [0.0, 1.0], "yaw": 0.0, "act": null, "target": null})
		var to := Vector2(0, 92) - world.predictor.pos
		_steer(to.normalized() if to.length() > 2.0 else Vector2.ZERO)
		for id in world.views:
			if world.views[id].rank == "boss":
				world.set_aim(Vector2(world.views[id].position.x, world.views[id].position.z))
				world.press_act("attack")
		seen.marks = world.raid_state.marks.size()
		seen.fx = maxi(seen.fx, world._mark_fx.size())
		await process_frame
	for k in [KEY_W, KEY_A, KEY_S, KEY_D]:
		_key(k, false)
	print("reached ", world.predictor.pos, " state ", world._my_state, " marks ", seen.marks)
	_check(seen.marks > 0, "a mark event reached the raid state")
	await process_frame
	seen.fx = maxi(seen.fx, world._mark_fx.size())
	var framed := world.party.members.filter(func(m: Dictionary) -> bool: return world.party_frames.marked_kind(int(m.char_id)) != "")
	_check(not framed.is_empty(), "marked member frames highlighted: %d" % framed.size())
	_check(seen.fx > 0 and world._mark_fx[0].label_text() != "", "mark fx with timer label: " + (world._mark_fx[0].label_text() if seen.fx > 0 else "none"))

	world.dungeon_panel.press()
	_check(await _wait_for(func() -> bool: return not world.dungeon_state.in_dungeon() and not world.hud.is_loading(), 5.0), "left the instance")
	net.send("dev_warp", {"id": "ashen_sanctum"})
	await _wait_for(func() -> bool: return world.dungeon_panel.is_active(), 5.0)
	await _wait(1.0)
	world.raid_state.apply_lockout({"raid": "ashen_sanctum", "until": int(Time.get_unix_time_from_system()) + 3 * 86400})
	await _wait(0.3)
	_check(world.dungeon_panel.lock_text().begins_with("Locked until "), "lockout line in the panel: [%s] near=%s" % [world.dungeon_panel.lock_text(), DungeonState.nearby(str(world._region.get("id", "")), world._vis_pos)])

	for b in _bots:
		b.close()
	world.queue_free()
	await process_frame
	net.close()
	print("raid smoke: %d failure(s)" % _fails)
	quit(_fails)
