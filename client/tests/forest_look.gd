extends SceneTree
## C-071a look-dev and technical check of the forest kit under dim dusk light.
## godot --path client --rendering-method forward_plus -s res://tests/forest_look.gd -- <shot> [w] [h]
## shots: tree1..tree4 (base + canopy views), under (looking up), kit (root, log, undergrowth), grid (perf), see SHOTS.
## Writes docs/art_review/forest/look_<shot>.jpg

const OUT := "res://../docs/art_review/forest/%s.jpg"


func _env() -> Environment:
	var sky := ProceduralSkyMaterial.new()
	sky.sky_top_color = Color(0.05, 0.06, 0.1)
	sky.sky_horizon_color = Color(0.12, 0.1, 0.18)
	sky.ground_bottom_color = Color(0.03, 0.04, 0.05)
	sky.ground_horizon_color = Color(0.1, 0.1, 0.14)
	var s := Sky.new()
	s.sky_material = sky
	var e := Environment.new()
	e.background_mode = Environment.BG_SKY
	e.sky = s
	e.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	e.ambient_light_color = Color(0.26, 0.31, 0.42)
	e.ambient_light_energy = 1.25
	e.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	e.tonemap_exposure = 1.0
	e.glow_enabled = true
	e.glow_intensity = 0.7
	e.glow_bloom = 0.08
	e.ssao_enabled = true
	e.ssao_radius = 1.5
	e.ssao_intensity = 2.0
	return e


func _ground(root_n: Node3D, size: float) -> void:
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
	mat.uv1_scale = Vector3(0.2, 0.2, 0.2)
	mat.roughness = 0.95
	m.material_override = mat
	root_n.add_child(m)


func _place(root_n: Node3D, file: String, pos: Vector3, yaw := 0.0, sc := 1.0) -> Node3D:
	var n := ForestKit.load_glb(file)
	n.position = pos
	n.rotation.y = yaw
	n.scale = Vector3.ONE * sc
	root_n.add_child(n)
	return n


func _light(root_n: Node3D) -> void:
	var d := DirectionalLight3D.new()
	d.light_color = Color(0.55, 0.5, 0.7)
	d.light_energy = 0.9
	d.rotation_degrees = Vector3(-55, 35, 0)
	d.shadow_enabled = false
	root_n.add_child(d)


func _lamp(root_n: Node3D, pos: Vector3, col := Color(1.0, 0.62, 0.3), e := 3.0, r := 9.0) -> void:
	var o := OmniLight3D.new()
	o.position = pos
	o.light_color = col
	o.light_energy = e
	o.omni_range = r
	root_n.add_child(o)


func _kit(w: Node3D) -> void:
	_place(w, "prop_forest_root_a.glb", Vector3(0, 0, 0))
	_place(w, "prop_forest_log_a.glb", Vector3(40, 0, 0))
	_place(w, "prop_forest_log_b.glb", Vector3(40, 0, -20), 0.4)
	_place(w, "prop_forest_log_c.glb", Vector3(40, 0, 20), -0.3)
	_place(w, "prop_forest_root_d.glb", Vector3(0, 0, -30))
	_place(w, "prop_forest_root_c.glb", Vector3(0, 0, 30))
	var rng := RandomNumberGenerator.new()
	rng.seed = 5
	var plants := ["fern_a", "fern_b", "fern_c", "fern_d", "broadleaf", "flowers", "moss_mat_a", "moss_mat_b", "litter_a", "litter_b", "shroom_a", "shroom_b", "shroom_c", "ivy"]
	for cx in [Vector2(86, 0), Vector2(106, 0)]:
		for i in 90:
			var a := rng.randf() * TAU
			var r := sqrt(rng.randf()) * 12.0
			var nm: String = plants[rng.randi() % plants.size()]
			_place(w, "prop_forest_%s.glb" % nm, Vector3(cx.x + cos(a) * r, 0, cx.y + sin(a) * r), rng.randf() * TAU, rng.randf_range(0.8, 1.25))
	_place(w, "prop_forest_shroom_giant_a.glb", Vector3(92, 0, -4))
	_place(w, "prop_forest_shroom_giant_b.glb", Vector3(108, 0, 3))
	_lamp(w, Vector3(84, 2.2, 2), Color(1.0, 0.62, 0.3), 4.0, 12.0)


func _init() -> void:
	_run.call_deferred()


func _run() -> void:
	var ua := OS.get_cmdline_user_args()
	var shot: String = ua[0] if ua.size() > 0 else "tree1"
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
	_ground(world, 400.0)
	var cam := Camera3D.new()
	cam.fov = 60
	cam.far = 600
	world.add_child(cam)
	cam.current = true
	var views: Array = []
	if shot.begins_with("tree"):
		var i := int(shot.substr(4))
		var lod := int(ua[3]) if ua.size() > 3 else 0
		var f := "prop_giant_tree_0%d%s.glb" % [i, "" if lod == 0 else "_lod%d" % lod]
		_place(world, f, Vector3.ZERO)
		views = [["base", Vector3(22, 1.7, 26), Vector3(0, 9, 0)], ["bark", Vector3(9, 1.7, 9), Vector3(0, 4, 0)],
			["up", Vector3(8, 1.7, 6), Vector3(0, 52, 0)], ["side", Vector3(110, 25, 120), Vector3(0, 45, 0)], ["canopy", Vector3(32, 1.7, 32), Vector3(0, 55, 0)]]
	elif shot == "piece":
		_place(world, ua[3], Vector3.ZERO)
		views = [["side", Vector3(0, 6, 62), Vector3(0, 3, 0)], ["top", Vector3(0, 55, 8), Vector3(0, 0, 0)], ["near", Vector3(-22, 1.7, 10), Vector3(-6, 2.5, 0)]]
	elif shot == "kit":
		_kit(world)
		views = [["root", Vector3(-10, 1.7, 14), Vector3(0, 2.0, 0)], ["log", Vector3(30, 1.7, 14), Vector3(40, 1.5, 0)],
			["ground", Vector3(78, 1.7, 8), Vector3(86, 0.4, 0)], ["ground2", Vector3(100, 1.0, 10), Vector3(106, 0.5, 0)]]
	for v in views:
		cam.position = v[1]
		cam.look_at(v[2])
		for k in 8:
			await process_frame
		await RenderingServer.frame_post_draw
		var path := ProjectSettings.globalize_path(OUT % ("look_%s_%s" % [shot, v[0]]))
		root.get_texture().get_image().save_jpg(path, 0.88)
		print("shot ", path)
	quit()
