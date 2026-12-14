class_name SlashFx
extends MeshInstance3D
## Melee hit effect: a bright warm crescent that grows across the target, alternating between two diagonals.

const RADIUS := 0.85
const SPAN_DEG := 130.0
const THICK := 0.2
const STEPS := 14
const LIFE := 0.24
const CHEST := 1.1

static var _mesh: ArrayMesh
static var _mat: StandardMaterial3D
static var _flip := 1.0


## Slash at `to` (feet of the target) coming from `from` (feet of the attacker).
static func play(parent: Node3D, from: Vector3, to: Vector3) -> void:
	var dir := to - from
	dir.y = 0.0
	dir = dir.normalized() if dir.length() > 0.01 else Vector3.FORWARD
	var fx := SlashFx.new()
	fx.mesh = _arc()
	fx.material_override = _material()
	fx.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_flip = -_flip
	fx.position = to + Vector3(0, CHEST, 0) - dir * 0.35
	fx.basis = Basis.looking_at(dir, Vector3.UP) * Basis(Vector3.BACK, deg_to_rad(28.0) * _flip)
	fx.scale = Vector3(0.7, 0.7, 1.0)
	parent.add_child(fx)
	var t := fx.create_tween().set_parallel(true)
	t.tween_property(fx, "scale", Vector3(1.15, 1.15, 1.0), LIFE).set_ease(Tween.EASE_OUT)
	t.tween_property(fx.material_override, "albedo_color:a", 0.0, LIFE).from(1.0).set_delay(LIFE * 0.35)
	t.chain().tween_callback(fx.queue_free)


static func _material() -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.cull_mode = BaseMaterial3D.CULL_DISABLED
	m.vertex_color_use_as_albedo = true
	m.albedo_color = Color(1, 1, 1, 1)
	return m


## Crescent in the XY plane, tapering to points at both ends, bright at the head and fading to the tail.
static func _arc() -> ArrayMesh:
	if _mesh != null:
		return _mesh
	var verts := PackedVector3Array()
	var cols := PackedColorArray()
	var idx := PackedInt32Array()
	var a0 := deg_to_rad(90.0 - SPAN_DEG * 0.5)
	var a1 := deg_to_rad(90.0 + SPAN_DEG * 0.5)
	for i in STEPS + 1:
		var u := float(i) / STEPS
		var a := lerpf(a1, a0, u)
		var w := sin(PI * u) * THICK
		verts.append(Vector3(cos(a), sin(a), 0.0) * RADIUS)
		verts.append(Vector3(cos(a), sin(a), 0.0) * (RADIUS - w))
		var head := Color(0.95, 0.85, 0.5, clampf(0.1 + u * 1.0, 0.0, 0.95))
		cols.append(head)
		cols.append(Color(0.9, 0.42, 0.12, head.a * 0.7))
		if i > 0:
			var k := (i - 1) * 2
			idx.append_array(PackedInt32Array([k, k + 1, k + 2, k + 1, k + 3, k + 2]))
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = verts
	arrays[Mesh.ARRAY_COLOR] = cols
	arrays[Mesh.ARRAY_INDEX] = idx
	_mesh = ArrayMesh.new()
	_mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	return _mesh
