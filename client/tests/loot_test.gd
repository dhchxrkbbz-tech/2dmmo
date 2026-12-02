extends SceneTree
## Unit tests: godot --headless --path client -s res://tests/loot_test.gd

var _fails := 0


func _check(ok: bool, what: String) -> void:
	print(("PASS " if ok else "FAIL ") + what)
	if not ok:
		_fails += 1


func _init() -> void:
	var p := LootPick.parse({"id": 5, "kind": "loot", "proto": "sword_t1", "rarity": "epic", "pos": [3.5, -2.0], "hp": 1})
	_check(p.proto == "sword_t1" and p.rarity == "epic" and p.pos == Vector2(3.5, -2.0), "parse full loot ent")
	var g := LootPick.parse({"id": 6, "proto": "gold", "pos": [0, 0]})
	_check(g.rarity == "common", "missing rarity defaults to common")
	_check(not LootPick.parse({"id": 5}).has("pos"), "delta without pos")

	var loots := {1: Vector2(0, 0), 2: Vector2(1.0, 0), 3: Vector2(10, 10)}
	_check(LootPick.hover_id(loots, Vector2(0.8, 0.0)) == 2, "hover picks closest within radius")
	_check(LootPick.hover_id(loots, Vector2(5, 5)) == -1, "hover none")
	_check(LootPick.hover_id({}, Vector2.ZERO) == -1, "hover empty")
	_check(LootPick.nearest_in_range(loots, Vector2(1.4, 0), 3.0) == 2, "nearest in range")
	_check(LootPick.nearest_in_range(loots, Vector2(-9, -9), 3.0) == -1, "nothing in range")
	_check(is_equal_approx(LootPick.pickup_range(), 3.0), "pickup range from balance")

	var bag := LootView.new()
	bag.setup("sword_t1", "legendary")
	_check(bag.color == ItemInfo.rarity_color("legendary") and bag.title() == str(GameData.items().bases.sword_t1.name), "item view color/title")
	_check(not bag.label_visible(), "label hidden by default")
	bag.set_label_visible(true)
	_check(bag.label_visible(), "label toggles")
	var gold := LootView.new()
	gold.setup("gold", "common")
	_check(gold.title() == "Gold" and gold.get_child_count() >= 3, "gold view")
	_check(LootView.model_path("enhance_shard") == "res://assets/generated/props/material_enhance_shard.glb", "model path from item data")
	_check(LootView.model_path("sword_t1") == "res://assets/generated/props/prop_loot_bag.glb", "gear without ground prop uses loot bag")
	_check(LootView.model_path("gold") == "res://assets/generated/props/prop_gold_pile.glb", "gold uses coin pile")
	quit(1 if _fails > 0 else 0)
