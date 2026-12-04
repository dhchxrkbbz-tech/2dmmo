class_name TerrainLayers
extends RefCounted
## Layer arrays for terrain.gdshader. Order: 0 grass, 1 dirt, 2 rock, 3 path, 4 sand, 5 snow.
## Regenerate: blender -b --python tools/blender/terrain_layers.py -- client/assets/generated/terrain, then godot --headless --import.

const DIR := "res://assets/generated/terrain/"
const COUNT := 6


static func apply(mat: ShaderMaterial) -> void:
	mat.set_shader_parameter("layer_albedo", load(DIR + "layers_albedo.png"))
	mat.set_shader_parameter("layer_normal", load(DIR + "layers_normal.png"))
	mat.set_shader_parameter("layer_orm", load(DIR + "layers_orm.png"))
