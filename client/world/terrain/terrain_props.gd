class_name TerrainProps
extends Node3D
## objects.json -> scene nodes, streamed per 64 m chunk (objects_chunks.json) in a ring around the focus. Props the client
## treats individually (occluder fade for trees / walls / towers, cosmetic physics for barrels / bushes: OccluderFade,
## PropPhysics meta tags) become own nodes; everything else (flowers, ferns, mushrooms, rocks, ...) is batched into one
## MultiMesh per prop part and chunk. A chunk is filled object by object under the frame budget, so a dense chunk never
## costs a frame spike; a chunk freed half-built is just dropped.
## Yaw: model front +z, forward = (sin yaw, cos yaw); scale is a number or [sx, sy, sz] in the model's local axes.

signal changed  ## a chunk was completed or freed (the world rebinds occluder fade / prop physics)

const BUILD_RADIUS := 500.0
const FREE_RADIUS := 560.0
const WIND_KINDS := ["tree", "bush"]

var data: TerrainData
var ring := ChunkRing.new()
var individual_count := 0  ## live counts (they drop when a chunk is freed)
var multimesh_count := 0
var batched_instances := 0
var missing: Array = []  ## prop ids without a GLB (fallback boxes / cylinders)
var _parts := {}  ## prop id -> Array of {mesh: Mesh, xf: Transform3D} (null = no GLB)
var _work: Array = []  ## chunk jobs not finished yet, nearest first
var _warm: Array = []  ## [id, wind] still to load on the main thread, nearest chunks first (one per frame)
var _warm_done := {}
var _warm_planned := false


func setup(d: TerrainData) -> void:
	data = d
	ring.setup(d.size_m, d.origin_m, d.obj_chunk_m, BUILD_RADIUS, FREE_RADIUS)
	ring.build_fn = _start_chunk
	ring.free_fn = _free_chunk


## Starts missing chunks (cheap: an empty container + the object list) and fills the queued ones while the budget lasts.
## Returns true while work is left.
func update_focus(focus: Vector2, budget: StreamBudget) -> bool:
	if not _warm_planned:
		_plan_warmup(focus)
	_warm_one()
	var pending := ring.update(focus, budget)
	while not _work.is_empty() and budget.allow() and _ready_to_pump(_work[0]):
		_pump_one(_work[0])
		budget.spent()
	return pending or not _work.is_empty() or not _warm.is_empty()


## Every prop id of the region, ordered by the distance of the nearest chunk using it.
func _plan_warmup(focus: Vector2) -> void:
	_warm_planned = true
	var keys: Array = data.obj_chunks.keys()
	var dist := {}
	for key: String in keys:
		var c := key.split(",")
		dist[key] = Vector2((int(c[0]) + 0.5) * data.obj_chunk_m, (int(c[1]) + 0.5) * data.obj_chunk_m).distance_to(focus)
	keys.sort_custom(func(a: String, b: String) -> bool: return dist[a] < dist[b])
	var seen := {}
	for key: String in keys:
		for idx: Variant in data.obj_chunks[key]:
			var ob: Dictionary = data.objects[int(idx)]
			if not seen.has(ob.id) and ob.get("vis", true):
				seen[ob.id] = true
				_warm.append([str(ob.id), is_wind(ob)])


## Loads one prop GLB (and its batched mesh parts) per frame; no threaded loading (it deadlocked with parallel textures).
func _warm_one() -> void:
	if _warm.is_empty():
		return
	var w: Array = _warm.pop_front()
	_load_prop(w[0], w[1])


func _load_prop(id: String, wind: bool) -> void:
	if _warm_done.has(id):
		return
	_warm_done[id] = true
	var tree := ForestKit.tree_index(id)
	if CapitalKit.is_capital(id):
		LevelBuilder._scene(LevelBuilder.PROP_DIR % id)
	elif tree > 0:
		for lod in 3:
			ForestKit.tree_parts(tree, lod)
	elif not OccluderFade.is_occluder(id) and PropPhysics.kind_of(id) == "" and id != "mill":
		_parts_of(id, wind)
	else:
		LevelBuilder._scene(LevelBuilder.PROP_DIR % id)


## A job waits for its next prop while the warm-up (nearest first) is still running, so a dense chunk never loads many GLBs in one frame.
func _ready_to_pump(job: Dictionary) -> bool:
	if _warm.is_empty() or job.next >= job.ids.size():
		return true
	var ob: Dictionary = data.objects[int(job.ids[job.next])]
	return not ob.get("vis", true) or _warm_done.has(str(ob.id))


