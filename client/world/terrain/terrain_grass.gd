class_name TerrainGrass
extends Node3D
## Dense instanced grass (D-43, C-055): procedural blade tufts (GrassMaterial.tuft_mesh) in one MultiMesh per 16 m chunk
## around the focus, built on demand and freed beyond FREE_RADIUS. Two levels of detail: dense 5-blade tufts near the camera,
## sparse wide 3-blade tufts farther out; the shader shrinks blades to nothing at the fade distance. Where grass grows comes
## from the grass density raster, minus paths, rock, sand and snow read from the terrain splat maps (downsampled once);
## dirt weight tints the blades dry. Wind and trampling are in grass.gdshader.

const CHUNK_M := 16.0
const NEAR_M := 20.0  ## chunk-centre distance up to which the dense LOD is used
const PER_M2 := [8.0, 2.4]
const BUILD_RADIUS := 55.0
const FREE_RADIUS := 80.0
const SPLAT_PX := 768  ## splat maps are kept at this size for the placement / tint lookups
const MIN_GRASS := 0.42
const MAX_BLOCK := 0.35

var instance_count := 0
var ring := ChunkRing.new()
var _data: TerrainData
var _density: Image
var _meshes: Array = []
var _material: ShaderMaterial
var _splat: Image  ## RGBA8: grass, dirt, rock, path
var _splat2: Image  ## RGBA8: sand, snow


func setup(d: TerrainData) -> bool:
	_data = d
	_density = d.density_image()
	if _density == null:
		return false
	_splat = small_splat(d.image("splat.png"))
	_splat2 = small_splat(d.image("splat2.png"))
	_meshes = [GrassMaterial.tuft_mesh(5, 2, 0.032, 0.24, 0.48, 0.2, 11), GrassMaterial.tuft_mesh(3, 2, 0.07, 0.3, 0.55, 0.25, 12)]
	_material = GrassMaterial.make()
	ring.setup(d.size_m, d.origin_m, CHUNK_M, BUILD_RADIUS, FREE_RADIUS)
	ring.lod_fn = func(dist: float) -> int: return 0 if dist < NEAR_M else 1
	ring.build_fn = _build
	ring.free_fn = _free
	return true


static func small_splat(img: Image) -> Image:
	if img == null:
		return null
	img.convert(Image.FORMAT_RGBA8)
	img.resize(SPLAT_PX, SPLAT_PX, Image.INTERPOLATE_BILINEAR)
	return img


func material() -> ShaderMaterial:
	return _material


func update_focus(focus: Vector2, budget: StreamBudget) -> bool:
	return not _meshes.is_empty() and ring.update(focus, budget)


## Grass grows here? Splat weights: enough grass, little path / rock / sand / snow.
func grows_at(x: float, z: float) -> bool:
	if _splat == null:
		return true
	var c := _splat.get_pixel(_px(x, 0), _px(z, 1))
	if c.r < MIN_GRASS or c.b > MAX_BLOCK or c.a > MAX_BLOCK:
		return false
	if _splat2 != null:
		var c2 := _splat2.get_pixel(_px(x, 0), _px(z, 1))
		if c2.r > MAX_BLOCK or c2.g > MAX_BLOCK:
			return false
	return true


## Dry / dirt tint 0..1 at a point.
func dry_at(x: float, z: float) -> float:
	if _splat == null:
		return 0.0
	var c := _splat.get_pixel(_px(x, 0), _px(z, 1))
	return clampf(c.g * 1.4 + c.b * 0.6, 0.0, 1.0)


func _px(v: float, axis: int) -> int:
	var o := _data.origin_m[axis]
	var s := _data.size_m[axis]
	return clampi(int((v - o) / s * SPLAT_PX), 0, SPLAT_PX - 1)


func _free(_c: Vector2i, mmi: MultiMeshInstance3D) -> void:
	if mmi != null:
		instance_count -= mmi.multimesh.instance_count
		mmi.queue_free()


func _build(c: Vector2i, lod: int, old: Variant) -> MultiMeshInstance3D:
	if old != null:
		_free(c, old)
	var d := _data
	var x0 := d.origin_m.x + c.x * CHUNK_M
	var z0 := d.origin_m.y + c.y * CHUNK_M
	var size := Vector2(minf(CHUNK_M, d.origin_m.x + d.size_m.x - x0), minf(CHUNK_M, d.origin_m.y + d.size_m.y - z0))
	var rect := Rect2i(roundi((x0 - d.origin_m.x) / d.res), roundi((z0 - d.origin_m.y) / d.res), roundi(size.x / d.res), roundi(size.y / d.res))
	var crop := _density.get_region(rect.intersection(Rect2i(Vector2i.ZERO, _density.get_size())))
	var pos := GrassMaterial.positions_from_density(crop, size, d.height, PER_M2[lod], c.x * 7919 + c.y * 104729 + 1, Vector2(x0, z0), grows_at)
	if pos.is_empty():
		return null
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.mesh = _meshes[lod]
	GrassMaterial.scatter(mm, pos, c.x * 31 + c.y * 17 + 5, dry_at)
	var mmi := MultiMeshInstance3D.new()
	mmi.multimesh = mm
	mmi.material_override = _material
	mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(mmi)
	instance_count += pos.size()
	return mmi
