class_name TerrainData
extends RefCounted
## Generated map data (client/data/world/<map>/, synced from shared/world/<map>/) with the same height / water / slope
## queries and movement rules as the server (server/src/haelion_server/world/terrain.py). Keep both in sync.
## All maths in 64-bit floats, pixel-centre convention, bilinear sampling (shared/world/README.md).
## Rasters are read from the raw little-endian companions (height.r16, water.r16, slope.r8, grass.r8) as one byte copy
## and sampled in place (decode_u16); the PNGs are only the fallback when a map has no binaries.

const DIR := "res://data/world/%s/"
const BRIDGE_LENGTH_M := 4.93
const BRIDGE_WIDTH_M := 2.5

static var _cache := {}

var map_id := ""
var meta: Dictionary
var res: float
var w: int
var h: int
var size_m: Vector2
var origin_m: Vector2
var h_min: float
var h_span: float
var w_max: float
var objects: Array = []
var water: Dictionary = {}
var features: Dictionary = {}
var colliders: TerrainColliders
var decks: DeckMap  ## multi-level surfaces (decks.json), null on a map without them
var obj_chunk_m := 64.0
var obj_chunks: Dictionary = {}  ## "cx,cz" -> Array of indices into `objects` (objects_chunks.json)
var max_slope_deg := 40.0
var shore_depth := 0.1
var wade_depth := 0.9
var swim_depth := 1.2
var wade_mult := 0.6
var swim_mult := 0.7
var _height: PackedByteArray  # uint16 LE, row-major
var _water: PackedByteArray  # uint16 LE
var _slope: PackedByteArray  # uint8
var _grass: Image  # L8 density, null if the map has none
var _decks: Array = []  # [cx, cz, half length, half width, cos, sin, deck y]


## Loaded once per map; null if the data folder is missing.
static func get_map(id: String) -> TerrainData:
	if not _cache.has(id):
		_cache[id] = load_map(id)
	return _cache[id]


static func load_map(id: String) -> TerrainData:
	var dir := RegionData.data_path("world/%s/" % id)
	var meta_d := RegionData.read_json(dir + "meta.json")
	if meta_d.is_empty():
		push_error("TerrainData: %s missing (run client/sync_data.bat)" % dir)
		return null
	var w := int(meta_d.width_px)
	var h := int(meta_d.height_px)
	var rasters := {}
	for n in [["height", 2], ["water", 2], ["slope", 1], ["grass", 1]]:
		var raw := _load_raster(dir, n[0], n[1], w, h)
		if raw.is_empty() and n[0] != "grass":
			push_error("TerrainData: %s%s raster missing or does not match meta.json" % [dir, n[0]])
			return null
		rasters[n[0]] = raw
	var t := TerrainData.new()
	t._init_from(id, meta_d, rasters.height, rasters.water, rasters.slope,
		RegionData.read_json(dir + "objects.json").get("objects", []), RegionData.read_json(dir + "water.json"),
		RegionData.read_json(dir + "features.json"), RegionData.read_json("res://data/balance.json").get("terrain", {}),
		DeckMap.load_map(id))
	if not rasters.grass.is_empty():
		t._grass = Image.create_from_data(w, h, false, Image.FORMAT_L8, rasters.grass)
	t._index_objects(RegionData.read_json(dir + "objects_chunks.json"))
	return t


## Raster bytes (w * h * bytes_per_sample, little-endian): the raw companion, else the PNG re-encoded; empty when
## neither exists or the size is wrong.
static func _load_raster(dir: String, name: String, bytes_per: int, w: int, h: int) -> PackedByteArray:
	var raw := FileAccess.get_file_as_bytes(dir + name + (".r16" if bytes_per == 2 else ".r8"))
	if raw.is_empty():
		var r := PngRaw.decode_gray(FileAccess.get_file_as_bytes(dir + name + ".png"))
		if r.is_empty() or r.w != w or r.h != h:
			return PackedByteArray()
		raw.resize(w * h * bytes_per)
		for i in r.samples.size():
			if bytes_per == 2:
				raw.encode_u16(i * 2, r.samples[i])
			else:
				raw[i] = r.samples[i]
	return raw if raw.size() == w * h * bytes_per else PackedByteArray()


