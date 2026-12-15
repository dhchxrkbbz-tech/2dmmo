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
	["wall_box", 24.0, 147.0, 0, 1, 20, 24.029162388766657, 148.9],
	["bridge_rail", 67.285, 105.37, 0.9266495157397223, 0.3759264222947599, 30, 68.67068087698448, 105.9321478732563],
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
	_check(png.w == 400 and png.depth == 16 and png.samples[0] == 5302 and png.samples[12345] == 7378 and sum == 2213978742, "16-bit PNG decode matches server decoder")
	_check(PngRaw.decode_gray(PackedByteArray([1, 2, 3])).is_empty(), "garbage is not a PNG")

	var t := TerrainData.get_map("sample")
	_check(t != null and t.w == 400 and is_equal_approx(t.size_m.x, 200.0) and t.objects.size() == 1066, "sample map loads")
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
	_check(t.swimming(60, 100) and not t.swimming(130.19, 129.74) and t.depth(67.285, 105.37) == 0.0 and t.water_depth_raw(67.285, 105.37) > 0.5, "swim / ford / bridge deck")
	var dk := t.deck_height(67.285, 105.37)
	_check(not is_nan(dk) and absf(dk - 10.902) < 1e-6 and t.ground(67.285, 105.37) > t.height(67.285, 105.37), "bridge centre stands on the deck")
	var ax := cos(1.1854)
	var az := -sin(1.1854)
	_check(not is_nan(t.deck_height(67.285 + ax * 8.7, 105.37 + az * 8.7)) and not is_nan(t.deck_height(67.285 - ax * 8.7, 105.37 - az * 8.7)), "bridge ends are on the deck")
	_check(is_nan(t.deck_height(67.285 + ax * 9.5, 105.37 + az * 9.5)) and is_nan(t.deck_height(60, 100)) and t.ground(60, 100) == t.height(60, 100), "off the bridge the ground is the terrain")
	var cross_ok := true
	for i in 21:
		var f := -8.7 + 17.4 * i / 20.0
		var bx := 67.285 + ax * f
		var bz := 105.37 + az * f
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
	var plain := MoveStep.build(RegionData.load_region("crypt_of_whispers"))
	_check(not plain.has("terrain"), "regions without terrain are unchanged")

	_check(t.colliders.solid_count() > 100 and t.colliders.slow(129.51, 192.39) == 0.6 and t.colliders.slow(120, 50) == 1.0, "object colliders and bush slow")

	_check(TerrainChunks.lod_for(10.0) == 0 and TerrainChunks.lod_for(100.0) == 1 and TerrainChunks.lod_for(180.0) == 2, "LOD by distance")
	var chunks := TerrainChunks.new()
	chunks.setup(t, ShaderMaterial.new(), TerrainWater.new(t))
	_check(chunks.ring.cols == 7 and chunks.ring.rows == 7, "200 m map = 7x7 chunks")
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
	var bud := StreamBudget.new()
	bud.start(4.0, 2)
	var pend := chunks.update_focus(Vector2(100, 100), bud)
	_check(pend and chunks.chunk_count() == 2 and chunks.lod_of(Vector2i(3, 3)) == 0, "chunk builds are budgeted per frame")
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
	props.setup(t)
	var big := StreamBudget.new()
	big.start(60000.0)
	var guard := 0
	while props.update_focus(Vector2(100, 100), big) and guard < 100:
		big.start(60000.0)
		guard += 1
	_check(props.individual_count + props.batched_instances == t.objects.size(), "every object within the build radius is placed (%d own nodes, %d batched in %d multimeshes)" % [props.individual_count, props.batched_instances, props.multimesh_count])
	_check(props.multimesh_count < 400, "multimesh count stays small")
	props.free()

	_run_binary(t)
	_run_ring()
	_run_decorate()
	_run_haelion()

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

	_run_bog()
	_run_island_decor()

	print("terrain_test: %d failure(s)" % _fails)
	quit(1 if _fails > 0 else 0)


