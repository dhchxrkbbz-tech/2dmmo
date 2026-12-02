extends SceneTree
## Headless integration test against a running server:
## godot --headless --path client -s res://tests/combat_smoke.gd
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
	r = await _req(net, "enter_world", {"char_id": char_id})
	var enter: Dictionary = r[1]
	var world := preload("res://world/world.tscn").instantiate() as World
	world.setup(enter)
	world.net = net
	root.add_child(world)
	var evs: Array = []
	net.on("ev", func(d: Dictionary) -> void: evs.append_array(d.list))
	await _wait(1.0)
	var me: EntityView = world.views[world.my_id]
	_check(float(enter.self.pos[1]) < -15.0, "entered near skeleton spawn %s" % [enter.self.pos])
	_check(me.get_child_count() >= 2, "own view has model + bar + weapons")
	var mob := _nearest_mob(world)
	_check(mob != null, "skeleton_warrior visible")
	if mob == null:
		quit(1)
		return
	var mob_id := 0
	for id in world.views:
		if world.views[id] == mob:
			mob_id = id
	var hp_before := mob.hp
	_check(hp_before == 120, "mob hp 120 (%d)" % hp_before)
	_mouse(MOUSE_BUTTON_LEFT, true)
	var deadline := Time.get_ticks_msec() + 12000
	while Time.get_ticks_msec() < deadline and mob.hp >= hp_before and mob.state != "dead":
		world.set_aim(Vector2(mob.position.x, mob.position.z))
		await process_frame
	_mouse(MOUSE_BUTTON_LEFT, false)
	var hits := evs.filter(func(e: Dictionary) -> bool: return e.k == "dmg" and int(e.src) == world.my_id and int(e.dst) == mob_id)
	_check(not hits.is_empty(), "received dmg events for my attack (%d)" % hits.size())
	_check(mob.hp < hp_before, "mob hp dropped %d -> %d" % [hp_before, mob.hp])
	_check(evs.any(func(e: Dictionary) -> bool: return e.k == "cast" and int(e.src) == world.my_id), "cast event for my attack")

	world.press_act("ab1")
	await _wait(0.4)
	_check(world.combat.ready_tick.has("shield_bash") and world.combat.remaining_ticks("shield_bash", world.now_tick()) > 50.0, "cd event applied for shield_bash")
	_check(not world.combat.act_ready("ab1", world.now_tick()), "ab1 gated by cooldown")
	await _wait(0.5)
	var p0: Vector2 = world.predictor.pos
	world.press_act("dodge")
	var saw_dodge := false
	var spent := false
	for i in 40:
		await process_frame
		saw_dodge = saw_dodge or me.state == "dodge" or me.current_animation() == "roll"
		spent = spent or world.combat.dodge_charges(world.now_tick()) == 1
		await _wait(0.01)
	_check(spent, "dodge charge consumed (display)")
	_check(saw_dodge, "dodge state/anim seen")
	await _wait(1.0)
	var moved: float = world.predictor.pos.distance_to(p0)
	_check(moved > 2.0, "dodge moved player %.2f m (reconciled)" % moved)
	_check(world.predictor.pending.size() <= 3, "prediction in sync after dodge")
	net.close()
	quit(1 if _fails > 0 else 0)
