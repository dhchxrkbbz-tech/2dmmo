class_name TerrainGrass
extends Node3D
## Instanced grass (D-43) from the grass density raster: one MultiMesh per 32 m chunk near the focus, built on demand
## (grass is the only high-count content) and freed beyond FREE_RADIUS. Positions: GrassMaterial.positions_from_density
## on the chunk's crop of the density map, blades from prop_grass_clump's mesh.

const CLUMP := "res://assets/generated/props/prop_grass_clump.glb"
const PER_M2 := 2.0
const BUILD_RADIUS := 55.0
const FREE_RADIUS := 85.0

var instance_count := 0
var ring := ChunkRing.new()
var _data: TerrainData
var _density: Image
var _mesh: Mesh
var _material: ShaderMaterial


func setup(d: TerrainData) -> bool:
	_data = d
	_density = d.density_image()
	var scene := load(CLUMP) as PackedScene if ResourceLoader.exists(CLUMP) else null
	if _density == null or scene == null:
		return false
	var inst := scene.instantiate()
	var stack: Array = [inst]
	while not stack.is_empty() and _mesh == null:
		var n: Node = stack.pop_back()
		if n is MeshInstance3D:
			_mesh = (n as MeshInstance3D).mesh
		stack.append_array(n.get_children())
	inst.free()
	_material = GrassMaterial.make()
	ring.setup(d.size_m, d.origin_m, TerrainChunks.CHUNK_M, BUILD_RADIUS, FREE_RADIUS)
	ring.build_fn = _build
	ring.free_fn = _free
	return _mesh != null


func material() -> ShaderMaterial:
	return _material


func update_focus(focus: Vector2, budget: StreamBudget) -> bool:
	return _mesh != null and ring.update(focus, budget)


func _free(_c: Vector2i, mmi: MultiMeshInstance3D) -> void:
	if mmi != null:
		instance_count -= mmi.multimesh.instance_count
		mmi.queue_free()


func _build(c: Vector2i, _lod: int, _old: Variant) -> MultiMeshInstance3D:
	var d := _data
	var x0 := d.origin_m.x + c.x * TerrainChunks.CHUNK_M
	var z0 := d.origin_m.y + c.y * TerrainChunks.CHUNK_M
	var size := Vector2(minf(TerrainChunks.CHUNK_M, d.origin_m.x + d.size_m.x - x0), minf(TerrainChunks.CHUNK_M, d.origin_m.y + d.size_m.y - z0))
	var rect := Rect2i(roundi((x0 - d.origin_m.x) / d.res), roundi((z0 - d.origin_m.y) / d.res), roundi(size.x / d.res), roundi(size.y / d.res))
	var crop := _density.get_region(rect.intersection(Rect2i(Vector2i.ZERO, _density.get_size())))
	var pos := GrassMaterial.positions_from_density(crop, size, d.height, PER_M2, c.x * 7919 + c.y * 104729 + 1, Vector2(x0, z0))
	if pos.is_empty():
		return null
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.mesh = _mesh
	GrassMaterial.scatter(mm, pos, c.x * 31 + c.y * 17 + 5)
	var mmi := MultiMeshInstance3D.new()
	mmi.multimesh = mm
	mmi.material_override = _material
	mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(mmi)
	instance_count += pos.size()
	return mmi
