class_name LevelBuilder
extends RefCounted
## Builds the visual level from a region JSON. Missing prop GLBs fall back to primitives
## sized from the collision shape.

const PROP_DIR := "res://assets/generated/props/prop_%s.glb"
const GROUND_TILE := "res://assets/generated/terrain/terrain_grass_01.glb"
const TILE_SIZE := 4.0
const GROUND_COLOR := Color(0.36, 0.5, 0.28)
const FALLBACK_COLORS := {
	"tree_oak": Color(0.3, 0.42, 0.2), "rock_large": Color(0.5, 0.48, 0.45), "ruin_wall": Color(0.55, 0.5, 0.42),
}
const FALLBACK_HEIGHT := {"tree_oak": 3.5, "rock_large": 1.8, "ruin_wall": 2.4}


static func build(region: Dictionary) -> Node3D:
	var root := Node3D.new()
	root.name = "Level"
	root.add_child(_ground(region.bounds))
	for ob in region.obstacles:
		root.add_child(_prop(ob))
	return root


static func _ground(b: Dictionary) -> Node3D:
	var lo := Vector2(b.min[0], b.min[1])
	var hi := Vector2(b.max[0], b.max[1])
	var tile := _tile_mesh()
	if tile == null:
		var mi := MeshInstance3D.new()
		var pm := PlaneMesh.new()
		pm.size = hi - lo
		mi.mesh = pm
		mi.material_override = _mat(GROUND_COLOR)
		mi.position = Vector3((lo.x + hi.x) / 2, 0, (lo.y + hi.y) / 2)
		return mi
	var nx := ceili((hi.x - lo.x) / TILE_SIZE)
	var nz := ceili((hi.y - lo.y) / TILE_SIZE)
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.mesh = tile
	mm.instance_count = nx * nz
	for ix in nx:
		for iz in nz:
			var at := Vector3(lo.x + TILE_SIZE * (ix + 0.5), 0, lo.y + TILE_SIZE * (iz + 0.5))
			mm.set_instance_transform(ix * nz + iz, Transform3D(Basis(), at))
	var mmi := MultiMeshInstance3D.new()
	mmi.multimesh = mm
	return mmi


static func _tile_mesh() -> Mesh:
	if not ResourceLoader.exists(GROUND_TILE):
		return null
	var inst := (load(GROUND_TILE) as PackedScene).instantiate()
	var found: Mesh = null
	var stack: Array = [inst]
	while not stack.is_empty() and found == null:
		var n: Node = stack.pop_back()
		if n is MeshInstance3D:
			found = (n as MeshInstance3D).mesh
		stack.append_array(n.get_children())
	inst.free()
	return found


static func _prop(ob: Dictionary) -> Node3D:
	var id: String = ob.prop
	var node := Node3D.new()
	node.position = Vector3(ob.pos[0], 0, ob.pos[1])
	var path := PROP_DIR % id
	var scene: PackedScene = load(path) if ResourceLoader.exists(path) else null
	if scene != null:
		var model := scene.instantiate() as Node3D
		model.rotation.y = float(ob.get("yaw", 0.0))
		model.scale = Vector3.ONE * float(ob.get("scale", 1.0))
		node.add_child(model)
		return node
	var h: float = FALLBACK_HEIGHT.get(id, 2.0)
	var mesh: Mesh
	if ob.shape == "circle":
		var cm := CylinderMesh.new()
		cm.top_radius = ob.radius
		cm.bottom_radius = ob.radius
		cm.height = h
		mesh = cm
	else:
		var bm := BoxMesh.new()
		bm.size = Vector3(ob.size[0], h, ob.size[1])
		mesh = bm
	var mi := MeshInstance3D.new()
	mi.mesh = mesh
	mi.material_override = _mat(FALLBACK_COLORS.get(id, Color(0.5, 0.5, 0.5)))
	mi.position.y = h / 2
	node.add_child(mi)
	return node


static func _mat(c: Color) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.albedo_color = c
	return m
