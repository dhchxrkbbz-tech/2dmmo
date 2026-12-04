class_name TerrainChunks
extends Node3D
## Chunked heightfield (D-39): 32 m chunks, built on demand around the focus with three levels of detail
## (vertex spacing 1 / 2 / 4 m). Cracks between different LODs are hidden by a skirt around every chunk.
## Normals come from the heightmap (terrain.gdshader takes the rock slope from them). One shared ShaderMaterial.

const CHUNK_M := 32.0
const LOD_STEP := [1.0, 2.0, 4.0]
const LOD_DIST := [72.0, 130.0]  ## chunk-centre distance up to which LOD 0 / LOD 1 apply
const LOAD_RADIUS := 215.0  ## beyond this (camera far plane is 200 m) a chunk is not kept
const SKIRT_PER_STEP := 1.5
const BUILDS_PER_FRAME := 2

var data: TerrainData
var material: ShaderMaterial
var water: TerrainWater
var cols := 0
var rows := 0
var _chunks := {}  ## Vector2i -> {mi: MeshInstance3D, lod: int}


func setup(d: TerrainData, mat: ShaderMaterial, water_builder: TerrainWater = null) -> void:
	data = d
	material = mat
	water = water_builder
	cols = ceili(d.size_m.x / CHUNK_M)
	rows = ceili(d.size_m.y / CHUNK_M)


static func lod_for(dist: float) -> int:
	if dist < LOD_DIST[0]:
		return 0
	return 1 if dist < LOD_DIST[1] else 2


func chunk_center(c: Vector2i) -> Vector2:
	return data.origin_m + Vector2((c.x + 0.5) * CHUNK_M, (c.y + 0.5) * CHUNK_M)


## Chunks within LOAD_RADIUS of a ground position, nearest first, as [Vector2i, lod] pairs.
func wanted(focus: Vector2) -> Array:
	var out: Array = []
	var span := ceili((LOAD_RADIUS + CHUNK_M) / CHUNK_M)
	var f := focus - data.origin_m
	var cx := floori(f.x / CHUNK_M)
	var cz := floori(f.y / CHUNK_M)
	for j in range(maxi(cz - span, 0), mini(cz + span + 1, rows)):
		for i in range(maxi(cx - span, 0), mini(cx + span + 1, cols)):
			var c := Vector2i(i, j)
			var d := chunk_center(c).distance_to(focus)
			if d <= LOAD_RADIUS:
				out.append([c, lod_for(d), d])
	out.sort_custom(func(a: Array, b: Array) -> bool: return a[2] < b[2])
	return out


## Creates / re-LODs the nearest missing chunks (at most BUILDS_PER_FRAME) and frees the far ones.
## Returns true while more chunk work is pending.
func update_focus(focus: Vector2) -> bool:
	var want := wanted(focus)
	var keep := {}
	var builds := 0
	var pending := false
	for w in want:
		var c: Vector2i = w[0]
		keep[c] = true
		var rec: Dictionary = _chunks.get(c, {})
		if not rec.is_empty() and rec.lod == w[1]:
			continue
		if builds >= BUILDS_PER_FRAME:
			pending = true
			continue
		builds += 1
		_set_chunk(c, w[1], rec)
	for c in _chunks.keys():
		if not keep.has(c):
			_chunks[c].mi.queue_free()
			_chunks.erase(c)
	return pending


func chunk_count() -> int:
	return _chunks.size()


func lod_of(c: Vector2i) -> int:
	return _chunks[c].lod if _chunks.has(c) else -1


func _set_chunk(c: Vector2i, lod: int, rec: Dictionary) -> void:
	var mi: MeshInstance3D = rec.get("mi")
	if mi == null:
		mi = MeshInstance3D.new()
		mi.name = "Chunk_%d_%d" % [c.x, c.y]
		mi.material_override = material
		mi.gi_mode = GeometryInstance3D.GI_MODE_STATIC
		add_child(mi)
	mi.mesh = build_mesh(data, c.x, c.y, lod)
	if rec.is_empty():
		var wm: ArrayMesh = water.build_chunk(c.x, c.y) if water != null else null
		if wm != null:
			var wi := MeshInstance3D.new()
			wi.name = "Water"
			wi.mesh = wm
			wi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			mi.add_child(wi)
	_chunks[c] = {"mi": mi, "lod": lod}


## Heightfield mesh of chunk (cx, cz) at a LOD: grid + skirt, world-space vertices.
static func build_mesh(d: TerrainData, cx: int, cz: int, lod: int) -> ArrayMesh:
	var step: float = LOD_STEP[lod]
	var x0 := d.origin_m.x + cx * CHUNK_M
	var z0 := d.origin_m.y + cz * CHUNK_M
	var x1 := minf(x0 + CHUNK_M, d.origin_m.x + d.size_m.x)
	var z1 := minf(z0 + CHUNK_M, d.origin_m.y + d.size_m.y)
	var nx := ceili((x1 - x0) / step)
	var nz := ceili((z1 - z0) / step)
	var verts := PackedVector3Array()
	var norms := PackedVector3Array()
	verts.resize((nx + 1) * (nz + 1))
	norms.resize((nx + 1) * (nz + 1))
	for j in nz + 1:
		var z := minf(z0 + j * step, z1)
		for i in nx + 1:
			var x := minf(x0 + i * step, x1)
			var k := j * (nx + 1) + i
			verts[k] = Vector3(x, d.height(x, z), z)
			norms[k] = d.normal(x, z)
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
