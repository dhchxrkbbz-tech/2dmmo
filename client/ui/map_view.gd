class_name MapView
extends Control
## Region map: cached static texture plus dynamic markers redrawn at 10 Hz.
## Modes: mini (follows the player, zoomable) and full (whole region, clickable waypoints).

signal waypoint_clicked(id: String)

const MINI_SIZE := Vector2(200, 200)
const REDRAW_DT := 0.1
const PICK_PX := 12.0
const PORTAL_COLOR := Color("#b46bff")

static var _textures := {}  ## region id -> ImageTexture (old drawing, regions without a map image)
static var _images := {}  ## image path -> {tex, rect, labels}

var full := false
var _region := {}
var _bounds := Rect2()
var _tex: Texture2D
var _img: Texture2D
var _img_rect := Rect2()
var _labels := {}
var _zoom := 1
var _snap := {}
var _discovered: Array = []
var _acc := 0.0
var _dirty := true


func setup(is_full: bool, view_size: Vector2) -> void:
	full = is_full
	custom_minimum_size = view_size
	size = view_size
	clip_contents = true
	mouse_filter = Control.MOUSE_FILTER_STOP if full else Control.MOUSE_FILTER_PASS


func set_region(region: Dictionary) -> void:
	_region = region
	_bounds = MapModel.bounds_rect(region)
	_img = null
	_labels = {}
	var terrain := str(region.get("terrain", ""))
	if terrain != "":
		_load_terrain_image(terrain, region)
	if _img == null:
		var rid := str(region.get("id", "")).split("#")[0]
		if not _textures.has(rid):
			_textures[rid] = ImageTexture.create_from_image(MapModel.render(region))
		_tex = _textures[rid]
	_dirty = true


func has_image() -> bool:
	return _img != null


## Terrain map image (north-up render of the real map) with its world rect and labels; null image keeps the old drawing.
func _load_terrain_image(terrain: String, region: Dictionary) -> void:
	for path in MapModel.image_candidates(terrain, full):
		if not _images.has(path):
			var meta := RegionData.read_json("res://data/world/%s/meta.json" % terrain)
			var features := RegionData.read_json("res://data/world/%s/features.json" % terrain)
			_images[path] = {"tex": load(path) if ResourceLoader.exists(path) else null, "rect": MapModel.image_rect(meta),
				"labels": MapModel.labels(features, region.get("zone_names", {}))}
		var entry: Dictionary = _images[path]
		if entry.tex != null and entry.rect.has_area():
			_img = entry.tex
			_img_rect = entry.rect
			_labels = entry.labels
			return


## snap: {me: Vector2, yaw: float, players: [Vector2], party?: [Vector2], hostile?: [Vector2], mobs: [Vector2], npcs: [{pos, marker}], objectives: [{pos, radius}]}
func set_dynamic(snap: Dictionary, discovered: Array) -> void:
	_snap = snap
	_discovered = discovered
	_dirty = true


func zoom_by(step: int) -> void:
	_zoom = clampi(_zoom + step, 0, MapModel.ZOOMS.size() - 1)
	_dirty = true


func zoom_index() -> int:
	return _zoom


func _process(delta: float) -> void:
	_acc += delta
	if _dirty and _acc >= REDRAW_DT and is_visible_in_tree():
		_acc = 0.0
		_dirty = false
		queue_redraw()


func _view() -> Dictionary:
	if full or not _snap.has("me"):
		return MapModel.fit(_bounds, size)
	return MapModel.follow(_bounds, size, _snap.me, MapModel.ZOOMS[_zoom])


func _gui_input(event: InputEvent) -> void:
	if not full:
		return
	if event is InputEventMouseButton and event.pressed and event.button_index == MOUSE_BUTTON_LEFT:
		var id := waypoint_at(event.position)
		if id != "":
			waypoint_clicked.emit(id)


