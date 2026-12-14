class_name ForestUndergrowth
extends Node3D
## Client-side undergrowth of the forest map (D-53..D-62): ferns, ground cover, litter, broadleaf plants and
## sparse glowing flowers / mushrooms scattered from grass.r8 (density), the splat maps and a deterministic hash, in clumps
## (smooth noise) and communities (a slow noise picks the main plant of a patch). One MultiMesh per species part and 16 m
## chunk, streamed around the focus like terrain_grass. Everything stays below knee height so no mob is ever hidden. Roads,
## decks' ground, water, steep slopes and bare rock stay clear; glowing plants prefer root soil around trunks.

const CHUNK_M := 16.0
const BUILD_RADIUS := 62.0
const FREE_RADIUS := 82.0
const CELL_M := 0.85
const MAX_ROAD := 0.12
const MAX_ROCK := 0.35
const MAX_SAND := 0.55
const MAX_SLOPE := 34.0
const GLOW_NEAR_ROOT := 0.12  ## glow chance per cell on root soil; 0.012 elsewhere
const GLOW_FAR := 0.012
## species -> [glb, size, scale jitter, fade end m, glow]. size > 0 = target height in m (plants stay ankle- to knee-high), < 0 = scale factor, 0 = kit size.
const SPECIES := {
	"fern_a": ["prop_forest_fern_a.glb", 0.55, 0.25, 52.0, false],
	"fern_b": ["prop_forest_fern_b.glb", 0.5, 0.25, 52.0, false],
	"fern_c": ["prop_forest_fern_c.glb", 0.45, 0.25, 48.0, false],
	"fern_d": ["prop_forest_fern_d.glb", 0.4, 0.25, 44.0, false],
	"broadleaf": ["prop_forest_broadleaf.glb", 0.5, 0.2, 50.0, false],
	"cover_a": ["prop_forest_cover_a.glb", -0.8, 0.25, 46.0, false],
	"cover_b": ["prop_forest_cover_b.glb", -0.8, 0.25, 46.0, false],
	"cover_c": ["prop_forest_cover_c.glb", -0.8, 0.25, 46.0, false],
	"litter_a": ["prop_forest_litter_a.glb", 0.0, 0.3, 38.0, false],
	"litter_b": ["prop_forest_litter_b.glb", 0.0, 0.3, 38.0, false],
	"flowers": ["prop_forest_flowers.glb", 0.45, 0.25, 40.0, true],
	"shroom_a": ["prop_forest_shroom_a.glb", 0.0, 0.3, 34.0, true],
	"shroom_b": ["prop_forest_shroom_b.glb", 0.0, 0.3, 34.0, true],
	"shroom_c": ["prop_forest_shroom_c.glb", 0.0, 0.3, 34.0, true],
}
## Communities picked by the patch noise (0..1 split in equal bands): the species of each, by variant.
const COMMUNITIES := [["fern_a", "fern_b", "fern_c", "fern_d"], ["cover_a", "cover_b", "cover_c", "cover_a"], ["cover_b", "cover_a", "fern_d", "cover_c"],
	["litter_a", "litter_b", "cover_c", "litter_a"], ["broadleaf", "fern_c", "fern_d", "broadleaf"]]
const GLOW_SPECIES := ["flowers", "flowers", "shroom_a", "shroom_b", "shroom_c"]

var instance_count := 0
var density_scale := 1.0  ## quality: share of the cells kept
var ring := ChunkRing.new()
var _data: TerrainData
var _density: Image
var _splat: Image
var _splat2: Image
var _clump := FastNoiseLite.new()
var _patch := FastNoiseLite.new()
var _parts := {}  ## species -> Array of {mesh, xf, size_y}


func setup(d: TerrainData) -> bool:
	_data = d
	_density = d.density_image()
	if _density == null:
		return false
	_splat = TerrainGrass.small_splat(d.image("splat.png"))
	_splat2 = TerrainGrass.small_splat(d.image("splat2.png"))
	_clump.seed = 11
	_clump.frequency = 0.16
	_patch.seed = 23
	_patch.frequency = 0.035
	ring.setup(d.size_m, d.origin_m, CHUNK_M, BUILD_RADIUS, FREE_RADIUS)
	ring.build_fn = _build
	ring.free_fn = _free
	return true


func update_focus(focus: Vector2, budget: StreamBudget) -> bool:
	return _density != null and ring.update(focus, budget)


## Quality change: the chunks around are rebuilt with the new density.
func set_density_scale(s: float) -> void:
	if is_equal_approx(s, density_scale):
		return
	density_scale = s
	ring.clear()


static func _hash(ix: int, iz: int, salt: int) -> float:
	var h := (ix * 73856093) ^ (iz * 19349663) ^ (salt * 83492791)
	h = ((h >> 13) ^ h) * 1274126177
	h = (h >> 16) ^ h
	return float(h & 0xFFFFFF) / 16777216.0


