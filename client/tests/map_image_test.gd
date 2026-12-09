extends SceneTree
## W-008: terrain map image mapping, minimap crop/zoom math, labels, fallback.
## godot --headless --path client -s res://tests/map_image_test.gd

var _fails := 0


func _check(ok: bool, what: String) -> void:
	print(("PASS " if ok else "FAIL ") + what)
	if not ok:
		_fails += 1


func _init() -> void:
	var meta := RegionData.read_json("res://data/world/haelion/meta.json")
	var feats := RegionData.read_json("res://data/world/haelion/features.json")
	var water := RegionData.read_json("res://data/world/haelion/water.json")
	var rect := MapModel.image_rect(meta)
	_check(rect == Rect2(0, 0, 1536, 1536) and MapModel.image_rect({}) == Rect2(), "image rect from meta.json")

	var tex: Texture2D = load("res://data/world/haelion/map_2048.png")
	var detail: Texture2D = load("res://data/world/haelion/map_4096.webp")
	_check(tex != null and tex.get_size() == Vector2(2048, 2048), "map_2048.png imported 2048")
	_check(detail != null and detail.get_size() == Vector2(4096, 4096), "map_4096.webp imported 4096")
	_check(MapModel.image_candidates("haelion", false)[0].ends_with("map_4096.webp") and MapModel.image_candidates("haelion", true)[0].ends_with("map_2048.png"), "image preference: minimap detail, world map light")

	_check(MapModel.world_to_uv(Vector2(0, 0), rect) == Vector2.ZERO and MapModel.world_to_uv(Vector2(1536, 1536), rect) == Vector2.ONE, "uv corners (north-up, row = z)")
	var spawn := Vector2(748, 1327)
	_check(MapModel.world_to_uv(spawn, rect).is_equal_approx(Vector2(748.0 / 1536.0, 1327.0 / 1536.0)), "uv at player spawn")

	if tex != null:
		var img := tex.get_image()
		img.decompress()
		var b: Dictionary = water.bridges[0]
		var px := _pixel_at(img, rect, Vector2(float(b.pos[0]), float(b.pos[1])))
		_check(absf(px.r - 0.44) < 0.1 and absf(px.g - 0.42) < 0.1 and absf(px.b - 0.41) < 0.1, "image shows the bridge deck at the great_bridge position (stone grey), got %s" % px)
		var river := _pixel_at(img, rect, Vector2(float(b.pos[0]), float(b.pos[1]) - 30.0))
		_check(river.b > river.r + 0.15, "image shows river water 30 m north of the bridge (blue), got %s" % river)
		var keep := _poi(feats, "keep")
		var roof := _pixel_at(img, rect, keep.pos)
		_check(roof.r > roof.b + 0.15, "image shows the keep roof at the keep POI (red-brown), got %s" % roof)

	var crop := MapModel.image_crop(rect, Vector2(2048, 2048), spawn, 2.0, Vector2(200, 200))
	_check(crop.dst == Rect2(0, 0, 200, 200) and crop.src.size.is_equal_approx(Vector2(100, 100) * 2048.0 / 1536.0), "crop size: 100 m x 100 m of the image")
	_check(crop.src.get_center().is_equal_approx(MapModel.world_to_uv(spawn, rect) * 2048.0), "crop centred on the focus")
	var follow := MapModel.follow(MapModel.bounds_rect({"bounds": {"min": [0, 0], "max": [1536, 1536]}}), Vector2(200, 200), Vector2(5, 5), 18.0)
	var edge := MapModel.image_crop(rect, Vector2(4096, 4096), follow.center, follow.ppm, Vector2(200, 200))
	_check(edge.src.position.is_equal_approx(Vector2.ZERO) and edge.dst == Rect2(0, 0, 200, 200), "crop clamped at the map corner stays inside the image")
	_check(MapModel.image_crop(rect, Vector2(2048, 2048), Vector2(-500, -500), 1.0, Vector2(100, 100)).is_empty(), "no crop when the view is off the image")
	var half := MapModel.image_crop(rect, Vector2(2048, 2048), Vector2(0, 768), 1.0, Vector2(100, 100))
	_check(half.dst.position.x == 50.0 and half.dst.size.x == 50.0 and half.src.position.x == 0.0, "view straddling the west edge is clipped to the image")

	for zi in MapModel.ZOOMS.size():
		var z := MapModel.follow(rect, MapView.MINI_SIZE, spawn, MapModel.ZOOMS[zi])
		var seen := Rect2(MapModel.view_to_world(Vector2.ZERO, z.center, z.ppm, MapView.MINI_SIZE), MapView.MINI_SIZE / z.ppm)
		_check(is_equal_approx(seen.size.x, MapModel.ZOOMS[zi] * 2.0) and rect.encloses(seen), "zoom %d shows %.0f m across, inside the map" % [zi, MapModel.ZOOMS[zi] * 2.0])

	var mesh := MapModel.circle_mesh(rect, spawn, 2.0, Vector2(200, 200))
	var uv_mean := Vector2.ZERO
	for uv in mesh.uvs:
		uv_mean += uv
	_check(mesh.points.size() == mesh.uvs.size() and (uv_mean / mesh.uvs.size()).is_equal_approx(MapModel.world_to_uv(spawn, rect)), "circle mesh UVs centre on the focus")
	_check(MapModel.inside_circle(Vector2(100, 100), Vector2(200, 200)) and not MapModel.inside_circle(Vector2(190, 190), Vector2(200, 200)) and MapModel.inside_circle(Vector2(199, 100), Vector2(200, 200)), "inside_circle (corner out, edge in)")
	_check(MapModel.COMPASS.size() == 4 and MapModel.COMPASS[0].letter == "N" and MapModel.COMPASS[0].dir == Vector2(0, -1), "compass: N is up")

	var region := RegionData.load_region("haelion")
	var labels := MapModel.labels(feats, region.get("zone_names", {}))
	_check(labels.areas.size() == 11 and labels.pois.size() == 19, "labels: 11 areas and the POIs (%d)" % labels.pois.size())
	var lake := {}
	for a in labels.areas:
		if a.name == "Mirror Lake":
			lake = a
	_check(not lake.is_empty() and lake.pos.is_equal_approx(Vector2(float(_zone(feats, "mirror_lake").center[0]), float(_zone(feats, "mirror_lake").center[1]))), "area label named from zone_names at the zone centre")
	var portal := {}
	for p in labels.pois:
		if p.type == "dungeon_portal":
			portal = p
	_check(not portal.is_empty() and portal.pos == _poi(feats, str(portal.name).to_snake_case()).pos, "portal label placed at its POI")

	var view := MapView.new()
	view.setup(false, MapView.MINI_SIZE)
	view.set_region(region)
	_check(view.has_image(), "minimap uses the terrain image for haelion")
	view.set_dynamic({"me": spawn, "yaw": 1.0, "players": [], "party": [spawn + Vector2(10, 0)], "hostile": [], "mobs": [], "npcs": [], "objectives": []}, [])
	_check(view._view().ppm == MapView.MINI_SIZE.x * 0.5 / MapModel.ZOOMS[1], "minimap default zoom")
	view.free()
	var old := MapView.new()
	old.setup(true, Vector2(360, 360))
	old.set_region({"id": "nowhere", "bounds": {"min": [0, 0], "max": [50, 50]}, "ground": "terrain_grass_01"})
	_check(not old.has_image(), "region without a terrain map falls back to the old drawing")
	old.free()
	quit(_fails)


func _pixel_at(img: Image, rect: Rect2, w: Vector2) -> Color:
	var uv := MapModel.world_to_uv(w, rect)
	return img.get_pixel(clampi(int(uv.x * img.get_width()), 0, img.get_width() - 1), clampi(int(uv.y * img.get_height()), 0, img.get_height() - 1))


func _poi(feats: Dictionary, id: String) -> Dictionary:
	for p in feats.pois:
		if p.id == id:
			return {"id": id, "pos": Vector2(float(p.pos[0]), float(p.pos[1]))}
	return {"id": id, "pos": Vector2(-1, -1)}


func _zone(feats: Dictionary, id: String) -> Dictionary:
	for z in feats.zones:
		if z.get("id", "") == id:
			return z
	return {}
