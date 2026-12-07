class_name VfxAssets
extends RefCounted
## Shared textures, materials, scenes and the particle emitter cap for combat effects.

const ARROW_PATH := "res://assets/generated/projectiles/projectile_arrow.glb"
const MAX_EMITTERS := 40

static var active_emitters := 0
static var _soft: GradientTexture2D
static var _mats := {}
static var _arrow: PackedScene
static var _arrow_tried := false
static var _shaders := {}


static func arrow_scene() -> PackedScene:
	if not _arrow_tried:
		_arrow_tried = true
		if ResourceLoader.exists(ARROW_PATH):
			_arrow = load(ARROW_PATH) as PackedScene
	return _arrow


## Arrow model (tip toward local -Z, origin at the nock) or null if the asset is missing.
static func arrow_instance() -> Node3D:
	var s := arrow_scene()
	return s.instantiate() as Node3D if s != null else null


static func shader(name: String) -> Shader:
	if not _shaders.has(name):
		_shaders[name] = load("res://shaders/vfx_%s.gdshader" % name)
	return _shaders[name]


static func soft_texture() -> GradientTexture2D:
	if _soft == null:
		var g := Gradient.new()
		g.set_color(0, Color(1, 1, 1, 1))
		g.set_color(1, Color(1, 1, 1, 0))
		_soft = GradientTexture2D.new()
		_soft.gradient = g
		_soft.fill = GradientTexture2D.FILL_RADIAL
		_soft.fill_from = Vector2(0.5, 0.5)
		_soft.fill_to = Vector2(1.0, 0.5)
		_soft.width = 64
		_soft.height = 64
	return _soft


## Billboard particle material; `additive` glows, otherwise normal blend (dark magic, dust).
static func particle_material(additive: bool) -> StandardMaterial3D:
	var key := "p_add" if additive else "p_mix"
	if not _mats.has(key):
		var m := StandardMaterial3D.new()
		m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		m.blend_mode = BaseMaterial3D.BLEND_MODE_ADD if additive else BaseMaterial3D.BLEND_MODE_MIX
		m.billboard_mode = BaseMaterial3D.BILLBOARD_PARTICLES
		m.particles_anim_h_frames = 1
		m.vertex_color_use_as_albedo = true
		m.albedo_texture = soft_texture()
		m.disable_receive_shadows = true
		_mats[key] = m
	return _mats[key]


static func shader_material(shader_name: String) -> ShaderMaterial:
	var m := ShaderMaterial.new()
	m.shader = shader(shader_name)
	return m


## Emitter budget: returns false when too many effects are alive; effects then skip their particles.
static func try_acquire(node: Node) -> bool:
	if active_emitters >= MAX_EMITTERS:
		return false
	active_emitters += 1
	node.tree_exited.connect(func() -> void: active_emitters = maxi(active_emitters - 1, 0), CONNECT_ONE_SHOT)
	return true


static func fade_ramp(color: Color, end_color: Color = Color(0, 0, 0, 0)) -> GradientTexture1D:
	var g := Gradient.new()
	g.set_color(0, color)
	g.set_color(1, Color(end_color.r, end_color.g, end_color.b, 0.0))
	var t := GradientTexture1D.new()
	t.gradient = g
	return t


## Configured, not yet parented GPUParticles3D. `p`: amount, life, size, speed, gravity (Vector3), spread (deg),
## dir (Vector3), additive, one_shot, world_space, color, end_color, damping.
static func emitter(p: Dictionary) -> GPUParticles3D:
	var g := GPUParticles3D.new()
	var pm := ParticleProcessMaterial.new()
	pm.direction = p.get("dir", Vector3.UP)
	pm.spread = float(p.get("spread", 30.0))
	var sp := float(p.get("speed", 1.0))
	pm.initial_velocity_min = sp * 0.5
	pm.initial_velocity_max = sp
	pm.gravity = p.get("gravity", Vector3.ZERO)
	pm.damping_min = float(p.get("damping", 0.0))
	pm.damping_max = float(p.get("damping", 0.0))
	var sz := float(p.get("size", 0.2))
	pm.scale_min = sz * 0.6
	pm.scale_max = sz
	pm.color_ramp = fade_ramp(p.get("color", Color.WHITE), p.get("end_color", Color(0, 0, 0, 0)))
	var curve := Curve.new()
	curve.add_point(Vector2(0, 0.4))
	curve.add_point(Vector2(0.25, 1.0))
	curve.add_point(Vector2(1, float(p.get("shrink", 0.2))))
	var ct := CurveTexture.new()
	ct.curve = curve
	pm.scale_curve = ct
	if p.has("ring_radius"):
		pm.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_RING
		pm.emission_ring_axis = Vector3.UP
		pm.emission_ring_radius = float(p.ring_radius)
		pm.emission_ring_inner_radius = float(p.get("ring_inner", 0.0))
		pm.emission_ring_height = 0.1
	elif p.has("sphere"):
		pm.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_SPHERE
		pm.emission_sphere_radius = float(p.sphere)
	g.process_material = pm
	var q := QuadMesh.new()
	q.size = Vector2.ONE
	q.material = particle_material(bool(p.get("additive", true)))
	g.draw_pass_1 = q
	g.amount = int(p.get("amount", 16))
	g.lifetime = float(p.get("life", 0.5))
	g.one_shot = bool(p.get("one_shot", false))
	g.explosiveness = 1.0 if g.one_shot else 0.0
	g.local_coords = not bool(p.get("world_space", false))
	g.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	g.visibility_aabb = AABB(Vector3(-8, -4, -8), Vector3(16, 12, 16))
	return g


## One-shot burst at `at` (parent-local) that frees itself.
static func burst(parent: Node, at: Vector3, p: Dictionary) -> void:
	var g := emitter(p.merged({"one_shot": true, "world_space": true}))
	if not try_acquire(g):
		g.free()
		return
	g.position = at
	parent.add_child(g)
	g.emitting = true
	var t := g.create_tween()
	t.tween_interval(g.lifetime + 0.4)
	t.tween_callback(g.queue_free)
