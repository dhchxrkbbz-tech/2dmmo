extends SceneTree
## C-071a forest kit: technical check, review images and a perf grid under permanent dusk (D-58: no fog, no sun).
## godot --path client --rendering-method forward_plus -s res://tests/forest_shots.gd -- <mode> [w] [h]
## modes: sheet (four trees + hero), among (eye level in the forest), perf (10 x 10 tree grid, instanced), check (loads everything)
## Writes docs/art_review/forest/<mode>_*.jpg (sheet pieces are composed by tools/blender/hae/forest_sheet.py).

const OUT := "res://../docs/art_review/forest/%s.jpg"
const TREE_R := {1: 11.0, 2: 8.0, 3: 12.5, 4: 6.5}
const UNDER := ["fern_a", "fern_b", "fern_c", "fern_d", "broadleaf", "flowers", "moss_mat_a", "moss_mat_b", "litter_a", "litter_b", "cover_a", "cover_b", "cover_c"]
const COVER := ["cover_a", "cover_b", "cover_c", "cover_a", "cover_c", "cover_b", "cover_a", "moss_mat_a"]
const SHROOMS := ["shroom_a", "shroom_b", "shroom_c"]

var _hero: Node3D


func _env() -> Environment:
	var sky := ProceduralSkyMaterial.new()
	sky.sky_top_color = Color(0.03, 0.05, 0.07)
	sky.sky_horizon_color = Color(0.07, 0.08, 0.11)
	sky.ground_bottom_color = Color(0.03, 0.04, 0.05)
	sky.ground_horizon_color = Color(0.1, 0.1, 0.14)
	var s := Sky.new()
	s.sky_material = sky
	var e := Environment.new()
	e.background_mode = Environment.BG_SKY
	e.sky = s
	e.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	e.ambient_light_color = Color(0.27, 0.34, 0.42)
	e.ambient_light_energy = 1.25
	e.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	e.glow_enabled = true
	e.glow_intensity = 0.8
	e.glow_bloom = 0.1
	e.ssao_enabled = true
	e.ssao_radius = 1.5
	e.ssao_intensity = 2.0
	return e


func _ground(parent: Node3D, size: float) -> void:
	var m := MeshInstance3D.new()
	var p := PlaneMesh.new()
	p.size = Vector2(size, size)
	m.mesh = p
	var mat := StandardMaterial3D.new()
	mat.albedo_texture = load("res://assets/generated/props/forest_floor_albedo.webp")
	mat.normal_enabled = true
	mat.normal_texture = load("res://assets/generated/props/forest_floor_normal.webp")
	mat.uv1_triplanar = true
	mat.uv1_world_triplanar = true
	mat.uv1_scale = Vector3.ONE * 0.2
	mat.roughness = 0.95
	m.material_override = mat
	parent.add_child(m)


func _light(parent: Node3D) -> void:
	var d := DirectionalLight3D.new()
	d.light_color = Color(0.6, 0.55, 0.75)
	d.light_energy = 0.9
	d.rotation_degrees = Vector3(-55, 35, 0)
	parent.add_child(d)


func _lamp(parent: Node3D, pos: Vector3, e := 4.0, r := 14.0) -> void:
	var o := OmniLight3D.new()
	o.position = pos
	o.light_color = Color(1.0, 0.62, 0.3)
	o.light_energy = e
	o.omni_range = r
	parent.add_child(o)


func _hero_at(parent: Node3D, pos: Vector3, yaw := 0.0) -> Node3D:
	var v := EntityView.new()
	parent.add_child(v)
	v.setup("player", "")
	v.set_equipment({"helmet": "helmet_t1_a", "chest": "chest_t1_a", "gloves": "gloves_t1_a", "boots": "boots_t1_a"})
	v.position = pos
	v.rotation.y = yaw
	return v


