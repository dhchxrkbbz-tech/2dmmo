class_name DemoDirector
extends Node
## Approval demo (V-009): `--demo` user arg or HAELION_DEMO=1. Logs in a dev character, dev_goto the sample region,
## then runs demo_script.json: cinematic camera path, scripted walk, day/weather sequence, HUD hidden.
## Keys: F10 screenshot (user://demo_shots/), F8 free-fly (WASD QE, Shift fast, RMB look), H HUD, F9 reload look.json.

const USER := "haelion_demo"
const PASS := "demo-pass-123"
const SHOT_DIR := "user://demo_shots"
const FLY_SPEED := 14.0
const ARRIVE_M := 2.0

var main: Node
var world: World
var plan := {}
var seq: DemoSequence
var sky: SkyRig
var cam_on := false
var walk_on := false
var free_fly := false
var hud_on := true
var _cam_t := 0.0
var _route_i := 0
var _watches: Array = []
var _sweep := {}
var _yaw := 0.0
var _pitch := 0.0
var _shots := 0


static func requested(args: PackedStringArray, env: String) -> bool:
	return "--demo" in args or env == "1"


func start(m: Node) -> void:
	main = m
	process_priority = 100
	var r := DemoScript.load_file()
	if not r.ok:
		push_error("Demo: %s" % r.err)
		return
	plan = r.script
	_boot.call_deferred()


func _req(t: String, d: Dictionary) -> Array:
	var box := []
	Net.request(t, d, func(rt: String, rd: Dictionary) -> void: box.append([rt, rd]))
	var deadline := Time.get_ticks_msec() + 8000
	while box.is_empty() and Time.get_ticks_msec() < deadline:
		await get_tree().process_frame
	return box[0] if not box.is_empty() else ["timeout", {}]


func _boot() -> void:
	Net.connect_to_server()
	var deadline := Time.get_ticks_msec() + 8000
	while not Net.is_ready() and Time.get_ticks_msec() < deadline:
		await get_tree().process_frame
	if not Net.is_ready():
		push_error("Demo: cannot reach the server (HAELION_URL)")
		return
	var r: Array = await _req("login", {"user": USER, "pass": PASS})
	if r[0] != "login_ok":
		r = await _req("register", {"user": USER, "pass": PASS})
	if r[0] != "login_ok":
		push_error("Demo: login failed: %s" % str(r[1]))
		return
	r = await _req("char_list", {})
	var chars: Array = r[1].get("chars", [])
	var id := 0
	if chars.is_empty():
		r = await _req("char_create", {"name": "Demo%d" % (randi() % 1000000), "class": "warrior"})
		id = int(r[1].get("char", {}).get("id", 0))
	else:
		id = int(chars[0].id)
	r = await _req("enter_world", {"char_id": id})
	if r[0] == "error" or r[0] == "timeout":
		push_error("Demo: enter_world failed: %s" % str(r[1]))
		return
	main.call("_enter_world", r[1])
	world = main.screen as World
	sky = world.sky
	Net.on("world_time", _on_net_time)
	Net.on("weather", _on_net_weather)
	if str(r[1].get("region", "")) != str(plan.region):
		var st: Array = plan.start
		Net.send("dev_goto", {"region": plan.region, "x": float(st[0]), "z": float(st[1])})
		var until := Time.get_ticks_msec() + 8000
		while Time.get_ticks_msec() < until and str(world._region.get("id", "")) != str(plan.region):
			await get_tree().process_frame
		if str(world._region.get("id", "")) != str(plan.region):
			push_error("Demo: dev_goto failed (server needs HAELION_DEV_CHEATS=1)")
			return
	_apply_look(LookTuning.load_file())
	await get_tree().create_timer(2.0).timeout
	seq = DemoSequence.new(plan.timeline)


func _apply_look(t: Dictionary) -> void:
	DayCycle.tuning = t
	if sky != null:
		sky.refresh(Time.get_ticks_msec())


func _exit_tree() -> void:
	DayCycle.tuning = {}
	if Net != null:
		Net.off("world_time", _on_net_time)
		Net.off("weather", _on_net_weather)


func _on_net_time(d: Dictionary) -> void:
	_arrived("world_time")
	if sky != null and sky.clock.hold and _sweep.is_empty():
		sky.clock.hold = false
		sky.on_world_time(d)


func _on_net_weather(d: Dictionary) -> void:
	_arrived("weather")
	if sky != null and sky.weather.hold:
		sky.weather.hold = false
		sky.weather.on_weather(d)


func _arrived(t: String) -> void:
	for w in _watches:
		w.arrive(t)


func _process(delta: float) -> void:
	if seq == null:
		return
	for e in seq.step(delta):
		_run(e)
	var now := Time.get_ticks_msec()
	for w in _watches.duplicate():
		if w.done:
			_watches.erase(w)
		elif w.expired(now):
			_watches.erase(w)
			_local(w.kind, w.args)
	_step_sweep(delta)
	_step_walk()
	_step_camera(delta)