## Discovered waypoint id under a view-space point, or "".
func waypoint_at(p: Vector2) -> String:
	var v := _view()
	for w in _region.get("waypoints", []):
		if _discovered.has(str(w.id)) and MapModel.world_to_view(Vector2(float(w.pos[0]), float(w.pos[1])), v.center, v.ppm, size).distance_to(p) <= PICK_PX:
			return str(w.id)
	return ""


func _draw() -> void:
	if _tex == null and _img == null:
		return
	var v := _view()
	var ppm: float = v.ppm
	var round_mini := _round()
	if _img != null:
		_draw_image(v, round_mini)
	else:
		var origin := MapModel.world_to_view(_bounds.position, v.center, ppm, size)
		draw_texture_rect(_tex, Rect2(origin, _bounds.size * ppm), false)
	var font := ThemeDB.fallback_font
	for z in _region.get("exits", []):
		if _shown(_at(z.pos, v), round_mini):
			_diamond(_at(z.pos, v), 4.0, Color("#7fd0ff"), true)
	if _img != null:
		for p in _labels.get("pois", []):
			var at := MapModel.world_to_view(p.pos, v.center, ppm, size)
			if p.type == "dungeon_portal" and _shown(at, round_mini):
				_diamond(at, 5.0, PORTAL_COLOR, true)
	for w in _region.get("waypoints", []):
		var found := _discovered.has(str(w.id))
		if _shown(_at(w.pos, v), round_mini):
			_diamond(_at(w.pos, v), 5.0, Color("#ffd24a") if found else Color("#8a8a8a"), found)
	for o in _snap.get("objectives", []):
		var p := MapModel.world_to_view(o.pos, v.center, ppm, size)
		if _shown(p, round_mini):
			draw_arc(p, maxf(float(o.radius) * ppm, 5.0), 0.0, TAU, 24, Color("#ffd24a"), 2.0)
	for p in _snap.get("mobs", []):
		var at := MapModel.world_to_view(p, v.center, ppm, size)
		if _shown(at, round_mini):
			draw_circle(at, 2.5, MapModel.dot_color("mob"))
	for p in _snap.get("players", []):
		var at := MapModel.world_to_view(p, v.center, ppm, size)
		if _shown(at, round_mini):
			draw_circle(at, 3.0, MapModel.dot_color("player"))
	for p in _snap.get("hostile", []):
		var at := MapModel.world_to_view(p, v.center, ppm, size)
		if _shown(at, round_mini):
			draw_circle(at, 3.5, MapModel.dot_color("hostile"))
	for p in _snap.get("party", []):
		var at := MapModel.world_to_view(p, v.center, ppm, size)
		if _shown(at, round_mini):
			draw_circle(at, 4.0, MapModel.dot_color("party"))
			draw_arc(at, 5.5, 0.0, TAU, 12, Color.BLACK, 1.0)
	for n in _snap.get("npcs", []):
		var icon := MapModel.npc_icon(str(n.marker))
		var p := MapModel.world_to_view(n.pos, v.center, ppm, size)
		if not _shown(p, round_mini):
			continue
		if icon.is_empty():
			draw_circle(p, 2.5, Color("#d8d8d8"))
		else:
			draw_string(font, p + Vector2(-4, 6), icon.glyph, HORIZONTAL_ALIGNMENT_LEFT, -1, 16, icon.color)
	if full and _img != null:
		_draw_labels(v, font)
	if _snap.has("me"):
		_arrow(MapModel.world_to_view(_snap.me, v.center, ppm, size), float(_snap.get("yaw", 0.0)))
	if round_mini:
		_draw_compass(font)
	else:
		draw_rect(Rect2(Vector2.ZERO, size), Color(0, 0, 0, 0.8), false, 2.0)


## The minimap is a circle only with a map image; markers outside it are skipped.
func _round() -> bool:
	return not full and _img != null


func _shown(p: Vector2, round_mini: bool) -> bool:
	return not round_mini or MapModel.inside_circle(p, size, 2.0)


