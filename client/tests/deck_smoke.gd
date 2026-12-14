extends SceneTree
## Integration test against a running server that serves the synthetic map "decktest" (tests/deck_world.py): walks up the
## ramp, across the platform, off its open edge onto the bridge below, under the platform and off the bridge, and compares
## the client's prediction with the server's position and floor y.
## godot --headless --path client -s res://tests/deck_smoke.gd

const NetClient := preload("res://net/net_client.gd")
const POS_LIMIT := 0.12  ## m between the predicted and the authoritative position at rest
const FY_LIMIT := 0.03  ## m between the predicted and the authoritative floor y at rest
const SHIFT := 60.0  ## deck_world.py moves the fixture this far east and south
const JUMP_LIMIT := 0.45  ## m per frame, the biggest allowed visible jump while walking

var _fails := 0
var _held := {}
var _worst_jump := 0.0
var _evs: Array = []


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


func _hold(code: Key, down: bool) -> void:
	if _held.get(code, false) == down:
		return
	_held[code] = down
	var e := InputEventKey.new()
	e.physical_keycode = code
	e.pressed = down
	Input.parse_input_event(e)


func _steer(world: World, target: Vector2, reach: float) -> void:
	var d := target - world.predictor.pos
	var axes := ThirdCamera.ground_axes(world.camera.yaw)
	var go := d.length() > reach
	var fwd: float = d.normalized().dot(axes[0])
	var right: float = d.normalized().dot(axes[1])
	_hold(KEY_W, go and fwd > 0.3)
	_hold(KEY_S, go and fwd < -0.3)
	_hold(KEY_D, go and right > 0.3)
	_hold(KEY_A, go and right < -0.3)


## Walks toward `target` until within `reach` (or the timeout); records the biggest per-frame jump of the drawn position.
func _goto(world: World, target: Vector2, reach: float, secs: float = 12.0) -> void:
	var deadline := Time.get_ticks_msec() + int(secs * 1000.0)
	var last: Vector3 = world.views[world.my_id].position
	while Time.get_ticks_msec() < deadline and world.predictor.pos.distance_to(target) > reach:
		_steer(world, target, reach)
		await process_frame
		var now: Vector3 = world.views[world.my_id].position
		_worst_jump = maxf(_worst_jump, now.distance_to(last) - 0.12)
		last = now
	_steer(world, world.predictor.pos, 1.0)


func _at(x: float, z: float) -> Vector2:
	return Vector2(x + SHIFT, z + SHIFT)


func _server_floor(world: World) -> float:
	return NAN if world._server_fy == null else float(world._server_fy)


func _errors(world: World) -> Array:
	var p: Vector2 = world.predictor.pos
	var s: Array = world._server_pos
	var pe := p.distance_to(Vector2(s[0], s[1]))
	var sf := _server_floor(world)
	var cf := world.predictor.floor_y()
	var fe := 0.0 if is_nan(sf) and is_nan(cf) else (999.0 if is_nan(sf) != is_nan(cf) else absf(sf - cf))
	return [pe, fe]


func _rest(world: World, tag: String) -> void:
	await _wait(0.8)
	var e := _errors(world)
	_check(e[0] < POS_LIMIT and e[1] < FY_LIMIT, "%s: prediction matches the server (pos %.3f m, fy %.3f m, server fy %s)" % [tag, e[0], e[1], str(world._server_fy)])


