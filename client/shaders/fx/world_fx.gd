class_name WorldFx
extends Node3D
## Pooled interaction effects: footprint decals, dust puffs, water splash, falling leaves.
## API (world positions): footprint(pos, yaw, left), step(pos, yaw, surface), dust(pos, tint), splash(pos), leaves(pos).
## Hooks for V-009: EntityView footsteps -> step() every ~0.45 s while moving (surface "water" -> splash), dodge/land -> dust(),
## bush contact -> leaves() + FoliageMaterial.shake(bush).

const DECALS := 24
const POOL := 6
const PRINT_LIFE := 14.0

var _decals: Array[Decal] = []
var _ages: Array[float] = []
var _next_decal := 0
var _pools := {}
var _next := {}
var _left := true


func _ready() -> void:
	var tex := _footprint_texture()
	for i in DECALS:
		var d := Decal.new()
		d.size = Vector3(0.35, 1.0, 0.6)
		d.texture_albedo = tex
		d.visible = false
		add_child(d)
		_decals.append(d)
		_ages.append(-1.0)
	_pools["dust"] = _make_pool(_soft_material(0.45), 14, 0.7, 0.6, 0.5)
	_pools["splash"] = _make_pool(_soft_material(0.7), 18, 0.6, 2.4, 0.35)
	_pools["leaves"] = _make_pool(_leaf_material(), 10, 3.0, 0.3, 0.3)
	for k in _pools:
		_next[k] = 0


func _process(delta: float) -> void:
	for i in DECALS:
		if _ages[i] >= 0.0:
			_ages[i] += delta
			var a := 1.0 - _ages[i] / PRINT_LIFE
			if a <= 0.0:
				_ages[i] = -1.0
				_decals[i].visible = false
			else:
				_decals[i].modulate.a = minf(a * 2.0, 1.0) * 0.8


func footprint(pos: Vector3, yaw: float, left: bool = true) -> void:
	var d := _decals[_next_decal]
	_ages[_next_decal] = 0.0
	_next_decal = (_next_decal + 1) % DECALS
	var side := 0.1 if left else -0.1
	d.global_position = pos + Vector3(cos(yaw), 0.0, -sin(yaw)) * side
	d.global_rotation = Vector3(0.0, yaw, 0.0)
	d.modulate.a = 0.8
	d.visible = true


func step(pos: Vector3, yaw: float, surface: String = "dirt") -> void:
	_left = not _left
	match surface:
		"water":
			splash(pos)
		"sand", "dirt":
			footprint(pos, yaw, _left)
			dust(pos)
		"snow":
			footprint(pos, yaw, _left)
			dust(pos, Color(0.95, 0.97, 1.0))


func dust(pos: Vector3, tint: Color = Color(0.55, 0.47, 0.36)) -> void:
	_emit("dust", pos, tint)


func splash(pos: Vector3) -> void:
	_emit("splash", pos, Color(0.85, 0.93, 1.0))


func leaves(pos: Vector3) -> void:
	_emit("leaves", pos, Color(0.4, 0.55, 0.18))


func _emit(kind: String, pos: Vector3, tint: Color) -> void:
	var arr: Array = _pools[kind]
	var p: GPUParticles3D = arr[_next[kind]]
	_next[kind] = (_next[kind] + 1) % arr.size()
	p.global_position = pos
	(p.process_material as ParticleProcessMaterial).color = tint
	p.restart()


func _make_pool(mat: StandardMaterial3D, amount: int, life: float, speed: float, size: float) -> Array:
	var out := []
	var curve := CurveTexture.new()
	var c := Curve.new()
	c.add_point(Vector2(0, 0.4))
	c.add_point(Vector2(0.3, 1.0))
	c.add_point(Vector2(1, 0.0))
	curve.curve = c
	for i in POOL:
		var p := GPUParticles3D.new()
		var pm := ParticleProcessMaterial.new()
		pm.direction = Vector3.UP
		pm.spread = 55.0
		pm.initial_velocity_min = speed * 0.5
		pm.initial_velocity_max = speed
		pm.gravity = Vector3(0, -2.5 if life < 2.0 else -0.6, 0)
		pm.angular_velocity_min = -90.0
		pm.angular_velocity_max = 90.0
		pm.scale_curve = curve
		pm.turbulence_enabled = life > 2.0
		p.process_material = pm
		var q := QuadMesh.new()
		q.size = Vector2(size, size)
		q.material = mat
		p.draw_pass_1 = q
		p.amount = amount
		p.lifetime = life
		p.one_shot = true
		p.explosiveness = 0.9
		p.emitting = false
		p.local_coords = false
		add_child(p)
		out.append(p)
	return out


func _soft_material(alpha: float) -> StandardMaterial3D:
	var g := Gradient.new()
	g.set_color(0, Color(1, 1, 1, 1))
	g.set_color(1, Color(1, 1, 1, 0))
	var t := GradientTexture2D.new()
	t.gradient = g
	t.fill = GradientTexture2D.FILL_RADIAL
	t.fill_from = Vector2(0.5, 0.5)
	t.fill_to = Vector2(1.0, 0.5)
	t.width = 64
	t.height = 64
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.billboard_mode = BaseMaterial3D.BILLBOARD_PARTICLES
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.vertex_color_use_as_albedo = true
	m.albedo_texture = t
	m.albedo_color = Color(1, 1, 1, alpha)
	return m


func _leaf_material() -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.billboard_mode = BaseMaterial3D.BILLBOARD_PARTICLES
	m.vertex_color_use_as_albedo = true
	m.cull_mode = BaseMaterial3D.CULL_DISABLED
	return m


func _footprint_texture() -> ImageTexture:
	var img := Image.create(32, 64, false, Image.FORMAT_RGBA8)
	for y in 64:
		for x in 32:
			var heel := Vector2((x - 16) / 8.0, (y - 48) / 11.0).length()
			var ball := Vector2((x - 16) / 11.0, (y - 22) / 17.0).length()
			var a := 0.0 if minf(heel, ball) > 1.0 else 0.55
			img.set_pixel(x, y, Color(0.12, 0.09, 0.07, a))
	return ImageTexture.create_from_image(img)
