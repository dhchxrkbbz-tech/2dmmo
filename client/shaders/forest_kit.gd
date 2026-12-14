class_name ForestKit
extends RefCounted
## Loads the C-071a forest kit GLBs (client/assets/generated/props/prop_giant_*, prop_forest_*) and gives their
## placeholder materials the forest shaders. Pure geometry GLBs carry only material names.

const DIR := "res://assets/generated/props/"
const BARK := preload("res://shaders/forest_bark.gdshader")
const LEAF := preload("res://shaders/forest_leaf.gdshader")
const GLOW := preload("res://shaders/forest_glow.gdshader")
const SHELL := preload("res://shaders/forest_shell.gdshader")
const BARK_FAR := preload("res://shaders/forest_bark_far.gdshader")

static var _mats := {}
## Trunk LODs from this index on fade (dithered) in and out; the near bark shader is too heavy for the discard path.
static var bark_fade_lod := 2


static func _tex(n: String) -> Texture2D:
	return load(DIR + n) as Texture2D


static func material(mat_name: String, far := false) -> Material:
	var key := mat_name + ("_far" if far else "")
	if _mats.has(key):
		return _mats[key]
	var m := ShaderMaterial.new()
	if mat_name.begins_with("forest_bark_") or mat_name == "forest_moss":
		var kind := "furrow" if mat_name == "forest_moss" else mat_name.trim_prefix("forest_bark_")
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


static func _ranged(n: Node, trunk: Vector2, canopy: Vector2, bark_fade: bool) -> void:
	for c in n.get_children():
		if c is GeometryInstance3D:
			var is_bark := String(c.name).contains("bark")
			var r := trunk if is_bark else canopy
			_set_range(c, r.x, r.y, bark_fade or not is_bark)
		else:
			_ranged(c, trunk, canopy, bark_fade)


## One giant tree (1..4): trunk and canopy have separate LOD ranges; a box occluder stands in for the trunk
## (needs Viewport.use_occlusion_culling = true).
static func add_tree(parent: Node, idx: int, pos: Vector3, yaw := 0.0, occluder := true) -> Node3D:
	var holder := Node3D.new()
	holder.position = pos
	holder.rotation.y = yaw
	for lod in 3:
		var f := "prop_giant_tree_0%d%s.glb" % [idx, "" if lod == 0 else "_lod%d" % lod]
		var n := load_glb(f, lod >= bark_fade_lod)
		var r: Array = LOD_RANGES[lod]
		_ranged(n, Vector2(r[0], r[1]), Vector2(r[2], r[3]), lod >= bark_fade_lod)
		holder.add_child(n)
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
