extends SceneTree
## Headless integration test against a running server:
## godot --headless --path client -s res://tests/combat_smoke.gd
## Protocol 2 target-lock combat, end to end. A walker client moves next to the skeleton spawn and logs out; the same
## character then enters through the World scene, picks a mob, auto-attacks, uses abilities and projectiles, and
## backpedals / strafes without reconcile jumps. Runs for the warrior (melee) and the mage (homing projectiles).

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


func _enter(cls: String) -> Array:
	var user := "cs%d" % (randi() % 100000000)
	var walker: Node = NetClient.new()
	root.add_child(walker)
	await _connect(walker)
	await _req(walker, "register", {"user": user, "pass": "secret123"})
	var r: Array = await _req(walker, "char_create", {"name": "Cs%d" % (randi() % 1000000), "class": cls})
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
	return [net, world, r[1]]


func _face(world: World, mob: EntityView) -> void:
	world.camera.yaw = atan2(mob.position.x - world.predictor.pos.x, mob.position.z - world.predictor.pos.y)


func _run() -> void:
	await _fight("warrior")
	root.get_node("Net").close()
	await _wait(0.5)
	await _fight("mage")
	root.get_node("Net").close()
	quit(1 if _fails > 0 else 0)


func _fight(cls: String) -> void:
	var entered: Array = await _enter(cls)
	var net: Node = entered[0]
	var world: World = entered[1]
	var enter: Dictionary = entered[2]
	var evs: Array = []
	net.on("ev", func(d: Dictionary) -> void: evs.append_array(d.list))
	await _wait(1.0)
	var tag := "[%s] " % cls
	var me: EntityView = world.views[world.my_id]
	_check(str(enter.self["class"]) == cls and enter.self.loadout.bar.size() == world.combat.abilities.size(), tag + "own loadout bar mirrored (%d abilities)" % world.combat.abilities.size())
	_check(world.hud.bar_size() == world.combat.abilities.size(), tag + "bar shows the real ability count")
	_check(me.get_child_count() >= 2, tag + "own view has model + bar + weapons")
	var mob := _nearest_mob(world)
	_check(mob != null, tag + "skeleton_warrior visible")
	if mob == null:
		return
	var mob_id := 0
	for id in world.views:
		if world.views[id] == mob:
			mob_id = id
	var ground := Vector2(mob.position.x, mob.position.z)
	_check(world.predictor.pos.distance_to(ground) < 40.0, tag + "mob in view range")

	# walk into range with the keyboard, then click-pick the mob through the crosshair ray
	var deadline := Time.get_ticks_msec() + 12000
	while Time.get_ticks_msec() < deadline and world.predictor.pos.distance_to(Vector2(mob.position.x, mob.position.z)) > (2.0 if cls == "warrior" else 9.0):
		_steer(world, Vector2(mob.position.x, mob.position.z), 1.0)
		await process_frame
	_steer(world, world.predictor.pos, 1.0)
	await _wait(0.3)
	var origin := world.camera.global_position
	var chest := mob.position + Vector3(0, 1.0, 0)
	var picked := world.pick_along(origin, (chest - origin).normalized())
	_check(picked == mob_id or (picked >= 0 and world.views[picked].proto == "skeleton_warrior"), tag + "crosshair ray picks a mob in front (%d, aimed at %d)" % [picked, mob_id])
	mob_id = picked if picked >= 0 else mob_id
	_check(world.pick_along(origin, (chest - origin).normalized().rotated(Vector3.UP, 0.8)) != mob_id, tag + "a ray far off the mob does not pick it")
	world.pick_override = mob_id
	_check(world.click_target() and world.target.id == mob_id, tag + "click selects at once")
	world.pick_override = World.NO_PICK
	await _wait(0.6)
	_check(world.target.auto, tag + "server: auto-attack running after selecting an enemy")
	_check(world.hud.target_text() != "", tag + "target frame shows %s" % world.hud.target_text())
	_check(world.views[mob_id].is_selected(), tag + "selection ring under the target")
	var hp_max := int(GameData.mobs()[mob.proto].hp)
	var mine := func(e: Dictionary) -> bool: return int(e.get("src", -1)) == world.my_id and e.k in ["dmg", "miss"]
	var d2 := Time.get_ticks_msec() + 12000
	while Time.get_ticks_msec() < d2 and not evs.any(mine):
		await process_frame
		_face(world, mob)
		if world.predictor.pos.distance_to(Vector2(mob.position.x, mob.position.z)) > (2.0 if cls == "warrior" else 9.0):
			_steer(world, Vector2(mob.position.x, mob.position.z), 1.0)
	_steer(world, world.predictor.pos, 1.0)
	_check(evs.any(func(e: Dictionary) -> bool: return e.k == "cast" and int(e.src) == world.my_id and e.ab == "attack" and int(e.windup_ms) > 0 and int(e.dst) == mob_id), tag + "auto-attack cast event with windup toward the target")
	_check(evs.any(mine), tag + "auto-attack ended in dmg or miss")
	if cls == "mage":
		_check(evs.any(func(e: Dictionary) -> bool: return e.k == "proj" and int(e.src) == world.my_id and int(e.dst) == mob_id and float(e.speed) > 0.0), tag + "projectile event homing on the target")
		_check(evs.any(func(e: Dictionary) -> bool: return e.k == "proj_end" and e.why == "hit"), tag + "projectile ended with a hit")
		_check(me._gear.has("weapon"), tag + "mage carries a weapon model (wand stand-in)")
	await _wait(0.5)
	var mob_hp: int = world.views[mob_id].hp if world.views.has(mob_id) else 0
	_check(mob_hp < hp_max or not world.views.has(mob_id) or evs.any(func(e: Dictionary) -> bool: return e.k == "miss"), tag + "mob lost hp or dodged (%d / %d)" % [mob_hp, hp_max])

	# key 1 toggles auto-attack
	var auto0 := world.target.auto
	_key(KEY_1)
	await _wait(0.5)
	_check(world.target.auto != auto0, tag + "key 1 flips the auto-attack switch (%s -> %s)" % [auto0, world.target.auto])
	_key(KEY_1)
	await _wait(0.5)
	_check(world.target.auto == auto0, tag + "key 1 flips it back")

	# ability on key 2
	evs.clear()
	var ab_id: String = world.combat.abilities[0]
	mob = _nearest_mob(world)
	if mob != null:
		mob_id = world.views.keys().filter(func(i: int) -> bool: return world.views[i] == mob)[0]
		world.pick_override = mob_id
		world.click_target()
		world.pick_override = World.NO_PICK
		_face(world, mob)
	await _wait(0.5)
	if mob != null:
		_key(KEY_2)
		await _wait(0.5)
		_check(evs.any(func(e: Dictionary) -> bool: return e.k == "cd" and e.ab == ab_id) or world.combat.ready_tick.has(ab_id), tag + "ability on key 2 started (cd for %s)" % ab_id)
		_check(not world.combat.act_ready("ab1", world.now_tick()), tag + "ab1 gated by its cooldown")
		_check(evs.any(func(e: Dictionary) -> bool: return e.k == "cast" and int(e.src) == world.my_id and e.ab == ab_id), tag + "ability cast event")
		var resolved := func(e: Dictionary) -> bool: return e.k in ["dmg", "miss"] and e.get("ab", "") == ab_id
		var until := Time.get_ticks_msec() + 6000
		while Time.get_ticks_msec() < until and not evs.any(resolved):
			await process_frame
		_check(evs.any(resolved), tag + "ability resolved on the target (dmg or miss)")

	# a ground-cursor aim without a target: abilities that need one are not sent
	evs.clear()
	world.target.clear()
	await _wait(0.3)
	_check(world.target.id == 0 and world.hud.target_text() == "", tag + "Esc path clears the selection and the frame")
	var pend_before := world.actions.has_pending()
	world.press_act("ab%d" % (world.combat.abilities.find("smite") + 1 if world.combat.abilities.has("smite") else 1))
	_check(not world.actions.has_pending() or pend_before, tag + "ability on an empty target is not even buffered")
	world.actions.take()

	# synthetic event handling on the live world
	var v: EntityView = world.views[mob_id] if world.views.has(mob_id) else null
	if v != null and v.state != "dead":
		world._on_ev({"tick": 1, "list": [{"k": "deny", "ab": ab_id, "why": "range"}]})
		_check(world.hud.message_text() == CombatState.REASONS.range, tag + "deny shows a short message")
		world._on_ev({"tick": 1, "list": [{"k": "cd", "ab": "heavy_strike", "ready_tick": 99999}]})
		_check(world.combat.ready_tick.get("heavy_strike", 0) == 99999, tag + "cd event stored")
		var labels_before := world.find_children("*", "Label3D", false, false).size()
		world._on_ev({"tick": 1, "list": [{"k": "miss", "src": world.my_id, "dst": mob_id, "ab": "attack", "why": "dodge"}]})
		_check(world.find_children("*", "Label3D", false, false).size() == labels_before + 1, tag + "miss shows floating text")
		var serial: int = v._action_serial
		world._on_ev({"tick": 1, "list": [{"k": "cast", "src": mob_id, "ab": "attack", "dst": world.my_id, "windup_ms": 400}]})
		_check(v._action_serial == serial + 1, tag + "cast event starts the action animation")
		world._on_ev({"tick": 1, "list": [{"k": "miss", "src": mob_id, "dst": world.my_id, "ab": "attack", "why": "gone"}]})
		_check(v._action_serial == serial + 2, tag + "miss gone cancels it cleanly")
		var projs_before := world._projs.size()
		world._on_ev({"tick": 1, "list": [{"k": "proj", "id": 777, "src": world.my_id, "dst": mob_id, "ab": "attack", "pos": [0.0, 0.0], "speed": 20.0}]})
		_check(world._projs.size() == projs_before + 1, tag + "proj event spawns a homing projectile")
		world._on_ev({"tick": 1, "list": [{"k": "proj_end", "id": 777, "pos": [1.0, 1.0], "why": "lost"}]})
		_check(not world._projs.has(777), tag + "proj_end drops it")

	# backpedal and strafe against a selected target: speeds as the server, no reconcile jumps
	mob = _nearest_mob(world)
	if mob != null:
		mob_id = world.views.keys().filter(func(i: int) -> bool: return world.views[i] == mob)[0]
		world.pick_override = mob_id
		world.click_target()
		world.pick_override = World.NO_PICK
		await _wait(0.5)
		var axes := ThirdCamera.ground_axes(world.camera.yaw)
		var speed := RegionData.player_speed()
		var back: Vector2 = -axes[0]
		var side: Vector2 = axes[1]
		for case in [["backpedal", back, 0.6], ["strafe", side, 1.0], ["strafe back", -side, 1.0]]:
			world.move_override = Vector2.ZERO
			await _wait(0.5)
			var p0: Vector2 = world.predictor.pos
			var last := p0
			var worst := 0.0
			var died := false
			world.move_override = case[1]
			var t0 := Time.get_ticks_msec()
			while Time.get_ticks_msec() - t0 < 1200:
				await process_frame
				died = died or world._my_state == "dead" or not world.target.locked_on()
				worst = maxf(worst, world.predictor.pos.distance_to(last))
				last = world.predictor.pos
			var moved := world.predictor.pos.distance_to(p0)
			var secs := float(Time.get_ticks_msec() - t0) / 1000.0
			var want: float = speed * float(case[2]) * secs
			_check(died or (moved <= want + 0.9 and moved > want * 0.4), tag + "%s moved %.2f m (expected about %.2f at most, bodies / terrain may block)" % [case[0], moved, want])
			_check(died or worst < speed * 0.05 * 2.5 + 0.2, tag + "%s: no reconcile jump (worst step %.2f m)" % [case[0], worst])
			var srv: Variant = world._server_pos
			_check(died or (srv != null and world.predictor.pos.distance_to(Vector2(srv[0], srv[1])) < 1.5), tag + "%s: prediction near the server position" % case[0])
		world.move_override = Vector2.ZERO

	# Esc: first clears the selection, the next opens the menu
	await _wait(0.3)
	world.pick_override = world.views.keys().filter(func(i: int) -> bool: return i != world.my_id)[0]
	world.click_target()
	world.pick_override = World.NO_PICK
	_check(world.target.locked_on(), tag + "selected again")
	_key(KEY_ESCAPE)
	await process_frame
	_check(not world.target.locked_on() and not world.settings_menu.is_open(), tag + "first Esc clears the selection, the menu stays closed")
	_key(KEY_ESCAPE)
	await process_frame
	_check(world.settings_menu.is_open(), tag + "second Esc opens the menu")
	_key(KEY_ESCAPE)
	world.queue_free()
	await _wait(0.5)
