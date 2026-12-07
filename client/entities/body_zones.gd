extends RefCounted
## Hero body zones hidden under armor, derived from bone weights (rig bone names).

const SHADER := preload("res://shaders/body_mask.gdshader")
const TORSO := 1
const HANDS := 2
const FEET := 4
const MAX_BONES := 128
const SLOT_ZONES := {"chest": TORSO, "gloves": HANDS, "boots": FEET}
const TORSO_BONES := ["Spine", "Chest", "UpperChest", "Shoulder", "UpperArm"]
const HAND_PREFIXES := ["Hand", "Thumb", "Index", "Middle", "Ring", "Little", "Pinky"]
const FOOT_PREFIXES := ["Foot", "Toe", "Ball"]


static func zone_of_bone(bone: String) -> int:
	if bone.begins_with("Socket_"):
		return 0
	var base := bone
	for side in ["Left", "Right"]:
		if bone.begins_with(side):
			base = bone.substr(side.length())
	if base in TORSO_BONES:
		return TORSO
	for p: String in HAND_PREFIXES:
		if base.begins_with(p):
			return HANDS
	for p: String in FOOT_PREFIXES:
		if base.begins_with(p):
			return FEET
	return 0


static func mask_for(models: Dictionary) -> int:
	var m := 0
	for slot: String in SLOT_ZONES:
		if str(models.get(slot, "")) != "":
			m |= SLOT_ZONES[slot]
	return m


## Replaces the surface materials of a skinned body mesh with the zone-masking shader (same textures).
## Returns the ShaderMaterials created (empty when the mesh cannot be masked).
static func prepare(mi: MeshInstance3D, skeleton: Skeleton3D) -> Array:
	var out := []
	if mi.mesh == null or skeleton == null:
		return out
	var zones := PackedInt32Array()
	zones.resize(MAX_BONES)
	var skin := mi.skin
	if skin != null:
		for i in mini(skin.get_bind_count(), MAX_BONES):
			var bname := skin.get_bind_name(i)
			if bname == "":
				var bi := skin.get_bind_bone(i)
				bname = skeleton.get_bone_name(bi) if bi >= 0 and bi < skeleton.get_bone_count() else ""
			zones[i] = zone_of_bone(bname)
	else:
		for i in mini(skeleton.get_bone_count(), MAX_BONES):
			zones[i] = zone_of_bone(skeleton.get_bone_name(i))
	for s in mi.mesh.get_surface_count():
		var src := mi.get_active_material(s) as BaseMaterial3D
		if src == null:
			continue
		var sm := ShaderMaterial.new()
		sm.shader = SHADER
		sm.set_shader_parameter("bone_zone", zones)
		sm.set_shader_parameter("albedo_color", src.albedo_color)
		if src.albedo_texture != null:
			sm.set_shader_parameter("albedo_tex", src.albedo_texture)
		if src.normal_enabled and src.normal_texture != null:
			sm.set_shader_parameter("normal_tex", src.normal_texture)
			sm.set_shader_parameter("normal_scale", src.normal_scale)
		var orm := src.orm_texture if src.orm_texture != null else src.roughness_texture
		if orm != null:
			sm.set_shader_parameter("orm_tex", orm)
		sm.set_shader_parameter("roughness_mult", src.roughness)
		sm.set_shader_parameter("metallic_mult", src.metallic)
		mi.set_surface_override_material(s, sm)
		out.append(sm)
	return out