func _run(e: Dictionary) -> void:
	match str(e.do):
		"hud":
			hud_on = bool(e.get("on", true))
			world.hud.visible = hud_on
		"camera":
			cam_on = bool(e.get("on", true))
			_cam_t = 0.0
			world.cam_free = cam_on or free_fly
		"walk":
			walk_on = bool(e.get("on", true))
			_route_i = 0
			if not walk_on and not free_fly:
				world.move_override = Vector2.INF
		"time":
			_do_time(e)
		"weather":
			var d := DevCommands.weather_args(e)
			_watches.append(DevCommands.Watch.new("weather", d, Time.get_ticks_msec()))
			DevCommands.send(Net, "dev_weather", d, func(_err: Dictionary) -> void: _local("weather", d))
		"end":
			print("Demo finished")


func _do_time(e: Dictionary) -> void:
	var target := float(e.t)
	var span := float(e.get("sweep_s", 0.0))
	if span > 0.0:
		_sweep = {"from": sky.clock.now(Time.get_ticks_msec()), "to": target, "dur": span, "t": 0.0}
		sky.clock.hold = true
	else:
		_send_time(target)


func _send_time(t: float) -> void:
	var d := DevCommands.time_args(t)
	_watches.append(DevCommands.Watch.new("world_time", d, Time.get_ticks_msec()))
	DevCommands.send(Net, "dev_time", d, func(_err: Dictionary) -> void: _local("world_time", d))


## Local-only override when the cheat is unavailable: holds the clock/weather against server syncs.
func _local(kind: String, d: Dictionary) -> void:
	if kind == "world_time":
		sky.clock.hold = true
		sky.clock.set_time(float(d.t), Time.get_ticks_msec())
		sky.refresh(Time.get_ticks_msec())
	else:
		sky.weather.hold = true
		sky.weather.on_weather(d, true)


func _step_sweep(delta: float) -> void:
	if _sweep.is_empty():
		return
	_sweep.t += delta
	var u := clampf(float(_sweep.t) / float(_sweep.dur), 0.0, 1.0)
	var from: float = _sweep.from
	var to: float = _sweep.to
	var diff := fposmod(to - from + 0.5, 1.0) - 0.5
	sky.clock.set_time(from + diff * u, Time.get_ticks_msec())
	if u >= 1.0:
		_sweep = {}
		_send_time(to)


func _step_walk() -> void:
	if not walk_on or free_fly:
		return
	var route: Array = plan.route
	if _route_i >= route.size():
		world.move_override = Vector2.ZERO
		return
	var goal := Vector2(float(route[_route_i][0]), float(route[_route_i][1]))
	var d := goal - world.predictor.pos
	if d.length() < ARRIVE_M:
		_route_i += 1
	world.move_override = d.normalized()


func _ground(p: Vector2) -> float:
	return float(EntityView.ground_fn.call(p)) if EntityView.ground_fn.is_valid() else 0.0


func _step_camera(delta: float) -> void:
	if free_fly:
		_fly(delta)
		return
	if not cam_on:
		return
	_cam_t += delta
	var keys: Array = plan.camera
	var player := Vector3(world.predictor.pos.x, _ground(world.predictor.pos), world.predictor.pos.y)
	var s := DemoPath.sample(keys, _cam_t, _ground, player)
	if s.is_empty():
		return
	world.camera.global_position = s.pos
	world.camera.look_at(s.look)
	if _cam_t >= DemoPath.total(keys):
		cam_on = false
		world.cam_free = false


func _fly(delta: float) -> void:
	var cam := world.camera
	var v := Vector3.ZERO
	var b := cam.global_transform.basis
	v += -b.z * (float(Input.is_physical_key_pressed(KEY_W)) - float(Input.is_physical_key_pressed(KEY_S)))
	v += b.x * (float(Input.is_physical_key_pressed(KEY_D)) - float(Input.is_physical_key_pressed(KEY_A)))
	v += Vector3.UP * (float(Input.is_physical_key_pressed(KEY_E)) - float(Input.is_physical_key_pressed(KEY_Q)))
	var sp := FLY_SPEED * (3.0 if Input.is_physical_key_pressed(KEY_SHIFT) else 1.0)
	cam.global_position += v * sp * delta


func _unhandled_input(event: InputEvent) -> void:
	if world == null:
		return
	if event is InputEventMouseMotion and free_fly and Input.is_mouse_button_pressed(MOUSE_BUTTON_RIGHT):
		_yaw -= event.relative.x * 0.003
		_pitch = clampf(_pitch - event.relative.y * 0.003, -1.5, 1.5)
		world.camera.global_transform.basis = Basis.from_euler(Vector3(_pitch, _yaw, 0.0))
	if not (event is InputEventKey and event.pressed and not event.echo):
		return
	match event.physical_keycode:
		KEY_F10:
			screenshot()
		KEY_F8:
			free_fly = not free_fly
			world.cam_free = free_fly or cam_on
			world.move_override = Vector2.ZERO if free_fly else (Vector2.INF if not walk_on else world.move_override)
			var e := world.camera.global_transform.basis.get_euler()
			_pitch = e.x
			_yaw = e.y
		KEY_H:
			hud_on = not hud_on
			world.hud.visible = hud_on
		KEY_F9:
			_apply_look(LookTuning.load_file())


func screenshot() -> String:
	DirAccess.make_dir_recursive_absolute(SHOT_DIR)
	_shots += 1
	var path := "%s/shot_%s_%03d.png" % [SHOT_DIR, Time.get_datetime_string_from_system().replace(":", "-"), _shots]
	get_viewport().get_texture().get_image().save_png(path)
	print("Demo screenshot: ", ProjectSettings.globalize_path(path))
	return path