func _px(v: float, axis: int) -> int:
	return clampi(int((v - _data.origin_m[axis]) / _data.size_m[axis] * TerrainGrass.SPLAT_PX), 0, TerrainGrass.SPLAT_PX - 1)


## Part meshes of a species with the forest materials; the scale that brings the plant to its target height.
func _species(id: String) -> Dictionary:
	if _parts.has(id):
		return _parts[id]
	var spec: Array = SPECIES[id]
	var root := ForestKit.load_glb(spec[0])
	var out: Array = []
	TerrainProps.collect_parts(root, Transform3D.IDENTITY, out)
	root.free()
	var top := 0.0
	for p in out:
		top = maxf(top, (p.mesh as Mesh).get_aabb().end.y * p.xf.basis.get_scale().y)
	var fit := 1.0 if float(spec[1]) == 0.0 else (-float(spec[1]) if float(spec[1]) < 0.0 else float(spec[1]) / maxf(top, 0.01))
	_parts[id] = {"parts": out, "fit": fit}
	return _parts[id]


func _free(_c: Vector2i, payload: Variant) -> void:
	if payload != null:
		instance_count -= payload.count
		payload.node.queue_free()


func _build(c: Vector2i, _lod: int, _old: Variant) -> Variant:
	var x0 := _data.origin_m.x + c.x * CHUNK_M
	var z0 := _data.origin_m.y + c.y * CHUNK_M
	var groups := {}
	var n := int(CHUNK_M / CELL_M)
	for j in n:
		for i in n:
			var ix := c.x * n + i
			var iz := c.y * n + j
			var x := x0 + (i + _hash(ix, iz, 1)) * CELL_M
			var z := z0 + (j + _hash(ix, iz, 2)) * CELL_M
			_try_cell(groups, ix, iz, x, z)
	if groups.is_empty():
		return null
	var node := Node3D.new()
	var count := 0
	for id: String in groups:
		var xfs: Array = groups[id]
		var sp: Dictionary = _species(id)
		for part: Dictionary in sp.parts:
			var mm := MultiMesh.new()
			mm.transform_format = MultiMesh.TRANSFORM_3D
			mm.mesh = part.mesh
			mm.instance_count = xfs.size()
			for k in xfs.size():
				mm.set_instance_transform(k, xfs[k] * part.xf)
			var mmi := MultiMeshInstance3D.new()
			mmi.multimesh = mm
			mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			var fade: float = SPECIES[id][3]
			mmi.visibility_range_end = fade
			mmi.visibility_range_end_margin = 8.0
			mmi.visibility_range_fade_mode = GeometryInstance3D.VISIBILITY_RANGE_FADE_SELF
			node.add_child(mmi)
		count += xfs.size()
	add_child(node)
	instance_count += count
	return {"node": node, "count": count}


func _try_cell(groups: Dictionary, ix: int, iz: int, x: float, z: float) -> void:
	var dens := _density.get_pixel(clampi(int((x - _data.origin_m.x) / _data.res), 0, _density.get_width() - 1), clampi(int((z - _data.origin_m.y) / _data.res), 0, _density.get_height() - 1)).r
	if dens < 0.04 or _hash(ix, iz, 3) > density_scale:
		return
	var clump := smoothstep(-0.05, 0.4, _clump.get_noise_2d(x, z))
	if _hash(ix, iz, 4) > dens * clump * 1.15:
		return
	if _data.depth(x, z) > 0.0 or _data.slope_deg(x, z) > MAX_SLOPE:
		return
	var a := _splat.get_pixel(_px(x, 0), _px(z, 1))
	var b := _splat2.get_pixel(_px(x, 0), _px(z, 1))
	if a.a > MAX_ROAD or a.b > MAX_ROCK or b.r > MAX_SAND:
		return
	var id := ""
	var glow_p := GLOW_FAR + (GLOW_NEAR_ROOT - GLOW_FAR) * clampf(b.g * 1.5, 0.0, 1.0)
	if _hash(ix, iz, 5) < glow_p:
		id = GLOW_SPECIES[int(_hash(ix, iz, 6) * GLOW_SPECIES.size()) % GLOW_SPECIES.size()]
	else:
		var comm: Array = COMMUNITIES[clampi(int((_patch.get_noise_2d(x, z) * 0.5 + 0.5) * COMMUNITIES.size()), 0, COMMUNITIES.size() - 1)]
		if comm[0] == "litter_a" and a.g < 0.15:
			comm = COMMUNITIES[1]
		id = comm[int(_hash(ix, iz, 7) * 4.0) % 4]
	var spec: Array = SPECIES[id]
	var s: float = float(_species(id).fit) * (1.0 + (_hash(ix, iz, 8) - 0.5) * 2.0 * spec[2])
	var t := Transform3D(Basis(Vector3.UP, _hash(ix, iz, 9) * TAU).scaled(Vector3(s, s, s)), Vector3(x, _data.height(x, z), z))
	if not groups.has(id):
		groups[id] = []
	groups[id].append(t)
