class_name MapView
extends Control
## Region map: cached static texture plus dynamic markers redrawn at 10 Hz.
## Modes: mini (follows the player, zoomable) and full (whole region, clickable waypoints).

signal waypoint_clicked(id: String)

const MINI_SIZE := Vector2(180, 180)
const REDRAW_DT := 0.1
const PICK_PX := 12.0

static var _textures := {}  ## region id -> ImageTexture

var full := false
var _region := {}
var _bounds := Rect2()
var _tex: Texture2D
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
	var rid := str(region.get("id", "")).split("#")[0]
	if not _textures.has(rid):
		_textures[rid] = ImageTexture.create_from_image(MapModel.render(region))
	_tex = _textures[rid]
	_dirty = true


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
	if _tex == null:
		return
	var v := _view()
	var ppm: float = v.ppm
	var origin := MapModel.world_to_view(_bounds.position, v.center, ppm, size)
	draw_texture_rect(_tex, Rect2(origin, _bounds.size * ppm), false)
	var font := ThemeDB.fallback_font
	for z in _region.get("exits", []):
		_diamond(_at(z.pos, v), 4.0, Color("#7fd0ff"), true)
	for w in _region.get("waypoints", []):
		var found := _discovered.has(str(w.id))
		_diamond(_at(w.pos, v), 5.0, Color("#ffd24a") if found else Color("#8a8a8a"), found)
	for o in _snap.get("objectives", []):
		var p := MapModel.world_to_view(o.pos, v.center, ppm, size)
		draw_arc(p, maxf(float(o.radius) * ppm, 5.0), 0.0, TAU, 24, Color("#ffd24a"), 2.0)
	for p in _snap.get("mobs", []):
		draw_circle(MapModel.world_to_view(p, v.center, ppm, size), 2.5, MapModel.dot_color("mob"))
	for p in _snap.get("players", []):
		draw_circle(MapModel.world_to_view(p, v.center, ppm, size), 3.0, MapModel.dot_color("player"))
	for p in _snap.get("hostile", []):
		draw_circle(MapModel.world_to_view(p, v.center, ppm, size), 3.5, MapModel.dot_color("hostile"))
	for p in _snap.get("party", []):
		var at := MapModel.world_to_view(p, v.center, ppm, size)
		draw_circle(at, 4.0, MapModel.dot_color("party"))
		draw_arc(at, 5.5, 0.0, TAU, 12, Color.BLACK, 1.0)
	for n in _snap.get("npcs", []):
		var icon := MapModel.npc_icon(str(n.marker))
		var p := MapModel.world_to_view(n.pos, v.center, ppm, size)
		if icon.is_empty():
			draw_circle(p, 2.5, Color("#d8d8d8"))
		else:
			draw_string(font, p + Vector2(-4, 6), icon.glyph, HORIZONTAL_ALIGNMENT_LEFT, -1, 16, icon.color)
	if _snap.has("me"):
		_arrow(MapModel.world_to_view(_snap.me, v.center, ppm, size), float(_snap.get("yaw", 0.0)))
	draw_rect(Rect2(Vector2.ZERO, size), Color(0, 0, 0, 0.8), false, 2.0)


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