func _draw_image(v: Dictionary, round_mini: bool) -> void:
	if round_mini:
		var m := MapModel.circle_mesh(_img_rect, v.center, v.ppm, size)
		draw_colored_polygon(m.points, Color.WHITE, m.uvs, _img)
		return
	var crop := MapModel.image_crop(_img_rect, _img.get_size(), v.center, v.ppm, size)
	if not crop.is_empty():
		draw_texture_rect_region(_img, crop.dst, crop.src)


func _draw_compass(font: Font) -> void:
	var r := minf(size.x, size.y) * 0.5
	draw_arc(size * 0.5, r - 1.5, 0.0, TAU, 64, Color(0, 0, 0, 0.85), 3.0)
	for c in MapModel.COMPASS:
		var at: Vector2 = size * 0.5 + c.dir * (r - 11.0) - Vector2(4, -5)
		draw_string_outline(font, at, c.letter, HORIZONTAL_ALIGNMENT_LEFT, -1, 12, 3, Color.BLACK)
		draw_string(font, at, c.letter, HORIZONTAL_ALIGNMENT_LEFT, -1, 12, Color("#ffd24a") if c.letter == "N" else Color.WHITE)


## World-map text: named areas, discovered waypoints, then points of interest; a label that would overlap one drawn already is skipped.
func _draw_labels(v: Dictionary, font: Font) -> void:
	var taken: Array[Rect2] = []
	for a in _labels.get("areas", []):
		_label(font, MapModel.world_to_view(a.pos, v.center, v.ppm, size), str(a.name), 13, Color("#ffe27a"), taken, true)
	for w in _region.get("waypoints", []):
		if _discovered.has(str(w.id)):
			_label(font, _at(w.pos, v) + Vector2(7, 4), Travel.pretty(str(w.id)), 11, Color("#ffd24a"), taken, false)
	for p in _labels.get("pois", []):
		var col := PORTAL_COLOR.lightened(0.3) if p.type == "dungeon_portal" else Color.WHITE
		var at := MapModel.world_to_view(p.pos, v.center, v.ppm, size)
		if _label(font, at + Vector2(6, 4), str(p.name), 10, col, taken, false):
			draw_circle(at, 2.0, col)


func _label(font: Font, at: Vector2, text: String, fsize: int, col: Color, taken: Array[Rect2], centred: bool) -> bool:
	var ts := font.get_string_size(text, HORIZONTAL_ALIGNMENT_LEFT, -1, fsize)
	var rect := Rect2(at - Vector2(ts.x * 0.5 if centred else 0.0, ts.y * 0.8), ts)
	if not Rect2(Vector2.ZERO, size).encloses(rect):
		return false
	for t in taken:
		if t.intersects(rect):
			return false
	taken.append(rect)
	draw_string_outline(font, rect.position + Vector2(0, ts.y * 0.8), text, HORIZONTAL_ALIGNMENT_LEFT, -1, fsize, 4, Color(0, 0, 0, 0.9))
	draw_string(font, rect.position + Vector2(0, ts.y * 0.8), text, HORIZONTAL_ALIGNMENT_LEFT, -1, fsize, col)
	return true


func _at(a: Array, v: Dictionary) -> Vector2:
	return MapModel.world_to_view(Vector2(float(a[0]), float(a[1])), v.center, v.ppm, size)


func _diamond(p: Vector2, r: float, col: Color, filled: bool) -> void:
	var pts := PackedVector2Array([p + Vector2(0, -r), p + Vector2(r, 0), p + Vector2(0, r), p + Vector2(-r, 0)])
	if filled:
		draw_colored_polygon(pts, col)
	pts.append(pts[0])
	draw_polyline(pts, Color.BLACK if filled else col, 1.5)


## Player arrow; yaw 0 faces +Z in world space, which is down on the north-up map.
func _arrow(p: Vector2, yaw: float) -> void:
	var dir := Vector2(sin(yaw), cos(yaw))
	var side := Vector2(-dir.y, dir.x)
	draw_colored_polygon(PackedVector2Array([p + dir * 7.0, p - dir * 5.0 + side * 4.5, p - dir * 2.0, p - dir * 5.0 - side * 4.5]), Color.WHITE)
