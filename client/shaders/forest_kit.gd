class_name ForestKit
extends RefCounted
## Loads the C-071a forest kit GLBs (client/assets/generated/props/prop_giant_*, prop_forest_*) and gives their
## placeholder materials the forest shaders. Pure geometry GLBs carry only material names.

const DIR := "res://assets/generated/props/"
const BARK := preload("res://shaders/forest_bark.gdshader")
const LEAF := preload("res://shaders/forest_leaf.gdshader")
const GLOW := preload("res://shaders/forest_glow.gdshader")
const SHELL := preload("res://shaders/forest_shell.gdshader")
const CRYSTAL := preload("res://shaders/crystal.gdshader")
const FOLIAGE := preload("res://shaders/foliage_wind.gdshader")
const BARK_FAR := preload("res://shaders/forest_bark_far.gdshader")

static var _mats := {}
## Trunk LODs from this index on fade (dithered) in and out; the near bark shader is too heavy for the discard path.
static var bark_fade_lod := 2
## Quality preset `tree_shadow_lod`: 0 = every LOD casts its own shadow; n > 0 = the shadow of the nearest LOD comes from LOD n (shadow-only copies), the near LOD stops casting.
static var shadow_proxy_lod := 0


static func _tex(n: String) -> Texture2D:
	return load(DIR + n) as Texture2D


static func material(mat_name: String, far := false) -> Material:
	var key := mat_name + ("_far" if far else "")
	if _mats.has(key):
		return _mats[key]
	var m := ShaderMaterial.new()
	if mat_name.begins_with("forest_bark_") or mat_name == "forest_moss":
		var kind := "furrow" if mat_name in ["forest_moss", "forest_bark_dead"] else mat_name.trim_prefix("forest_bark_")
		m.shader = BARK_FAR if far else BARK
		m.set_shader_parameter("bark_albedo", _tex("forest_bark_%s_albedo.webp" % kind))
		m.set_shader_parameter("bark_normal", _tex("forest_bark_%s_normal.webp" % kind))
		m.set_shader_parameter("bark_orm", _tex("forest_bark_%s_orm.webp" % kind))
		m.set_shader_parameter("moss_albedo", _tex("forest_moss_albedo.webp"))
		m.set_shader_parameter("moss_normal", _tex("forest_moss_normal.webp"))
		m.set_shader_parameter("moss_orm", _tex("forest_moss_orm.webp"))
		m.set_shader_parameter("moss_only", 1.0 if mat_name == "forest_moss" else 0.0)
		if kind == "plate":
			m.set_shader_parameter("tint", Color(1.05, 1.0, 0.98))
		if mat_name == "forest_bark_dead":
			m.set_shader_parameter("tint", Color(1.05, 1.02, 0.95))
			m.set_shader_parameter("moss_world", 0.9)
	elif mat_name == "forest_leaf":
		m.shader = LEAF
		m.set_shader_parameter("atlas", _tex("forest_leaf_atlas.webp"))
		m.set_shader_parameter("tint", Color(0.76, 0.88, 0.8))
		m.set_shader_parameter("tint2", Color(0.92, 0.9, 0.68))
		m.set_shader_parameter("floor_light", 0.2)
	elif mat_name == "forest_shell":
		m.shader = SHELL
		m.set_shader_parameter("atlas", _tex("forest_leaf_atlas.webp"))
		m.set_shader_parameter("tint", Color(0.76, 0.88, 0.8))
		m.set_shader_parameter("tint2", Color(0.92, 0.9, 0.68))
		m.set_shader_parameter("floor_light", 0.2)
	elif mat_name == "forest_plant":
		m.shader = LEAF
		m.set_shader_parameter("atlas", _tex("forest_plants_atlas.webp"))
		m.set_shader_parameter("backlight", 0.35)
		m.set_shader_parameter("emit", 2.0)
		m.set_shader_parameter("tint", Color(1.05, 1.1, 1.0))
		m.set_shader_parameter("tint2", Color(1.0, 1.0, 0.9))
		m.set_shader_parameter("cut", 0.5)
	elif mat_name == "forest_crystal":
		m.shader = CRYSTAL
	elif mat_name == "forest_cattail":
		m.shader = FOLIAGE
		m.set_shader_parameter("albedo_tex", _tex("forest_cattail_atlas.webp"))
		m.set_shader_parameter("albedo_color", Color(0.9, 0.98, 0.88))
		m.set_shader_parameter("alpha_cut", 0.5)
		m.set_shader_parameter("trunk_sway", 0.14)
		m.set_shader_parameter("flutter_amount", 0.03)
		m.set_shader_parameter("roughness_fallback", 0.75)
		m.set_shader_parameter("translucency", 0.35)
	elif mat_name == "forest_glow":
		m.shader = GLOW
	else:
		return null
	_mats[key] = m
	return m


## Ground plants (ferns, cover, flowers, ivy, litter) fade out per instance (dithered) between these distances.
const PLANT_FADE := [70.0, 90.0]


static func apply(root: Node, far := false) -> void:
	if root is MeshInstance3D:
		var mi: MeshInstance3D = root
		if mi.mesh:
			for i in mi.mesh.get_surface_count():
				var src := mi.mesh.surface_get_material(i)
				var nm := src.resource_name if src else ""
				var m := material(nm, far)
				if m:
					mi.set_surface_override_material(i, m)
					if nm == "forest_plant" or nm == "forest_moss":
						mi.visibility_range_end = PLANT_FADE[1]
						mi.visibility_range_end_margin = PLANT_FADE[1] - PLANT_FADE[0]
						mi.visibility_range_fade_mode = GeometryInstance3D.VISIBILITY_RANGE_FADE_SELF
	for c in root.get_children():
		apply(c, far)