func _scatter(parent: Node3D, center: Vector2, radius: float, seed_: int, clumps: int, with_shrooms := true) -> void:
	var rng := RandomNumberGenerator.new()
	rng.seed = seed_
	for c in clumps:
		var a := rng.randf() * TAU
		var cp := center + Vector2(cos(a), sin(a)) * sqrt(rng.randf()) * radius
		var kinds: Array = []
		for k in 2:
			kinds.append(UNDER[rng.randi() % UNDER.size()])
		var n := rng.randi_range(7, 13)
		for i in n:
			var aa := rng.randf() * TAU
			var rr := sqrt(rng.randf()) * rng.randf_range(1.5, 4.5)
			var nm: String = kinds[rng.randi() % 2]
			var sc := rng.randf_range(0.9, 1.5) if nm.begins_with("fern") or nm == "broadleaf" else rng.randf_range(0.8, 1.3)
			var node := ForestKit.load_glb("prop_forest_%s.glb" % nm)
			node.position = Vector3(cp.x + cos(aa) * rr, 0, cp.y + sin(aa) * rr)
			node.rotation.y = rng.randf() * TAU
			node.scale = Vector3.ONE * sc
			parent.add_child(node)
		if with_shrooms and rng.randf() < 0.4:
			var s := ForestKit.load_glb("prop_forest_%s.glb" % SHROOMS[rng.randi() % 3])
			s.position = Vector3(cp.x + rng.randf_range(-2, 2), 0, cp.y + rng.randf_range(-2, 2))
			s.scale = Vector3.ONE * rng.randf_range(1.0, 1.8)
			parent.add_child(s)


var _scratch := ""


func _shot(cam: Camera3D, pos: Vector3, target: Vector3, name: String, frames := 10) -> void:
	cam.position = pos
	cam.look_at(target)
	for k in frames:
		await process_frame
	await RenderingServer.frame_post_draw
	var path := _scratch + name + ".jpg" if _scratch != "" else ProjectSettings.globalize_path(OUT % name)
	root.get_texture().get_image().save_jpg(path, 0.9)
	print("shot ", path)


func _init() -> void:
	_run.call_deferred()


