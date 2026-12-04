class_name WaterMaterial
extends RefCounted
## water.gdshader factory with generated seamless normal / foam noise textures.

const SHADER := preload("res://shaders/water.gdshader")


static func make(flow_dir: Vector2 = Vector2(1, 0)) -> ShaderMaterial:
	var m := ShaderMaterial.new()
	m.shader = SHADER
	m.set_shader_parameter("flow_dir", flow_dir)
	m.set_shader_parameter("normal_a", _noise(0.02, 1, true))
	m.set_shader_parameter("normal_b", _noise(0.035, 2, true))
	m.set_shader_parameter("foam_tex", _noise(0.05, 3, false))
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
