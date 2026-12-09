extends SceneTree
## Headless integration test against a running server:
## godot --headless --path client -s res://tests/combat_smoke.gd
## A walker client moves next to the skeleton spawn and logs out; the same character then
## enters through the World scene and fights using only its real input path.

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


var _held := {}


func _hold(code: Key, down: bool) -> void:
	if _held.get(code, false) == down:
		return
	_held[code] = down
	var e := InputEventKey.new()
	e.physical_keycode = code
	e.pressed = down
	Input.parse_input_event(e)


## Holds WASD so the player walks toward `target` (stops within `reach` metres).
func _steer(world: World, target: Vector2, reach: float) -> void:
	var d := target - world.predictor.pos
	var axes := ThirdCamera.ground_axes()
	var go := d.length() > reach
	var fwd: float = d.normalized().dot(axes[0])
	var right: float = d.normalized().dot(axes[1])
	_hold(KEY_W, go and fwd > 0.3)
	_hold(KEY_S, go and fwd < -0.3)
	_hold(KEY_D, go and right > 0.3)
	_hold(KEY_A, go and right < -0.3)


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
	await MobWalk.walk(walker, r[1], self)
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
	_check(float(enter.self.pos[1]) < 1100.0 and str(enter.region) == "haelion", "entered near skeleton spawn %s" % [enter.self.pos])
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
	var hp_max := int(GameData.mobs()[mob.proto].hp)
	_check(hp_before == hp_max, "mob at full hp %d (%d)" % [hp_max, hp_before])
	var mine := func(e: Dictionary) -> bool: return e.k == "dmg" and int(e.src) == world.my_id
	_mouse(MOUSE_BUTTON_LEFT, true)
	var deadline := Time.get_ticks_msec() + 12000
	while Time.get_ticks_msec() < deadline and not evs.any(mine):
		var target := _nearest_mob(world)
		if target != null:
			var at := Vector2(target.position.x, target.position.z)
			world.set_aim(at)
			_steer(world, at, 1.2)
		await process_frame
	_steer(world, world.predictor.pos, 1.2)
	_mouse(MOUSE_BUTTON_LEFT, false)
	await _wait(0.3)
	var hits := evs.filter(mine)
	_check(not hits.is_empty(), "received dmg events for my attack (%d)" % hits.size())
	if not hits.is_empty():
		mob_id = int(hits[0].dst)
		mob = world.views[mob_id]
	_check(mob.hp < hp_before, "mob hp dropped %d -> %d" % [hp_before, mob.hp])
	_check(evs.any(func(e: Dictionary) -> bool: return e.k == "cast" and int(e.src) == world.my_id), "cast event for my attack")

	world.press_act("ab1")
	await _wait(0.4)
	_check(world.combat.ready_tick.has("shield_bash") and world.combat.remaining_ticks("shield_bash", world.now_tick()) > 50.0, "cd event applied for shield_bash")
	_check(not world.combat.act_ready("ab1", world.now_tick()), "ab1 gated by cooldown")
	await _wait(0.5)
	var p0: Vector2 = world.predictor.pos
	var st_before: float = world.stamina.value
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
	_check(evs.any(func(e: Dictionary) -> bool: return e.k == "dodge" and int(e.src) == world.my_id and e.style == "leap"), "dodge event carries the warrior leap style")
	_check(world.stamina.value < st_before, "dodge spent stamina %.0f -> %.0f" % [st_before, world.stamina.value])
	var dir := Vector2.ZERO
	for cand in [Vector2(-1, 0), Vector2(1, 0), Vector2(0, 1), Vector2(0, -1)]:
		var probe: Vector2 = world.predictor.pos
		world.move_override = cand
		await _wait(0.4)
		if world.predictor.pos.distance_to(probe) > 0.8:
			dir = cand
			break
	var sp0: Vector2 = world.predictor.pos
	var st0: float = world.stamina.value
	world.sprint_override = true
	world.move_override = dir
	await _wait(1.0)
	var sprinted: float = world.predictor.pos.distance_to(sp0)
	var st1: float = world.stamina.value
	world.move_override = Vector2.ZERO
	world.sprint_override = false
	_check(sprinted > 6.0, "sprint speed %.1f m/s (walk 5)" % sprinted)
	_check(st1 < st0 - 8.0, "sprint drains stamina %.0f -> %.0f" % [st0, st1])
	net.close()
	quit(1 if _fails > 0 else 0)
