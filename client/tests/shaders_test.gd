extends SceneTree
## Shader + helper test. godot --headless --path client -s res://tests/shaders_test.gd
## The dummy renderer still parses/type-checks shaders: errors print "SHADER ERROR" + "Shader compilation failed" and the
## uniform list comes back empty (checked here). GPU-side GLSL compile is only covered by the windowed visual checks.

const GrassMaterial := preload("res://shaders/grass_material.gd")
const FoliageMaterial := preload("res://shaders/foliage_material.gd")
const WaterMaterial := preload("res://shaders/water_material.gd")
const Wind := preload("res://shaders/wind.gd")
const TerrainLayersScript := preload("res://shaders/terrain_layers.gd")
const WorldFx := preload("res://shaders/fx/world_fx.gd")
const SHADERS := ["grass", "foliage_wind", "terrain", "water", "waterfall"]

var _fails := 0


func _init() -> void:
	_run.call_deferred()


func _check(ok: bool, what: String) -> void:
	print(("PASS " if ok else "FAIL ") + what)
	if not ok:
		_fails += 1


func _run() -> void:
	var wf: PackedScene = load("res://assets/generated/props/prop_waterfall.glb")
	var wf_root := wf.instantiate() as Node3D
	var foot: Variant = WaterfallMaterial.foot_of(wf_root)
	var wf_n := WaterfallMaterial.apply(wf_root)
	var sprays := 0
	for c in wf_root.get_children():
		if c is GPUParticles3D:
			sprays += 1
	_check(wf_n >= 1 and sprays == 2 and foot != null, "waterfall prop gets animated surfaces and two spray emitters")
	wf_root.free()
	var tuft := GrassMaterial.tuft_mesh(5, 2, 0.03, 0.2, 0.4, 0.2, 1)
	var tv: PackedVector3Array = tuft.surface_get_arrays(0)[Mesh.ARRAY_VERTEX]
	var ti: PackedInt32Array = tuft.surface_get_arrays(0)[Mesh.ARRAY_INDEX]
	_check(tv.size() == 5 * 5 and ti.size() == 5 * 9, "grass tuft: 5 blades x (2 rows + tip), 3 triangles each")
	var sky_sh: Shader = load("res://shaders/sky.gdshader")
	_check(sky_sh != null and sky_sh.get_mode() == Shader.MODE_SKY and sky_sh.get_shader_uniform_list().size() >= 8, "sky shader loads as a sky shader with its uniforms")
	for n in SHADERS:
		var sh: Shader = load("res://shaders/%s.gdshader" % n)
		_check(sh != null and sh.get_mode() == Shader.MODE_SPATIAL, n + " loads as spatial")
		var uniforms := sh.get_shader_uniform_list()
		_check(uniforms.size() > 3, n + " exposes uniforms (%d)" % uniforms.size())
		var mat := ShaderMaterial.new()
		mat.shader = sh
		var mi := MeshInstance3D.new()
		mi.mesh = BoxMesh.new()
		mi.material_override = mat
		root.add_child(mi)
	await process_frame

	var gm := GrassMaterial.make()
	GrassMaterial.set_interactors(gm, [Vector3(1, 0, 2), Vector3(3, 0, 4)], 1.5)
	var arr: PackedVector4Array = gm.get_shader_parameter("interactors")
	_check(arr.size() == 8 and arr[0] == Vector4(1, 0, 2, 1.5) and arr[2].w == 0.0, "grass interactors packed")

	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	GrassMaterial.scatter(mm, PackedVector3Array([Vector3.ZERO, Vector3(1, 0, 1)]), 5)
	_check(mm.instance_count == 2 and mm.use_custom_data, "grass scatter")
	var img := Image.create(4, 4, false, Image.FORMAT_L8)
	img.fill(Color(1, 1, 1))
	var pos := GrassMaterial.positions_from_density(img, Vector2(4, 4), func(_x, _z): return 2.0, 1.0, 1)
	_check(pos.size() > 8 and pos[0].y == 2.0, "grass density positions")

	var holder := Node3D.new()
	var fm := MeshInstance3D.new()
	var box := BoxMesh.new()
	var src := StandardMaterial3D.new()
	src.albedo_texture = GradientTexture2D.new()
	src.ao_texture = GradientTexture2D.new()
	box.material = src
	fm.mesh = box
	holder.add_child(fm)
	root.add_child(holder)
	_check(FoliageMaterial.apply(holder) == 1, "foliage apply count")
	var applied := fm.get_surface_override_material(0) as ShaderMaterial
	_check(applied != null and applied.get_shader_parameter("use_orm_tex") == true and applied.get_shader_parameter("albedo_tex") == src.albedo_texture, "foliage keeps textures")
	FoliageMaterial.apply(holder)
	_check(fm.get_surface_override_material(0) == applied, "foliage material cached")
	FoliageMaterial.shake(holder, 1.0, 0.1)

	var wm := WaterMaterial.make(Vector2(0, 1))
	_check(wm.get_shader_parameter("normal_a") is NoiseTexture2D and wm.get_shader_parameter("flow_dir") == Vector2(0, 1), "water material")

	var tm := ShaderMaterial.new()
	tm.shader = load("res://shaders/terrain.gdshader")
	TerrainLayersScript.apply(tm)
	for u in ["layer_albedo", "layer_normal", "layer_orm"]:
		var ta := tm.get_shader_parameter(u) as TextureLayered
		_check(ta != null and ta.get_layers() == 6 and ta.get_width() == TerrainLayersScript.SIZE and ta.get_height() == TerrainLayersScript.SIZE and ta.has_mipmaps(), u + " 6 layers 2048 mipmapped")
	_check(tm.get_shader_parameter("macro_tex") is Texture2D, "terrain macro_tex set")
	var fmt := (tm.get_shader_parameter("layer_albedo") as TextureLayered).get_format()
	_check(fmt == Image.FORMAT_RGB8 or fmt == Image.FORMAT_RGBA8 or fmt == Image.FORMAT_DXT1 or fmt == Image.FORMAT_DXT5 or fmt == Image.FORMAT_BPTC_RGBA, "layer format %d" % fmt)
	for u in ["height_weight", "anti_noise_scale", "detail_scale", "detail_strength", "detail_fade_start", "detail_fade_end", "blend_sharpness"]:
		_check(tm.shader.get_shader_uniform_list().any(func(d): return d.name == u), "terrain uniform " + u)

	Wind.set_wind(Vector2(1, 0), 0.5)
	Wind.set_quality(2)

	var fx := WorldFx.new()
	root.add_child(fx)
	fx.step(Vector3(0, 0, 0), 0.5, "dirt")
	fx.step(Vector3(1, 0, 0), 0.5, "water")
	fx.leaves(Vector3.ZERO)
	fx._process(0.1)
	_check(fx.get_child_count() == WorldFx.DECALS + 3 * WorldFx.POOL, "fx pools built")
	_check(fx._decals[0].visible, "footprint decal shown")

	print("shaders_test: %d failure(s)" % _fails)
	quit(1 if _fails > 0 else 0)
