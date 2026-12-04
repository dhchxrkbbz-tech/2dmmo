class_name TerrainWorld
extends Node3D
## Visual level of a region with a `terrain` map: LOD chunks + water, props (individual + batched) and grass.
## `update_focus` is called by the world every frame with the player's ground position.

const SHADER := preload("res://shaders/terrain.gdshader")
const REFOCUS_M := 3.0

var data: TerrainData
var chunks := TerrainChunks.new()
var props := TerrainProps.new()
var grass := TerrainGrass.new()
var material: ShaderMaterial
var _last_focus := Vector2(INF, INF)
var _pending := true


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
	props.build(d.objects)
	add_child(props)
	grass.name = "Grass"
	grass.setup(d)
	add_child(grass)
	if not props.missing.is_empty():
		push_warning("TerrainWorld: no model for %s (fallback shapes)" % [props.missing])


func update_focus(pos: Vector3) -> void:
	var f := Vector2(pos.x, pos.z)
	if not _pending and f.distance_to(_last_focus) < REFOCUS_M:
		return
	_last_focus = f
	_pending = chunks.update_focus(f)
	grass.update_focus(f)


func set_interactors(points: Array) -> void:
	if grass.material() != null:
		GrassMaterial.set_interactors(grass.material(), points)


func _make_material(d: TerrainData) -> ShaderMaterial:
	var m := ShaderMaterial.new()
	m.shader = SHADER
	for pair in [["control_a", "splat.png"], ["control_b", "splat2.png"]]:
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
