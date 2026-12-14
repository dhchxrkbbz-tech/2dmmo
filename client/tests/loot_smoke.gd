extends SceneTree
## Headless integration test against a running server:
## godot --headless --path client -s res://tests/loot_smoke.gd
## Kills a skeleton through the real input path, then picks up its personal loot (click, Z, TOO_FAR).

const NetClient := preload("res://net/net_client.gd")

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


func _face(world: World, mob: EntityView) -> void:
	world.camera.yaw = atan2(mob.position.x - world.predictor.pos.x, mob.position.z - world.predictor.pos.y)


func _id_of(world: World, v: EntityView) -> int:
	for id in world.views:
		if world.views[id] == v:
			return id
	return -1


func _nearest_mob(world: World) -> EntityView:
	var best: EntityView = null
	for id in world.views:
		var v: EntityView = world.views[id]
		if v.proto == "skeleton_warrior" and v.state != "dead":
			if best == null or v.position.distance_to(world.views[world.my_id].position) < best.position.distance_to(world.views[world.my_id].position):
				best = v
	return best


func _hold(code: Key, down: bool) -> void:
	var e := InputEventKey.new()
	e.physical_keycode = code
	e.pressed = down
	Input.parse_input_event(e)


func _walk_until(world: World, code: Key, pred: Callable) -> void:
	_hold(code, true)
	var deadline := Time.get_ticks_msec() + 4000
	while Time.get_ticks_msec() < deadline and not pred.call():
		await process_frame
	_hold(code, false)
	await _wait(0.3)


func _bag_count(state: PlayerState) -> int:
	return state.bag.filter(func(i: Variant) -> bool: return i != null).size()


func _run() -> void:
	var user := "ls%d" % (randi() % 100000000)
	var walker: Node = NetClient.new()
	root.add_child(walker)
	await _connect(walker)
	await _req(walker, "register", {"user": user, "pass": "secret123"})
	var r: Array = await _req(walker, "char_create", {"name": "Ls%d" % (randi() % 1000000), "class": "warrior"})
	var char_id := int(r[1].char.id)
	r = await _req(walker, "enter_world", {"char_id": char_id})
	await MobWalk.walk(walker, r[1], self)
	await _wait(0.3)
	walker.close()
	await _wait(1.0)

	var net: Node = root.get_node("Net")
	await _connect(net)
	await _req(net, "login", {"user": user, "pass": "secret123"})
	r = await _req(net, "enter_world", {"char_id": char_id})
	var world := preload("res://world/world.tscn").instantiate() as World
	world.setup(r[1])
	world.net = net
	root.add_child(world)
	var evs: Array = []
	net.on("ev", func(d: Dictionary) -> void: evs.append_array(d.list))
	await _wait(1.0)
	net.send("dev_set_level", {"level": 12})
	await _wait(1.0)
	var mob := _nearest_mob(world)
	_check(mob != null and world.loots.is_empty(), "mob visible, no loot yet")
	if mob == null:
		quit(1)
		return
	world.target.select(_id_of(world, mob))
	var deadline := Time.get_ticks_msec() + 30000
	while Time.get_ticks_msec() < deadline and is_instance_valid(mob) and mob.state != "dead":
		_face(world, mob)
		await process_frame
	_check(not is_instance_valid(mob) or mob.state == "dead", "skeleton killed")
	await _wait(1.0)
	_check(not world.loots.is_empty(), "loot entities received (%d)" % world.loots.size())
	var gold_id := -1
	for id in world.loots:
		var lv: LootView = world.loots[id]
		if lv.proto == "gold":
			gold_id = id
	_check(gold_id >= 0, "gold loot present")
	if gold_id < 0:
		quit(1)
		return
	var gpos: Vector2 = world._loot_pos[gold_id]
	world.set_aim(gpos)
	await _wait(0.2)
	_check(world.hovered_loot() == gold_id and world.loots[gold_id].label_visible(), "hover shows label")
	world.set_aim(gpos + Vector2(20, 20))
	await _wait(0.2)
	_check(not world.loots[gold_id].label_visible(), "label hidden when not hovered")

	var start := world.predictor.pos
	await _walk_until(world, KEY_W, func() -> bool: return world.predictor.pos.distance_to(gpos) > 5.0)
	_check(world.predictor.pos.distance_to(gpos) > 3.5, "walked out of reach (%.1f m)" % world.predictor.pos.distance_to(gpos))
	var casts := evs.filter(func(e: Dictionary) -> bool: return e.k == "cast" and int(e.src) == world.my_id).size()
	world.set_aim(gpos)
	_mouse(MOUSE_BUTTON_LEFT, true)
	await _wait(0.5)
	_mouse(MOUSE_BUTTON_LEFT, false)
	_check(world.hud.message_text() == ErrorText.readable("TOO_FAR"), "TOO_FAR shown: '%s'" % world.hud.message_text())
	_check(evs.filter(func(e: Dictionary) -> bool: return e.k == "cast" and int(e.src) == world.my_id).size() == casts, "loot click fired no attack")
	_check(world.loots.has(gold_id), "loot still on the ground after TOO_FAR")

	await _walk_until(world, KEY_S, func() -> bool: return world.predictor.pos.distance_to(gpos) < 2.5)
	_check(world.predictor.pos.distance_to(gpos) <= 3.0, "back within pickup range (%.1f m)" % world.predictor.pos.distance_to(gpos))
	var gold0 := world.state.gold
	world.set_aim(gpos)
	_mouse(MOUSE_BUTTON_LEFT, true)
	await _wait(0.4)
	_mouse(MOUSE_BUTTON_LEFT, false)
	_check(world.state.gold > gold0, "gold %d -> %d via click" % [gold0, world.state.gold])
	_check(not world.loots.has(gold_id), "picked loot removed via gone")
	_check(evs.filter(func(e: Dictionary) -> bool: return e.k == "cast" and int(e.src) == world.my_id).size() == casts, "pickup click fired no attack")

	for id in world.loots.keys():
		if world.loots[id].proto != "gold":
			var bag0 := _bag_count(world.state)
			if world.predictor.pos.distance_to(world._loot_pos[id]) > LootPick.pickup_range() - 0.2:
				continue
			world.pickup(id)
			await _wait(1.0)
			_check(_bag_count(world.state) == bag0 + 1 and not world.loots.has(id), "item picked into bag")
	net.close()
	quit(1 if _fails > 0 else 0)
