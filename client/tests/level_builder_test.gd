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
	var city := RegionData.load_region("sunken_bastion")
	var cc := MoveStep.build(city)
	_check(cc.circles.size() + cc.boxes.size() == city.obstacles.size(), "instance collision set = all obstacles")
	_walls()
	quit(1 if _fails > 0 else 0)


func _walls() -> void:
	_check(LevelBuilder.wall_tile_count(7.5) == 2 and LevelBuilder.wall_tile_count(52) == 13 and LevelBuilder.wall_tile_count(2) == 1, "wall tile counts")
	var region := {"bounds": {"min": [-60, -60], "max": [60, 60]}, "obstacles": [
		{"prop": "crypt_wall", "shape": "box", "pos": [10, 5], "size": [7.5, 2]},
		{"prop": "sanctum_wall", "shape": "box", "pos": [-10, 0], "size": [2, 52]},
		{"prop": "arena_wall", "shape": "box", "pos": [0, 20], "size": [30, 1]},
		{"prop": "city_wall", "shape": "box", "pos": [20, 20], "size": [4, 1.2], "yaw": 3.1416},
	]}
	var lvl := LevelBuilder.build(region)
	var cases := [[1, 2, 7.5, 0.0], [2, 13, 52.0, PI / 2], [3, 8, 30.0, 0.0]]
	for c in cases:
		var run := lvl.get_child(c[0]).get_child(0) as Node3D
		_check(run.get_child_count() == c[1] and is_equal_approx(run.rotation.y, c[3]), "wall run %d tiles yaw %.2f" % [c[1], c[3]])
		var lo := INF
		var hi := -INF
		for t in run.get_children():
			var half: float = 2.0 * t.scale.x
			lo = minf(lo, t.position.x - half)
			hi = maxf(hi, t.position.x + half)
		_check(is_equal_approx(lo, -c[2] / 2) and is_equal_approx(hi, c[2] / 2), "wall run covers %.1f m exactly" % c[2])
	var other := lvl.get_child(4)
	_check(other.get_child_count() == 1 and other.get_child(0).get_child_count() > 0 and is_equal_approx(other.get_child(0).rotation.y, 3.1416), "non-wall prop single model with yaw")
	_check(MoveStep.build(region).boxes.size() == 4, "wall collision boxes unchanged")
	lvl.free()
