class_name TerrainData
extends RefCounted
## Generated map data (client/data/world/<map>/, synced from shared/world/<map>/) with the same height / water / slope
## queries and movement rules as the server (server/src/haelion_server/world/terrain.py). Keep both in sync.
## All maths in 64-bit floats, pixel-centre convention, bilinear sampling (shared/world/README.md).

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
var max_slope_deg := 40.0
var shore_depth := 0.1
var wade_depth := 0.9
var swim_depth := 1.2
var wade_mult := 0.6
var swim_mult := 0.7
var _height: PackedInt32Array
var _water: PackedInt32Array
var _slope: PackedInt32Array
var _decks: Array = []  # [cx, cz, half length, half width, cos, sin, deck y]


## Loaded once per map; null if the data folder is missing.
static func get_map(id: String) -> TerrainData:
	if not _cache.has(id):
		_cache[id] = load_map(id)
	return _cache[id]


static func load_map(id: String) -> TerrainData:
	var dir := DIR % id
	var meta_d := RegionData.read_json(dir + "meta.json")
	if meta_d.is_empty():
		push_error("TerrainData: %s missing (run client/sync_data.bat)" % dir)
		return null
	var rasters := {}
	for n in ["height", "water", "slope"]:
		var r := PngRaw.decode_gray(FileAccess.get_file_as_bytes(dir + n + ".png"))
		if r.is_empty() or r.w != int(meta_d.width_px) or r.h != int(meta_d.height_px):
			push_error("TerrainData: %s%s.png does not match meta.json" % [dir, n])
			return null
		rasters[n] = r.samples
	var t := TerrainData.new()
	t._init_from(id, meta_d, rasters.height, rasters.water, rasters.slope,
		RegionData.read_json(dir + "objects.json").get("objects", []), RegionData.read_json(dir + "water.json"),
		RegionData.read_json(dir + "features.json"), RegionData.read_json("res://data/balance.json").get("terrain", {}))
	return t


func _init_from(id: String, meta_d: Dictionary, height: PackedInt32Array, water_r: PackedInt32Array, slope: PackedInt32Array,
		objs: Array, water_d: Dictionary, feat: Dictionary, rules: Dictionary) -> void:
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
		_decks.append([float(b.pos[0]), float(b.pos[1]), float(b.scale[0]) * BRIDGE_LENGTH_M / 2,
			float(b.scale[2]) * BRIDGE_WIDTH_M / 2, cos(float(b.yaw)), sin(float(b.yaw)), float(b.get("deck_y", b.get("y", NAN)))])
	colliders = TerrainColliders.build(objs)


func _bilinear(arr: PackedInt32Array, x: float, z: float) -> float:
	var u := minf(maxf(x / res - 0.5, 0.0), w - 1.0)
	var v := minf(maxf(z / res - 0.5, 0.0), h - 1.0)
	var i := mini(int(u), w - 2)
	var j := mini(int(v), h - 2)
	var fu := u - i
	var fv := v - j
	var k := j * w + i
	var top := arr[k] * (1 - fu) + arr[k + 1] * fu
	var bot := arr[k + w] * (1 - fu) + arr[k + w + 1] * fu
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
	return _height[iz * w + ix]


func image(name: String) -> Image:
	var img := Image.new()
	if img.load_png_from_buffer(FileAccess.get_file_as_bytes((DIR % map_id) + name)) != OK:
		return null
	return img