## objects_chunks.json (64 m cells -> object indices); built from `objects` when the file is missing.
func _index_objects(idx: Dictionary) -> void:
	if idx.has("chunks"):
		obj_chunk_m = float(idx.chunk_m)
		obj_chunks = idx.chunks
		return
	for i in objects.size():
		var ob: Dictionary = objects[i]
		var key := "%d,%d" % [floori(ob.pos[0] / obj_chunk_m), floori(ob.pos[1] / obj_chunk_m)]
		if not obj_chunks.has(key):
			obj_chunks[key] = []
		obj_chunks[key].append(i)


func _init_from(id: String, meta_d: Dictionary, height: PackedByteArray, water_r: PackedByteArray, slope: PackedByteArray,
		objs: Array, water_d: Dictionary, feat: Dictionary, rules: Dictionary, deck_map: DeckMap = null) -> void:
	map_id = id
	meta = meta_d
	res = float(meta_d.resolution_m)
	w = int(meta_d.width_px)
	h = int(meta_d.height_px)
	size_m = Vector2(float(meta_d.size_m[0]), float(meta_d.size_m[1]))
	var o: Array = meta_d.get("origin_m", [0.0, 0.0])
	origin_m = Vector2(float(o[0]), float(o[1]))
	h_min = float(meta_d.height_min)
	h_span = float(meta_d.height_max) - float(meta_d.height_min)
	w_max = float(meta_d.water_depth_max)
	_height = height
	_water = water_r
	_slope = slope
	objects = objs
	water = water_d
	features = feat
	max_slope_deg = float(rules.get("max_slope_deg", max_slope_deg))
	shore_depth = float(rules.get("shore_depth_m", shore_depth))
	wade_depth = float(rules.get("wade_depth_m", wade_depth))
	swim_depth = float(rules.get("swim_depth_m", swim_depth))
	wade_mult = float(rules.get("wade_mult", wade_mult))
	swim_mult = float(rules.get("swim_mult", swim_mult))
	for b in water_d.get("bridges", []):
		_decks.append(_deck_of(b))
	decks = deck_map
	colliders = TerrainColliders.build(objs, deck_map.rail_boxes() if deck_map != null else [])


## Deck rectangle of a bridge: the a-b abutment segment and `width` when present (generator >= W-007a), else the scaled model.
## [cx, cz, half length, half width, cos, sin, deck y] with the yaw convention (local x axis = (cos, -sin)).
static func _deck_of(b: Dictionary) -> Array:
	var dy := float(b.get("deck_y", b.get("y", NAN)))
	if b.has("a") and b.has("b") and b.has("width"):
		var ax := float(b.a[0])
		var az := float(b.a[1])
		var dx := float(b.b[0]) - ax
		var dz := float(b.b[1]) - az
		var len := sqrt(dx * dx + dz * dz)
		if len > 1e-9:
			return [ax + dx / 2, az + dz / 2, len / 2, float(b.width) / 2, dx / len, -dz / len, dy]
	return [float(b.pos[0]), float(b.pos[1]), float(b.scale[0]) * BRIDGE_LENGTH_M / 2, float(b.scale[2]) * BRIDGE_WIDTH_M / 2,
		cos(float(b.yaw)), sin(float(b.yaw)), dy]


func _bilinear(arr: PackedByteArray, x: float, z: float) -> float:
	var u := minf(maxf(x / res - 0.5, 0.0), w - 1.0)
	var v := minf(maxf(z / res - 0.5, 0.0), h - 1.0)
	var i := mini(int(u), w - 2)
	var j := mini(int(v), h - 2)
	var fu := u - i
	var fv := v - j
	var k := j * w + i
	var top := arr.decode_u16(k * 2) * (1 - fu) + arr.decode_u16(k * 2 + 2) * fu
	var bot := arr.decode_u16((k + w) * 2) * (1 - fu) + arr.decode_u16((k + w) * 2 + 2) * fu
	return top * (1 - fv) + bot * fv


func height(x: float, z: float) -> float:
	return h_min + _bilinear(_height, x, z) / 65535 * h_span


## Deck top height where (x, z) is on a bridge deck, else NAN.
func deck_height(x: float, z: float) -> float:
	for d in _decks:
		var dx: float = x - d[0]
		var dz: float = z - d[1]
		if absf(dx * d[4] - dz * d[5]) <= d[2] and absf(dx * d[5] + dz * d[4]) <= d[3]:
			return d[6]
	return NAN