func _start_chunk(c: Vector2i, _lod: int, _old: Variant) -> Dictionary:
	var node := Node3D.new()
	node.name = "Props_%d_%d" % [c.x, c.y]
	add_child(node)
	var job := {"node": node, "ids": data.obj_chunks.get("%d,%d" % [c.x, c.y], []), "next": 0, "groups": {}, "small": {},
		"individual": 0, "multimeshes": 0, "batched": 0}
	_work.append(job)
	return job


func _free_chunk(_c: Vector2i, job: Dictionary) -> void:
	_work.erase(job)
	individual_count -= job.individual
	multimesh_count -= job.multimeshes
	batched_instances -= job.batched
	job.node.queue_free()
	changed.emit()


## One object of a job; the job's multimeshes are created after its last object.
func _pump_one(job: Dictionary) -> void:
	var ids: Array = job.ids
	if job.next < ids.size():
		_place(job, data.objects[int(ids[job.next])])
		job.next += 1
	if job.next >= ids.size():
		_flush(job)
		_work.erase(job)
		changed.emit()


func _place(job: Dictionary, ob: Dictionary) -> void:
	var id: String = ob.id
	if not ob.get("vis", true):
		return
	if CapitalKit.is_capital(id):
		job.node.add_child(_capital(ob))
		job.individual += 1
		individual_count += 1
		return
	var tree := ForestKit.tree_index(id)
	if tree > 0:
		var t := placement(ob)
		ForestKit.add_tree(job.node, tree, t.origin, float(ob.get("yaw", 0.0)), true, t.basis.get_scale().x)
		job.individual += 1
		individual_count += 1
		return
	var tagged := OccluderFade.is_occluder(id) or PropPhysics.kind_of(id) != ""
	if not tagged and id != "mill" and _parts_of(id, is_wind(ob)) != null:
		if not job.groups.has(id):
			job.groups[id] = []
		job.groups[id].append(placement(ob))
		if id in LevelBuilder.SMALL_DECOR:
			job.small[id] = true
		return
	job.node.add_child(_individual(ob))
	job.individual += 1
	individual_count += 1


func _flush(job: Dictionary) -> void:
	for id in job.groups:
		var xfs: Array = job.groups[id]
		for part in _parts[id]:
			var mm := MultiMesh.new()
			mm.transform_format = MultiMesh.TRANSFORM_3D
			mm.mesh = part.mesh
			mm.instance_count = xfs.size()
			for i in xfs.size():
				mm.set_instance_transform(i, xfs[i] * part.xf)
			var mmi := MultiMeshInstance3D.new()
			mmi.multimesh = mm
			if job.small.has(id):
				mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
				mmi.visibility_range_end = LevelBuilder.SMALL_VISIBLE_RANGE + ring.chunk_m
			elif LevelBuilder.is_soft_decor(id):
				if not LevelBuilder.soft_shadows:
					mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
				if LevelBuilder.soft_range > 0.0:
					mmi.visibility_range_end = LevelBuilder.soft_range + ring.chunk_m
			elif ForestKit.is_decor(id):
				mmi.visibility_range_end = ForestKit.DECOR_RANGE
				mmi.visibility_range_end_margin = ring.chunk_m
			job.node.add_child(mmi)
			job.multimeshes += 1
			multimesh_count += 1
		job.batched += xfs.size()
		batched_instances += xfs.size()
	job.groups.clear()


## Trees, bushes and reeds sway in the wind.
static func is_wind(ob: Dictionary) -> bool:
	return ob.kind in WIND_KINDS or str(ob.id).begins_with("reeds_")


## Material swaps of a freshly instantiated prop model: wind for foliage, animated water for waterfall props.
## Returns the number of surfaces changed.
static func decorate(model: Node, id: String, wind: bool) -> int:
	var n := 0
	if wind:
		n += FoliageMaterial.apply(model)
	if id.begins_with("waterfall"):
		n += WaterfallMaterial.apply(model)
	return n


## World transform of an object: position (x, y, z) * yaw * local scale.
static func placement(ob: Dictionary) -> Transform3D:
	var s: Variant = ob.get("scale", 1.0)
	var sc := Vector3(s[0], s[1], s[2]) if s is Array else Vector3.ONE * float(s)
	var basis := Basis(Vector3.UP, float(ob.get("yaw", 0.0))) * Basis.from_scale(sc)
	return Transform3D(basis, Vector3(ob.pos[0], ob.get("y", 0.0), ob.pos[1]))


