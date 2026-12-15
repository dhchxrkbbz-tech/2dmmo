class_name CapitalKit
extends RefCounted
## The tree capital of the forest map (C-071): city groups (c<band><sector>), satellite trees (sat<N>), main trunk and
## canopy, exported by tools/blender/hae/forest_capital.py as prop_capital_*.glb with vertex colours. Colliders and lamps
## are separate `vis: false` objects of the part file (capital_wall, capital_trunk_col, capital_lamp*).

const PREFIX := "capital_"
const NON_VISUAL := ["capital_wall", "capital_trunk_col", "capital_lamp", "capital_lamp_big"]
const SURFACE := preload("res://shaders/capital_surface.gdshader")
const TEXTURED := {"capital_wood": "wood", "capital_plaster": "plaster", "capital_roof": "roof", "capital_metal": "metal"}
const GLOW := preload("res://shaders/capital_glow.gdshader")
const VIEW_RANGE := 900.0
const CITY_RANGE := 700.0
## Satellite trees: the full model up to this distance, the `_lod1` model (about a quarter of the triangles) beyond it.
const SAT_LOD_RANGE := 150.0

static var _mats := {}


static func is_capital(id: String) -> bool:
	return id.begins_with(PREFIX) and not id in NON_VISUAL


static func material(mat_name: String) -> Material:
	if _mats.has(mat_name):
		return _mats[mat_name]
	var m: Material = ForestKit.material(mat_name)
	if m == null:
		if TEXTURED.has(mat_name):
			var kind: String = TEXTURED[mat_name]
			var tm := ShaderMaterial.new()
			tm.shader = SURFACE
			for part in ["albedo", "normal", "orm"]:
				tm.set_shader_parameter(part + "_tex", load(ForestKit.DIR + "capital_%s_%s.webp" % [kind, part]))
			tm.set_shader_parameter("metal", 0.7 if kind == "metal" else 0.0)
			m = tm
		elif mat_name == "capital_glow":
			var sm := ShaderMaterial.new()
			sm.shader = GLOW
			m = sm
		else:
			var st := StandardMaterial3D.new()
			st.vertex_color_use_as_albedo = true
			st.roughness = 0.88
			st.cull_mode = BaseMaterial3D.CULL_DISABLED if mat_name == "capital_cloth" else BaseMaterial3D.CULL_BACK
			m = st
	_mats[mat_name] = m
	return m


## A prop model with the capital materials and view ranges (trunk / canopy are seen from the whole island).
static func instance(scene: PackedScene, id: String) -> Node3D:
	var model := scene.instantiate() as Node3D
	var far := VIEW_RANGE if id in ["capital_trunk", "capital_canopy"] else CITY_RANGE
	var lod: PackedScene = LevelBuilder._scene(LevelBuilder.PROP_DIR % (id + "_lod1")) if id.begins_with("capital_sat") else null
	if lod == null:
		_apply(model, far)
		return model
	var holder := Node3D.new()
	_apply(model, SAT_LOD_RANGE)
	var far_model := lod.instantiate() as Node3D
	_apply(far_model, far, SAT_LOD_RANGE)
	holder.add_child(model)
	holder.add_child(far_model)
	return holder


static func _apply(n: Node, far: float, near := 0.0) -> void:
	if n is MeshInstance3D:
		var mi: MeshInstance3D = n
		if mi.mesh:
			for i in mi.mesh.get_surface_count():
				var src := mi.mesh.surface_get_material(i)
				var m := material(src.resource_name if src else "")
				if m:
					mi.set_surface_override_material(i, m)
		mi.visibility_range_end = far
		mi.visibility_range_end_margin = 24.0
		mi.visibility_range_fade_mode = GeometryInstance3D.VISIBILITY_RANGE_FADE_DISABLED
	for c in n.get_children():
		_apply(c, far, near)
