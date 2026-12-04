extends SceneTree
## Headless unit test: godot --headless --path client -s res://tests/terrain_test.gd
## Expected values were produced by the server code (server/src/haelion_server/world/terrain.py + region.py) on the
## `sample` map: samples [x, z, height, depth, slope_deg, water_mult]; cases [name, x, z, mx, mz, ticks, end_x, end_z]
## with one MoveStep.step per tick (speed 5 m/s).

const SAMPLES := [
	[0.25, 0.25, 9.670359836728466, 0.0, 1.0, 1.0],
	[10.3, 77.7, 9.549852761837187, 0.0, 8.5, 1.0],
	[60, 100, 7.430520757991912, 1.5031906614785993, 11.0, 0.7],
	[66.42, 105.02, 7.34117504938735, 0.0, 4.5, 1.0],
	[130.19, 129.74, 8.50280880140383, 0.40002954146639197, 0.0, 0.6],
	[104.4, 82.0, 15.079663303501945, 0.0, 13.0, 1.0],
	[199.9, 199.9, 9.083412951857786, 0.0, 1.5, 1.0],
	[150, 45, 38.47332670138094, 0.0, 4.0, 1.0],
	[33.33, 171.9, 9.700121898222324, 0.0, 0.0, 1.0],
]
const CASES := [
	["cliff", 104.4, 82.0, 0.9403762257505052, -0.3401360816544389, 80, 108.866787072315, 75.28231238732434],
	["deep_swim", 60.0, 100.0, 1, 0, 20, 63.33439886789163, 100.0],
	["ford_wade", 130.23, 129.67, 0.21114479724538204, -0.9774547941445714, 5, 130.38835859793397, 128.9369089043916],
	["flat_free", 120, 50, 1, 0, 4, 121.0, 50.0],
	["tree_circle", 163.53, 130.39, 1, 0, 20, 165.74, 130.39],
	["bush_slow", 127.50999999999999, 192.39, 1, 0, 12, 129.91000000000003, 192.39],
	["wall_box", 24.0, 147.0, 0, 1, 20, 24.791057147370047, 148.8999999999479],
	["bridge_rail", 66.42, 105.02, 0.926084583837229, 0.3773159731299835, 30, 67.80912687575584, 105.585973959695],
	["edge_clamp", 0.6, 100, -1, 0, 10, 0.4, 100.0],
]

var _fails := 0


func _init() -> void:
	_run.call_deferred()


func _check(ok: bool, what: String) -> void:
	print(("PASS " if ok else "FAIL ") + what)
	if not ok:
		_fails += 1