func _run() -> void:
	var ua := OS.get_cmdline_user_args()
	var mode: String = ua[0] if ua.size() > 0 else "check"
	var w := int(ua[1]) if ua.size() > 1 else 960
	var h := int(ua[2]) if ua.size() > 2 else 540
	root.size = Vector2i(w, h)
	root.msaa_3d = Viewport.MSAA_2X
	root.anisotropic_filtering_level = Viewport.ANISOTROPY_16X
	var world := Node3D.new()
	root.add_child(world)
	var we := WorldEnvironment.new()
	we.environment = _env()
	world.add_child(we)
	_light(world)
	_ground(world, 1600.0)
	var cam := Camera3D.new()
	cam.far = 900
	world.add_child(cam)
	cam.current = true
	match mode:
		"sheet":
			_scratch = ua[3] if ua.size() > 3 else ""
			(world.get_child(0) as WorldEnvironment).environment.ambient_light_energy = 2.4
			(world.get_child(1) as DirectionalLight3D).light_energy = 1.7
			var flat := StandardMaterial3D.new()
			flat.albedo_color = Color(0.1, 0.1, 0.09)
			flat.roughness = 1.0
			(world.get_child(2) as MeshInstance3D).material_override = flat
			cam.fov = 70
			var xs := [-105.0, -35.0, 35.0, 105.0]
			for i in 4:
				ForestKit.add_tree(world, i + 1, Vector3(xs[i], 0, 0), i * 1.3)
			await _shot(cam, Vector3(0, 50, 150), Vector3(0, 46, 0), "sheet_wide", 24)
			for i in 4:
				var base := Vector3(xs[i], 0, 0)
				var hp := base + Vector3(0.0, 0, TREE_R[i + 1] * 1.1 + 5.0)
				_hero = _hero_at(world, hp, PI)
				cam.fov = 55
				(world.get_child(0) as WorldEnvironment).environment.ambient_light_energy = 1.25
				await _shot(cam, hp + Vector3(8, 3.4, 11 + TREE_R[i + 1] * 0.9), base + Vector3(0, 9.0, 0), "sheet_base%d" % (i + 1), 24)
				_hero.queue_free()
		"crown":
			_scratch = ua[3] if ua.size() > 3 else ""
			var which := int(ua[4]) if ua.size() > 4 else 1
			ForestKit.add_tree(world, which, Vector3.ZERO, 0.0)
			cam.fov = 60
			await _shot(cam, Vector3(0, 1.7, 0), Vector3(0, 60, -4), "up_%d" % which, 14)
			await _shot(cam, Vector3(30, 1.7, 40), Vector3(0, 50, 0), "below_%d" % which, 14)
			cam.fov = 40
			await _shot(cam, Vector3(0, 45, 150), Vector3(0, 45, 0), "side150_%d" % which, 14)
			await _shot(cam, Vector3(0, 55, 330), Vector3(0, 45, 0), "side330_%d" % which, 14)
			await _shot(cam, Vector3(0, 45, 80), Vector3(0, 55, 0), "side80_%d" % which, 14)
		"under":
			_scratch = ua[3] if ua.size() > 3 else ""
			_scatter(world, Vector2(0, 0), 7.0, 5, 14)
			_lamp(world, Vector3(0, 3.0, 2.0), 5.0, 16.0)
			_hero = _hero_at(world, Vector3(0, 0, 0), PI)
			cam.fov = 40
			await _shot(cam, Vector3(0, 9, 9), Vector3(0, 0.5, 0), "under_iso", 12)
			cam.fov = 60
			await _shot(cam, Vector3(1.5, 1.2, 3.5), Vector3(-1, 0.3, -1), "under_close", 12)
		"among":
			_scratch = ua[3] if ua.size() > 3 else ""
			cam.fov = 50
			var spots := [[1, Vector3(-38, 0, -20)], [3, Vector3(34, 0, -34)], [2, Vector3(-30, 0, -78)], [4, Vector3(44, 0, -90)],
				[1, Vector3(0, 0, -150)], [3, Vector3(-70, 0, 30)], [2, Vector3(70, 0, 20)], [4, Vector3(-10, 0, 60)], [3, Vector3(-95, 0, -40)], [1, Vector3(95, 0, -55)], [2, Vector3(-60, 0, -130)], [4, Vector3(70, 0, -140)], [3, Vector3(0, 0, -210)], [1, Vector3(-110, 0, 70)], [2, Vector3(100, 0, 60)]]
			for s in spots:
				ForestKit.add_tree(world, s[0], s[1], s[1].x)
			var r1 := ForestKit.load_glb("prop_forest_root_a.glb")
			r1.position = Vector3(-5, 0, -48)
			r1.rotation.y = 1.3
			world.add_child(r1)
			var l1 := ForestKit.load_glb("prop_forest_log_a.glb")
			l1.position = Vector3(14, 0, -22)
			l1.rotation.y = 0.5
			world.add_child(l1)
			_scatter(world, Vector2(0, -10), 26.0, 3, 70)
			_scatter(world, Vector2(0, -60), 40.0, 4, 60)
			var g1 := ForestKit.load_glb("prop_forest_shroom_giant_a.glb")
			g1.position = Vector3(-9, 0, -14)
			world.add_child(g1)
			var g2 := ForestKit.load_glb("prop_forest_shroom_giant_b.glb")
			g2.position = Vector3(20, 0, -48)
			world.add_child(g2)
			_lamp(world, Vector3(7.5, 2.6, -4.0), 5.0, 16.0)
			_lamp(world, Vector3(-6, 2.6, -22), 4.0, 14.0)
			_hero = _hero_at(world, Vector3(1, 0, -3), PI)
			await _shot(cam, Vector3(3.5, 3.4, 4.0), Vector3(-2, 2.6, -38), "among_eye", 20)
			cam.fov = 60
			await _shot(cam, Vector3(-3, 1.8, -26), Vector3(-8, 14, -52), "among_arch", 20)
			await _shot(cam, Vector3(1, 3.2, 5.0), Vector3(1, 28, -6), "among_up", 20)
		"perf":
			await _perf(world, cam)
		_:
			for i in 4:
				ForestKit.add_tree(world, i + 1, Vector3(i * 60, 0, 0))
			await process_frame
			print("check ok")
	quit()


