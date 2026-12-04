extends SceneTree
## Unit tests: godot --headless --path client -s res://tests/map_test.gd

var _fails := 0


func _check(ok: bool, what: String) -> void:
	print(("PASS " if ok else "FAIL ") + what)
	if not ok:
		_fails += 1


func _init() -> void:
	var b := Rect2(-40, -40, 80, 80)
	var size := Vector2(200, 200)
	var f := MapModel.fit(b, size)
	_check(f.ppm == 2.5 and f.center == Vector2.ZERO, "fit square bounds")
	_check(MapModel.world_to_view(Vector2(-40, -40), f.center, f.ppm, size) == Vector2.ZERO, "min corner -> top-left (north-up)")
	_check(MapModel.world_to_view(Vector2(40, 40), f.center, f.ppm, size) == size, "max corner -> bottom-right")
	_check(MapModel.world_to_view(Vector2(0, -40), f.center, f.ppm, size).y == 0.0, "north (-Z) is up")
	var wide := MapModel.fit(Rect2(-100, -50, 200, 100), Vector2(400, 400))
	_check(wide.ppm == 2.0, "fit uses the limiting axis")
	var p := Vector2(13.5, -7.25)
	_check(MapModel.view_to_world(MapModel.world_to_view(p, wide.center, wide.ppm, Vector2(400, 400)), wide.center, wide.ppm, Vector2(400, 400)).is_equal_approx(p), "view/world round trip")

	var fl := MapModel.follow(Rect2(-100, -100, 200, 200), Vector2(180, 180), Vector2(99, 0), 30.0)
	_check(is_equal_approx(fl.ppm, 3.0) and is_equal_approx(fl.center.x, 70.0) and fl.center.y == 0.0, "follow clamps to bounds edge")
	var small := MapModel.follow(Rect2(-10, -10, 20, 20), Vector2(180, 180), Vector2(8, 8), 30.0)
	_check(small.center == Vector2.ZERO, "follow centres a region smaller than the view")

	_check(MapModel.layers({"roads": [1], "obstacles": []}) == ["ground", "roads"], "layers: only present ones")
	_check(MapModel.layers({"obstacles": [1], "waypoints": [1], "exits": [1], "safe_zones": [1]}) == ["ground", "obstacles", "safe_zones", "waypoints", "exits"], "layers: draw order")
	_check(MapModel.npc_icon("available").glyph == "!" and MapModel.npc_icon("ready").glyph == "?", "npc marker icons")
	_check(MapModel.npc_icon("active").color != MapModel.npc_icon("ready").color and MapModel.npc_icon("").is_empty(), "active greyed, none empty")
	_check(MapModel.dot_color("player") != MapModel.dot_color("mob") and MapModel.dot_color("x") == MapModel.dot_color("mob"), "dot colours")
	_check(MapModel.ground_color("terrain_grass_02") == MapModel.GROUND_COLORS.grass and MapModel.ground_color("zzz") == Color("#55595e"), "ground colour lookup")

	var region := {"bounds": {"min": [-50, -25], "max": [50, 25]}, "ground": "terrain_cobble_01",
		"roads": [{"from": [-50, 0], "to": [50, 0], "width": 4}], "obstacles": [{"shape": "circle", "pos": [0, 10], "radius": 2}],
		"safe_zones": [{"pos": [30, 0], "radius": 8}]}
	var img := MapModel.render(region, 200)
	_check(img.get_size() == Vector2i(200, 100), "render keeps aspect")
	_check(img.get_pixel(100, 50) == MapModel.ROAD_COLOR, "road drawn at centre")
	_check(img.get_pixel(100, 70) == MapModel.OBSTACLE_COLOR, "obstacle drawn (z=10 -> below centre)")
	_check(img.get_pixel(10, 10) == MapModel.ground_color("terrain_cobble_01"), "ground colour at corner")
	_check(img.get_pixel(160, 50) != MapModel.ROAD_COLOR, "safe zone tints road")
	quit(_fails)
