extends SceneTree
## Unit tests: godot --headless --path client -s res://tests/player_state_test.gd

var _fails := 0
var _signals := []


func _check(ok: bool, what: String) -> void:
	print(("PASS " if ok else "FAIL ") + what)
	if not ok:
		_fails += 1


func _init() -> void:
	var s := PlayerState.new()
	for sig in ["stats_changed", "xp_changed", "level_changed", "inventory_changed", "gold_changed", "enhance_done"]:
		s.get(sig).connect(func(_a = null, _b = null, _c = null) -> void: _signals.append(sig))
	s.apply_enter({"you": 7, "self": {"level": 3, "xp": 40, "xp_next": 200, "hp_max": 150, "free_points": 2,
		"attributes": {"str": 12, "dex": 8, "int": 5, "vit": 10}, "derived": {"attack": 30}}})
	_check(s.level == 3 and s.my_id == 7 and s.free_points == 2 and s.attributes.str == 12 and s.derived.attack == 30, "enter state")
	_check(is_equal_approx(s.xp_fraction(), 0.2), "xp fraction")

	var item := {"uid": "a1", "base": "sword_t1", "rarity": "common", "ilvl": 1, "affixes": [], "enhance": 0, "bound": true}
	var bag := []
	bag.resize(30)
	bag.fill(null)
	bag[2] = {"uid": "b2", "base": "mace_t1"}
	s.apply_inventory({"gold": 55, "bag": bag, "equip": {"weapon": item}})
	_check(s.gold == 55 and s.bag.size() == 30 and s.bag[2].uid == "b2" and s.equip.weapon.uid == "a1", "inventory message")
	_check(s.find_item("a1").base == "sword_t1" and s.find_item("b2").base == "mace_t1" and s.find_item("zz").is_empty(), "find_item")

	s.apply_event({"k": "inv", "bag": {"2": null, "5": {"uid": "c3", "base": "bow_t1"}}, "equip": {"weapon": null, "offhand": {"uid": "d4"}}})
	_check(s.bag[2] == null and s.bag[5].uid == "c3" and not s.equip.has("weapon") and s.equip.offhand.uid == "d4", "inv delta incl. clears")
	s.apply_event({"k": "gold", "gold": 90})
	_check(s.gold == 90, "gold event")
	s.apply_event({"k": "xp", "amt": 10, "xp": 50, "xp_next": 200})
	_check(s.xp == 50 and is_equal_approx(s.xp_fraction(), 0.25), "xp event")
	s.apply_event({"k": "level", "id": 99, "level": 9})
	_check(s.level == 3, "other player's level ignored")
	s.apply_event({"k": "level", "id": 7, "level": 4})
	_check(s.level == 4, "own level event")
	s.apply_event({"k": "stats", "attributes": {"str": 13, "dex": 8, "int": 5, "vit": 10}, "derived": {"attack": 33}, "hp_max": 170, "free_points": 1,
		"sets": [{"id": "x", "count": 2, "active": [2]}]})
	_check(s.attributes.str == 13 and s.derived.attack == 33 and s.hp_max == 170 and s.free_points == 1 and s.sets.size() == 1, "stats event")
	_signals.clear()
	s.apply_event({"k": "enhance", "uid": "a1", "ok": true, "level": 2})
	_check(_signals == ["enhance_done"], "enhance signal")
	s.apply_event({"k": "stats", "attributes": s.attributes, "derived": s.derived, "hp_max": 170, "free_points": 0})
	_check(s.free_points == 0 and _signals.has("stats_changed"), "free points update emits stats_changed")
	s.apply_event({"k": "xp", "amt": 1, "xp": 5, "xp_next": 0})
	_check(s.xp_fraction() == 1.0, "max level bar full")

	var region := {"city_zone": {"pos": [0, 50], "radius": 15}}
	_check(RegionData.in_city(region, Vector2(0, 40)) and not RegionData.in_city(region, Vector2(0, 0)) and not RegionData.in_city({}, Vector2.ZERO), "city zone test")
	_check(ErrorText.readable("NOT_IN_CITY") != "" and not ErrorText.readable("BAG_FULL").begins_with("Unexpected"), "error texts")

	for f in ["abilities", "balance", "classes", "mobs", "items", "loot", "sets"]:
		var local := RegionData.read_json("res://data/%s.json" % f)
		var shared := RegionData.read_json(ProjectSettings.globalize_path("res://").path_join("../shared/data/%s.json" % f))
		_check(not local.is_empty() and (shared.is_empty() or shared == local), "client/data/%s.json matches shared (run sync_data.bat)" % f)
	quit(1 if _fails > 0 else 0)