func _capital(ob: Dictionary) -> Node3D:
	var node := Node3D.new()
	node.name = ob.id
	node.transform = placement(ob)
	var scene: PackedScene = LevelBuilder._scene(LevelBuilder.PROP_DIR % ob.id)
	if scene != null:
		node.add_child(CapitalKit.instance(scene, ob.id))
	else:
		_note_missing(ob.id)
	return node


func _individual(ob: Dictionary) -> Node3D:
	var id: String = ob.id
	var node := Node3D.new()
	node.name = id
	node.transform = placement(ob)
	var scene: PackedScene = LevelBuilder._scene(LevelBuilder.PROP_DIR % id)
	if scene != null:
		var model := scene.instantiate() as Node3D
		decorate(model, id, is_wind(ob))
		if ForestKit.uses_kit(id):
			ForestKit.apply(model)
		MillSails.attach(model, id, fposmod(float(ob.pos[0]) * 0.37 + float(ob.pos[1]) * 0.61, TAU))
		if id in LevelBuilder.SMALL_DECOR:
			LevelBuilder._cull_small(model)
		elif ob.kind == "tree":
			LevelBuilder.cull_far(model, LevelBuilder.TREE_VISIBLE_RANGE)
		node.add_child(model)
	else:
		_note_missing(id)
		var fb := _fallback(ob)
		if fb != null:
			node.add_child(fb)
	return LevelBuilder._tagged(node, id)


## Box / cylinder standing in for a prop without a model, sized from its collision shape (world metres, so the
## node's own scale is undone).
func _fallback(ob: Dictionary) -> MeshInstance3D:
	var col: Variant = ob.get("collision")
	var shape: Dictionary = (col[0] if col is Array else col) if col != null and not (col is Array and col.is_empty()) else {}
	if shape.is_empty():
		return null
	var h: float = LevelBuilder.FALLBACK_HEIGHT.get(ob.id, 2.0)
	var mesh: Mesh
	var off := Vector3.ZERO
	if shape.shape == "circle":
		var cm := CylinderMesh.new()
		cm.top_radius = shape.r
		cm.bottom_radius = shape.r
		cm.height = h
		mesh = cm
	else:
		var bm := BoxMesh.new()
		bm.size = Vector3(shape.size[0], h, shape.size[1])
		mesh = bm
		var o: Array = shape.get("offset", [0, 0])
		off = Vector3(o[0], 0, o[1])
	var mi := MeshInstance3D.new()
	mi.mesh = mesh
	mi.material_override = LevelBuilder._mat(LevelBuilder.FALLBACK_COLORS.get(ob.id, Color(0.5, 0.5, 0.5)))
	mi.position = off + Vector3(0, h / 2, 0)
	var s: Variant = ob.get("scale", 1.0)
	mi.scale = Vector3(1.0 / s[0], 1.0 / s[1], 1.0 / s[2]) if s is Array else Vector3.ONE / float(s)
	return mi


func _note_missing(id: String) -> void:
	if not id in missing:
		missing.append(id)


## Mesh parts of a prop GLB (cached; null when the GLB does not exist). Foliage materials are baked into duplicated meshes.
func _parts_of(id: String, wind: bool) -> Variant:
	if _parts.has(id):
		return _parts[id]
	var scene: PackedScene = LevelBuilder._scene(LevelBuilder.PROP_DIR % id)
	if scene == null:
		_note_missing(id)
		_parts[id] = null
		return null
	var root := scene.instantiate() as Node3D
	decorate(root, id, wind)
	if ForestKit.uses_kit(id):
		ForestKit.apply(root)
	var out: Array = []
	collect_parts(root, Transform3D.IDENTITY, out)
	root.free()
	_parts[id] = out
	return out


## {mesh, xf} of every MeshInstance3D below `n` (mesh duplicated, surface override materials baked in).
static func collect_parts(n: Node, xf: Transform3D, out: Array) -> void:
	if n is Node3D:
		xf = xf * (n as Node3D).transform
	if n is MeshInstance3D and (n as MeshInstance3D).mesh != null:
		var mi := n as MeshInstance3D
		var mesh := mi.mesh.duplicate() as Mesh
		for s in mesh.get_surface_count():
			var mat: Material = mi.get_surface_override_material(s)
			if mat != null:
				mesh.surface_set_material(s, mat)
		out.append({"mesh": mesh, "xf": xf})
	for c in n.get_children():
		collect_parts(c, xf, out)
