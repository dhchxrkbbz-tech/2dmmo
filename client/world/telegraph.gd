class_name Telegraph
extends Node3D
## Ground decal for a mob `telegraph` event: a faint outline of the hit area and a fill that grows
## until `resolve_tick`. Forward is local +Z; the node is rotated by the event yaw.

const ARC_STEPS := 24
const LIFT := 0.06
const AFTER_TICKS := 3.0
const COLOR_HOSTILE := Color(1.0, 0.25, 0.15)
const COLOR_FRIENDLY := Color(0.3, 0.6, 1.0)
const COLOR_NEUTRAL := Color(1.0, 0.7, 0.2)

var spec := {}
var _fill: MeshInstance3D
var _base_mat: StandardMaterial3D
var _fill_mat: StandardMaterial3D


## `ev`: telegraph event; `start_tick`: server tick it was received. Returns {} for an unknown shape.
static func parse(ev: Dictionary, start_tick: float) -> Dictionary:
	var shape := str(ev.get("shape", ""))
	if not shape in ["circle", "cone", "line"]:
		return {}
	var pos: Array = ev.get("pos", [0, 0])
	var out := {
		"shape": shape, "src": int(ev.get("src", -1)), "pos": Vector2(float(pos[0]), float(pos[1])),
		"yaw": float(ev.get("yaw", 0.0)), "start": start_tick, "resolve": float(ev.get("resolve_tick", start_tick)),
		"radius": float(ev.get("radius", 0.0)), "length": float(ev.get("length", 0.0)),
		"angle": deg_to_rad(float(ev.get("angle", 0.0))), "width": float(ev.get("width", 0.0)),
	}
	return out


## Fill progress 0..1 at `now_tick`.
static func progress(sp: Dictionary, now_tick: float) -> float:
	var span: float = float(sp.resolve) - float(sp.start)
	if span <= 0.0:
		return 1.0
	return clampf((now_tick - float(sp.start)) / span, 0.0, 1.0)


## Scale of the fill mesh (same geometry as the outline) for progress `f`.
static func fill_scale(sp: Dictionary, f: float) -> Vector3:
	return Vector3(1, 1, f) if sp.shape == "line" else Vector3(f, 1, f)


static func is_expired(sp: Dictionary, now_tick: float) -> bool:
	return now_tick >= float(sp.resolve) + AFTER_TICKS


## Arena teams are 0 and 1; -1 means "no team" (mobs, open world) and is always hostile.
static func color_for(src_team: int, my_team: int) -> Color:
	if src_team < 0 or my_team < 0:
		return COLOR_HOSTILE
	return COLOR_FRIENDLY if src_team == my_team else COLOR_HOSTILE


## Ground-plane outline points (x, z) in the decal's local space; circle/cone are fans around the origin.
static func outline(sp: Dictionary) -> PackedVector2Array:
	var pts := PackedVector2Array()
	match str(sp.shape):
		"circle":
			for i in ARC_STEPS:
				var a := TAU * float(i) / ARC_STEPS
				pts.append(Vector2(sin(a), cos(a)) * float(sp.radius))
		"cone":
			pts.append(Vector2.ZERO)
			var half: float = float(sp.angle) / 2.0
			for i in ARC_STEPS + 1:
				var a := -half + float(sp.angle) * float(i) / ARC_STEPS
				pts.append(Vector2(sin(a), cos(a)) * float(sp.length))
		"line":
			var w: float = float(sp.width) / 2.0
			pts = PackedVector2Array([Vector2(-w, 0), Vector2(w, 0), Vector2(w, float(sp.length)), Vector2(-w, float(sp.length))])
	return pts


static func _mesh(sp: Dictionary) -> ArrayMesh:
	var pts := outline(sp)
	var verts := PackedVector3Array()
	var idx := PackedInt32Array()
	if sp.shape == "line":
		for p in pts:
			verts.append(Vector3(p.x, 0, p.y))
		idx = PackedInt32Array([0, 2, 1, 0, 3, 2])
	else:
		var ring := pts if sp.shape == "circle" else pts.slice(1)
		verts.append(Vector3.ZERO)
		for p in ring:
			verts.append(Vector3(p.x, 0, p.y))
		for i in ring.size() - 1:
			idx.append_array([0, i + 1, i + 2])
		if sp.shape == "circle":
			idx.append_array([0, ring.size(), 1])
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = verts
	arrays[Mesh.ARRAY_INDEX] = idx
	var m := ArrayMesh.new()
	m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	return m


static func _mat(c: Color) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.cull_mode = BaseMaterial3D.CULL_DISABLED
	m.albedo_color = c
	return m


func setup(sp: Dictionary, color: Color) -> void:
	spec = sp
	var mesh := _mesh(sp)
	_base_mat = _mat(Color(color, 0.25))
	_fill_mat = _mat(Color(color, 0.5))
	var base := MeshInstance3D.new()
	base.mesh = mesh
	base.material_override = _base_mat
	base.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(base)
	_fill = MeshInstance3D.new()
	_fill.mesh = mesh
	_fill.material_override = _fill_mat
	_fill.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_fill.position.y = 0.01
	add_child(_fill)
	var p: Vector2 = sp.pos
	position = Vector3(p.x, LIFT, p.y)
	rotation.y = float(sp.yaw) if sp.shape != "circle" else 0.0
	update(float(sp.start))


## Returns false once the decal has expired and was freed.
func update(now_tick: float) -> bool:
	if is_expired(spec, now_tick):
		queue_free()
		return false
	var f := progress(spec, now_tick)
	_fill.scale = fill_scale(spec, maxf(f, 0.001))
	_fill_mat.albedo_color.a = 0.5 if f < 1.0 else 0.8
	return true
