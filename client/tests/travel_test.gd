extends SceneTree
## Unit tests: godot --headless --path client -s res://tests/travel_test.gd

var _fails := 0


func _check(ok: bool, what: String) -> void:
	print(("PASS " if ok else "FAIL ") + what)
	if not ok:
		_fails += 1


func _init() -> void:
	var regions := Travel.all_regions()
	_check(regions.has("greenvale") and regions.has("haelion_city"), "regions loaded")
	var list := Travel.waypoint_list(regions, ["greenvale_gate", "haelion_plaza", "nope"])
	_check(list.size() == 2 and list[0].id == "greenvale_gate" and list[1].id == "haelion_plaza", "list discovered, sorted by region")
	_check(list[0].name == "Greenvale Gate" and list[0].pos == Vector2(0, 78), "waypoint name and pos")
	_check(Travel.waypoint_list(regions, []).is_empty(), "empty when nothing discovered")
	var inst := {"crypt": {"instance": true, "waypoints": [{"id": "x", "pos": [0, 0], "radius": 1}]}}
	_check(Travel.waypoint_list(inst, ["x"]).is_empty(), "instances excluded")

	var city: Dictionary = regions.haelion_city
	var wastes: Dictionary = regions.ember_wastes
	_check(Travel.in_safe_zone(city, Vector2(500, 500)), "safe region")
	var sz: Dictionary = wastes.safe_zones[0]
	var c := Vector2(float(sz.pos[0]), float(sz.pos[1]))
	_check(Travel.in_safe_zone(wastes, c), "inside safe zone")
	_check(not Travel.in_safe_zone(wastes, c + Vector2(float(sz.radius) + 1.0, 0)), "outside safe zone")
	_check(Travel.zone_label(wastes, c + Vector2(float(sz.radius) + 1.0, 0)).begins_with("PvP"), "pvp warning outside safe zone")
	_check(Travel.zone_label(wastes, c) == "Safe zone", "safe label wins in pvp region")
	_check(Travel.zone_label(regions.greenvale, Vector2.ZERO) == "", "no label in plain region")

	_check(Travel.banner_text(regions.greenvale) == "Greenvale", "banner plain")
	_check(Travel.banner_text(wastes) == "Ember Wastes  (PvP zone)", "banner pvp")
	_check(Travel.banner_text(city) == "Haelion City  (Safe zone)", "banner safe")
	_check(Travel.banner_text({"id": "crypt_of_whispers"}) == "Crypt Of Whispers", "banner instance template")
	_check(Travel.error_text("IN_COMBAT").contains("combat") and Travel.error_text("NOT_DISCOVERED") != "", "error texts")

	var s := PlayerState.new()
	var got := []
	s.waypoint_discovered.connect(func(id: String) -> void: got.append(id))
	s.apply_enter({"you": 1, "self": {"waypoints": ["haelion_plaza"]}})
	_check(s.waypoints == ["haelion_plaza"], "enter waypoints")
	s.apply_event({"k": "waypoint", "id": "greenvale_gate"})
	s.apply_event({"k": "waypoint", "id": "greenvale_gate"})
	_check(s.waypoints.size() == 2 and got == ["greenvale_gate"], "waypoint event once")
	quit(_fails)
