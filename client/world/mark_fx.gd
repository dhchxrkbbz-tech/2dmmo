class_name MarkFx
extends Node3D
## Raid mechanic marker on the ground and above a player: spread/stack ring following the target,
## a label with the countdown, and for fixate a line from the add to its target.

const LIFT := 0.08
const COLORS := {
	"spread": Color(1.0, 0.6, 0.18), "stack": Color(0.3, 0.76, 1.0), "fixate": Color(0.88, 0.25, 0.6),
}

var spec := {}
var target_id := -1
var _ring: MeshInstance3D
var _line: MeshInstance3D
var _label: Label3D


func setup(m: Dictionary, target: int) -> void:
	spec = m
	target_id = target
	var c: Color = COLORS[str(m.kind)]
	if str(m.kind) != "fixate":
		_ring = MeshInstance3D.new()
		var tm := TorusMesh.new()
		tm.inner_radius = maxf(float(m.radius) - 0.12, 0.05)
		tm.outer_radius = float(m.radius)
		_ring.mesh = tm
		_ring.material_override = _mat(Color(c, 0.8))
		_ring.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		_ring.scale.y = 0.05
		add_child(_ring)
	else:
		_line = MeshInstance3D.new()
		var bm := BoxMesh.new()
		bm.size = Vector3(0.12, 0.04, 1.0)
		_line.mesh = bm
		_line.material_override = _mat(Color(c, 0.9))
		_line.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		add_child(_line)
	_label = Label3D.new()
	_label.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	_label.no_depth_test = true
	_label.pixel_size = 0.012
	_label.modulate = c
	_label.outline_size = 8
	add_child(_label)


static func _mat(c: Color) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.albedo_color = c
	return m


func label_text() -> String:
	return _label.text


## Follows `target` (and `src` for fixate); `src_pos` may be null when the add is out of view.
func update(target_pos: Vector3, src_pos: Variant, now_tick: float) -> void:
	position = Vector3(target_pos.x, LIFT, target_pos.z)
	_label.position = Vector3(0, 2.8, 0)
	_label.text = "%s %.1f" % [RaidState.MARK_NAMES[str(spec.kind)], RaidState.mark_left(spec, now_tick)]
	if _line != null:
		_line.visible = src_pos != null
		if src_pos != null:
			var s: Vector3 = src_pos
			var d := Vector3(s.x - target_pos.x, 0, s.z - target_pos.z)
			var len := maxf(d.length(), 0.01)
			_line.scale = Vector3(1, 1, len)
			_line.position = Vector3(d.x / 2.0, 0, d.z / 2.0)
			_line.rotation.y = atan2(d.x, d.z)
