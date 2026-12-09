class_name TerrainChunks
extends Node3D
## Chunked heightfield (D-39): 32 m chunks, built on demand around the focus with three levels of detail
## (vertex spacing 1 / 2 / 4 m). Cracks between different LODs are hidden by a skirt around every chunk.
## Normals come from the heightmap (terrain.gdshader takes the rock slope from them). One shared ShaderMaterial.

const CHUNK_M := 32.0
const LOD_STEP := [1.0, 2.0, 4.0]
const LOD_DIST := [80.0, 160.0]  ## chunk-centre distance up to which LOD 0 / LOD 1 apply
const BUILD_RADIUS := 500.0  ## view distance (C-052); the camera far plane is 700 m
const FREE_RADIUS := 560.0
const SKIRT_PER_STEP := 1.5

var data: TerrainData
var material: ShaderMaterial
var water: TerrainWater
var ring := ChunkRing.new()
var _water_todo: Array = []  ## chunks whose water surface is still to be built


func setup(d: TerrainData, mat: ShaderMaterial, water_builder: TerrainWater = null) -> void:
	data = d
	material = mat
	water = water_builder
	ring.setup(d.size_m, d.origin_m, CHUNK_M, BUILD_RADIUS, FREE_RADIUS)
	ring.lod_fn = lod_for
	ring.build_fn = _build_chunk
	ring.free_fn = _free_chunk


static func lod_for(dist: float) -> int:
	if dist < LOD_DIST[0]:
		return 0
	return 1 if dist < LOD_DIST[1] else 2


func chunk_center(c: Vector2i) -> Vector2:
	return ring.center(c)


## Chunks within BUILD_RADIUS of a ground position, nearest first, as [Vector2i, lod, dist].
func wanted(focus: Vector2) -> Array:
	return ring.wanted(focus)


## Creates / re-LODs the nearest missing chunks while the budget lasts and frees the far ones.
## Returns true while more chunk work is pending.
func update_focus(focus: Vector2, budget: StreamBudget) -> bool:
	var pending := ring.update(focus, budget)
	while not _water_todo.is_empty() and budget.allow():
		_add_water(_water_todo.pop_front())
		budget.spent()
	return pending or not _water_todo.is_empty()


func chunk_count() -> int:
	return ring.chunk_count()


func lod_of(c: Vector2i) -> int:
	return ring.lod_of(c)


func _free_chunk(c: Vector2i, mi: MeshInstance3D) -> void:
	_water_todo.erase(c)
	mi.queue_free()


## Water surface of a freshly built chunk, in a later budget slot than its terrain mesh.
func _add_water(c: Vector2i) -> void:
	var mi: MeshInstance3D = ring.payload_of(c)
	var wm: ArrayMesh = water.build_chunk(c.x, c.y)
	if mi == null or wm == null:
		return
	var wi := MeshInstance3D.new()
	wi.name = "Water"
	wi.mesh = wm
	wi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	mi.add_child(wi)


func _build_chunk(c: Vector2i, lod: int, old: Variant) -> MeshInstance3D:
	var mi: MeshInstance3D = old
	if mi == null:
		mi = MeshInstance3D.new()
		mi.name = "Chunk_%d_%d" % [c.x, c.y]
		mi.material_override = material
		mi.gi_mode = GeometryInstance3D.GI_MODE_STATIC
		add_child(mi)
	mi.mesh = build_mesh(data, c.x, c.y, lod)
	if old == null and water != null:
		_water_todo.append(c)
	return mi


## Heightfield mesh of chunk (cx, cz) at a LOD: grid + skirt, world-space vertices.
static func build_mesh(d: TerrainData, cx: int, cz: int, lod: int) -> ArrayMesh:
	var step: float = LOD_STEP[lod]
	var x0 := d.origin_m.x + cx * CHUNK_M
	var z0 := d.origin_m.y + cz * CHUNK_M
	var x1 := minf(x0 + CHUNK_M, d.origin_m.x + d.size_m.x)
	var z1 := minf(z0 + CHUNK_M, d.origin_m.y + d.size_m.y)
	var nx := ceili((x1 - x0) / step)
	var nz := ceili((z1 - z0) / step)
	# One height sample per raster cell over the chunk plus a 1-cell margin (normals use +-res differences), then
	# vertices and normals are read from it: far fewer bilinear lookups than sampling every vertex five times.
	var res := d.res
	var gx := roundi((x1 - x0) / res) + 3
	var gz := roundi((z1 - z0) / res) + 3
	var grid := PackedFloat64Array()
	grid.resize(gx * gz)
	for j in gz:
		for i in gx:
			grid[j * gx + i] = d.height(x0 + (i - 1) * res, z0 + (j - 1) * res)
	var verts := PackedVector3Array()
	var norms := PackedVector3Array()
	verts.resize((nx + 1) * (nz + 1))
	norms.resize((nx + 1) * (nz + 1))
	for j in nz + 1:
		var z := minf(z0 + j * step, z1)
		var gj := roundi((z - z0) / res) + 1
		for i in nx + 1:
			var x := minf(x0 + i * step, x1)
			var gi := roundi((x - x0) / res) + 1
			var k := j * (nx + 1) + i
			var g := gj * gx + gi
			verts[k] = Vector3(x, grid[g], z)
			norms[k] = Vector3(grid[g - 1] - grid[g + 1], 2.0 * res, grid[g - gx] - grid[g + gx]).normalized()
	var idx := PackedInt32Array()
	for j in nz:
		for i in nx:
			var a := j * (nx + 1) + i
			var b := a + 1
			var c := a + nx + 1
			var e := c + 1
			idx.append_array([a, b, c, b, e, c])
	# skirt: the perimeter walked clockwise seen from above, each vertex duplicated lower
	var ring := PackedInt32Array()
	for i in nx + 1:
		ring.append(i)
	for j in range(1, nz + 1):
		ring.append(j * (nx + 1) + nx)
	for i in range(nx - 1, -1, -1):
		ring.append(nz * (nx + 1) + i)
	for j in range(nz - 1, 0, -1):
		ring.append(j * (nx + 1))
	var drop := step * SKIRT_PER_STEP
	var base := verts.size()
	for r in ring:
		verts.append(verts[r] - Vector3(0, drop, 0))
		norms.append(norms[r])
	for n in ring.size():
		var a := ring[n]
		var b := ring[(n + 1) % ring.size()]
		var a2 := base + n
		var b2 := base + (n + 1) % ring.size()
		idx.append_array([a, a2, b, b, a2, b2])
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = verts
	arrays[Mesh.ARRAY_NORMAL] = norms
	arrays[Mesh.ARRAY_INDEX] = idx
	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	return mesh
