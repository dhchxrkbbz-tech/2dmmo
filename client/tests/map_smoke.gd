extends SceneTree
## Headless: renders a map texture for every region in res://data/regions.
## godot --headless --path client -s res://tests/map_smoke.gd

func _init() -> void:
	var fails := 0
	var regions := Travel.all_regions()
	for id in regions:
		var r: Dictionary = regions[id]
		var img := MapModel.render(r)
		var ok := img != null and img.get_width() > 0 and maxi(img.get_width(), img.get_height()) == MapModel.TEX_PX and not MapModel.layers(r).is_empty()
		var view := MapView.new()
		view.setup(true, Vector2(360, 360))
		view.set_region(r)
		view.set_dynamic({"me": MapModel.bounds_rect(r).get_center(), "yaw": 0.0, "players": [], "mobs": [], "npcs": [], "objectives": []}, [])
		view.free()
		print(("PASS " if ok else "FAIL ") + "map " + id)
		if not ok:
			fails += 1
	print("PASS regions=%d" % regions.size() if regions.size() >= 7 else "FAIL region count")
	quit(fails)
