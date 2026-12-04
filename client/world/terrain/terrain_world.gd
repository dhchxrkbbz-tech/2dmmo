class_name TerrainWorld
extends Node3D
## Visual level of a region with a `terrain` map: LOD chunks + water, props (individual + batched) and grass.
## `update_focus` is called by the world every frame with the player's ground position.

const SHADER := preload("res://shaders/terrain.gdshader")
## Maps whose splat PNGs are imported VRAM-compressed (BC7, mipmaps) via the .import next to them; others decode at runtime.
const IMPORTED_SPLAT_MAPS := ["haelion"]
const REFOCUS_M := 3.0
const PROPS_SIGNAL_MS := 500

signal props_changed  ## streamed props were added / removed (rebind occluder fade and prop physics)

var budget := StreamBudget.new()
var data: TerrainData
var chunks := TerrainChunks.new()
var props := TerrainProps.new()
var grass := TerrainGrass.new()
var material: ShaderMaterial
var _last_focus := Vector2(INF, INF)
var _pending := true
var _props_dirty := false
var _last_props_signal := 0


## "Level" node for LevelBuilder.build: the terrain world below a plain Node3D (props stay direct children for the
## occluder / physics binders, which walk the level tree).
static func build_level(region: Dictionary) -> Node3D:
	var root := Node3D.new()
	root.name = "Level"
	var d := TerrainData.get_map(str(region.terrain))
	if d == null:
		return root
	var tw := TerrainWorld.new()
	tw.name = "Terrain"
	tw.setup(d)
	root.add_child(tw)
	return root


func setup(d: TerrainData) -> void:
	data = d
	material = _make_material(d)
	chunks.name = "Chunks"
	chunks.setup(d, material, TerrainWater.new(d))
	add_child(chunks)
	props.name = "Props"
	props.setup(d)
	props.changed.connect(_on_props_changed)
	add_child(props)
	grass.name = "Grass"
	grass.setup(d)
	add_child(grass)


## Streams terrain, water, props and grass around the focus within one shared per-frame budget (StreamBudget).
func update_focus(pos: Vector3) -> void:
	var f := Vector2(pos.x, pos.z)
	_emit_props_changed()
	if not _pending and f.distance_to(_last_focus) < REFOCUS_M:
		return
	_last_focus = f
	budget.start()
	_pending = chunks.update_focus(f, budget)
	_pending = props.update_focus(f, budget) or _pending
	_pending = grass.update_focus(f, budget) or _pending


## `props_changed` fires at most every PROPS_SIGNAL_MS: rebinding the tagged props walks the whole level tree.
func _on_props_changed() -> void:
	_props_dirty = true


func _emit_props_changed() -> void:
	if _props_dirty and Time.get_ticks_msec() - _last_props_signal >= PROPS_SIGNAL_MS:
		_props_dirty = false
		_last_props_signal = Time.get_ticks_msec()
		props_changed.emit()


func set_interactors(points: Array) -> void:
	if grass.material() != null:
		GrassMaterial.set_interactors(grass.material(), points)


func _make_material(d: TerrainData) -> ShaderMaterial:
	var m := ShaderMaterial.new()
	m.shader = SHADER
	for pair in [["control_a", "splat.png"], ["control_b", "splat2.png"]]:
		var path: String = TerrainData.DIR % d.map_id + pair[1]
		if d.map_id in IMPORTED_SPLAT_MAPS and ResourceLoader.exists(path):
			var tex: Texture2D = load(path)
			if tex != null:
				m.set_shader_parameter(pair[0], tex)
				continue
		var img := d.image(pair[1])
		if img != null:
			# Own texture and size (splat_scale x the height raster); the shader samples by normalised UV.
			img.generate_mipmaps()
			m.set_shader_parameter(pair[0], ImageTexture.create_from_image(img))
	m.set_shader_parameter("terrain_origin", d.origin_m)
	m.set_shader_parameter("terrain_size", d.size_m)
	TerrainLayers.apply(m)
	_rock_from_layers(m)
	return m


## terrain.gdshader's triplanar rock wants single textures; take layer 2 of the arrays.
static func _rock_from_layers(m: ShaderMaterial) -> void:
	for pair in [["layer_albedo", "rock_albedo"], ["layer_normal", "rock_normal"], ["layer_orm", "rock_orm"]]:
		var arr: Variant = m.get_shader_parameter(pair[0])
		if arr is TextureLayered and (arr as TextureLayered).get_layers() > 2:
			var img: Image = (arr as TextureLayered).get_layer_data(2)
			if img != null:
				m.set_shader_parameter(pair[1], ImageTexture.create_from_image(img))