static func load_glb(file: String, far := false) -> Node3D:
	var ps := load(DIR + file) as PackedScene
	var n := ps.instantiate() as Node3D
	apply(n, far)
	return n


## Per part visibility ranges: [trunk_begin, trunk_end, canopy_begin, canopy_end] for LOD0, LOD1, LOD2.
## The canopy starts 24-38 m above the ground, so the full-card canopy (LOD0) is only used within 45 m.
const LOD_RANGES := [[0.0, 50.0, 0.0, 45.0], [50.0, 200.0, 45.0, 240.0], [200.0, 800.0, 240.0, 800.0]]


static func _set_range(n: Node, begin: float, end: float, fade: bool) -> void:
	if n is GeometryInstance3D:
		var g := n as GeometryInstance3D
		g.visibility_range_begin = begin
		g.visibility_range_begin_margin = 12.0 if begin > 0.0 else 0.0
		g.visibility_range_end = end
		g.visibility_range_end_margin = 12.0
		g.visibility_range_fade_mode = GeometryInstance3D.VISIBILITY_RANGE_FADE_SELF if fade else GeometryInstance3D.VISIBILITY_RANGE_FADE_DISABLED
	for c in n.get_children():
		_set_range(c, begin, end, fade)


const DECOR_PREFIXES := ["forest_root_", "forest_log_", "forest_shroom_giant_"]
const DECOR_RANGE := 380.0  ## roots, logs and giant mushrooms are big: visible far, beyond the 64 m chunk spread

## Small decoration of the starting island (crystals, swamp props): batched with kit materials, no long view range.
const KIT_PREFIXES := ["crystal_cluster_", "cattail_clump_", "lily_pads_", "snag_stump_", "bog_log_", "cave_"]

static var _tree_parts := {}


## 1..4 for the map object ids giant_tree_01..04, else 0.
static func tree_index(id: String) -> int:
	return int(id.trim_prefix("giant_tree_")) if id.begins_with("giant_tree_") else 0


## Roots, fallen logs and giant mushrooms of the forest kit (batched, forest materials, long view range).
static func is_decor(id: String) -> bool:
	for p in DECOR_PREFIXES:
		if id.begins_with(p):
			return true
	return false


## Props whose GLB materials are names resolved by material() (decor plus the small island decoration).
static func uses_kit(id: String) -> bool:
	if is_decor(id):
		return true
	for p in KIT_PREFIXES:
		if id.begins_with(p):
			return true
	return false


## Mesh parts of one tree LOD: {mesh, xf, mats, bark} per MeshInstance3D of the GLB (cached; the GLB is instanced once).
static func tree_parts(idx: int, lod: int) -> Array:
	var key := idx * 10 + lod
	if _tree_parts.has(key):
		return _tree_parts[key]
	var f := "prop_giant_tree_0%d%s.glb" % [idx, "" if lod == 0 else "_lod%d" % lod]
	var n := load_glb(f, lod >= bark_fade_lod)
	var out: Array = []
	_collect(n, Transform3D.IDENTITY, out)
	n.free()
	_tree_parts[key] = out
	return out


static func _collect(n: Node, xf: Transform3D, out: Array) -> void:
	if n is Node3D:
		xf = xf * (n as Node3D).transform
	if n is MeshInstance3D and (n as MeshInstance3D).mesh != null:
		var mi := n as MeshInstance3D
		var mats: Array = []
		for s in mi.mesh.get_surface_count():
			mats.append(mi.get_surface_override_material(s))
		out.append({"mesh": mi.mesh, "xf": xf, "mats": mats, "bark": String(mi.name).contains("bark")})
	for c in n.get_children():
		_collect(c, xf, out)


## One giant tree (1..4): trunk and canopy have separate LOD ranges; a box occluder stands in for the trunk
## (needs Viewport.use_occlusion_culling = true). Parts are built straight from the cached LOD meshes.
static func add_tree(parent: Node, idx: int, pos: Vector3, yaw := 0.0, occluder := true, scale := 1.0) -> Node3D:
	var holder := Node3D.new()
	holder.position = pos
	holder.rotation.y = yaw
	holder.scale = Vector3.ONE * scale
	for lod in 3:
		var r: Array = LOD_RANGES[lod]
		for part: Dictionary in tree_parts(idx, lod):
			var mi := MeshInstance3D.new()
			mi.mesh = part.mesh
			mi.transform = part.xf
			for s in part.mats.size():
				if part.mats[s] != null:
					mi.set_surface_override_material(s, part.mats[s])
			var rng: Vector2 = Vector2(r[0], r[1]) if part.bark else Vector2(r[2], r[3])
			_set_range(mi, rng.x, rng.y, lod >= bark_fade_lod or not part.bark)
			if lod == 0 and shadow_proxy_lod > 0:
				mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			holder.add_child(mi)
	if shadow_proxy_lod > 0:
		var near: Array = LOD_RANGES[0]
		for part: Dictionary in tree_parts(idx, shadow_proxy_lod):
			var sm := MeshInstance3D.new()
			sm.mesh = part.mesh
			sm.transform = part.xf
			sm.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_SHADOWS_ONLY
			sm.visibility_range_end = near[1] if part.bark else near[3]
			sm.visibility_range_end_margin = 12.0
			holder.add_child(sm)
	if occluder:
		var oc := OccluderInstance3D.new()
		var b := BoxOccluder3D.new()
		var w: float = [11.0, 8.0, 12.5, 6.5][idx - 1] * 0.8
		b.size = Vector3(w, 40.0, w)
		oc.occluder = b
		oc.position = Vector3(0, 20.0, 0)
		holder.add_child(oc)
	parent.add_child(holder)
	return holder
