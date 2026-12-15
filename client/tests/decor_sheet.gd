extends SceneTree
## C-079 / C-080 review sheet: the ten island decoration props under the forest dusk light.
## python tests/godot_bg.py -s res://tests/decor_sheet.gd -- [w] [h]   -> docs/art_review/forest/decor_sheet.jpg

const OUT := "res://../docs/art_review/forest/decor_sheet.jpg"
const ROW_A := ["crystal_cluster_a", "crystal_cluster_b", "crystal_cluster_c", "snag_stump_a", "snag_stump_b"]
const ROW_B := ["cattail_clump_a", "cattail_clump_b", "lily_pads_a", "lily_pads_b", "bog_log_a"]
const X_A := [-9.0, -5.0, -0.5, 4.5, 8.5]
const X_B := [-11.0, -7.5, -2.5, 2.5, 11.0]


func _init() -> void:
	_run.call_deferred()


func _env() -> Environment:
	var sky := ProceduralSkyMaterial.new()
	sky.sky_top_color = Color(0.05, 0.06, 0.1)
	sky.sky_horizon_color = Color(0.12, 0.1, 0.18)
	var s := Sky.new()
	s.sky_material = sky
	var e := Environment.new()
	e.background_mode = Environment.BG_SKY
	e.sky = s
	e.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	e.ambient_light_color = Color(0.26, 0.31, 0.42)
	e.ambient_light_energy = 1.25
	e.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	e.glow_enabled = true
	e.glow_intensity = 0.7
	e.glow_bloom = 0.08
	e.ssao_enabled = true
	e.ssao_radius = 1.5
	e.ssao_intensity = 2.0
	return e


func _plane(w: Node3D, pos: Vector3, size: Vector2, mat: Material) -> void:
	var m := MeshInstance3D.new()
	var p := PlaneMesh.new()
	p.size = size
	m.mesh = p
	m.material_override = mat
	m.position = pos
	w.add_child(m)


func _run() -> void:
	var ua := OS.get_cmdline_user_args()
	root.size = Vector2i(int(ua[0]) if ua.size() > 0 else 2000, int(ua[1]) if ua.size() > 1 else 960)
	root.msaa_3d = Viewport.MSAA_2X
	root.anisotropic_filtering_level = Viewport.ANISOTROPY_16X
	RenderingServer.global_shader_parameter_set("wind_dir", Vector2(1, 0.3))
	RenderingServer.global_shader_parameter_set("wind_strength", 0.35)
	RenderingServer.global_shader_parameter_set("fx_quality", 2)
	var w := Node3D.new()
	root.add_child(w)
	var we := WorldEnvironment.new()
	we.environment = _env()
	w.add_child(we)
	var sun := DirectionalLight3D.new()
	sun.light_color = Color(0.55, 0.5, 0.7)
	sun.light_energy = 0.9
	sun.rotation_degrees = Vector3(-55, 35, 0)
	w.add_child(sun)
	var ground := StandardMaterial3D.new()
	ground.albedo_texture = load("res://assets/generated/props/forest_floor_albedo.webp")
	ground.normal_enabled = true
	ground.normal_texture = load("res://assets/generated/props/forest_floor_normal.webp")
	ground.uv1_triplanar = true
	ground.uv1_world_triplanar = true
	ground.uv1_scale = Vector3(0.2, 0.2, 0.2)
	ground.roughness = 0.95
	ground.albedo_color = Color(0.62, 0.68, 0.62)
	_plane(w, Vector3(0, -0.05, 0), Vector2(120, 80), ground)
	var water := StandardMaterial3D.new()
	water.albedo_color = Color(0.04, 0.09, 0.08)
	water.roughness = 0.08
	water.metallic = 0.2
	_plane(w, Vector3(4.5, 0.0, 6.0), Vector2(20.0, 7.0), water)
	for i in ROW_A.size():
		_prop(w, ROW_A[i], Vector3(X_A[i], 0, -3.0), i * 0.9)
	for i in ROW_B.size():
		_prop(w, ROW_B[i], Vector3(X_B[i], 0, 6.0), 0.3 * i)
	var cam := Camera3D.new()
	cam.fov = 38
	cam.far = 300
	w.add_child(cam)
	cam.current = true
	cam.position = Vector3(1.0, 11, 21)
	cam.look_at(Vector3(1.0, 0.5, 1.2))
	for k in 12:
		await process_frame
	await RenderingServer.frame_post_draw
	var path := ProjectSettings.globalize_path(OUT)
	root.get_texture().get_image().save_jpg(path, 0.9)
	print("sheet ", path)
	quit()


func _prop(w: Node3D, id: String, pos: Vector3, yaw: float) -> void:
	var n := ForestKit.load_glb("prop_%s.glb" % id)
	n.position = pos
	n.rotation.y = yaw
	w.add_child(n)
	if id.begins_with("crystal_"):
		var spec: Array = ForestLights.SOURCES[id]
		var o := OmniLight3D.new()
		o.position = pos + Vector3(0, spec[0], 0)
		o.light_color = spec[3]
		o.light_energy = spec[1]
		o.omni_range = spec[2]
		o.omni_attenuation = 1.3
		w.add_child(o)
