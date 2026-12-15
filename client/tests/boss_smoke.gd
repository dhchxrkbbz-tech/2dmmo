extends SceneTree
## Integration test against a running server started with HAELION_DEV_CHEATS=1:
## godot --headless --path client -s res://tests/boss_smoke.gd
## Enters the Crypt of Whispers through the portal UI, checks the snapshot buffer, then runs
## to the boss and asserts the boss bar and its phases.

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


func _key(code: Key, down: bool) -> void:
	var e := InputEventKey.new()
	e.physical_keycode = code
	e.pressed = down
	Input.parse_input_event(e)


## Holds the WASD combination whose camera-relative direction is closest to `dir` (ground x, z).
func _steer(world: World, dir: Vector2) -> void:
	var axes := ThirdCamera.ground_axes(world.camera.yaw)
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


## Fights through whatever mob is closest within 12 m (select + server auto-attack, closing in by hand), else walks toward `goal`.
func _advance(world: World, goal: Vector2) -> void:
	var me: Vector2 = world.predictor.pos
	var best_id := -1
	var best_d := 12.0
	for id in world.views:
		var v: EntityView = world.views[id]
		if id == world.my_id or not GameData.mobs().has(v.proto) or v.state == "dead":
			continue
		var d := me.distance_to(Vector2(v.position.x, v.position.z))
		if d < best_d:
			best_d = d
			best_id = id
	if best_id < 0:
		_steer(world, (goal - me).normalized() if me.distance_to(goal) > 2.0 else Vector2.ZERO)
		return
	var at := Vector2(world.views[best_id].position.x, world.views[best_id].position.z)
	world.camera.yaw = atan2(at.x - me.x, at.y - me.y)
	if world.target.id != best_id:
		world.target.select(best_id)
	_steer(world, (at - me).normalized() if best_d > 2.0 else Vector2.ZERO)


func _wait_for(cond: Callable, sec: float) -> bool:
	var deadline := Time.get_ticks_msec() + int(sec * 1000.0)
	while Time.get_ticks_msec() < deadline:
		if cond.call():
			return true
		await process_frame
	return false


func _run() -> void:
	var net: Node = root.get_node("Net")
	net.connect_to_server()
	await _wait_for(func() -> bool: return net.is_ready(), 5.0)
	var user := "bs%d" % (randi() % 100000000)
	await _req(net, "register", {"user": user, "pass": "secret123"})
	var r: Array = await _req(net, "char_create", {"name": "Bs%d" % (randi() % 1000000), "class": "warrior"})
	r = await _req(net, "enter_world", {"char_id": int(r[1].char.id)})
	net.send("dev_set_level", {"level": 60})
	var world := preload("res://world/world.tscn").instantiate() as World
	world.setup(r[1])
	world.net = net
	root.add_child(world)
	await _wait(1.0)
	net.send("dev_warp", {"id": "crypt_of_whispers"})
	await _wait_for(func() -> bool: return DungeonState.nearby(str(world._region.get("id", "")), world._vis_pos) != "" and world.dungeon_panel.is_active(), 5.0)
	_check(world.dungeon_panel.is_active() and world.dungeon_panel.title_text() == "Crypt of Whispers", "enter prompt at the portal")
	world.dungeon_panel.press()
	_check(await _wait_for(func() -> bool: return world.dungeon_state.in_dungeon() and not world.hud.is_loading() and str(world._region.get("id", "")) == "crypt_of_whispers", 5.0), "entered the crypt instance")
	_check(world.dungeon_state.instance.begins_with("crypt_of_whispers#"), "instance id: " + world.dungeon_state.instance)
	await _wait(1.0)
	_check(world.views.size() > 1, "entities present after region load: %d" % world.views.size())
	_check(world.dungeon_panel.is_active() and world.dungeon_panel.info_text() != "", "leave prompt inside")

	var seen := {"boss": 0, "bar": false, "phase": 0}
	net.on("ev", func(d: Dictionary) -> void:
		for ev in d.get("list", []):
			if str(ev.get("k", "")) == "boss":
				seen.boss += 1)
	var spawn := world.predictor.pos
	var deadline := Time.get_ticks_msec() + 150000
	while Time.get_ticks_msec() < deadline and not seen.bar:
		_advance(world, Vector2(0, 80))
		if world.boss_bar.shown and not world.boss_bar.reset_shown:
			seen.bar = true
			seen.phase = world.boss_bar.phase
		if world._my_state == "dead":
			break
		await process_frame
	for k in [KEY_W, KEY_A, KEY_S, KEY_D]:
		_key(k, false)
	print("reached ", world.predictor.pos, " from ", spawn, " state ", world._my_state)
	_check(seen.boss > 0 and seen.bar, "boss event shows the bar, phase %d" % seen.phase)
	_check(world.boss_bar.name_text() == "Whisper Lich", "boss bar name")
	net.send("dev_boss_hp", {"pct": 55})
	_check(await _wait_for(func() -> bool: return world.boss_bar.phase == 2, 4.0), "phase 2 shown after dev_boss_hp 55")
	net.send("dev_boss_hp", {"pct": 25})
	_check(await _wait_for(func() -> bool: return world.boss_bar.phase == 3, 4.0), "phase 3 shown after dev_boss_hp 25")
	world.dungeon_panel.press()
	_check(await _wait_for(func() -> bool: return not world.dungeon_state.in_dungeon() and not world.hud.is_loading(), 5.0), "left the dungeon via the panel")
	_check(not world.boss_bar.shown or world.boss_bar.reset_shown, "boss bar cleared after leaving")
	world.queue_free()
	await process_frame
	net.close()
	print("boss smoke: %d failure(s)" % _fails)
	quit(_fails)