## The raw companions sample exactly like the PNG decode.
func _run_binary(t: TerrainData) -> void:
	var ok := true
	for n in ["height", "water"]:
		var png := PngRaw.decode_gray(FileAccess.get_file_as_bytes("res://data/world/sample/%s.png" % n))
		var raw := FileAccess.get_file_as_bytes("res://data/world/sample/%s.r16" % n)
		ok = ok and raw.size() == png.samples.size() * 2
		for i in range(0, png.samples.size(), 97):
			ok = ok and raw.decode_u16(i * 2) == png.samples[i]
	var sl := PngRaw.decode_gray(FileAccess.get_file_as_bytes("res://data/world/sample/slope.png"))
	var sraw := FileAccess.get_file_as_bytes("res://data/world/sample/slope.r8")
	for i in range(0, sl.samples.size(), 97):
		ok = ok and sraw[i] == sl.samples[i]
	var hp := PngRaw.decode_gray(FileAccess.get_file_as_bytes("res://data/world/sample/height.png"))
	_check(ok and t.raw_height(37, 211) == hp.samples[211 * t.w + 37] and t.density_image() != null, "binary rasters equal the PNG decode")
	_check(t.water_any(0, 0, 399, 399) and not t.water_any(390, 0, 399, 5), "water_any row compare")


## Ring streaming with a fake camera path: no chunk built twice, far chunks freed, budget respected.
func _run_ring() -> void:
	var ring := ChunkRing.new().setup(Vector2(1536, 1536), Vector2.ZERO, 32.0, 200.0, 260.0)
	var built := {}
	var dup := 0
	ring.build_fn = func(c: Vector2i, _lod: int, _old: Variant) -> bool:
		if built.has(c):
			dup += 1
		built[c] = true
		return true
	ring.free_fn = func(c: Vector2i, _p: Variant) -> void: built.erase(c)
	var bud := StreamBudget.new()
	var worst_builds := 0
	var max_dist := 0.0
	var max_chunks := 0
	var pos := Vector2(100, 100)
	for frame in 400:
		pos += Vector2(4.5, 4.5)
		bud.start(4.0, 3)
		var before := ring.builds
		ring.update(pos, bud)
		worst_builds = maxi(worst_builds, ring.builds - before)
		max_chunks = maxi(max_chunks, ring.chunk_count())
		for c in built:
			max_dist = maxf(max_dist, ring.center(c).distance_to(pos))
	_check(dup == 0, "ring: no chunk built twice along the path")
	_check(worst_builds <= 3, "ring: per-frame budget respected (%d builds max)" % worst_builds)
	_check(max_dist <= 260.0 and max_chunks < 220, "ring: chunks are freed beyond 260 m (%d kept at most)" % max_chunks)
	for _i in 200:
		bud.start(4.0, 50)
		ring.update(pos, bud)
	var near_all := true
	for w in ring.wanted(pos):
		near_all = near_all and ring.has_chunk(w[0])
	_check(near_all and ring.frees > 0, "ring: everything inside the build radius ends up built")
	ring.clear()
	_check(built.is_empty() and ring.chunk_count() == 0, "ring: clear frees all")


## Waterfall props get the animated shader, reeds count as foliage.
func _run_decorate() -> void:
	var fall := Node3D.new()
	var mi := MeshInstance3D.new()
	var bm := BoxMesh.new()
	var src := StandardMaterial3D.new()
	src.resource_name = "waterfall_water"
	bm.material = src
	mi.mesh = bm
	fall.add_child(mi)
	var n := TerrainProps.decorate(fall, "waterfall", false)
	var mat := mi.get_surface_override_material(0)
	_check(n == 1 and mat is ShaderMaterial and (mat as ShaderMaterial).shader == WaterfallMaterial.SHADER, "waterfall prop gets the waterfall shader")
	fall.free()
	_check(TerrainProps.is_wind({"id": "reeds_01", "kind": "decor"}) and TerrainProps.is_wind({"id": "tree_oak", "kind": "tree"}) and not TerrainProps.is_wind({"id": "rock_small", "kind": "rock"}), "reeds count as wind foliage")
	var reeds := Node3D.new()
	var rm := MeshInstance3D.new()
	var rb := BoxMesh.new()
	rb.material = StandardMaterial3D.new()
	rm.mesh = rb
	reeds.add_child(rm)
	var rn := TerrainProps.decorate(reeds, "reeds_01", TerrainProps.is_wind({"id": "reeds_01", "kind": "decor"}))
	_check(rn == 1 and rm.get_surface_override_material(0) is ShaderMaterial, "reeds get the foliage wind material")
	reeds.free()


