class_name WaterMaterial
extends RefCounted
## water.gdshader factory with generated seamless normal / foam noise textures.

const SHADER := preload("res://shaders/water.gdshader")

## Darker, bluer water for the permanent forest dusk (set by TerrainWorld for forest maps before any surface is built).
static var dusk := false


static func make(flow_dir: Vector2 = Vector2(1, 0)) -> ShaderMaterial:
	var m := ShaderMaterial.new()
	m.shader = SHADER
	m.set_shader_parameter("flow_dir", flow_dir)
	m.set_shader_parameter("normal_a", _noise(0.02, 1, true))
	m.set_shader_parameter("normal_b", _noise(0.035, 2, true))
	m.set_shader_parameter("foam_tex", _noise(0.05, 3, false))
	if dusk:
		m.set_shader_parameter("shallow_color", Color(0.05, 0.17, 0.2))
		m.set_shader_parameter("deep_color", Color(0.008, 0.035, 0.08))
		m.set_shader_parameter("foam_color", Color(0.4, 0.46, 0.55))
		m.set_shader_parameter("specular", 0.2)
		m.set_shader_parameter("fresnel_max", 0.3)
		m.set_shader_parameter("roughness", 0.18)
	return m


## Open sea: slow depth tint over several metres, wider shore foam, longer swell.
static func make_sea() -> ShaderMaterial:
	var m := make(Vector2.ZERO)
	m.set_shader_parameter("shallow_color", Color(0.14, 0.52, 0.52))
	m.set_shader_parameter("deep_color", Color(0.015, 0.1, 0.24))
	m.set_shader_parameter("depth_scale", 0.4)
	m.set_shader_parameter("clarity", 0.8)
	m.set_shader_parameter("foam_depth", 0.55)
	m.set_shader_parameter("foam_scale", 0.22)
	m.set_shader_parameter("normal_scale", 0.14)
	m.set_shader_parameter("normal_strength", 1.0)
	m.set_shader_parameter("swell_amp", 0.12)
	m.set_shader_parameter("swell_len", 18.0)
	m.set_shader_parameter("foam_crest", 0.55)
	return m


static func _noise(freq: float, rng_seed: int, as_normal: bool) -> NoiseTexture2D:
	var n := FastNoiseLite.new()
	n.frequency = freq
	n.seed = rng_seed
	n.fractal_octaves = 3
	var t := NoiseTexture2D.new()
	t.noise = n
	t.width = 256
	t.height = 256
	t.seamless = true
	t.as_normal_map = as_normal
	t.bump_strength = 6.0
	return t