func _perf(world: Node3D, cam: Camera3D) -> void:
	var bf := OS.get_cmdline_user_args()
	for t in bf:
		if t.contains("bf"):
			ForestKit.bark_fade_lod = int(t.substr(t.find("bf") + 2, 1))
	var vp := root.get_viewport_rid()
	RenderingServer.viewport_set_measure_render_time(vp, true)
	for i in 20:
		await process_frame
	var mem0 := RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_VIDEO_MEM_USED)
	var rng := RandomNumberGenerator.new()
	rng.seed = 9
	for gx in 10:
		for gz in 10:
			var p := Vector3((gx - 4.5) * 50.0 + rng.randf_range(-12, 12), 0, (gz - 4.5) * 50.0 + rng.randf_range(-12, 12))
			ForestKit.add_tree(world, rng.randi_range(1, 4), p, rng.randf() * TAU)
	cam.fov = 60
	var ua := OS.get_cmdline_user_args()
	var tk: String = ua[3] if ua.size() > 3 else ""
	if tk.contains("nofade"):
		_no_fade(world)
	if tk.contains("noshell"):
		_hide_parts(world, "shell")
	if tk.contains("noleaf") or tk.contains("nobark"):
		_hide_parts(world, "leaf" if tk.contains("noleaf") else "bark")
	var tok: String = ua[3] if ua.size() > 3 else ""
	var wenv := (world.get_child(0) as WorldEnvironment).environment
	if tok.contains("nossao"):
		wenv.ssao_enabled = false
	if tok.contains("noglow"):
		wenv.glow_enabled = false
	if tok.contains("nomsaa"):
		root.msaa_3d = Viewport.MSAA_DISABLED
	if tok.begins_with("lite"):
		(world.get_child(0) as WorldEnvironment).environment.ssao_enabled = false
		(world.get_child(0) as WorldEnvironment).environment.glow_enabled = false
		root.msaa_3d = Viewport.MSAA_DISABLED
	if ua.size() > 3 and ua[3].contains("occ"):
		root.use_occlusion_culling = true
	for i in 10:
		await process_frame
	var mem1 := RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_VIDEO_MEM_USED)
	var t := 0.0
	var frames := 0
	var gpu := 0.0
	var prims := 0.0
	var draws := 0.0
	var ft := 0.0
	cam.position = Vector3(0, 3.4, 0)
	for i in 30:
		await process_frame
	var t0 := Time.get_ticks_usec()
	while t < 12.0:
		var dt := 1.0 / 30.0
		t += dt
		var a := t * 0.5
		cam.position = Vector3(cos(t * 0.4) * 60.0, 3.4, sin(t * 0.4) * 60.0)
		cam.look_at(cam.position + Vector3(cos(a), 0.35, sin(a)))
		await process_frame
		frames += 1
		gpu += RenderingServer.viewport_get_measured_render_time_gpu(vp)
		prims += Performance.get_monitor(Performance.RENDER_TOTAL_PRIMITIVES_IN_FRAME)
		draws += Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME)
	var wall := (Time.get_ticks_usec() - t0) / 1e6
	if tk.contains("ab"):
		await _ab(world, cam, vp)
	print("PERF frames=%d fps=%.1f gpu_ms=%.1f prims=%.0f draws=%.0f vram_added_MB=%.1f" % [frames, frames / wall, gpu / frames, prims / frames, draws / frames, (mem1 - mem0) / 1048576.0])
	await _shot(cam, Vector3(0, 3.4, 0), Vector3(20, 14, 20), "perf_view", 8)


func _set_fade(n: Node, bark: bool, canopy: bool) -> void:
	if n is GeometryInstance3D:
		var is_bark := String(n.name).contains("bark")
		var on := bark if is_bark else canopy
		(n as GeometryInstance3D).visibility_range_fade_mode = GeometryInstance3D.VISIBILITY_RANGE_FADE_SELF if on else GeometryInstance3D.VISIBILITY_RANGE_FADE_DISABLED
	for c in n.get_children():
		_set_fade(c, bark, canopy)


## Interleaved A/B: same process, same camera path, median of the per-frame GPU time.
func _ab(world: Node3D, cam: Camera3D, vp: RID) -> void:
	var cfgs := [["fade_all", true, true], ["fade_canopy", false, true], ["fade_none", false, false]]
	for rep in 3:
		for c in cfgs:
			_set_fade(world, c[1], c[2])
			var vals: Array = []
			for i in 190:
				var a := i * 0.05
				cam.position = Vector3(cos(i * 0.03) * 60.0, 3.4, sin(i * 0.03) * 60.0)
				cam.look_at(cam.position + Vector3(cos(a), 0.35, sin(a)))
				await process_frame
				if i >= 40:
					vals.append(RenderingServer.viewport_get_measured_render_time_gpu(vp))
			vals.sort()
			print("AB %s median=%.1f p90=%.1f" % [c[0], vals[vals.size() / 2], vals[int(vals.size() * 0.9)]])


func _no_fade(n: Node) -> void:
	if n is GeometryInstance3D:
		(n as GeometryInstance3D).visibility_range_fade_mode = GeometryInstance3D.VISIBILITY_RANGE_FADE_DISABLED
	for c in n.get_children():
		_no_fade(c)


func _hide_parts(n: Node, part: String) -> void:
	if n is MeshInstance3D and (String(n.name).contains(part) or (part == "leaf" and String(n.name).contains("shell"))):
		(n as MeshInstance3D).visible = false
	for c in n.get_children():
		_hide_parts(c, part)
