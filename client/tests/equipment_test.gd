extends SceneTree
## Unit tests: godot --headless --path client -s res://tests/equipment_test.gd

var _fails := 0


func _check(ok: bool, what: String) -> void:
	print(("PASS " if ok else "FAIL ") + what)
	if not ok:
		_fails += 1


func _init() -> void:
	var v := EntityView.new()
	root.add_child(v)
	v.setup("player", "warrior")
	var sk := v._skeleton
	_check(sk != null and v.gear_nodes().is_empty(), "no gear before eq")
	v.set_equipment({"weapon": "weapon_sword_t1", "offhand": "offhand_shield_t1", "helmet": "helmet_t1_a", "chest": "chest_t1_a"})
	var g := v.gear_nodes()
	_check(g.size() == 4, "four slots attached")
	_check(g.weapon is BoneAttachment3D and g.weapon.bone_name == "Socket_WeaponR" and g.weapon.get_parent() == sk, "sword on right socket")
	_check(g.offhand.bone_name == "Socket_ShieldL", "shield on left socket")
	_check(g.helmet is MeshInstance3D and g.helmet.get_parent() == sk and g.helmet.skeleton == NodePath(".."), "armor mesh on skeleton")
	_check(g.helmet.owner == null, "armor owner cleared")
	var old_helmet: Node = g.helmet
	v.set_equipment({"weapon": "weapon_staff_t2", "offhand": "offhand_quiver_t1", "helmet": "helmet_t1_a", "chest": "chest_t1_a"})
	g = v.gear_nodes()
	_check(g.helmet == old_helmet and g.chest.get_parent() == sk, "unchanged slot kept")
	_check(g.weapon.bone_name == "Socket_WeaponR" and g.offhand.bone_name == "Socket_Back", "swap staff and quiver")
	v.set_equipment({"weapon": "weapon_staff_t2", "helmet": "nope_missing"})
	g = v.gear_nodes()
	_check(g.size() == 1 and g.has("weapon"), "empty slots removed, missing model skipped")
	v.set_equipment({})
	_check(v.gear_nodes().is_empty(), "all removed")
	var mob := EntityView.new()
	root.add_child(mob)
	mob.setup("mob", "forest_wolf")
	mob.set_equipment({"weapon": "weapon_sword_t1"})
	_check(mob.gear_nodes().is_empty(), "mobs ignore eq")
	print("RESULT ", "OK" if _fails == 0 else "FAILED")
	quit(_fails)
