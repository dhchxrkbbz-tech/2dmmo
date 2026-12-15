extends SceneTree
## Render benchmark (windowed, vsync off):
## godot --path client --rendering-method forward_plus -s res://tests/perf_bench.gd -- greenvale 30 20
## Args: region id, players, mobs, entity radius, [spawn x, spawn z, camera heading deg, quality 0-3 (default High), flags]; flags (substring list): nomsaa noglow noshadow nossao oldssao oldsoft oldshadow (distance 60, own-LOD tree shadows) flatsky nosky and nochunks noprops noundergrowth nolights noseaskirt to hide one terrain subsystem; High preset, terrain streamed around the spawn. Prints one RESULT line (frame ms, draw calls, objects, primitives, memory, nodes).

const WARMUP := 420
const FRAMES := 300
const GEAR := {"helmet": "helmet_t2_a", "chest": "chest_t2_a", "gloves": "gloves_t2_a", "boots": "boots_t2_a", "weapon": "weapon_sword_t2", "offhand": "offhand_shield_t2"}

var _views: Array = []
var _cam: ThirdCamera
var _terrain: TerrainWorld
var _frame := 0
var _times: Array = []
var _t0 := 0
var _spawn := Vector2.ZERO
var _region_id := "haelion"
var _build_ms := 0.0
var _mem0 := 0.0
var _cpu := 0.0
var _gpu := 0.0
var _proc := 0.0
var _stream_us := 0


func _init() -> void:
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	Engine.max_fps = 0
	var a := OS.get_cmdline_user_args()
	_region_id = a[0] if a.size() > 0 else "haelion"
	var n_players := int(a[1]) if a.size() > 1 else 30
	var n_mobs := int(a[2]) if a.size() > 2 else 20
	_start.call_deferred(n_players, n_mobs)


func _start(n_players: int, n_mobs: int) -> void:
	var region := RegionData.load_region(_region_id)
	var t := Time.get_ticks_usec()
	_mem0 = Performance.get_monitor(Performance.MEMORY_STATIC)
	var rig := SkyRig.new()
	root.add_child(rig)
	rig.set_fixed(true)
	rig.set_forest(region.get("environment", {}).has("fixed_time"))
	var qi := int(OS.get_cmdline_user_args()[7]) if OS.get_cmdline_user_args().size() > 7 else Quality.DEFAULT
	rig.apply_quality(Quality.preset(qi))
	root.mesh_lod_threshold = LevelBuilder.MESH_LOD_THRESHOLD
	root.msaa_3d = Viewport.MSAA_2X if int(Quality.preset(qi).msaa) == 1 else (Viewport.MSAA_4X if int(Quality.preset(qi).msaa) == 2 else Viewport.MSAA_DISABLED)
	_cam = ThirdCamera.new()
	root.add_child(_cam)
	_cam.current = true
	var level: Node = LevelBuilder.build(region)
	root.add_child(level)
	_terrain = level.get_node_or_null("Terrain") as TerrainWorld
	if _terrain != null:
		_terrain.apply_quality(Quality.preset(qi))
	if region.spawn is Array:
		_spawn = Vector2(region.spawn[0], region.spawn[1])
	var args := OS.get_cmdline_user_args()
	if args.size() > 5:
		_spawn = Vector2(float(args[4]), float(args[5]))
	if _terrain != null:
		_cam.ground_fn = func(p: Vector2) -> float: return _terrain.data.ground(p.x, p.y)
		EntityView.ground_fn = _cam.ground_fn
	_cam.follow(Vector3(_spawn.x, _cam.ground_fn.call(_spawn) if _cam.ground_fn.is_valid() else 0.0, _spawn.y))
	if args.size() > 6:
		_cam.yaw = deg_to_rad(float(args[6]))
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
	var ua := OS.get_cmdline_user_args()
	if ua.size() > 8 and ua[8].contains("nomsaa"):
		root.msaa_3d = Viewport.MSAA_DISABLED
	if ua.size() > 8 and ua[8].contains("noglow"):
		rig.env.glow_enabled = false
	if ua.size() > 8 and ua[8].contains("noshadow"):
		rig.sun.shadow_enabled = false
	if ua.size() > 8 and ua[8].contains("oldshadow"):
		rig.sun.directional_shadow_max_distance = LevelBuilder.SHADOW_DISTANCE
		ForestKit.shadow_proxy_lod = 0
	if ua.size() > 8 and ua[8].contains("oldssao"):
		RenderingServer.environment_set_ssao_quality(RenderingServer.ENV_SSAO_QUALITY_MEDIUM, true, 0.5, 2, 50.0, 300.0)
	if ua.size() > 8 and ua[8].contains("oldsoft"):
		LevelBuilder.soft_shadows = true
		LevelBuilder.soft_range = 0.0
		RenderingServer.directional_shadow_atlas_set_size(4096, true)
	if ua.size() > 8 and ua[8].contains("nossao"):
		rig.env.ssao_enabled = false
	if _terrain != null and ua.size() > 8:
		for part in ["Chunks", "Props", "Undergrowth", "Lights", "SeaSkirt"]:
			if ua[8].contains("no" + part.to_lower()):
				var n := _terrain.get_node_or_null(part) as Node3D
				if n != null:
					n.visible = false
	if ua.size() > 8 and ua[8].contains("flatsky"):
		rig.env.background_mode = Environment.BG_COLOR
		rig.env.background_color = Color(0.4, 0.6, 0.8)
		rig.env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
		rig.env.ambient_light_color = Color(0.75, 0.72, 0.68)
		rig.env.fog_aerial_perspective = 0.0
		rig.set_process(false)
	if ua.size() > 8 and ua[8].contains("nosky"):
		rig.set_process(false)
	process_frame.connect(_tick)
	_t0 = Time.get_ticks_usec()


func _tick() -> void:
	if _terrain != null:
		var u0 := Time.get_ticks_usec()
		_terrain.update_focus(Vector3(_spawn.x, 0, _spawn.y))
		if _frame > WARMUP:
			_stream_us += Time.get_ticks_usec() - u0
	var now := Time.get_ticks_usec()
	var t := now / 1e6
	for v: EntityView in _views:
		var a: float = float(v.get_meta("a")) + t * 0.3
		var r: float = v.get_meta("r")
		var px := _spawn.x + cos(a) * r
		var pz := _spawn.y + sin(a) * r
		v.position = Vector3(px, float(_cam.ground_fn.call(Vector2(px, pz))) if _cam.ground_fn.is_valid() else 0.0, pz)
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
	print("STREAM ms/frame=%.2f" % (_stream_us / 1000.0 / FRAMES))
	print("RESULT region=%s views=%d build_ms=%.0f frame_avg_ms=%.2f fps=%.0f p99_ms=%.2f render_cpu_ms=%.2f gpu_ms=%.2f script_ms=%.2f draws=%d objects=%d prims=%d mem_mb=%.0f nodes=%d" % [
		_region_id, _views.size(), _build_ms, avg, 1000.0 / avg, p99, _cpu / FRAMES, _gpu / FRAMES, _proc / FRAMES, d, o, p,
		(Performance.get_monitor(Performance.MEMORY_STATIC) - _mem0) / 1048576.0,
		int(Performance.get_monitor(Performance.OBJECT_NODE_COUNT))])
	quit(0)
