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
var combat: CombatState
var actions := ActionBuffer.new()
var hud: Hud
var state := PlayerState.new()
var char_panel: CharacterPanel
var inventory_panel: InventoryPanel

var _region := {}
var _interp := {}  ## entity id -> EntityInterp
var _acc := 0.0
var _clock := 0.0
var _yaw := 0.0
var _my_state := "idle"
var _last_move := Vector2.ZERO
var _server_pos: Variant = null
var _vis_pos := Vector2.ZERO
var _aim_point: Variant = null  ## mouse ground point (Vector2), null before the first aim
var _lock_inputs := 0  ## inputs the server will drop (dodge/cast lock) that were not yet seen in a snapshot
var _server_tick := 0
var _tick_clock := 0.0
var _own_hp := 0
var _own_hp_max := 1
var _level_seen := 0


func setup(data: Dictionary) -> void:
	enter_data = data


func _ready() -> void:
	if net == null:
		net = get_node("/root/Net")
	var region := RegionData.load_region(str(enter_data.get("region", "")))
	if region.is_empty():
		push_error("World: region data missing for '%s' (run client/sync_data.bat)" % enter_data.get("region", "?"))
		return
	_region = region
	my_id = int(enter_data.you)
	var me: Dictionary = enter_data.get("self", {})
	var start: Array = region.spawn
	if me.has("pos"):
		start = me.pos
	_yaw = float(me.get("yaw", 0.0))
	predictor = Predictor.new(MoveStep.build(region), RegionData.player_speed(), float(start[0]), float(start[1]))
	_server_pos = [float(start[0]), float(start[1])]
	_vis_pos = Vector2(start[0], start[1])
	_server_tick = int(enter_data.get("tick", 0))
	_own_hp = int(me.get("hp", 0))
	_own_hp_max = int(me.get("hp_max", 1))
	combat = CombatState.new(me.get("abilities", []), GameData.abilities(), GameData.balance())
	add_child(LevelBuilder.build(region))
	_add_lighting()
	camera = IsoCamera.new()
	add_child(camera)
	camera.current = true
	camera.follow(Vector3(start[0], 0, start[1]))
	hud = Hud.new()
	add_child(hud)
	hud.setup(combat)
	char_panel = CharacterPanel.new()
	hud.add_child(char_panel)
	char_panel.setup(state, net)
	inventory_panel = InventoryPanel.new()
	hud.add_child(inventory_panel)
	inventory_panel.setup(state, net)
	state.xp_changed.connect(_refresh_xp)
	state.level_changed.connect(_on_level_changed)
	state.attach(net)
	state.apply_enter(enter_data)
	net.on("snap", _on_snap)
	net.on("ev", _on_ev)


func _exit_tree() -> void:
	state.detach()
	net.off("snap", _on_snap)
	net.off("ev", _on_ev)


func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventMouseButton and event.pressed:
		match event.button_index:
			MOUSE_BUTTON_WHEEL_UP:
				if camera != null:
					camera.zoom(-1)
			MOUSE_BUTTON_WHEEL_DOWN:
				if camera != null:
					camera.zoom(1)
			MOUSE_BUTTON_LEFT:
				press_act("attack")
			MOUSE_BUTTON_RIGHT:
				press_act("ab1")
	elif event is InputEventKey and event.pressed and not event.echo:
		match event.physical_keycode:
			KEY_Q:
				press_act("ab2")
			KEY_E:
				press_act("ab3")
			KEY_R:
				press_act("ab4")
			KEY_F:
				press_act("ab5")
			KEY_SPACE:
				press_act("dodge")
			KEY_C:
				char_panel.toggle()
			KEY_I:
				inventory_panel.toggle()


## Buffers an action for the next input unless it is certain to be ignored (dead, on cooldown).
func press_act(act: String) -> void:
	if _my_state != "dead" and combat.act_ready(act, now_tick()):
		actions.press(act)


## Aims at a ground point (the mouse does this every frame in a windowed run).
func set_aim(point: Vector2) -> void:
	_aim_point = point
	var d := point - predictor.pos
	if d.length() > 0.05:
		_yaw = atan2(d.x, d.y)


## Estimated current server tick.
func now_tick() -> float:
	return float(_server_tick) + (_clock - _tick_clock) * CombatState.TICK_RATE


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
	hud.refresh(now_tick(), _own_hp, _own_hp_max, _my_state == "dead")
	char_panel.set_in_city(RegionData.in_city(_region, predictor.pos))


