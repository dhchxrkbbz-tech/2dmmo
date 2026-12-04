extends SceneTree
## Unit tests: godot --headless --path client -s res://tests/travel_test.gd

var _fails := 0


func _check(ok: bool, what: String) -> void:
	print(("PASS " if ok else "FAIL ") + what)
	if not ok:
		_fails += 1


func _init() -> void:
	var regions := Travel.all_regions()
	_check(regions.has("haelion") and not regions.has("greenvale") and not regions.has("haelion_city"), "regions loaded")
	var list := Travel.waypoint_list(regions, ["greenvale_gate", "haelion_plaza", "nope"])
	_check(list.size() == 2 and list[0].id == "greenvale_gate" and list[1].id == "haelion_plaza", "list discovered, sorted by id")
	_check(list[0].name == "Greenvale Gate" and list[0].pos == Vector2(700, 1134), "waypoint name and pos")
	_check(Travel.waypoint_list(regions, []).is_empty(), "empty when nothing discovered")
	var inst := {"crypt": {"instance": true, "waypoints": [{"id": "x", "pos": [0, 0], "radius": 1}]}}
	_check(Travel.waypoint_list(inst, ["x"]).is_empty(), "instances excluded")

	var shapes := Travel.area_shapes("haelion")
	_check(shapes.has("old_ruins") and shapes.old_ruins.pos == Vector2(598, 750) and shapes.old_ruins.radius == 60.0, "circle area shape")
	_check(shapes.has("greenvale") and shapes.greenvale.radius > 100.0 and not shapes.has("haelion_fake"), "polygon area shape")
	var z := ZoneState.new()
	_check(z.label() == "" and z.banner_text() == "", "empty zone state")
	_check(z.apply_zone({"id": "haelion_city", "name": "Haelion", "kind": "safe"}) and z.label() == "Safe zone", "safe zone label")
	_check(z.banner_text() == "Haelion  (Safe zone)", "safe banner")
	_check(not z.apply_zone({"id": "haelion_city", "name": "Haelion", "kind": "safe"}), "same zone: no banner")
	z.apply_zone({"id": "ember_wastes", "name": "Ember Wastes", "kind": "pvp", "level": [14, 18]})
	_check(z.banner_text() == "Ember Wastes  (PvP zone)  Lv 14-18", "pvp banner with level")
	z.apply_pvp(true)
	_check(z.label().begins_with("PvP"), "pvp warning outside safe spots")
	z.apply_pvp(false)
	_check(z.label() == "Safe zone", "pvp zone safe spot")
	z.apply_zone({"id": null, "name": "", "kind": "wild"})
	_check(z.label() == "" and z.banner_text() == "", "outside any area")
	z.reset()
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
