class_name WaterfallMaterial
extends RefCounted
## Swaps the water meshes of waterfall props for animated materials: surface material names containing
## "waterfall_water" get waterfall.gdshader, "pool_water" gets water.gdshader (still, WaterMaterial).

const SHADER := preload("res://shaders/waterfall.gdshader")

static var _fall: ShaderMaterial = null
static var _pool: ShaderMaterial = null


static func apply(root: Node) -> int:
	var n := 0
	if root is MeshInstance3D:
		var mi := root as MeshInstance3D
		if mi.mesh != null:
			for s in mi.mesh.get_surface_count():
				var src := mi.get_active_material(s)
				var mat := _replacement(src.resource_name if src != null else "")
				if mat != null:
					mi.set_surface_override_material(s, mat)
					mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
					n += 1
	for c in root.get_children():
		n += apply(c)
	return n


static func _replacement(mat_name: String) -> ShaderMaterial:
	if mat_name.contains("waterfall_water"):
		if _fall == null:
			_fall = make_fall()
		return _fall
	if mat_name.contains("pool_water"):
		if _pool == null:
			_pool = WaterMaterial.make(Vector2.ZERO)
		return _pool
	return null


static func make_fall() -> ShaderMaterial:
	var m := ShaderMaterial.new()
	m.shader = SHADER
	m.set_shader_parameter("streak_tex", _noise(0.035, 1, Vector2i(256, 256)))
	m.set_shader_parameter("foam_tex", _noise(0.05, 2, Vector2i(256, 256)))
	return m


static func _noise(freq: float, rng_seed: int, size: Vector2i) -> NoiseTexture2D:
	var n := FastNoiseLite.new()
	n.frequency = freq
	n.seed = rng_seed
	n.fractal_octaves = 3
	var t := NoiseTexture2D.new()
	t.noise = n
	t.width = size.x
	t.height = size.y
	t.seamless = true
	return t
