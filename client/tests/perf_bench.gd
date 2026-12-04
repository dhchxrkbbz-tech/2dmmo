extends SceneTree
## Render benchmark (windowed, vsync off):
## godot --path client --rendering-method forward_plus -s res://tests/perf_bench.gd -- greenvale 30 20
## Args: region id, players, mobs. Prints one RESULT line (frame ms, draw calls, objects, primitives, memory, nodes).

const WARMUP := 90
const FRAMES := 300
const GEAR := {"helmet": "helmet_t2_a", "chest": "chest_t2_a", "gloves": "gloves_t2_a", "boots": "boots_t2_a", "weapon": "weapon_sword_t2", "offhand": "offhand_shield_t2"}

var _views: Array = []
var _cam: IsoCamera
var _frame := 0
var _times: Array = []
var _t0 := 0
var _spawn := Vector2.ZERO
var _region_id := "greenvale"
var _build_ms := 0.0
var _mem0 := 0.0
var _cpu := 0.0
var _gpu := 0.0
var _proc := 0.0


func _init() -> void:
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	Engine.max_fps = 0
	var a := OS.get_cmdline_user_args()
	_region_id = a[0] if a.size() > 0 else "greenvale"
	var n_players := int(a[1]) if a.size() > 1 else 30
	var n_mobs := int(a[2]) if a.size() > 2 else 20
	_start.call_deferred(n_players, n_mobs)


func _start(n_players: int, n_mobs: int) -> void:
	var region := RegionData.load_region(_region_id)
	var t := Time.get_ticks_usec()
	_mem0 = Performance.get_monitor(Performance.MEMORY_STATIC)
	var env := Environment.new()
	env.background_mode = Environment.BG_COLOR
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color(0.75, 0.72, 0.68)
	env.ambient_light_energy = 0.6
	var we := WorldEnvironment.new()
	we.environment = env
	root.add_child(we)
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-55, 30, 0)
	sun.shadow_enabled = true
	var lb: GDScript = LevelBuilder
	if lb.has_method("tune_sun"):
		lb.call("tune_sun", sun)
	root.add_child(sun)
	_cam = IsoCamera.new()
	root.add_child(_cam)
	_cam.current = true
	root.add_child(LevelBuilder.build(region))
	_spawn = Vector2(region.spawn[0], region.spawn[1])
	_cam.follow(Vector3(_spawn.x, 0, _spawn.y))
	var mob_ids: Array = GameData.mobs().keys().filter(func(k: String) -> bool: return not k.begins_with("_") and str(GameData.mobs()[k].get("rank", "normal")) == "normal")
	var rng := RandomNumberGenerator.new()
	rng.seed = 7
	for i in n_players + n_mobs:
		var v := EntityView.new()
		root.add_child(v)
		if i < n_players:
			v.setup("player")
			v.set_equipment(GEAR)
		else:
			v.setup("mob", mob_ids[i % mob_ids.size()])
		v.set_hp(80, 100)
		v.set_state("move")
		v.set_meta("a", rng.randf() * TAU)
		v.set_meta("r", rng.randf_range(2.0, float(OS.get_cmdline_user_args()[3]) if OS.get_cmdline_user_args().size() > 3 else 24.0))
		_views.append(v)
	_build_ms = (Time.get_ticks_usec() - t) / 1000.0
	RenderingServer.viewport_set_measure_render_time(root.get_viewport().get_viewport_rid(), true)
	process_frame.connect(_tick)
	_t0 = Time.get_ticks_usec()


func _tick() -> void:
	var now := Time.get_ticks_usec()
	var t := now / 1e6
	for v: EntityView in _views:
		var a: float = float(v.get_meta("a")) + t * 0.3
		var r: float = v.get_meta("r")
		v.position = Vector3(_spawn.x + cos(a) * r, 0, _spawn.y + sin(a) * r)
		v.rotation.y = -a
		if v.has_method("set_far"):
			v.set_far(v.position.distance_squared_to(Vector3(_spawn.x, 0, _spawn.y)) > 256.0)
	_frame += 1
	if _frame > WARMUP:
		_times.append((now - _t0) / 1000.0)
	_t0 = now
	if _frame > WARMUP:
		var rid := root.get_viewport().get_viewport_rid()
		_cpu += RenderingServer.viewport_get_measured_render_time_cpu(rid) + RenderingServer.get_frame_setup_time_cpu()
		_gpu += RenderingServer.viewport_get_measured_render_time_gpu(rid)
		_proc += Performance.get_monitor(Performance.TIME_PROCESS) * 1000.0
	if _frame >= WARMUP + FRAMES:
		_report()


func _report() -> void:
	_times.sort()
	var sum := 0.0
	for x: float in _times:
		sum += x
	var avg := sum / _times.size()
	var p99: float = _times[int(_times.size() * 0.99) - 1]
	var vp := root.get_viewport()
	var d := vp.get_render_info(Viewport.RENDER_INFO_TYPE_VISIBLE, Viewport.RENDER_INFO_DRAW_CALLS_IN_FRAME)
	var o := vp.get_render_info(Viewport.RENDER_INFO_TYPE_VISIBLE, Viewport.RENDER_INFO_OBJECTS_IN_FRAME)
	var p := vp.get_render_info(Viewport.RENDER_INFO_TYPE_VISIBLE, Viewport.RENDER_INFO_PRIMITIVES_IN_FRAME)
	print("RESULT region=%s views=%d build_ms=%.0f frame_avg_ms=%.2f fps=%.0f p99_ms=%.2f render_cpu_ms=%.2f gpu_ms=%.2f script_ms=%.2f draws=%d objects=%d prims=%d mem_mb=%.0f nodes=%d" % [
		_region_id, _views.size(), _build_ms, avg, 1000.0 / avg, p99, _cpu / FRAMES, _gpu / FRAMES, _proc / FRAMES, d, o, p,
		(Performance.get_monitor(Performance.MEMORY_STATIC) - _mem0) / 1048576.0,
		int(Performance.get_monitor(Performance.OBJECT_NODE_COUNT))])
	quit(0)