## The 1.5 km map: binary load, chunk index, bridge deck from a / b / width, and the load + chunk build cost.
func _run_haelion() -> void:
	var t0 := Time.get_ticks_msec()
	var t := TerrainData.get_map("haelion")
	var load_ms := Time.get_ticks_msec() - t0
	_check(t != null and t.w == 1536 and t.objects.size() > 30000, "haelion loads (%d ms)" % load_ms)
	if t == null:
		return
	var idx := 0
	for k in t.obj_chunks:
		idx += t.obj_chunks[k].size()
	_check(idx == t.objects.size() and t.obj_chunk_m == 64.0, "objects_chunks.json indexes every object")
	var great: Dictionary = t.water.bridges[0]
	var dk := t.deck_height(great.pos[0], great.pos[1])
	_check(absf(dk - float(great.deck_y)) < 1e-9 and t.depth(great.pos[0], great.pos[1]) == 0.0 and t.water_depth_raw(great.pos[0], great.pos[1]) > 0.5, "great bridge deck from a / b / width")
	var ws := TerrainWorld.new()
	var tm := Time.get_ticks_usec()
	var hmat := ws._make_material(t)
	for pn in ["control_a", "control_b"]:
		var ct: Texture2D = hmat.get_shader_parameter(pn)
		var cimg: Image = ct.get_image() if ct != null else null
		_check(ct is CompressedTexture2D and cimg != null and cimg.get_format() == Image.FORMAT_BPTC_RGBA and cimg.has_mipmaps() and ct.get_width() == 3072, "haelion %s is BC7 with mipmaps" % pn)
	_check(t.image("splat.png") != null, "haelion splat.png still decodes (sample path)")
	var mat_ms := (Time.get_ticks_usec() - tm) / 1000.0
	var cm := Time.get_ticks_usec()
	var worst := 0.0
	for c in [Vector2i(21, 40), Vector2i(26, 41), Vector2i(10, 10)]:
		var a := Time.get_ticks_usec()
		TerrainChunks.build_mesh(t, c.x, c.y, 0)
		worst = maxf(worst, (Time.get_ticks_usec() - a) / 1000.0)
	var wm := Time.get_ticks_usec()
	var water := TerrainWater.new(t)
	water.build_chunk(26, 41)
	var water_ms := (Time.get_ticks_usec() - wm) / 1000.0
	print("INFO haelion: material %.0f ms, LOD0 mesh worst %.2f ms, river water chunk %.2f ms (%d ms total)" % [mat_ms, worst, water_ms, (Time.get_ticks_usec() - cm) / 1000])
	ws.free()

	var tw := TerrainWorld.new()
	var ts := Time.get_ticks_msec()
	tw.setup(t)
	root.add_child(tw)
	var setup_ms := Time.get_ticks_msec() - ts
	var times: Array = []
	var focus := Vector3(700, 0, 1327)
	for frame in 240:
		focus.x += 0.6 if frame > 60 else 0.0
		var a := Time.get_ticks_usec()
		tw.update_focus(focus)
		times.append((Time.get_ticks_usec() - a) / 1000.0)
	for fi in times.size():
		if times[fi] > 12.0:
			print("INFO slow frame %d: %.1f ms" % [fi, times[fi]])
	var steady: Array = times.slice(100)
	steady.sort()
	var first := times.duplicate()
	first.sort()
	print("INFO haelion streaming: setup %d ms, per-frame update max %.1f ms, steady-state p50 %.2f / max %.2f ms, chunks %d terrain / %d props / %d grass, %d own nodes + %d batched" % [setup_ms, first[-1], steady[steady.size() / 2], steady[-1], tw.chunks.chunk_count(), tw.props.ring.chunk_count(), tw.grass.ring.chunk_count(), tw.props.individual_count, tw.props.batched_instances])
	_check(tw.chunks.chunk_count() > 50 and tw.props.ring.chunk_count() > 10 and tw.grass.ring.chunk_count() > 0 and steady[-1] < 20.0, "streaming around the city spawn builds terrain, props and grass within the frame budget (the first use of a model GLB may spike)")
	tw.queue_free()