func _run() -> void:
	var user := "dk%d" % (randi() % 100000000)
	var net: Node = root.get_node("Net")
	net.connect_to_server()
	var deadline := Time.get_ticks_msec() + 5000
	while not net.is_ready() and Time.get_ticks_msec() < deadline:
		await process_frame
	await _req(net, "register", {"user": user, "pass": "secret123"})
	var r: Array = await _req(net, "char_create", {"name": "Dk%d" % (randi() % 1000000), "class": "warrior"})
	r = await _req(net, "enter_world", {"char_id": int(r[1].char.id)})
	var world := preload("res://world/world.tscn").instantiate() as World
	world.setup(r[1])
	world.net = net
	root.add_child(world)
	net.on("ev", func(d: Dictionary) -> void: _evs.append_array(d.list))
	await _wait(1.0)
	net.send("dev_goto", {"region": "decktest", "x": SHIFT - 20.0, "z": SHIFT + 15.0})
	await _wait(3.0)
	_check(str(world._region.get("id", "")) == "decktest" and MoveStep.has_decks(world.predictor._col), "entered decktest with decks loaded")
	await _rest(world, "spawn on the ground")

	await _goto(world, _at(0.0, 15.0), 0.3)
	await _wait(0.3)
	_check(world.predictor.deck == "ramp" and world.predictor.floor_y() > 2.0, "on the ramp (deck %s, y %.2f)" % [world.predictor.deck, world.predictor.floor_y()])
	await _goto(world, _at(15.0, 15.0), 0.4)
	await _rest(world, "platform")
	_check(world.predictor.deck == "plat" and absf(float(world._server_fy) - 6.0) < 0.02, "server and client agree: on the platform at 6 m")
	_check(world.views[world.my_id].position.y > 5.9 and world.views[world.my_id].position.y < 6.1, "hero drawn at the platform floor (%.2f)" % world.views[world.my_id].position.y)
	_check(_worst_jump < JUMP_LIMIT - 0.12, "no visible jump on the ramp (worst %.3f m over the frame step)" % _worst_jump)

	_evs.clear()
	await _goto(world, _at(15.0, 6.0), 0.3, 6.0)
	var fell := world.predictor.falling() or world.predictor.deck == "bridge"
	_check(fell, "the open south edge drops the hero")
	await _wait(1.2)
	await _rest(world, "bridge below the platform")
	_check(world.predictor.deck == "bridge" and absf(float(world._server_fy) - 3.0) < 0.02, "landed on the bridge at 3 m")
	_check(_evs.any(func(e: Dictionary) -> bool: return e.k == "fall" and int(e.src) == world.my_id), "fall event received")
	await _goto(world, _at(15.0, 16.0), 0.4)
	await _rest(world, "under the platform")
	var cam: Vector3 = world.camera.global_position
	var inside := false
	for hs in world._terrain.decks.at(cam.x, cam.z):
		inside = inside or absf(cam.y - hs[0]) < 0.25
	_check(not inside, "camera is not inside a floor under the platform (y %.2f)" % cam.y)
	var arm: float = cam.distance_to(world.views[world.my_id].position + Vector3(0, ThirdCamera.PIVOT_H, 0))
	_check(arm < world.camera.distance + 1.0, "camera arm under the low deck is %.2f m" % arm)

	_evs.clear()
	await _goto(world, _at(19.5, 16.0), 0.3, 6.0)
	await _wait(1.5)
	await _rest(world, "ground after leaving the bridge sideways")
	_check(world.predictor.deck == "" and world._server_fy == null, "back on the ground")

	await _goto(world, _at(-14.0, 15.0), 0.4, 15.0)
	await _goto(world, _at(15.0, 15.0), 0.4)
	_evs.clear()
	await _goto(world, _at(12.0, 8.0), 0.3, 6.0)
	await _wait(1.5)
	await _rest(world, "after the 6 m fall")
	var landed: Array = _evs.filter(func(e: Dictionary) -> bool: return e.k == "fall" and int(e.src) == world.my_id)
	_check(not landed.is_empty() and int(landed[0].dmg) > 0, "6 m fall hurts (%s, at %s)" % [str(landed), str(world.predictor.pos)])
	_hold(KEY_W, false)
	_hold(KEY_S, false)
	_hold(KEY_A, false)
	_hold(KEY_D, false)
	net.close()
	quit(1 if _fails > 0 else 0)
