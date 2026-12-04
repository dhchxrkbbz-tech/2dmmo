class_name FoliageMaterial
extends RefCounted
## Swaps imported GLB materials for foliage_wind.gdshader, keeping albedo / normal / ORM textures.

const SHADER := preload("res://shaders/foliage_wind.gdshader")

static var _cache := {}


static func apply(root: Node) -> int:
	var n := 0
	if root is MeshInstance3D:
		n += _apply_mesh(root)
	for c in root.get_children():
		n += apply(c)
	return n


static func shake(root: Node, strength: float = 1.0, duration: float = 0.7) -> void:
	var meshes := _meshes(root)
	if meshes.is_empty():
		return
	for m in meshes:
		m.set_instance_shader_parameter("shake", strength)
	var tw := root.create_tween()
	tw.tween_method(func(v: float) -> void:
		for m in meshes:
			if is_instance_valid(m):
				m.set_instance_shader_parameter("shake", v), strength, 0.0, duration)


static func material_for(src: BaseMaterial3D) -> ShaderMaterial:
	if _cache.has(src):
		return _cache[src]
	var m := ShaderMaterial.new()
	m.shader = SHADER
	if src.albedo_texture:
		m.set_shader_parameter("albedo_tex", src.albedo_texture)
	m.set_shader_parameter("albedo_color", src.albedo_color)
	if src.normal_enabled and src.normal_texture:
		m.set_shader_parameter("normal_tex", src.normal_texture)
		m.set_shader_parameter("use_normal_tex", true)
		m.set_shader_parameter("normal_strength", src.normal_scale)
	var orm: Texture2D = src.ao_texture if src.ao_texture else (src.roughness_texture if src.roughness_texture else src.metallic_texture)
	if orm:
		m.set_shader_parameter("orm_tex", orm)
		m.set_shader_parameter("use_orm_tex", true)
	if src.transparency == BaseMaterial3D.TRANSPARENCY_ALPHA_SCISSOR:
		m.set_shader_parameter("alpha_cut", src.alpha_scissor_threshold)
	_cache[src] = m
	return m


static func _apply_mesh(mi: MeshInstance3D) -> int:
	var n := 0
	if mi.mesh == null:
		return 0
	for s in mi.mesh.get_surface_count():
		var src := mi.get_active_material(s)
		if src is BaseMaterial3D:
			mi.set_surface_override_material(s, material_for(src))
			n += 1
	return n


static func _meshes(root: Node) -> Array[MeshInstance3D]:
	var out: Array[MeshInstance3D] = []
	if root is MeshInstance3D:
		out.append(root)
	for c in root.get_children():
		out.append_array(_meshes(c))
	return out