## Where a body stands: the terrain, or the deck when on a bridge.
func ground(x: float, z: float) -> float:
	var g := height(x, z)
	var dk := deck_height(x, z)
	return g if is_nan(dk) else maxf(g, dk)


## Water depth in metres (0 = dry, and on a bridge deck).
func depth(x: float, z: float) -> float:
	for d in _decks:
		var dx: float = x - d[0]
		var dz: float = z - d[1]
		if absf(dx * d[4] - dz * d[5]) <= d[2] and absf(dx * d[5] + dz * d[4]) <= d[3]:
			return 0.0
	return _bilinear(_water, x, z) / 65535 * w_max


## Water depth from the raster only (visual surfaces; bridge decks do not remove the river underneath).
func water_depth_raw(x: float, z: float) -> float:
	return _bilinear(_water, x, z) / 65535 * w_max


func slope_deg(x: float, z: float) -> float:
	var i := mini(maxi(int(x / res), 0), w - 1)
	var j := mini(maxi(int(z / res), 0), h - 1)
	return _slope[j * w + i] / 2.0


func swimming(x: float, z: float) -> bool:
	return depth(x, z) > swim_depth


## Speed factor of the water at (x, z): flat wading factor up to wade_depth, easing to the swimming factor.
func water_mult(x: float, z: float) -> float:
	var d := depth(x, z)
	if d < shore_depth:
		return 1.0
	if d <= wade_depth:
		return wade_mult
	if d >= swim_depth:
		return swim_mult
	return wade_mult + (swim_mult - wade_mult) * (d - wade_depth) / (swim_depth - wade_depth)


## Surface normal from the heightmap (central differences over one raster cell).
func normal(x: float, z: float) -> Vector3:
	return Vector3(height(x - res, z) - height(x + res, z), 2.0 * res, height(x, z - res) - height(x, z + res)).normalized()


## Is the step walkable? Too steep (unless already on a steep slope and going downhill) or into deeper water for walkers
## that cannot swim is not.
func can_step(x0: float, z0: float, x1: float, z1: float, swim: bool) -> bool:
	var dist := sqrt((x1 - x0) * (x1 - x0) + (z1 - z0) * (z1 - z0))
	if dist < 1e-9:
		return true
	var dh := height(x1, z1) - height(x0, z0)
	if rad_to_deg(atan2(absf(dh), dist)) > max_slope_deg and not (dh <= 0 and slope_deg(x0, z0) > max_slope_deg):
		return false
	return swim or not swimming(x1, z1) or depth(x1, z1) <= depth(x0, z0)


## Movement factor at a spot: bushes and water (D-44, D-40).
func speed_mult(x: float, z: float) -> float:
	return colliders.slow(x, z) * water_mult(x, z)


## Raw rasters for the mesh builders (read-only use).
func raw_height(ix: int, iz: int) -> int:
	return _height.decode_u16((iz * w + ix) * 2)


## Is any water pixel set in the pixel rectangle [ix0, ix1] x [iz0, iz1] (clamped)? Row compares run natively.
func water_any(ix0: int, iz0: int, ix1: int, iz1: int) -> bool:
	ix0 = maxi(ix0, 0)
	iz0 = maxi(iz0, 0)
	ix1 = mini(ix1, w - 1)
	iz1 = mini(iz1, h - 1)
	if ix1 < ix0 or iz1 < iz0:
		return false
	var zeros := PackedByteArray()
	zeros.resize((ix1 - ix0 + 1) * 2)
	for j in range(iz0, iz1 + 1):
		if _water.slice((j * w + ix0) * 2, (j * w + ix1 + 1) * 2) != zeros:
			return true
	return false


## Distinct prop ids of the map's objects (meta.object_stats has them for generated maps; this is the fallback).
func objects_ids() -> Array:
	var seen := {}
	for ob in objects:
		seen[ob.id] = true
	return seen.keys()


## Grass density map (L8, one pixel per raster pixel), or null.
func density_image() -> Image:
	return _grass


func image(name: String) -> Image:
	var img := Image.new()
	if img.load_png_from_buffer(FileAccess.get_file_as_bytes(RegionData.data_path("world/%s/" % map_id) + name)) != OK:
		return null
	return img
