class_name LevelBuilder
extends RefCounted
## Builds the visual level from a region JSON. Missing prop GLBs fall back to primitives
## sized from the collision shape. Collision itself lives in MoveStep, not here.

const PROP_DIR := "res://assets/generated/props/prop_%s.glb"
const TILE_DIR := "res://assets/generated/terrain/%s.glb"
const DEFAULT_GROUND := "terrain_grass_01"
const TILE_SIZE := 4.0
const ROAD_LIFT := 0.02
const GROUND_COLOR := Color(0.36, 0.5, 0.28)
const FALLBACK_COLORS := {
	"tree_oak": Color(0.3, 0.42, 0.2), "rock_large": Color(0.5, 0.48, 0.45), "ruin_wall": Color(0.55, 0.5, 0.42),
}
const WALL_TILES := ["crypt_wall", "bastion_wall", "sanctum_wall", "arena_wall"]
const WALL_TILE_LEN := 4.0
const FALLBACK_HEIGHT := {"tree_oak": 3.5, "rock_large": 1.8, "ruin_wall": 2.4}

const MESH_LOD_THRESHOLD := 4.0  ## screen-space error in px before an imported mesh drops a LOD level: far trees stay cheap at 500 m
const SHADOW_DISTANCE := 60.0
const SMALL_DECOR := ["fern", "flowers_purple", "flowers_white", "flowers_yellow", "mushroom_brown", "mushroom_red", "rock_small"]
const SMALL_VISIBLE_RANGE := 60.0
const SOFT_DECOR_PREFIXES := ["bush_", "reeds_", "cattail_", "crystal_cluster", "forest_moss_mat", "lily", "forest_shroom_c"]  ## low plants: no sun shadow and a view range on lower presets
static var soft_shadows := true  ## quality: soft decor casts a sun shadow
static var soft_range := 0.0  ## quality: soft decor view range in m (0 = unlimited)
const TREE_VISIBLE_RANGE := 520.0  ## view distance (C-052); the sun shadow ends at SHADOW_DISTANCE

## Props that glow at night: id -> [light height m, energy, range m, colour]. Joined to SkyRig's "night_light" group.
const NIGHT_LIGHTS := {
	"lantern_post": [2.4, 2.2, 7.0, Color(1.0, 0.78, 0.45)],
	"crypt_brazier": [1.1, 2.0, 6.0, Color(1.0, 0.6, 0.3)],
	"ember_brazier": [1.1, 2.0, 6.0, Color(1.0, 0.55, 0.25)],
	"wall_window": [1.6, 1.4, 5.0, Color(1.0, 0.82, 0.5)],
}

static var _scenes: Dictionary = {}


## Camera sits 12-30 m from the target, so two cascades over 60 m cover everything visible.
static func is_soft_decor(id: String) -> bool:
	for p: String in SOFT_DECOR_PREFIXES:
		if id.begins_with(p):
			return true
	return false


static func tune_sun(sun: DirectionalLight3D) -> void:
	sun.directional_shadow_mode = DirectionalLight3D.SHADOW_PARALLEL_2_SPLITS
	sun.directional_shadow_max_distance = SHADOW_DISTANCE


static func build(region: Dictionary) -> Node3D:
	if str(region.get("terrain", "")) != "":
		return TerrainWorld.build_level(region)
	var root := Node3D.new()
	root.name = "Level"
	root.add_child(_ground(region.bounds, str(region.get("ground", ""))))
	for road in region.get("roads", []):
		var strip := _road(road)
		if strip != null:
			root.add_child(strip)
	for ob in region.obstacles:
		if ob.get("visual", true):
			root.add_child(_prop(ob))
	for d in region.get("decor", []):
		root.add_child(_prop(d))
	return root


static func _tagged(n: Node3D, id: String) -> Node3D:
	if OccluderFade.is_occluder(id):
		n.set_meta(OccluderFade.META, true)
	var kind := PropPhysics.kind_of(id)
	if kind != "":
		n.set_meta(PropPhysics.META, kind)
	if NIGHT_LIGHTS.has(id):
		n.add_child(_night_light(NIGHT_LIGHTS[id]))
	return n


static func _night_light(spec: Array) -> OmniLight3D:
	var l := OmniLight3D.new()
	l.position.y = spec[0]
	l.light_energy = spec[1]
	l.omni_range = spec[2]
	l.light_color = spec[3]
	l.omni_attenuation = 1.3
	l.shadow_enabled = false
	l.visible = false
	l.add_to_group(SkyRig.NIGHT_LIGHT_GROUP)
	return l


static func _ground(b: Dictionary, tile_id: String) -> Node3D:
	var lo := Vector2(b.min[0], b.min[1])
	var hi := Vector2(b.max[0], b.max[1])
	if tile_id == "" or tile_id == "none":
		tile_id = DEFAULT_GROUND
	var tile := _tile_mesh(tile_id)
	if tile == null:
		var mi := MeshInstance3D.new()
		var pm := PlaneMesh.new()
		pm.size = hi - lo
		mi.mesh = pm
		mi.material_override = _mat(GROUND_COLOR)
		mi.position = Vector3((lo.x + hi.x) / 2, 0, (lo.y + hi.y) / 2)
		return mi
	var nx := ceili((hi.x - lo.x) / TILE_SIZE)
	var nz := ceili((hi.y - lo.y) / TILE_SIZE)
	var mm := _multimesh(tile, nx * nz)
	for ix in nx:
		for iz in nz:
			var at := Vector3(lo.x + TILE_SIZE * (ix + 0.5), 0, lo.y + TILE_SIZE * (iz + 0.5))
			mm.set_instance_transform(ix * nz + iz, Transform3D(Basis(), at))
	return _mmi(mm)


