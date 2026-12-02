extends SceneTree
## Unit tests: godot --headless --path client -s res://tests/inventory_test.gd

var _fails := 0


func _check(ok: bool, what: String) -> void:
	print(("PASS " if ok else "FAIL ") + what)
	if not ok:
		_fails += 1


func _init() -> void:
	var sword := {"uid": 1, "base": "sword_t1", "rarity": "common", "ilvl": 1, "affixes": [], "enhance": 0, "bound": true}
	var rare := {"uid": 2, "base": "sword_t2", "rarity": "rare", "ilvl": 12, "affixes": [["crit", 0.02], ["str", 3]], "enhance": 2, "bound": false}
	var ring := {"uid": 3, "base": "ring_t1_a", "rarity": "epic", "ilvl": 3, "affixes": [], "enhance": 0, "bound": false}

	_check(ItemInfo.rarity_color("common").to_html(false) == "c8c8c8" and ItemInfo.rarity_color("rare").to_html(false) == "3d7edb"
		and ItemInfo.rarity_color("epic").to_html(false) == "9b4fd6" and ItemInfo.rarity_color("legendary").to_html(false) == "e08a1e", "rarity colors")
	_check(ItemInfo.format_stat("attack", 6.0) == "+6 Attack", "int stat: " + ItemInfo.format_stat("attack", 6.0))
	_check(ItemInfo.format_stat("crit", 0.025) == "+2.5% Crit chance", "percent stat: " + ItemInfo.format_stat("crit", 0.025))
	_check(ItemInfo.format_stat("atk_speed", 0.05) == "+5% Attack speed", "percent stat whole")
	_check(ItemInfo.format_stat("attack", 6.3) == "+6.3 Attack", "fractional stat")
	_check(ItemInfo.display_name(sword) == str(GameData.items().bases.sword_t1.name) and ItemInfo.display_name(rare) == "%s +2" % str(GameData.items().bases.sword_t2.name) and ItemInfo.display_name({"base": "nope"}) == "nope", "display names")
	_check(ItemInfo.glyph(sword) == "Swd" and ItemInfo.glyph(ring) == "Rng" and ItemInfo.glyph({"base": "nope"}) == "?", "glyphs")
	_check(ItemInfo.slot_of(sword) == "weapon" and ItemInfo.slot_of(ring) == "ring", "slot_of")
	_check(ItemInfo.icon_path(sword) == "res://assets/generated/icons/sword_t1.png", "icon path")
	var base_attack := float(GameData.items().bases.sword_t2.stats.attack)
	_check(ItemInfo.base_stat_lines(rare)[0] == ItemInfo.format_stat("attack", base_attack * 1.1), "enhance scales base stats +5%/level: " + str(ItemInfo.base_stat_lines(rare)))
	_check(ItemInfo.affix_lines(rare) == ["+2% Crit chance", "+3 Strength"], "affix lines: " + str(ItemInfo.affix_lines(rare)))

	var tip := ItemInfo.tooltip_bbcode(rare, [{"id": "vanguard_t2", "count": 2, "active": [2]}], ["sword_t2", "shield_t2"])
	_check(tip.contains("3d7edb") and tip.contains("%s +2" % str(GameData.items().bases.sword_t2.name)) and tip.contains("Rare Sword") and tip.contains("Item level 12"), "tooltip header")
	_check(tip.contains("+2% Crit chance") and tip.contains("+3 Strength"), "tooltip bonus stats")
	_check(tip.contains("Vanguard (2/4)") and tip.contains("[color=#6FD16F](2) +8 Defense, +30 Health") and tip.contains("[color=#808080](4) +12 Attack, +4 Strength"), "tooltip set progress/bonuses")
	_check(tip.contains("[color=#6FD16F]  %s" % str(GameData.items().bases.shield_t2.name)) and tip.contains("[color=#808080]  %s" % str(GameData.items().bases.helmet_t2_a.name)), "tooltip owned/missing pieces")
	_check(not ItemInfo.tooltip_bbcode(sword).contains("Vanguard") and ItemInfo.tooltip_bbcode(sword).contains("Bound"), "no set block on non-set item, bound shown")

	var bag0 := {"kind": "bag", "idx": 0}
	var bag5 := {"kind": "bag", "idx": 5}
	var plan := ItemInfo.plan_move(bag0, bag5, sword)
	_check(plan == {"t": "move_item", "d": {"uid": 1, "to": 5}}, "bag->bag = move_item")
	_check(ItemInfo.plan_move(bag0, bag0, sword).is_empty(), "same slot ignored")
	_check(ItemInfo.plan_move(bag0, {"kind": "equip", "slot": "weapon"}, sword) == {"t": "equip", "d": {"uid": 1}}, "bag->matching equip slot = equip")
	_check(ItemInfo.plan_move(bag0, {"kind": "equip", "slot": "ring"}, sword).is_empty(), "bag->wrong equip slot ignored")
	_check(ItemInfo.plan_move({"kind": "equip", "slot": "weapon"}, bag5, sword) == {"t": "unequip", "d": {"slot": "weapon"}}, "equip->bag = unequip")
	_check(ItemInfo.plan_move({"kind": "equip", "slot": "weapon"}, {"kind": "equip", "slot": "offhand"}, sword).is_empty(), "equip->equip ignored")
	_check(ItemInfo.plan_move(bag0, {"kind": "trash"}, sword) == {"t": "drop_item", "d": {"uid": 1}}, "bag->trash = drop_item")
	_check(ItemInfo.plan_move({"kind": "equip", "slot": "weapon"}, {"kind": "trash"}, sword).is_empty(), "equipped item cannot be destroyed")
	quit(1 if _fails > 0 else 0)
