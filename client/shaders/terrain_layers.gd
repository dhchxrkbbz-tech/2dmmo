class_name TerrainLayers
extends RefCounted
## Layer arrays for terrain.gdshader (2048 px per slice, CC0 scans graded to the nature_v2 palette).
## Order: 0 grass, 1 dirt, 2 rock, 3 path, 4 sand, 5 snow.
## Regenerate: python tools/blender/terrain_layers_cc0.py <cc0 source dir> (sources: docs/art_review/terrain/SOURCES.md),
## then godot --headless --import.

const DIR := "res://assets/generated/terrain/"
const COUNT := 6
const SIZE := 2048


static func apply(mat: ShaderMaterial) -> void:
	mat.set_shader_parameter("layer_albedo", load(DIR + "layers_albedo.webp"))
	mat.set_shader_parameter("layer_normal", load(DIR + "layers_normal.webp"))
	mat.set_shader_parameter("layer_orm", load(DIR + "layers_orm.webp"))
	mat.set_shader_parameter("macro_tex", load(DIR + "terrain_macro.png"))
