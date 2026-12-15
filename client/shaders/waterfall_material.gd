class_name WaterfallMaterial
extends RefCounted
## Swaps the water meshes of waterfall props for animated materials: surface material names containing
## "waterfall_water" get waterfall.gdshader, "pool_water" gets water.gdshader (still, WaterMaterial).

const SHADER := preload("res://shaders/waterfall.gdshader")

static var _fall: ShaderMaterial = null
static var _pool: ShaderMaterial = null
static var _fall_dusk: ShaderMaterial = null
static var _pool_dusk: ShaderMaterial = null


## Spray: a soft mist plume and a few splash droplets at the foot of the fall sheet (part of `apply` on a prop root).
const SPRAY_AMOUNT := 36
const SPLASH_AMOUNT := 18


static func apply(root: Node, top: bool = true) -> int:
	var n := 0
	if top and root is Node3D:
		_add_spray(root as Node3D)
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
		n += apply(c, false)
	return n


## Foot of the waterfall sheet in `root` space (centre, lowest point), or null without a fall surface.
static func foot_of(root: Node3D) -> Variant:
	var stack: Array = [root]
	while not stack.is_empty():
		var n: Node = stack.pop_back()
		if n is MeshInstance3D and (n as MeshInstance3D).mesh != null:
			var mi := n as MeshInstance3D
			for s in mi.mesh.get_surface_count():
				var m := mi.get_active_material(s)
				if m != null and m.resource_name.contains("waterfall_water"):
					var box := mi.mesh.get_aabb()
					var rel := Transform3D()
					var cur: Node = mi
					while cur != null and cur != root:
						rel = (cur as Node3D).transform * rel
						cur = cur.get_parent()
					var c := rel * (box.position + box.size * Vector3(0.5, 0.0, 0.5))
					return c
		stack.append_array(n.get_children())
	return null


static func _add_spray(root: Node3D) -> void:
	var foot: Variant = foot_of(root)
	if foot == null:
		return
	var mist := VfxAssets.emitter({"amount": SPRAY_AMOUNT, "life": 1.8, "size": 1.7, "speed": 1.1, "spread": 75.0, "dir": Vector3.UP,
		"gravity": Vector3(0, 0.25, 0), "sphere": 1.3, "color": Color(0.92, 0.96, 1.0, 0.2), "end_color": Color(0.9, 0.95, 1.0, 0.0),
		"additive": false, "shrink": 1.6, "damping": 0.8})
	var splash := VfxAssets.emitter({"amount": SPLASH_AMOUNT, "life": 0.7, "size": 0.16, "speed": 3.2, "spread": 55.0, "dir": Vector3.UP,
		"gravity": Vector3(0, -9.0, 0), "sphere": 0.9, "color": Color(1, 1, 1, 0.8), "end_color": Color(0.9, 0.95, 1.0, 0.0), "additive": false})
	mist.name = "Spray"
	splash.name = "Splash"
	for g: GPUParticles3D in [mist, splash]:
		g.position = foot + Vector3(0, 0.2, 0)
		g.emitting = true
		g.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		g.visibility_aabb = AABB(Vector3(-6, -2, -6), Vector3(12, 10, 12))
		root.add_child(g)


static func _replacement(mat_name: String) -> ShaderMaterial:
	if mat_name.contains("waterfall_water"):
		if WaterMaterial.dusk:
			if _fall_dusk == null:
				_fall_dusk = make_fall()
				_fall_dusk.set_shader_parameter("water_color", Color(0.1, 0.22, 0.3))
				_fall_dusk.set_shader_parameter("foam_color", Color(0.5, 0.58, 0.68))
			return _fall_dusk
		if _fall == null:
			_fall = make_fall()
		return _fall
	if mat_name.contains("pool_water"):
		if WaterMaterial.dusk:
			if _pool_dusk == null:
				_pool_dusk = WaterMaterial.make(Vector2.ZERO)
			return _pool_dusk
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
