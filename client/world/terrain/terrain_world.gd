class_name TerrainWorld
extends Node3D
## Visual level of a region with a `terrain` map: LOD chunks + water, props (individual + batched) and grass.
## `update_focus` is called by the world every frame with the player's ground position.

const SHADER := preload("res://shaders/terrain.gdshader")
## Maps whose splat PNGs are imported VRAM-compressed (BC7, mipmaps) via the .import next to them; others decode at runtime.
const IMPORTED_SPLAT_MAPS := ["haelion"]
## Maps whose ground cover is the forest undergrowth (ForestUndergrowth) instead of blade grass.
const FOREST_MAPS := ["forest_isle"]
const REFOCUS_M := 3.0
const NEAR_TERRAIN_M := 200.0  ## terrain beyond this streams after the near props and grass (500 m view, C-052)
const PROPS_SIGNAL_MS := 500
const SKIRT_M := 3000.0  ## sea radius around the map centre (the camera far plane is 700 m)

signal props_changed  ## streamed props were added / removed (rebind occluder fade and prop physics)

var budget := StreamBudget.new()
var data: TerrainData
var chunks := TerrainChunks.new()
var props := TerrainProps.new()
var grass := TerrainGrass.new()
var undergrowth := ForestUndergrowth.new()
var lights := ForestLights.new()
var ambience := Ambience.new()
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
	WaterMaterial.dusk = d.map_id in FOREST_MAPS
	material = _make_material(d)
	chunks.name = "Chunks"
	chunks.setup(d, material, TerrainWater.new(d))
	add_child(chunks)
	props.name = "Props"
	props.setup(d)
	props.changed.connect(_on_props_changed)
	add_child(props)
	if d.map_id in FOREST_MAPS:
		undergrowth.name = "Undergrowth"
		undergrowth.setup(d)
		add_child(undergrowth)
		lights.name = "Lights"
		lights.setup(d)
		add_child(lights)
		ambience.name = "Ambience"
		ambience.setup(d, RegionData.read_json("res://assets/audio/manifest.json").get("ambience", {}), true)
		add_child(ambience)
	else:
		grass.name = "Grass"
		grass.setup(d)
		add_child(grass)
	if d.decks != null:
		add_child(DeckView.build(d.decks))
	_add_sea_skirt(d)


## Flat sea from the coast polygon (water.json `sea.coast`) out to SKIRT_M, 0.15 m under the sea level, same water
## material as the in-map sea: the island is ringed by water to the horizon instead of void, also where the streamed
## chunks (water.png) are not built yet. The streamed sea surface sits above it and hides it.
func _add_sea_skirt(d: TerrainData) -> void:
	if not d.water.has("sea"):
		return
	var y := float(d.water.sea.level) - 0.15
	var coast: Array = d.water.sea.coast
	var c := d.origin_m + d.size_m * 0.5
	var verts := PackedVector3Array()
	for i in coast.size():
		var p: Array = coast[i]
		var q: Array = coast[(i + 1) % coast.size()]
		var a := Vector3(p[0], y, p[1])
		var a2 := Vector3(q[0], y, q[1])
		var dir := Vector3(p[0] - c.x, 0, p[1] - c.y).normalized()
		var dir2 := Vector3(q[0] - c.x, 0, q[1] - c.y).normalized()
		var b := Vector3(c.x, y, c.y) + dir * SKIRT_M
		var b2 := Vector3(c.x, y, c.y) + dir2 * SKIRT_M
		verts.append_array(PackedVector3Array([a, b, a2, a2, b, b2]))
	var norms := PackedVector3Array()
	norms.resize(verts.size())
	norms.fill(Vector3.UP)
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = verts
	arrays[Mesh.ARRAY_NORMAL] = norms
	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	mesh.surface_set_material(0, WaterMaterial.make_sea())
	var mi := MeshInstance3D.new()
	mi.name = "SeaSkirt"
	mi.mesh = mesh
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	mi.custom_aabb = AABB(Vector3(c.x - SKIRT_M, y - 1.0, c.y - SKIRT_M), Vector3(2.0 * SKIRT_M, 2.0, 2.0 * SKIRT_M))
	add_child(mi)


## Streams terrain, water, props and grass around the focus within one shared per-frame budget (StreamBudget).
func update_focus(pos: Vector3) -> void:
	var f := Vector2(pos.x, pos.z)
	lights.follow(pos)
	ambience.follow(pos)
	_emit_props_changed()
	if not _pending and f.distance_to(_last_focus) < REFOCUS_M:
		return
	_last_focus = f
	budget.start()
	chunks.ring.build_radius = NEAR_TERRAIN_M
	_pending = chunks.update_focus(f, budget)
	_pending = grass.update_focus(f, budget) or _pending
	_pending = undergrowth.update_focus(f, budget) or _pending
	_pending = props.update_focus(f, budget) or _pending
	chunks.ring.build_radius = TerrainChunks.BUILD_RADIUS
	_pending = chunks.update_focus(f, budget) or _pending


## `props_changed` fires at most every PROPS_SIGNAL_MS: rebinding the tagged props walks the whole level tree.
func _on_props_changed() -> void:
	_props_dirty = true


func _emit_props_changed() -> void:
	if _props_dirty and Time.get_ticks_msec() - _last_props_signal >= PROPS_SIGNAL_MS:
		_props_dirty = false
		_last_props_signal = Time.get_ticks_msec()
		props_changed.emit()


## Quality preset: forest undergrowth density, the number of real lamp lights and the giant-tree shadow LOD.
func apply_quality(q: Dictionary) -> void:
	undergrowth.set_density_scale(float(q.under))
	ForestKit.shadow_proxy_lod = int(q.get("tree_shadow_lod", 0))
	LevelBuilder.soft_shadows = bool(q.get("soft_shadows", true))
	LevelBuilder.soft_range = float(q.get("soft_range", 0.0))
	lights.set_count(int(q.lights) if data.map_id in FOREST_MAPS else 0)


func set_interactors(points: Array) -> void:
	if grass.material() != null:
		GrassMaterial.set_interactors(grass.material(), points)


func _make_material(d: TerrainData) -> ShaderMaterial:
	var m := ShaderMaterial.new()
	m.shader = SHADER
	for pair in [["control_a", "splat.png"], ["control_b", "splat2.png"]]:
		var path: String = RegionData.data_path("world/%s/" % d.map_id) + pair[1]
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
	if d.water.has("sea"):  # the sea ring ends the map: no sinking / fading border, the sea floor stays
		m.set_shader_parameter("edge_drop_m", 0.0)
		m.set_shader_parameter("edge_fade_m", 1.0)
	if d.map_id in FOREST_MAPS:
		TerrainBog.apply(m, d.features, d.origin_m, d.size_m)
	TerrainLayers.apply(m, d.map_id)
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