func _run() -> void:
	var png := PngRaw.decode_gray(FileAccess.get_file_as_bytes("res://data/world/sample/height.png"))
	var sum := 0
	for v in png.samples:
		sum += v
	_check(png.w == 400 and png.depth == 16 and png.samples[0] == 5302 and png.samples[12345] == 7378 and sum == 2213603595, "16-bit PNG decode matches server decoder")
	_check(PngRaw.decode_gray(PackedByteArray([1, 2, 3])).is_empty(), "garbage is not a PNG")

	var t := TerrainData.get_map("sample")
	_check(t != null and t.w == 400 and is_equal_approx(t.size_m.x, 200.0) and t.objects.size() == 1069, "sample map loads")
	if t == null:
		quit(1)
		return
	_check(TerrainData.get_map("sample") == t, "map is cached")
	var sp := t.image("splat.png")
	var sp2 := t.image("splat2.png")
	_check(sp != null and sp2 != null and sp.get_size() == sp2.get_size() and sp.get_width() == t.w * 4, "splat maps are splat_scale x the height raster")
	for s in SAMPLES:
		var ok := absf(t.height(s[0], s[1]) - s[2]) < 1e-9 and absf(t.depth(s[0], s[1]) - s[3]) < 1e-9 \
			and absf(t.slope_deg(s[0], s[1]) - s[4]) < 1e-9 and absf(t.water_mult(s[0], s[1]) - s[5]) < 1e-9
		_check(ok, "terrain sample at (%s, %s) equals server" % [s[0], s[1]])
	_check(t.swimming(60, 100) and not t.swimming(130.19, 129.74) and t.depth(66.42, 105.02) == 0.0 and t.water_depth_raw(66.42, 105.02) > 0.5, "swim / ford / bridge deck")
	var dk := t.deck_height(66.42, 105.02)
	_check(not is_nan(dk) and absf(dk - 9.772) < 1e-6 and t.ground(66.42, 105.02) > t.height(66.42, 105.02), "bridge centre stands on the deck")
	var ax := cos(1.1839)
	var az := -sin(1.1839)
	_check(not is_nan(t.deck_height(66.42 + ax * 6.5, 105.02 + az * 6.5)) and not is_nan(t.deck_height(66.42 - ax * 6.5, 105.02 - az * 6.5)), "bridge ends are on the deck")
	_check(is_nan(t.deck_height(66.42 + ax * 8.0, 105.02 + az * 8.0)) and is_nan(t.deck_height(60, 100)) and t.ground(60, 100) == t.height(60, 100), "off the bridge the ground is the terrain")
	var cross_ok := true
	for i in 21:
		var f := -6.5 + 13.0 * i / 20.0
		var bx := 66.42 + ax * f
		var bz := 105.02 + az * f
		cross_ok = cross_ok and not t.swimming(bx, bz) and t.ground(bx, bz) >= dk - 1e-9
	_check(cross_ok, "walking across the bridge stays out of the water")
	_check(t.normal(104.4, 82.0).y < 0.99 and t.normal(104.4, 82.0).y > 0.9 and absf(t.normal(33.33, 171.9).length() - 1.0) < 1e-6, "heightmap normals")

	var region := RegionData.load_region("sample")
	_check(region.get("terrain") == "sample", "sample region has terrain")
	var col := MoveStep.build(region)
	_check(col.has("terrain") and col.terrain == t, "MoveStep.build attaches the terrain")
	for c in CASES:
		var x: float = c[1]
		var z: float = c[2]
		for _i in int(c[5]):
			var p := MoveStep.step(col, x, z, c[3], c[4], 5.0)
			x = p[0]
			z = p[1]
		_check(absf(x - c[6]) < 1e-9 and absf(z - c[7]) < 1e-9, "prediction parity: %s (%.9f, %.9f)" % [c[0], x, z])
	var plain := MoveStep.build(RegionData.load_region("greenvale"))
	_check(not plain.has("terrain"), "regions without terrain are unchanged")

	_check(t.colliders.solid_count() > 100 and t.colliders.slow(129.51, 192.39) == 0.6 and t.colliders.slow(120, 50) == 1.0, "object colliders and bush slow")

	_check(TerrainChunks.lod_for(10.0) == 0 and TerrainChunks.lod_for(100.0) == 1 and TerrainChunks.lod_for(180.0) == 2, "LOD by distance")
	var chunks := TerrainChunks.new()
	chunks.setup(t, ShaderMaterial.new(), TerrainWater.new(t))
	_check(chunks.cols == 7 and chunks.rows == 7, "200 m map = 7x7 chunks")
	var want := chunks.wanted(Vector2(100, 100))
	_check(want.size() == 49 and want[0][0] == Vector2i(3, 3) and want[0][1] == 0 and want[-1][1] >= 1, "wanted chunks sorted nearest first with LOD")
	var near_far := chunks.wanted(Vector2(8, 8))
	_check(near_far[0][0] == Vector2i(0, 0) and near_far[0][1] == 0, "focus chunk is LOD 0")
	var m0 := TerrainChunks.build_mesh(t, 0, 0, 0)
	var m2 := TerrainChunks.build_mesh(t, 0, 0, 2)
	var v0: PackedVector3Array = m0.surface_get_arrays(0)[Mesh.ARRAY_VERTEX]
	var v2: PackedVector3Array = m2.surface_get_arrays(0)[Mesh.ARRAY_VERTEX]
	_check(v0.size() == 33 * 33 + 128 and v2.size() == 9 * 9 + 32, "chunk vertex counts per LOD (grid + skirt)")
	_check(absf(v0[0].y - t.height(0, 0)) < 1e-4 and v0[33 * 33].y < v0[0].y - 1.0, "mesh heights from the heightmap, skirt below")
	var seam := true
	var a: PackedVector3Array = TerrainChunks.build_mesh(t, 1, 0, 0).surface_get_arrays(0)[Mesh.ARRAY_VERTEX]
	for j in 33:
		seam = seam and v0[j * 33 + 32].is_equal_approx(a[j * 33])
	_check(seam, "neighbouring chunks share their edge vertices")
	chunks.update_focus(Vector2(100, 100))
	_check(chunks.chunk_count() == TerrainChunks.BUILDS_PER_FRAME and chunks.lod_of(Vector2i(3, 3)) == 0, "chunk builds are budgeted per frame")
	chunks.free()

	var water := TerrainWater.new(t)
	var wm := water.build_chunk(1, 3)
	_check(wm != null and wm.get_surface_count() >= 1, "river chunk has a water surface")
	_check(water.build_chunk(6, 0) == null, "dry chunk has none")
	_check(water.bucket_at(-8.25, 60.97) < TerrainWater.FLOW_BUCKETS and water.bucket_at(100, 190) == TerrainWater.FLOW_BUCKETS, "flow bucket on the river / still elsewhere")

	var ob := {"pos": [10.0, 20.0], "y": 5.0, "yaw": PI / 2, "scale": [2.0, 1.0, 1.0]}
	var xf := TerrainProps.placement(ob)
	_check(xf.origin.is_equal_approx(Vector3(10, 5, 20)) and (xf.basis * Vector3(0, 0, 1)).is_equal_approx(Vector3(1, 0, 0)) and (xf.basis * Vector3(1, 0, 0)).is_equal_approx(Vector3(0, 0, -2)), "placement: yaw 0 front +z, forward (sin, cos), scale in local axes")
	var props := TerrainProps.new()
	props.build(t.objects)
	_check(props.individual_count + props.batched_instances == 1069, "every object is placed (%d own nodes, %d batched in %d multimeshes)" % [props.individual_count, props.batched_instances, props.multimesh_count])
	_check(props.multimesh_count < 400, "multimesh count stays small")
	props.free()

	var env := EnvironmentState.new()
	var got: Array = []
	env.time_synced.connect(func(tt: float) -> void: got.append(tt))
	env.weather_changed.connect(func(w: Dictionary) -> void: got.append(w.kind))
	env.apply_time(0.5, 7200.0, 1000000.0)
	_check(absf(env.time_at(1000000.0 + 3600000.0) - 0.0) < 1e-9 and absf(env.time_at(1000000.0 + 1800000.0) - 0.75) < 1e-9, "world_time interpolation and wrap")
	_check(env.phase_at(0.5) == "day" and env.phase_at(0.95) == "night" and env.phase_at(0.05) == "night" and env.phase_at(0.15) == "dawn" and env.phase_at(0.9) == "night" and env.phase_at(0.85) == "dusk", "phases")
	env._on_weather({"zone": "sample", "season": "winter", "kind": "snow", "intensity": 0.7, "wind": {"dir": [0.0, 1.0], "strength": 0.4}})
	_check(got == [0.5, "snow"] and env.kind() == "snow" and env.wind_dir() == Vector2(0, 1) and is_equal_approx(env.wind_strength(), 0.4), "weather signal and accessors")
	env.apply_enter({"region": "crypt", "instance": "x1"})
	_check(env.indoor and env.kind() == "clear" and env.weather.is_empty(), "instance = no weather")

	print("terrain_test: %d failure(s)" % _fails)
	quit(1 if _fails > 0 else 0)
