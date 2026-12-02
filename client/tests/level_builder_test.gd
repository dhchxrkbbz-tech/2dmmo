extends SceneTree
## Headless unit test: godot --headless --path client -s res://tests/level_builder_test.gd

var _fails := 0


func _init() -> void:
	_run.call_deferred()


func _check(ok: bool, what: String) -> void:
	print(("PASS " if ok else "FAIL ") + what)
	if not ok:
		_fails += 1


func _run() -> void:
	var region := {
		"bounds": {"min": [-8, -8], "max": [8, 8]},
		"ground": "terrain_cobble_01",
		"roads": [{"tile": "terrain_dirt_road_01", "from": [0, -8], "to": [0, 8], "width": 3}],
		"decor": [{"prop": "roof_gable", "pos": [2, 2], "yaw": 0.0, "scale": 1.0}],
		"obstacles": [
			{"prop": "barrel", "shape": "circle", "pos": [1, 1], "radius": 0.5},
			{"prop": "city_gate", "shape": "box", "pos": [4, 4], "size": [2, 2], "visual": false},
		],
	}
	var lvl := LevelBuilder.build(region)
	_check(lvl.get_child_count() == 4, "ground + road + 1 visible obstacle + 1 decor (visual:false skipped)")
	var ground := lvl.get_child(0) as MultiMeshInstance3D
	var road := lvl.get_child(1) as MultiMeshInstance3D
	_check(ground != null and ground.multimesh.instance_count == 16, "ground MultiMesh 4x4 tiles")
	_check(road != null and road.multimesh.instance_count == 4, "road strip: 16 m / 4 m tiles")
	_check(lvl.get_child(3).position == Vector3(2, 0, 2), "decor placed")
	lvl.free()
	var col := MoveStep.build(region)
	_check(col.circles.size() == 1 and col.boxes.size() == 1, "visual:false obstacle still collides, decor does not")
	region.erase("ground")
	region.erase("roads")
	region.erase("decor")
	lvl = LevelBuilder.build(region)
	_check(lvl.get_child_count() == 2, "defaults: grass ground + 1 visible obstacle")
	lvl.free()
	var city := RegionData.load_region("haelion_city")
	var cc := MoveStep.build(city)
	_check(cc.circles.size() + cc.boxes.size() == city.obstacles.size(), "city collision set = all obstacles")
	quit(1 if _fails > 0 else 0)
