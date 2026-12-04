class_name MapModel
extends RefCounted
## Pure map helpers. Maps are north-up: north is -Z (screen up), east is +X (screen right).

const TEX_PX := 512
const ZOOMS := [18.0, 30.0, 50.0, 80.0]  ## minimap half-extent in metres (view radius)
const GROUND_COLORS := {
	"grass": Color("#4d7a3c"), "cobble": Color("#7b7468"), "ember": Color("#6b3a2a"),
	"sand": Color("#b59a62"), "sanctum": Color("#4a3f5c"), "crypt": Color("#3d4048"), "bastion": Color("#3f5560"),
}
const ROAD_COLOR := Color("#b39b72")
const OBSTACLE_COLOR := Color("#2f3a2a")
const SAFE_TINT := Color(0.3, 0.8, 1.0, 0.28)
const DOT_COLORS := {"player": Color("#6fb7ff"), "mob": Color("#e04a3a"), "party": Color("#5df07a"), "hostile": Color("#ff2a6a")}
const NPC_ICONS := {
	"available": {"glyph": "!", "color": Color("#ffd24a")},
	"ready": {"glyph": "?", "color": Color("#ffd24a")},
	"active": {"glyph": "?", "color": Color("#9a9a9a")},
}


static func bounds_rect(region: Dictionary) -> Rect2:
	var b: Dictionary = region.get("bounds", {})
	var lo := Vector2(float(b.min[0]), float(b.min[1]))
	return Rect2(lo, Vector2(float(b.max[0]), float(b.max[1])) - lo)


static func world_to_view(w: Vector2, center: Vector2, ppm: float, size: Vector2) -> Vector2:
	return size * 0.5 + (w - center) * ppm


static func view_to_world(v: Vector2, center: Vector2, ppm: float, size: Vector2) -> Vector2:
	return center + (v - size * 0.5) / ppm


## {center, ppm} that fits the whole region bounds centred in a view of `size`.
static func fit(bounds: Rect2, size: Vector2) -> Dictionary:
	return {"center": bounds.get_center(), "ppm": minf(size.x / bounds.size.x, size.y / bounds.size.y)}


## {center, ppm} for the minimap: `half` metres around `focus` across the shorter view side,
## focus clamped so the view never leaves the bounds (a region smaller than the view is centred).
static func follow(bounds: Rect2, size: Vector2, focus: Vector2, half: float) -> Dictionary:
	var ppm := minf(size.x, size.y) * 0.5 / half
	var c := focus
	var span := size / ppm * 0.5
	for axis in 2:
		if bounds.size[axis] <= span[axis] * 2.0:
			c[axis] = bounds.get_center()[axis]
		else:
			c[axis] = clampf(c[axis], bounds.position[axis] + span[axis], bounds.end[axis] - span[axis])
	return {"center": c, "ppm": ppm}


## Layers present in a region, in draw order.
static func layers(region: Dictionary) -> Array:
	var out := ["ground"]
	if not region.get("roads", []).is_empty():
		out.append("roads")
	if not region.get("obstacles", []).is_empty():
		out.append("obstacles")
	if not region.get("safe_zones", []).is_empty():
		out.append("safe_zones")
	if not region.get("waypoints", []).is_empty():
		out.append("waypoints")
	if not region.get("exits", []).is_empty():
		out.append("exits")
	return out


static func ground_color(tile_id: String) -> Color:
	for key in GROUND_COLORS:
		if tile_id.contains(key):
			return GROUND_COLORS[key]
	return Color("#55595e")


## Icon for an NPC quest marker state ("available"/"ready"/"active"); {} for none.
static func npc_icon(marker: String) -> Dictionary:
	return NPC_ICONS.get(marker, {})


## Dot colour for an entity kind ("player", "mob", "party" or "hostile" player).
static func dot_color(kind: String) -> Color:
	return DOT_COLORS.get(kind, DOT_COLORS.mob)


## Static region layout as a north-up image no larger than `px` on the long side.
static func render(region: Dictionary, px: int = TEX_PX) -> Image:
	var b := bounds_rect(region)
	var ppm := float(px) / maxf(b.size.x, b.size.y)
	var img := Image.create(maxi(1, ceili(b.size.x * ppm)), maxi(1, ceili(b.size.y * ppm)), false, Image.FORMAT_RGBA8)
	var layer := layers(region)
	img.fill(ground_color(str(region.get("ground", ""))))
	var size := Vector2(img.get_size())
	var c := b.get_center()
	if layer.has("roads"):
		for r in region.roads:
			_segment(img, _pt(r["from"], c, ppm, size), _pt(r.to, c, ppm, size), float(r.width) * ppm * 0.5, ROAD_COLOR)
	if layer.has("safe_zones"):
		for z in region.safe_zones:
			_disc(img, _pt(z.pos, c, ppm, size), float(z.radius) * ppm, SAFE_TINT, true)
	if layer.has("obstacles"):
		for ob in region.obstacles:
			var p := _pt(ob.pos, c, ppm, size)
			if str(ob.get("shape", "box")) == "circle":
				_disc(img, p, maxf(float(ob.radius) * ppm, 0.8), OBSTACLE_COLOR, false)
			else:
				var half := Vector2(float(ob.size[0]), float(ob.size[1])) * ppm * 0.5
				img.fill_rect(Rect2i(Vector2i((p - half).round()), Vector2i(maxi(1, roundi(half.x * 2.0)), maxi(1, roundi(half.y * 2.0)))).intersection(Rect2i(Vector2i.ZERO, img.get_size())), OBSTACLE_COLOR)
	return img


static func _pt(a: Array, center: Vector2, ppm: float, size: Vector2) -> Vector2:
	return world_to_view(Vector2(float(a[0]), float(a[1])), center, ppm, size)


static func _disc(img: Image, p: Vector2, r: float, col: Color, blend: bool) -> void:
	var x0 := maxi(0, floori(p.x - r))
	var x1 := mini(img.get_width() - 1, ceili(p.x + r))
	for y in range(maxi(0, floori(p.y - r)), mini(img.get_height() - 1, ceili(p.y + r)) + 1):
		for x in range(x0, x1 + 1):
			if Vector2(x + 0.5, y + 0.5).distance_to(p) <= r:
				img.set_pixel(x, y, img.get_pixel(x, y).blend(col) if blend else col)


static func _segment(img: Image, a: Vector2, b: Vector2, r: float, col: Color) -> void:
	var lo := a.min(b) - Vector2(r, r)
	var hi := a.max(b) + Vector2(r, r)
	var ab := b - a
	var len2 := maxf(ab.length_squared(), 0.0001)
	for y in range(maxi(0, floori(lo.y)), mini(img.get_height() - 1, ceili(hi.y)) + 1):
		for x in range(maxi(0, floori(lo.x)), mini(img.get_width() - 1, ceili(hi.x)) + 1):
			var q := Vector2(x + 0.5, y + 0.5)
			var t := clampf((q - a).dot(ab) / len2, 0.0, 1.0)
			if q.distance_to(a + ab * t) <= r:
				img.set_pixel(x, y, col)
