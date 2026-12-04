extends SceneTree
## Unit tests: godot --headless --path client -s res://tests/craft_test.gd

var _fails := 0


class FakeNet:
	extends Node
	var log := []

	func request_errors(t: String, d: Dictionary, _cb: Callable, _ttl: int = 0) -> void:
		log.append([t, d])


func _check(ok: bool, what: String) -> void:
	print(("PASS " if ok else "FAIL ") + what)
	if not ok:
		_fails += 1


func _init() -> void:
	var recipes := GameData.recipes()
	var dust: Dictionary = recipes.bone_to_dust
	var bag: Array = [null, {"uid": 1, "base": "bone_dust", "qty": 6}, {"uid": 2, "base": "bone_dust", "qty": 5}, {"uid": 3, "base": "sword_t1", "qty": 1}]
	_check(Crafting.count_of(bag, "bone_dust") == 11 and Crafting.count_of(bag, "wolf_pelt") == 0, "count over stacks")
	var m := Crafting.materials(dust, bag, 1)
	_check(m.size() == 1 and m[0].have == 11 and m[0].need == 10, "materials have/need")
	_check(Crafting.availability(dust, bag, 5, 1).ok, "available with exact gold")
	_check(Crafting.availability(dust, bag, 4, 1).reason == "Not enough gold", "gold short")
	_check(Crafting.availability(dust, bag, 99, 1, 2).reason == "Missing materials", "qty 2 needs 20 dust")
	_check(Crafting.availability(recipes.pelt_jerkin, bag, 999, 3).reason == "Requires level 4", "level gate")
	_check(Crafting.availability(recipes.pelt_jerkin, bag, 999, 4).reason == "Missing materials", "missing materials")
	_check(Crafting.is_bulk(dust) and not Crafting.is_bulk(recipes.pelt_jerkin), "bulk only for material results")
	_check(Crafting.offered(["shard_press", "nope", "bone_to_dust"], recipes).map(func(r: Dictionary) -> String: return r.id) == ["shard_press", "bone_to_dust"], "offered skips unknown ids")
	_check(Crafting.result_item(recipes.greaves_of_the_pack).rarity == "rare" and Crafting.result_item(recipes.pelt_jerkin).rarity == "rare", "result rarity")

	var state := PlayerState.new()
	state.level = 1
	state.apply_inventory({"gold": 5, "bag": bag.slice(0, 3), "equip": {}})
	var net := FakeNet.new()
	var errors := []
	var panel := CraftPanel.new()
	root.add_child(panel)
	panel.setup(state, net, func(t: String) -> void: errors.append(t))
	panel.show_recipes(7, ["bone_to_dust", "shard_press"])
	_check(panel.can_craft("bone_to_dust") and not panel.can_craft("shard_press"), "buttons follow availability")
	panel.craft("bone_to_dust")
	_check(net.log == [["craft", {"recipe": "bone_to_dust"}]], "craft request without qty")
	state.apply_inventory({"gold": 0, "bag": [], "equip": {}})
	_check(not panel.can_craft("bone_to_dust"), "button disables after materials are gone")
	var uids := []
	state.craft_done.connect(func(_r: String, u: Array) -> void: uids.append(u))
	state.apply_event({"k": "craft", "recipe": "bone_to_dust", "uids": [9]})
	_check(uids == [[9]] and panel.result_text() == "Crafted: Grind Bone Dust into Arcane Dust", "craft event feedback")
	panel.queue_free()
	quit(1 if _fails > 0 else 0)