## Bog polygons from features.json bake into an R8 mask (1 px per 2 m); no bogs -> no mask and bog_on stays 0.
func _run_bog() -> void:
	var poly := [[10.0, 10.0], [50.0, 10.0], [50.0, 30.0], [10.0, 30.0]]
	var img := TerrainBog.build_mask([{"id": "b1", "poly": poly}], Vector2.ZERO, Vector2(100, 100))
	_check(img != null and img.get_width() == 50 and img.get_height() == 50 and img.get_format() == Image.FORMAT_R8, "bog mask is 1 px per 2 m")
	_check(img != null and img.get_pixel(15, 10).r > 0.9 and img.get_pixel(40, 20).r < 0.1 and img.get_pixel(4, 4).r < 0.1, "bog mask is set inside the polygon only")
	_check(TerrainBog.build_mask([], Vector2.ZERO, Vector2(100, 100)) == null and TerrainBog.build_mask([{"id": "x", "poly": [[0, 0], [1, 1]]}], Vector2.ZERO, Vector2(100, 100)) == null, "no usable bog polygon: no mask")
	var m := ShaderMaterial.new()
	m.shader = load("res://shaders/terrain.gdshader")
	_check(TerrainBog.apply(m, {"bogs": [{"id": "b1", "poly": poly}]}, Vector2.ZERO, Vector2(100, 100)) and m.get_shader_parameter("bog_on") == 1.0 and m.get_shader_parameter("bog_mask") is Texture2D, "bog mask reaches the terrain material")
	_check(not TerrainBog.apply(m, {}, Vector2.ZERO, Vector2(100, 100)) and m.get_shader_parameter("bog_on") == 0.0, "features without bogs switch the tint off")


## Island decoration: crystals get the crystal shader, cattails the foliage wind shader with alpha cut, crystal ids become light sources.
func _run_island_decor() -> void:
	_check(ForestKit.uses_kit("crystal_cluster_b") and ForestKit.uses_kit("lily_pads_a") and ForestKit.uses_kit("bog_log_a") and ForestKit.uses_kit("forest_log_a") and not ForestKit.uses_kit("reeds_01"), "island decoration ids use the kit materials")
	var c := ForestKit.material("forest_crystal") as ShaderMaterial
	var t := ForestKit.material("forest_cattail") as ShaderMaterial
	_check(c != null and c.shader.get_shader_uniform_list().size() > 3 and t != null and t.get_shader_parameter("alpha_cut") == 0.5 and ForestKit.material("forest_bark_dead") != null, "crystal, cattail and dead-wood materials resolve")
	for id in ["crystal_cluster_a", "crystal_cluster_b", "crystal_cluster_c"]:
		_check(ForestLights.SOURCES.has(id), id + " is a light source")
	var fl := ForestLights.new()
	var d := TerrainData.new()
	for i in 8:
		d.objects.append({"id": "crystal_cluster_a", "pos": [float(i), 0.0], "y": 0.0})
	d.objects.append({"id": "lantern_post", "pos": [100.0, 0.0], "y": 0.0})
	fl.setup(d)
	fl.set_count(4)
	fl.follow(Vector3.ZERO)
	fl._assign()
	var crystals := 0
	var lamps := 0
	for p: Dictionary in fl._pool:
		if p.src >= 0:
			if fl._sources[p.src].crystal:
				crystals += 1
			else:
				lamps += 1
	_check(crystals == 2 and lamps == 1 and fl._pool.filter(func(p: Dictionary) -> bool: return p.src >= 0).size() == 3, "crystal lights take at most half of the pool and leave room for lamps")
	fl.free()
