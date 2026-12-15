class_name OccluderFade
extends RefCounted
## Fades walls, roofs and trees that sit between the camera and the player (D-49). Level nodes tagged with
## meta "occluder" are collected on `bind`; every CHECK_S the camera->head segment is tested against their
## world AABBs (pure geometry, no physics) and the hit set eases `GeometryInstance3D.transparency` (dithered
## fade) toward MAX_FADE; everything else eases back to opaque. All surfaces of one tagged prop fade together
## (hit test on the union box of the prop); emissive kit shaders also get the instance uniform FADE_UNIFORM, since
## emission does not follow the instance transparency.

const META := "occluder"
const CHECK_S := 0.1
const MAX_FADE := 0.85
const FADE_RATE := 8.0
const HEAD := 1.2
const PAD := 0.25
const FADE_UNIFORM := "fade_out"
const KEYWORDS := ["wall", "roof", "gable", "tower", "tree", "gate", "pillar", "stall", "ruin"]

var _items: Array = []  ## {geo: GeometryInstance3D, root: Node, cur: float}
var _acc := CHECK_S
var _hit := {}  ## geo instance id -> true


static func is_occluder(prop_id: String) -> bool:
	if ForestKit.tree_index(prop_id) > 0:
		return false
	for k in KEYWORDS:
		if prop_id.contains(k):
			return true
	return false


## Slab test: does segment a-b cross the box?
static func segment_hits_aabb(a: Vector3, b: Vector3, box: AABB) -> bool:
	var d := b - a
	var t0 := 0.0
	var t1 := 1.0
	for i in 3:
		var lo: float = box.position[i]
		var hi: float = box.end[i]
		if absf(d[i]) < 0.00001:
			if a[i] < lo or a[i] > hi:
				return false
			continue
		var ta: float = (lo - a[i]) / d[i]
		var tb: float = (hi - a[i]) / d[i]
		t0 = maxf(t0, minf(ta, tb))
		t1 = minf(t1, maxf(ta, tb))
		if t0 > t1:
			return false
	return true


static func step_fade(cur: float, hit: bool, dt: float) -> float:
	var goal := MAX_FADE if hit else 0.0
	var v := lerpf(cur, goal, 1.0 - exp(-FADE_RATE * dt))
	return 0.0 if v < 0.01 else v


## Collects the geometry of every tagged node below `root`; restores the old set first.
func bind(root: Node) -> void:
	reset()
	_items.clear()
	_hit.clear()
	if root != null:
		_collect(root)


func reset() -> void:
	for it in _items:
		if is_instance_valid(it.geo):
			_apply(it.geo, 0.0)
		it.cur = 0.0


func count() -> int:
	return _items.size()


func _collect(n: Node) -> void:
	if n.has_meta(META):
		_add_geos(n, n)
		return
	for c in n.get_children():
		_collect(c)


func _add_geos(n: Node, root: Node) -> void:
	if n is GeometryInstance3D:
		_items.append({"geo": n, "root": root, "cur": 0.0})
	for c in n.get_children():
		_add_geos(c, root)


func _apply(geo: GeometryInstance3D, v: float) -> void:
	geo.transparency = v
	geo.set_instance_shader_parameter(FADE_UNIFORM, v)


func tick(dt: float, cam_pos: Vector3, focus: Vector3) -> void:
	_acc += dt
	if _acc >= CHECK_S:
		_acc = 0.0
		_recompute(cam_pos, focus + Vector3(0, HEAD, 0))
	for it in _items:
		if not is_instance_valid(it.geo):
			continue
		var geo: GeometryInstance3D = it.geo
		var v := step_fade(it.cur, _hit.has(geo.get_instance_id()), dt)
		if v != it.cur:
			it.cur = v
			_apply(geo, v)


func _recompute(cam_pos: Vector3, head: Vector3) -> void:
	_hit.clear()
	_items = _items.filter(func(it: Dictionary) -> bool: return is_instance_valid(it.geo))
	var boxes := {}
	for it in _items:
		var geo: GeometryInstance3D = it.geo
		if not geo.is_inside_tree():
			continue
		var box: AABB = geo.global_transform * geo.get_aabb()
		var rid: int = it.root.get_instance_id()
		boxes[rid] = box if not boxes.has(rid) else boxes[rid].merge(box)
	var root_hit := {}
	for rid in boxes:
		root_hit[rid] = segment_hits_aabb(cam_pos, head, boxes[rid].grow(PAD))
	for it in _items:
		if root_hit.get(it.root.get_instance_id(), false):
			_hit[it.geo.get_instance_id()] = true
