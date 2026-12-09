class_name SwingTrail
extends Node3D
## Ribbon behind a weapon tip in world space. Samples the tip every frame while `_left` > 0, then fades out and frees itself.

const LIFE_S := 0.12
const MAX_SAMPLES := 24

var _weapon: Node3D
var _tip_local := Vector3(0, 0, 0.8)
var _base_local := Vector3.ZERO
var _left := 0.0
var _strong := false
var _samples: Array = []  ## [{a: Vector3, b: Vector3, t: float}]
var _mesh := ImmediateMesh.new()
var _mat: StandardMaterial3D


static func start(weapon: Node3D, duration: float, strong: bool) -> void:
	if weapon == null or not is_instance_valid(weapon) or not weapon.is_inside_tree() or not weapon.is_visible_in_tree():
		return
	var host: Node = weapon
	while host.get_parent() is Node3D:
		host = host.get_parent()
	var st := SwingTrail.new()
	st._weapon = weapon
	st._left = maxf(duration, 0.05)
	st._strong = strong
	st._measure()
	st.top_level = true
	host.add_child(st)


func _ready() -> void:
	var mi := MeshInstance3D.new()
	mi.mesh = _mesh
	_mat = StandardMaterial3D.new()
	_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_mat.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	_mat.cull_mode = BaseMaterial3D.CULL_DISABLED
	_mat.vertex_color_use_as_albedo = true
	mi.material_override = _mat
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	mi.extra_cull_margin = 16.0
	add_child(mi)
	global_transform = Transform3D.IDENTITY


## Tip = mesh point farthest from the weapon origin; the ribbon starts 65% along the way.
func _measure() -> void:
	var best := 0.0
	for n in _weapon.find_children("*", "MeshInstance3D", true, false):
		var mi := n as MeshInstance3D
		if mi.mesh == null:
			continue
		var to_weapon := _weapon.global_transform.affine_inverse() * mi.global_transform
		var box := mi.mesh.get_aabb()
		for i in 8:
			var p := to_weapon * box.get_endpoint(i)
			if p.length() > best:
				best = p.length()
				_tip_local = p
	_base_local = _tip_local * 0.65


func _process(delta: float) -> void:
	for s in _samples:
		s.t += delta
	while not _samples.is_empty() and _samples[0].t >= LIFE_S:
		_samples.pop_front()
	_left -= delta
	if _left > 0.0 and is_instance_valid(_weapon) and _weapon.is_inside_tree():
		var gt := _weapon.global_transform
		_samples.append({"a": gt * _base_local, "b": gt * _tip_local, "t": 0.0})
		if _samples.size() > MAX_SAMPLES:
			_samples.pop_front()
	elif _samples.is_empty():
		queue_free()
		return
	_rebuild()


func _rebuild() -> void:
	_mesh.clear_surfaces()
	if _samples.size() < 2:
		return
	var peak := 0.8 if _strong else 0.35
	var hot := Color(1.0, 0.88, 0.5) if _strong else Color(0.75, 0.85, 1.0)
	_mesh.surface_begin(Mesh.PRIMITIVE_TRIANGLE_STRIP)
	for s in _samples:
		var k := 1.0 - float(s.t) / LIFE_S
		_mesh.surface_set_color(Color(hot.r, hot.g, hot.b, 0.0))
		_mesh.surface_add_vertex(s.a)
		_mesh.surface_set_color(Color(hot.r, hot.g, hot.b, peak * k * k))
		_mesh.surface_add_vertex(s.b)
	_mesh.surface_end()
