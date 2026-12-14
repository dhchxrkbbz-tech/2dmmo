class_name TerrainLayers
extends RefCounted
## Layer arrays for terrain.gdshader (2048 px per slice, CC0 scans graded to the nature_v2 palette).
## Order: 0 grass, 1 dirt, 2 rock, 3 path, 4 sand, 5 snow. Maps in SETS use their own slices (forest_isle: 0 moss, 1 leaf litter,
## 2 rock, 3 dirt road, 4 wet gravel, 5 root soil; `<set>_layers_*.webp`, tile sizes in metres).
## Regenerate: python tools/blender/terrain_layers_cc0.py <cc0 source dir> (sources: docs/art_review/terrain/SOURCES.md),
## then godot --headless --import.

const DIR := "res://assets/generated/terrain/"
const COUNT := 6
const SIZE := 2048


const SETS := {"forest_isle": {"prefix": "forest_", "scale_a": Vector3(5.0, 4.0, 6.0), "scale_b": Vector3(4.0, 5.0, 5.0)}}


static func apply(mat: ShaderMaterial, map_id := "") -> void:
	var set: Dictionary = SETS.get(map_id, {})
	var prefix: String = set.get("prefix", "")
	mat.set_shader_parameter("layer_albedo", load(DIR + prefix + "layers_albedo.webp"))
	mat.set_shader_parameter("layer_normal", load(DIR + prefix + "layers_normal.webp"))
	mat.set_shader_parameter("layer_orm", load(DIR + prefix + "layers_orm.webp"))
	if not set.is_empty():
		mat.set_shader_parameter("layer_scale_a", set.scale_a)
		mat.set_shader_parameter("layer_scale_b", set.scale_b)
	mat.set_shader_parameter("macro_tex", load(DIR + "terrain_macro.png"))
