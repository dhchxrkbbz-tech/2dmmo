class_name TerrainGrass
extends Node3D
## Instanced grass (D-43) from grass.png: one MultiMesh per 32 m chunk near the focus, built on demand (grass is
## the only high-count content) and freed beyond FREE_RADIUS. Positions: GrassMaterial.positions_from_density on the
## chunk's crop of the density map, blades from prop_grass_clump's mesh.

const CLUMP := "res://assets/generated/props/prop_grass_clump.glb"
const PER_M2 := 2.0
const BUILD_RADIUS := 55.0
const FREE_RADIUS := 85.0
const BUILDS_PER_FRAME := 1

var instance_count := 0
var _data: TerrainData
var _density: Image
var _mesh: Mesh
var _material: ShaderMaterial
var _cells := {}  ## Vector2i -> MultiMeshInstance3D (null = no grass in that chunk)


func setup(d: TerrainData) -> bool:
	_data = d
	_density = d.image("grass.png")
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
	return _mesh != null


func material() -> ShaderMaterial:
	return _material


func update_focus(focus: Vector2) -> void:
	if _mesh == null:
		return
	var f := focus - _data.origin_m
	var span := ceili(BUILD_RADIUS / TerrainChunks.CHUNK_M) + 1
	var cx := floori(f.x / TerrainChunks.CHUNK_M)
	var cz := floori(f.y / TerrainChunks.CHUNK_M)
	var builds := 0
	for j in range(cz - span, cz + span + 1):
		for i in range(cx - span, cx + span + 1):
			var c := Vector2i(i, j)
			if _cells.has(c) or i < 0 or j < 0 or i * TerrainChunks.CHUNK_M >= _data.size_m.x or j * TerrainChunks.CHUNK_M >= _data.size_m.y:
				continue
			if _center(c).distance_to(focus) > BUILD_RADIUS or builds >= BUILDS_PER_FRAME:
				continue
			builds += 1
			_cells[c] = _build(c)
	for c in _cells.keys():
		if _center(c).distance_to(focus) > FREE_RADIUS:
			var mmi: MultiMeshInstance3D = _cells[c]
			if mmi != null:
				instance_count -= mmi.multimesh.instance_count
				mmi.queue_free()
			_cells.erase(c)


func _center(c: Vector2i) -> Vector2:
	return _data.origin_m + Vector2((c.x + 0.5) * TerrainChunks.CHUNK_M, (c.y + 0.5) * TerrainChunks.CHUNK_M)


func _build(c: Vector2i) -> MultiMeshInstance3D:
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
