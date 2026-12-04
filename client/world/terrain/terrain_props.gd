class_name TerrainProps
extends Node3D
## objects.json -> scene nodes. Props the client treats individually (occluder fade for trees / walls / towers,
## cosmetic physics for barrels / bushes: OccluderFade, PropPhysics meta tags) become own nodes; everything else
## (flowers, ferns, mushrooms, rocks, ...) is batched into one MultiMesh per prop part and 32 m cell.
## Yaw: model front +z, forward = (sin yaw, cos yaw); scale is a number or [sx, sy, sz] in the model's local axes.

const CELL_M := 32.0
const WIND_KINDS := ["tree", "bush"]

var individual_count := 0
var multimesh_count := 0
var batched_instances := 0
var missing: Array = []  ## prop ids without a GLB (fallback boxes / cylinders)
var _parts := {}  ## prop id -> Array of {mesh: Mesh, xf: Transform3D} (null = no GLB)


func build(objects: Array) -> void:
	var groups := {}  ## id -> {cell Vector2i -> Array[Transform3D]}
	var small_ids := {}
	for ob in objects:
		var id: String = ob.id
		var tagged := OccluderFade.is_occluder(id) or PropPhysics.kind_of(id) != ""
		if not tagged and _parts_of(id, ob.kind in WIND_KINDS) != null:
			var cell := Vector2i(floori(ob.pos[0] / CELL_M), floori(ob.pos[1] / CELL_M))
			if not groups.has(id):
				groups[id] = {}
			if not groups[id].has(cell):
				groups[id][cell] = []
			groups[id][cell].append(placement(ob))
			if id in LevelBuilder.SMALL_DECOR:
				small_ids[id] = true
			continue
		add_child(_individual(ob))
		individual_count += 1
	for id in groups:
		for cell in groups[id]:
			var xfs: Array = groups[id][cell]
			for part in _parts[id]:
				var mm := MultiMesh.new()
				mm.transform_format = MultiMesh.TRANSFORM_3D
				mm.mesh = part.mesh
				mm.instance_count = xfs.size()
				for i in xfs.size():
					mm.set_instance_transform(i, xfs[i] * part.xf)
				var mmi := MultiMeshInstance3D.new()
				mmi.multimesh = mm
				if small_ids.has(id):
					mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
					mmi.visibility_range_end = LevelBuilder.SMALL_VISIBLE_RANGE + CELL_M
				add_child(mmi)
				multimesh_count += 1
			batched_instances += xfs.size()


## World transform of an object: position (x, y, z) * yaw * local scale.
static func placement(ob: Dictionary) -> Transform3D:
	var s: Variant = ob.get("scale", 1.0)
	var sc := Vector3(s[0], s[1], s[2]) if s is Array else Vector3.ONE * float(s)
	var basis := Basis(Vector3.UP, float(ob.get("yaw", 0.0))) * Basis.from_scale(sc)
	return Transform3D(basis, Vector3(ob.pos[0], ob.get("y", 0.0), ob.pos[1]))


func _individual(ob: Dictionary) -> Node3D:
	var id: String = ob.id
	var node := Node3D.new()
	node.name = id
	node.transform = placement(ob)
	var scene: PackedScene = LevelBuilder._scene(LevelBuilder.PROP_DIR % id)
	if scene != null:
		var model := scene.instantiate() as Node3D
		if ob.kind in WIND_KINDS:
			FoliageMaterial.apply(model)
		if id in LevelBuilder.SMALL_DECOR:
			LevelBuilder._cull_small(model)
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
	if wind:
		FoliageMaterial.apply(root)
	var out: Array = []
	_collect(root, Transform3D.IDENTITY, out)
	root.free()
	_parts[id] = out
	return out


static func _collect(n: Node, xf: Transform3D, out: Array) -> void:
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
		_collect(c, xf, out)