func _send_input() -> void:
	var m := _read_move()
	var held := "attack" if Input.is_mouse_button_pressed(MOUSE_BUTTON_LEFT) and combat.act_ready("attack", 0.0) else ""
	var act := actions.take(held)
	if act != "" and (_my_state == "dead" or not combat.act_ready(act, now_tick())):
		act = ""
	var locked := _lock_inputs > 0 or _my_state in ["dead", "cast", "dodge"] or act == "dodge"
	if _lock_inputs > 0:
		_lock_inputs -= 1
	var r := predictor.input(m.x, m.y, not locked)
	_last_move = Vector2(r.mx, r.mz)
	var target: Variant = null
	if _aim_point != null:
		target = [snappedf(_aim_point.x, 0.01), snappedf(_aim_point.y, 0.01)]
	if act != "":
		_lock_inputs = maxi(_lock_inputs, combat.lock_ticks(act) - (1 if act == "dodge" else 0))
	net.send("input", {"seq": r.seq, "move": [r.mx, r.mz], "yaw": _yaw, "act": null if act == "" else act, "target": target})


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
	if hit != null:
		set_aim(Vector2(hit.x, hit.z))


func _on_snap(d: Dictionary) -> void:
	_server_tick = int(d.get("tick", _server_tick))
	_tick_clock = _clock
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
		v.setup(str(e.kind), str(e.get("proto", "")))
		v.show_bar = id != my_id
		views[id] = v
		if id != my_id:
			_interp[id] = EntityInterp.new()
	var pos: Variant = null
	if e.has("pos"):
		pos = [float(e.pos[0]), float(e.pos[1])]
	var yaw: Variant = null
	if e.has("yaw"):
		yaw = float(e.yaw)
	if e.has("hp"):
		views[id].set_hp(int(e.hp), int(e.get("hp_max", views[id].hp_max)))
		if id == my_id:
			_own_hp = int(e.hp)
			_own_hp_max = int(e.get("hp_max", _own_hp_max))
	if id == my_id:
		if pos != null:
			_server_pos = pos
		if e.has("state"):
			_my_state = str(e.state)
		return
	_interp[id].add(_clock, null if pos == null else Vector2(pos[0], pos[1]), yaw)
	if e.has("state"):
		views[id].set_state(str(e.state))


func _on_ev(d: Dictionary) -> void:
	for ev in d.get("list", []):
		match str(ev.get("k", "")):
			"dmg":
				_on_hit(ev)
			"heal":
				if views.has(int(ev.dst)):
					Vfx.floating_text(self, views[int(ev.dst)].position + Vector3(0, 2.2, 0), "+%d" % int(ev.amt), Vfx.COLOR_HEAL, false)
			"cast":
				_on_cast(ev)
			"death":
				var id := int(ev.id)
				if views.has(id):
					views[id].set_state("dead")
				if id == my_id:
					_my_state = "dead"
			"respawn":
				var id := int(ev.id)
				if views.has(id):
					views[id].set_state("idle")
				if id == my_id:
					_my_state = "idle"
					_lock_inputs = 0
			"cd":
				combat.apply_cd(ev, int(d.get("tick", 0)))


func _refresh_xp() -> void:
	hud.set_xp(state.level, state.xp, state.xp_next)


func _on_level_changed(level: int) -> void:
	_refresh_xp()
	if _level_seen != 0 and level > _level_seen and views.has(my_id):
		Vfx.level_up(self, views[my_id].position)
	_level_seen = level


func _on_hit(ev: Dictionary) -> void:
	var dst := int(ev.dst)
	if not views.has(dst):
		return
	var v: EntityView = views[dst]
	v.flash()
	var crit := bool(ev.get("crit", false))
	var color := Vfx.COLOR_CRIT if crit else (Vfx.COLOR_HURT if dst == my_id else Vfx.COLOR_DAMAGE)
	Vfx.floating_text(self, v.position + Vector3(0, 2.2, 0), "%d%s" % [int(ev.amt), "!" if crit else ""], color, crit)


func _on_cast(ev: Dictionary) -> void:
	var src := int(ev.src)
	if not views.has(src):
		return
	var v: EntityView = views[src]
	var key := str(ev.ab)
	var spec: Dictionary
	if key == "attack":
		spec = GameData.classes().get(v.proto, {}).get("basic_attack", {})
	else:
		spec = GameData.abilities().get(key, {})
	var t: Array = ev.get("target", [v.position.x, v.position.z])
	Vfx.cast(self, v.position, Vector3(t[0], 0, t[1]), spec)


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
