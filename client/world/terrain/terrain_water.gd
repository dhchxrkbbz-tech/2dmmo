class_name TerrainWater
extends RefCounted
## Water surfaces from water.png: a 1 m grid per 32 m chunk over every wet quad, surface y = terrain y + depth
## (so the shore line is exactly where the server's depth reaches 0; the shader fades alpha with scene depth).
## Flow direction per quad comes from the nearest water.json river sample, quantised to FLOW_BUCKETS directions
## (one cached WaterMaterial per bucket); lakes and wide pools without a river sample stand still.

const STEP := 1.0
const MIN_DEPTH := 0.02
const FLOW_BUCKETS := 16
const SNAP_M := 4.0  ## hash cell of the river samples
const SEA_BUCKET := FLOW_BUCKETS + 1  ## quads at the sea level (water.json `sea`)
const SEA_TOL := 0.04

var _data: TerrainData
var _samples := {}  ## Vector2i cell -> Array of [x, z, dx, dz, reach]
var _materials := {}  ## bucket -> ShaderMaterial
var _sea_level := NAN


func _init(d: TerrainData) -> void:
	_data = d
	if d.water.has("sea"):
		_sea_level = float(d.water.sea.level)
	for r in d.water.get("rivers", []):
		var pts: Array = r.points
		for i in pts.size():
			var a: Array = pts[maxi(i - 1, 0)]
			var b: Array = pts[mini(i + 1, pts.size() - 1)]
			var dir := Vector2(b[0] - a[0], b[1] - a[1]).normalized()
			var p: Array = pts[i]
			var reach: float = float(p[3]) * 0.6 + 2.0
			var cell := Vector2i(floori(p[0] / SNAP_M), floori(p[1] / SNAP_M))
			if not _samples.has(cell):
				_samples[cell] = []
			_samples[cell].append([p[0], p[1], dir.x, dir.y, reach])


## Flow bucket (0..FLOW_BUCKETS-1) at a point, FLOW_BUCKETS = still water.
func bucket_at(x: float, z: float) -> int:
	var cx := floori(x / SNAP_M)
	var cz := floori(z / SNAP_M)
	var best := INF
	var out := FLOW_BUCKETS
	for j in range(cz - 2, cz + 3):
		for i in range(cx - 2, cx + 3):
			for s in _samples.get(Vector2i(i, j), []):
				var d2: float = (x - s[0]) * (x - s[0]) + (z - s[1]) * (z - s[1])
				if d2 < best and d2 <= s[4] * s[4]:
					best = d2
					out = posmod(roundi(atan2(s[3], s[2]) / TAU * FLOW_BUCKETS), FLOW_BUCKETS)
	return out


func material_for(bucket: int) -> ShaderMaterial:
	if not _materials.has(bucket):
		if bucket == SEA_BUCKET:
			_materials[bucket] = WaterMaterial.make_sea()
			return _materials[bucket]
		var dir := Vector2.ZERO
		if bucket < FLOW_BUCKETS:
			var a := float(bucket) / FLOW_BUCKETS * TAU
			dir = Vector2(cos(a), sin(a))
		_materials[bucket] = WaterMaterial.make(dir)
	return _materials[bucket]


## Surface mesh of chunk (cx, cz) with one surface per flow bucket, or null when the chunk is dry.
func build_chunk(cx: int, cz: int) -> ArrayMesh:
	var d := _data
	var x0 := d.origin_m.x + cx * TerrainChunks.CHUNK_M
	var z0 := d.origin_m.y + cz * TerrainChunks.CHUNK_M
	var x1 := minf(x0 + TerrainChunks.CHUNK_M, d.origin_m.x + d.size_m.x)
	var z1 := minf(z0 + TerrainChunks.CHUNK_M, d.origin_m.y + d.size_m.y)
	if not d.water_any(floori(x0 / d.res) - 1, floori(z0 / d.res) - 1, ceili(x1 / d.res), ceili(z1 / d.res)):
		return null
	var nx := ceili((x1 - x0) / STEP)
	var nz := ceili((z1 - z0) / STEP)
	var depth := PackedFloat32Array()
	depth.resize((nx + 1) * (nz + 1))
	var any := false
	for j in nz + 1:
		for i in nx + 1:
			var v := d.water_depth_raw(minf(x0 + i * STEP, x1), minf(z0 + j * STEP, z1))
			depth[j * (nx + 1) + i] = v
			any = any or v > MIN_DEPTH
	if not any:
		return null
	var per := {}  ## bucket -> PackedVector3Array
	var blocks := {}
	var hts := PackedFloat32Array()
	hts.resize(depth.size())
	hts.fill(NAN)
	for j in nz:
		for i in nx:
			var k := j * (nx + 1) + i
			var da := depth[k]
			var db := depth[k + 1]
			var dc := depth[k + nx + 1]
			var de := depth[k + nx + 2]
			if maxf(maxf(da, db), maxf(dc, de)) <= MIN_DEPTH:
				continue
			var xa := minf(x0 + i * STEP, x1)
			var xb := minf(x0 + (i + 1) * STEP, x1)
			var za := minf(z0 + j * STEP, z1)
			var zb := minf(z0 + (j + 1) * STEP, z1)
			var bkey := (j >> 2) * 64 + (i >> 2)  # flow bucket per 4 x 4 m block
			if not blocks.has(bkey):
				blocks[bkey] = bucket_at(x0 + ((i >> 2) * 4 + 2) * STEP, z0 + ((j >> 2) * 4 + 2) * STEP)
			var b: int = blocks[bkey]
			for kk in [k, k + 1, k + nx + 1, k + nx + 2]:
				if is_nan(hts[kk]):
					hts[kk] = d.height(minf(x0 + (kk % (nx + 1)) * STEP, x1), minf(z0 + (kk / (nx + 1)) * STEP, z1))
			if b == FLOW_BUCKETS and absf(hts[k] + da - _sea_level) < SEA_TOL:
				b = SEA_BUCKET
			if not per.has(b):
				per[b] = PackedVector3Array()
			var pa := Vector3(xa, hts[k] + da, za)
			var pb := Vector3(xb, hts[k + 1] + db, za)
			var pc := Vector3(xa, hts[k + nx + 1] + dc, zb)
			var pe := Vector3(xb, hts[k + nx + 2] + de, zb)
			per[b].append_array(PackedVector3Array([pa, pb, pc, pb, pe, pc]))
	var mesh := ArrayMesh.new()
	for b in per:
		var verts: PackedVector3Array = per[b]
		var norms := PackedVector3Array()
		norms.resize(verts.size())
		norms.fill(Vector3.UP)
		var arrays := []
		arrays.resize(Mesh.ARRAY_MAX)
		arrays[Mesh.ARRAY_VERTEX] = verts
		arrays[Mesh.ARRAY_NORMAL] = norms
		mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
		mesh.surface_set_material(mesh.get_surface_count() - 1, material_for(b))
	return mesh if mesh.get_surface_count() > 0 else null
