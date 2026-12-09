class_name AimPreview
extends Node3D
## Subtle ground preview of the own attack (S-052): a melee arc (`range` + `angle_deg`) along the aim, or the circle of a
## ground ability at the aimed point clamped to its range. One flat mesh, rebuilt only when the shape changes.

const LIFT := 0.09
const STEPS := 28
const COLOR := Color(1.0, 0.95, 0.75, 0.16)
const COLOR_CIRCLE := Color(0.7, 0.9, 1.0, 0.2)

var _mi := MeshInstance3D.new()
var _mat := StandardMaterial3D.new()
var _key := ""


func _init() -> void:
	_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_mat.cull_mode = BaseMaterial3D.CULL_DISABLED
	_mi.material_override = _mat
	_mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(_mi)
	visible = false


## Point of a ground circle: the aimed point, pulled back to `range_m` from the caster (xz).
static func clamp_point(from: Vector2, aim: Vector2, range_m: float) -> Vector2:
	var d := aim - from
	return aim if d.length() <= range_m or d.length() < 0.0001 else from + d.normalized() * range_m


## Fan of `angle` radians (full circle at TAU) and radius `r`, centred on local +z, as triangles on the xz plane.
static func fan(r: float, angle: float) -> ArrayMesh:
	var verts := PackedVector3Array()
	var idx := PackedInt32Array()
	verts.append(Vector3.ZERO)
	var full := angle >= TAU - 0.001
	var n := STEPS
	for i in n + 1:
		var a := -angle * 0.5 + angle * float(i) / float(n)
		verts.append(Vector3(sin(a) * r, 0.0, cos(a) * r))
	for i in n:
		idx.append_array([0, i + 1, i + 2])
	if full:
		idx[idx.size() - 1] = 1
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = verts
	arrays[Mesh.ARRAY_INDEX] = idx
	var m := ArrayMesh.new()
	m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	return m


## Shows an arc at `at` facing `yaw`.
func show_arc(at: Vector3, yaw: float, range_m: float, angle_deg: float) -> void:
	_show("arc_%.2f_%.0f" % [range_m, angle_deg], range_m, deg_to_rad(angle_deg), COLOR)
	position = at + Vector3(0, LIFT, 0)
	rotation.y = yaw


## Shows a circle of `radius` centred on `at`.
func show_circle(at: Vector3, radius: float) -> void:
	_show("circle_%.2f" % radius, radius, TAU, COLOR_CIRCLE)
	position = at + Vector3(0, LIFT, 0)
	rotation.y = 0.0


func hide_preview() -> void:
	visible = false


func _show(key: String, r: float, angle: float, color: Color) -> void:
	if key != _key:
		_key = key
		_mi.mesh = fan(r, angle)
	_mat.albedo_color = color
	visible = true
