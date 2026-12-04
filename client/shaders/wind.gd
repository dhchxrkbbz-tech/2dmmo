class_name Wind
extends RefCounted
## Writes the global shader uniforms shared by grass, foliage_wind, terrain and water
## (declared in project.godot [shader_globals]; V-005 weather and V-004 quality presets call these).


static func set_wind(dir: Vector2, strength: float) -> void:
	RenderingServer.global_shader_parameter_set("wind_dir", dir)
	RenderingServer.global_shader_parameter_set("wind_strength", strength)


static func set_quality(level: int) -> void:
	RenderingServer.global_shader_parameter_set("fx_quality", clampi(level, 0, 2))
