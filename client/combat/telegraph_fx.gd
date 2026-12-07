class_name TelegraphFx
extends Telegraph
## Telegraph decal drawn by one shader: outline glow, hatched warning area and a fill front that reaches the rim at resolve.

var _tmat: ShaderMaterial


func setup(sp: Dictionary, color: Color) -> void:
	spec = sp
	_tmat = VfxAssets.shader_material("telegraph")
	_tmat.set_shader_parameter("color", color)
	_tmat.set_shader_parameter("shape", ["circle", "cone", "line"].find(str(sp.shape)))
	_tmat.set_shader_parameter("radius", maxf(float(sp.radius), 0.01))
	_tmat.set_shader_parameter("length_m", maxf(float(sp.length), 0.01))
	_tmat.set_shader_parameter("half_angle", float(sp.angle) / 2.0)
	_tmat.set_shader_parameter("width", float(sp.width))
	var mi := MeshInstance3D.new()
	mi.mesh = Telegraph._mesh(sp)
	mi.material_override = _tmat
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(mi)
	var p: Vector2 = sp.pos
	position = Vector3(p.x, Telegraph.LIFT, p.y)
	rotation.y = float(sp.yaw) if sp.shape != "circle" else 0.0
	update(float(sp.start))


func update(now_tick: float) -> bool:
	if Telegraph.is_expired(spec, now_tick):
		queue_free()
		return false
	_tmat.set_shader_parameter("progress", Telegraph.progress(spec, now_tick))
	return true
