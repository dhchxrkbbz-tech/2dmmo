class_name World
extends Node3D
## In-world scene: level, isometric camera, WASD + mouse aim, prediction/reconciliation of
## the own player, interpolation of everything else (D-06).

const INPUT_DT := 0.05
const MAX_CATCHUP := 2
const SNAP_DIST := 3.0
const SMOOTH_RATE := 25.0

var enter_data: Dictionary = {}
var predictor: Predictor
var my_id := 0
var views := {}  ## entity id -> EntityView
var camera: IsoCamera
var net: Node  ## connection; defaults to the Net autoload

var _interp := {}  ## entity id -> EntityInterp
var _acc := 0.0
var _clock := 0.0
var _yaw := 0.0
var _my_state := "idle"
var _last_move := Vector2.ZERO
var _server_pos: Variant = null
var _vis_pos := Vector2.ZERO


func setup(data: Dictionary) -> void:
	enter_data = data


func _ready() -> void:
	if net == null:
		net = get_node("/root/Net")
	var region := RegionData.load_region(str(enter_data.get("region", "")))
	if region.is_empty():
		push_error("World: region data missing for '%s' (run client/sync_data.bat)" % enter_data.get("region", "?"))
		return
	my_id = int(enter_data.you)
	var me: Dictionary = enter_data.get("self", {})
	var start: Array = region.spawn
	if me.has("pos"):
		start = me.pos
	_yaw = float(me.get("yaw", 0.0))
	predictor = Predictor.new(MoveStep.build(region), RegionData.player_speed(), float(start[0]), float(start[1]))
	_server_pos = [float(start[0]), float(start[1])]
	_vis_pos = Vector2(start[0], start[1])
	add_child(LevelBuilder.build(region))
	_add_lighting()
	camera = IsoCamera.new()
	add_child(camera)
	camera.current = true
	camera.follow(Vector3(start[0], 0, start[1]))
	net.on("snap", _on_snap)


func _exit_tree() -> void:
	net.off("snap", _on_snap)


func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventMouseButton and event.pressed and camera != null:
		if event.button_index == MOUSE_BUTTON_WHEEL_UP:
			camera.zoom(-1)
		elif event.button_index == MOUSE_BUTTON_WHEEL_DOWN:
			camera.zoom(1)


func _process(delta: float) -> void:
	if predictor == null:
		return
	_clock += delta
	_update_aim()
	_acc += delta
	var sent := 0
	while _acc >= INPUT_DT:
		_acc -= INPUT_DT
		if sent < MAX_CATCHUP:
			_send_input()
			sent += 1
	_update_views(delta)


func _send_input() -> void:
	var m := _read_move()
	var r := predictor.input(m.x, m.y, _my_state != "dead")
	_last_move = Vector2(r.mx, r.mz)
	net.send("input", {"seq": r.seq, "move": [r.mx, r.mz], "yaw": _yaw, "act": null, "target": null})


func _read_move() -> Vector2:
	var fwd := float(Input.is_physical_key_pressed(KEY_W)) - float(Input.is_physical_key_pressed(KEY_S))
	var right := float(Input.is_physical_key_pressed(KEY_D)) - float(Input.is_physical_key_pressed(KEY_A))
	var axes := IsoCamera.ground_axes()
	var m: Vector2 = axes[0] * fwd + axes[1] * right
	return m.normalized() if m.length() > 1.0 else m


func _update_aim() -> void:
	var vp := get_viewport()
	if camera == null or vp == null or DisplayServer.get_name() == "headless":
		return
	var mouse := vp.get_mouse_position()
	var hit: Variant = Plane(Vector3.UP, 0.0).intersects_ray(camera.project_ray_origin(mouse), camera.project_ray_normal(mouse))
	if hit == null:
		return
	var d := Vector2(hit.x, hit.z) - predictor.pos
	if d.length() > 0.05:
		_yaw = atan2(d.x, d.y)


func _on_snap(d: Dictionary) -> void:
	for e in d.get("ents", []):
		_apply_ent(e)
	for g in d.get("gone", []):
		_remove(int(g))
	predictor.reconcile(int(d.get("ack", 0)), _server_pos)


func _apply_ent(e: Dictionary) -> void:
	var id := int(e.id)
	if not views.has(id):
		if not e.has("kind"):
			return
		var v := EntityView.new()
		add_child(v)
		v.setup(str(e.kind))
		views[id] = v
		if id != my_id:
			_interp[id] = EntityInterp.new()
	var pos: Variant = null
	if e.has("pos"):
		pos = [float(e.pos[0]), float(e.pos[1])]
	var yaw: Variant = null
	if e.has("yaw"):
		yaw = float(e.yaw)
	if id == my_id:
		if pos != null:
			_server_pos = pos
		if e.has("state"):
			_my_state = str(e.state)
		return
	_interp[id].add(_clock, null if pos == null else Vector2(pos[0], pos[1]), yaw)
	if e.has("state"):
		views[id].set_state(str(e.state))


func _remove(id: int) -> void:
	if views.has(id):
		views[id].queue_free()
		views.erase(id)
	_interp.erase(id)


func _update_views(delta: float) -> void:
	if views.has(my_id):
		var target := predictor.pos
		if _vis_pos.distance_to(target) > SNAP_DIST:
			_vis_pos = target
		else:
			_vis_pos = _vis_pos.lerp(target, 1.0 - exp(-SMOOTH_RATE * delta))
		var v: EntityView = views[my_id]
		v.position = Vector3(_vis_pos.x, 0, _vis_pos.y)
		v.rotation.y = _yaw
		v.set_state(_own_anim_state())
		camera.follow(v.position)
	for id in _interp:
		var s: Array = _interp[id].sample(_clock)
		var ev: EntityView = views[id]
		ev.position = Vector3(s[0].x, 0, s[0].y)
		ev.rotation.y = s[1]


func _own_anim_state() -> String:
	if _my_state in ["attack", "cast", "dodge", "dead"]:
		return _my_state
	return "move" if _last_move != Vector2.ZERO else "idle"


func _add_lighting() -> void:
	var env := Environment.new()
	env.background_mode = Environment.BG_COLOR
	env.background_color = Color(0.45, 0.6, 0.72)
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color(0.75, 0.72, 0.68)
	env.ambient_light_energy = 0.6
	var we := WorldEnvironment.new()
	we.environment = env
	add_child(we)
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-55, 30, 0)
	sun.light_color = Color(1.0, 0.94, 0.82)
	sun.shadow_enabled = true
	add_child(sun)
