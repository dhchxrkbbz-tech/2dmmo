extends SceneTree
## Unit tests: godot --headless --path client -s res://tests/body_zones_test.gd

const BodyZones := preload("res://entities/body_zones.gd")
const CloakRig := preload("res://entities/cloak_rig.gd")

var _fails := 0


func _check(ok: bool, what: String) -> void:
	print(("PASS " if ok else "FAIL ") + what)
	if not ok:
		_fails += 1


func _cloak_skeleton() -> Skeleton3D:
	var sk := Skeleton3D.new()
	sk.name = "CloakRig"
	for i in 4:
		sk.add_bone("Cloak_%d" % i)
		if i > 0:
			sk.set_bone_parent(i, i - 1)
		sk.set_bone_rest(i, Transform3D(Basis.IDENTITY, Vector3(0, -0.2 if i > 0 else 0.0, 0)))
	sk.reset_bone_poses()
	var mi := MeshInstance3D.new()
	mi.name = "CloakMesh"
	mi.mesh = BoxMesh.new()
	sk.add_child(mi)
	return sk


func _init() -> void:
	_check(BodyZones.zone_of_bone("LeftHand") == BodyZones.HANDS and BodyZones.zone_of_bone("RightThumb1") == BodyZones.HANDS, "hand bones -> HANDS")
	_check(BodyZones.zone_of_bone("LeftFoot") == BodyZones.FEET and BodyZones.zone_of_bone("RightToes") == BodyZones.FEET, "foot bones -> FEET")
	_check(BodyZones.zone_of_bone("Chest") == BodyZones.TORSO and BodyZones.zone_of_bone("LeftUpperArm") == BodyZones.TORSO, "chest/arm bones -> TORSO")
	_check(BodyZones.zone_of_bone("Head") == 0 and BodyZones.zone_of_bone("Hips") == 0 and BodyZones.zone_of_bone("LeftLowerLeg") == 0, "head/hips/legs not zoned")
	_check(BodyZones.zone_of_bone("Socket_WeaponR") == 0, "sockets not zoned")
	_check(BodyZones.mask_for({"helmet": "h"}) == 0, "helmet hides no body zone")
	_check(BodyZones.mask_for({"chest": "c", "boots": "b"}) == (BodyZones.TORSO | BodyZones.FEET), "chest+boots mask")
	_check(BodyZones.mask_for({"gloves": "g", "chest": ""}) == BodyZones.HANDS, "gloves only mask")

	var v := EntityView.new()
	root.add_child(v)
	v.setup("player", "warrior")
	var sk := v._skeleton
	_check(v._body_mats.size() > 0, "body material converted to zone shader")
	var zones: PackedInt32Array = v._body_mats[0].get_shader_parameter("bone_zone")
	var seen := 0
	for z: int in zones:
		seen |= z
	_check(seen == (BodyZones.TORSO | BodyZones.HANDS | BodyZones.FEET), "all zones present in skin bind table")
	_check(v.zone_mask() == 0, "no mask before equipment")

	var hair := MeshInstance3D.new()
	hair.name = "Hair"
	v._model.add_child(hair)
	v._hair = hair
	v.set_equipment({"helmet": "helmet_t1_a"})
	_check(v.zone_mask() == 0 and not hair.visible, "helmet hides hair, no body zone")
	v.set_equipment({"chest": "chest_t1_a", "gloves": "gloves_t1_a", "boots": "boots_t1_a"})
	_check(hair.visible, "hair back without helmet")
	_check(v.zone_mask() == (BodyZones.TORSO | BodyZones.HANDS | BodyZones.FEET), "all zones masked")
	_check(v._body_mats[0].get_shader_parameter("hidden_mask") == v.zone_mask(), "mask pushed to shader")
	v.set_equipment({"boots": "boots_t1_a"})
	_check(v.zone_mask() == BodyZones.FEET, "only feet after unequip")
	v.set_equipment({})
	_check(v.zone_mask() == 0, "mask cleared")

	var inst := Node3D.new()
	var cloak := _cloak_skeleton()
	cloak.position = Vector3(0, 1.4, 0)
	inst.add_child(cloak)
	_check(CloakRig.find(inst) == cloak, "cloak skeleton found by bone prefix")
	var plain := Skeleton3D.new()
	plain.add_bone("Hips")
	_check(CloakRig.find(plain) == null, "plain skeleton is not a cloak")
	var att := CloakRig.attach(cloak, inst, sk)
	_check(att != null and att.get_parent() == sk and att.bone_name == "UpperChest", "cloak attached to UpperChest")
	_check(cloak.get_parent() == att, "cloak skeleton under attachment")
	var sim: SpringBoneSimulator3D = cloak.get_node_or_null("CloakSpring")
	_check(sim != null and sim.get_root_bone_name(0) == "Cloak_0" and sim.get_end_bone_name(0) == "Cloak_3", "spring chain Cloak_0..Cloak_3")
	var rest := sk.get_bone_global_rest(sk.find_bone("UpperChest"))
	_check((rest * cloak.transform).origin.is_equal_approx(Vector3(0, 1.4, 0)), "cloak keeps authored rest placement")
	var wr: WeakRef = weakref(att)
	v._free_cloak(att)
	_check(wr.get_ref() == null, "cloak freed with its attachment")
	inst.free()

	print("RESULT ", "OK" if _fails == 0 else "FAILED")
	quit(_fails)
