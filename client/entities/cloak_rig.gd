extends RefCounted
## Cloak object shipped inside a chest GLB: Skeleton3D ("CloakRig", bones "Cloak_0".."Cloak_N")
## re-parented to the character's upper-chest bone and driven by a SpringBoneSimulator3D.

const BONE_PREFIX := "Cloak_"
const FOLLOW_BONES := ["UpperChest", "Chest", "Spine"]
const STIFFNESS := 1.5
const DRAG := 0.35
const GRAVITY := 1.0
const RADIUS := 0.04


static func find(n: Node) -> Skeleton3D:
	if n is Skeleton3D and n.get_bone_count() > 0 and n.get_bone_name(0).begins_with(BONE_PREFIX):
		return n
	for c in n.get_children():
		var r := find(c)
		if r != null:
			return r
	return null


static func _relative(n: Node3D, top: Node) -> Transform3D:
	var t := Transform3D.IDENTITY
	var cur: Node = n
	while cur != null and cur != top:
		if cur is Node3D:
			t = (cur as Node3D).transform * t
		cur = cur.get_parent()
	return t


## Moves `cloak` (a Skeleton3D inside `inst`) onto `body`; returns the BoneAttachment3D holding it, or null.
static func attach(cloak: Skeleton3D, inst: Node, body: Skeleton3D) -> BoneAttachment3D:
	var follow := ""
	for b: String in FOLLOW_BONES:
		if body.find_bone(b) >= 0:
			follow = b
			break
	if follow == "":
		return null
	var rel := _relative(cloak, inst)
	cloak.get_parent().remove_child(cloak)
	cloak.owner = null
	var att := BoneAttachment3D.new()
	body.add_child(att)
	att.bone_name = follow
	att.add_child(cloak)
	var rest := body.get_bone_global_rest(body.find_bone(follow))
	cloak.transform = rest.affine_inverse() * rel
	_add_springs(cloak)
	return att


static func _add_springs(cloak: Skeleton3D) -> void:
	var last := cloak.get_bone_count() - 1
	for i in cloak.get_bone_count():
		if not cloak.get_bone_name(i).begins_with(BONE_PREFIX):
			continue
		last = i
	var sim := SpringBoneSimulator3D.new()
	sim.name = "CloakSpring"
	sim.setting_count = 1
	cloak.add_child(sim)
	sim.set_root_bone_name(0, cloak.get_bone_name(0))
	sim.set_end_bone_name(0, cloak.get_bone_name(last))
	sim.set_extend_end_bone(0, true)
	sim.set_end_bone_length(0, 0.15)
	sim.set_radius(0, RADIUS)
	sim.set_stiffness(0, STIFFNESS)
	sim.set_drag(0, DRAG)
	sim.set_gravity(0, GRAVITY)