## Road strip: tiles laid from -> to, squeezed to the strip width and lifted to avoid z-fighting with the ground.
static func _road(r: Dictionary) -> Node3D:
	var tile := _tile_mesh(str(r.tile))
	var a := Vector2(r.from[0], r.from[1])
	var dir := Vector2(r.to[0], r.to[1]) - a
	var length := dir.length()
	if tile == null or length < 0.01:
		return null
	var n := ceili(length / TILE_SIZE)
	var basis := Basis(Vector3.UP, atan2(-dir.y, dir.x)) * Basis.from_scale(
		Vector3(length / (n * TILE_SIZE), 1.0, float(r.width) / TILE_SIZE))
	var mm := _multimesh(tile, n)
	for i in n:
		var c := a + dir * ((i + 0.5) / n)
		mm.set_instance_transform(i, Transform3D(basis, Vector3(c.x, ROAD_LIFT, c.y)))
	return _mmi(mm)


static func _multimesh(mesh: Mesh, count: int) -> MultiMesh:
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.mesh = mesh
	mm.instance_count = count
	return mm


static func _mmi(mm: MultiMesh) -> MultiMeshInstance3D:
	var mmi := MultiMeshInstance3D.new()
	mmi.multimesh = mm
	return mmi


static func _scene(path: String) -> PackedScene:
	if not _scenes.has(path):
		_scenes[path] = load(path) if ResourceLoader.exists(path) else null
	return _scenes[path]


static func _tile_mesh(tile_id: String) -> Mesh:
	var scene := _scene(TILE_DIR % tile_id)
	if scene == null:
		return null
	var inst := scene.instantiate()
	var found: Mesh = null
	var stack: Array = [inst]
	while not stack.is_empty() and found == null:
		var n: Node = stack.pop_back()
		if n is MeshInstance3D:
			found = (n as MeshInstance3D).mesh
		stack.append_array(n.get_children())
	inst.free()
	return found


static func _prop(ob: Dictionary) -> Node3D:
	var id: String = ob.prop
	var node := Node3D.new()
	node.position = Vector3(ob.pos[0], 0, ob.pos[1])
	var scene := _scene(PROP_DIR % id)
	if scene != null and id in WALL_TILES and ob.get("shape", "box") == "box":
		node.add_child(_wall_run(scene, ob))
		return node
	if scene != null:
		var model := scene.instantiate() as Node3D
		if id in SMALL_DECOR:
			_cull_small(model)
		model.rotation.y = float(ob.get("yaw", 0.0))
		model.scale = Vector3.ONE * float(ob.get("scale", 1.0))
		if id.begins_with("waterfall"):
			WaterfallMaterial.apply(model)
		MillSails.attach(model, id, fposmod(float(ob.pos[0]) * 0.37 + float(ob.pos[1]) * 0.61, TAU))
		node.add_child(model)
		return node
	var h: float = FALLBACK_HEIGHT.get(id, 2.0)
	var mesh: Mesh
	if ob.get("shape", "box") == "circle":
		var cm := CylinderMesh.new()
		cm.top_radius = ob.radius
		cm.bottom_radius = ob.radius
		cm.height = h
		mesh = cm
	else:
		var bm := BoxMesh.new()
		var sz: Array = ob.get("size", [1.0, 1.0])
		bm.size = Vector3(sz[0], h, sz[1])
		mesh = bm
	var mi := MeshInstance3D.new()
	mi.mesh = mesh
	mi.material_override = _mat(FALLBACK_COLORS.get(id, Color(0.5, 0.5, 0.5)))
	mi.position.y = h / 2
	node.add_child(mi)
	return node


## Ground cover casts no shadow worth a shadow-pass draw and is hidden beyond the camera's reach.
static func cull_far(n: Node, range_m: float) -> void:
	if n is GeometryInstance3D:
		(n as GeometryInstance3D).visibility_range_end = range_m
	for c in n.get_children():
		cull_far(c, range_m)


static func _cull_small(n: Node) -> void:
	if n is GeometryInstance3D:
		var g := n as GeometryInstance3D
		g.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		g.visibility_range_end = SMALL_VISIBLE_RANGE
	for c in n.get_children():
		_cull_small(c)


static func wall_tile_count(length: float) -> int:
	return maxi(1, roundi(length / WALL_TILE_LEN))


## Repeats a fixed-length wall GLB along the long axis of a box obstacle; tiles are stretched to cover it exactly.
static func _wall_run(scene: PackedScene, ob: Dictionary) -> Node3D:
	var sz: Array = ob.size
	var along_z: bool = float(sz[1]) > float(sz[0])
	var length := maxf(float(sz[0]), float(sz[1]))
	var n := wall_tile_count(length)
	var run := Node3D.new()
	run.rotation.y = float(ob.get("yaw", 0.0)) + (PI / 2 if along_z else 0.0)
	for i in n:
		var tile := scene.instantiate() as Node3D
		tile.position.x = -length / 2 + (i + 0.5) * length / n
		tile.scale.x = length / (n * WALL_TILE_LEN)
		run.add_child(tile)
	return run


static func _mat(c: Color) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.albedo_color = c
	return m
