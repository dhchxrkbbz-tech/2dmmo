class_name TerrainBog
extends RefCounted
## Bog ground tint of the forest maps (C-080): features.json `bogs: [{id, poly: [[x, z], ...]}]` is baked into a small R8 mask
## (one pixel per PX_M metres over the map) that terrain.gdshader samples as `bog_mask`; absent or empty -> no mask.

const PX_M := 2.0


## R8 image covering origin..origin+size, 255 inside any polygon (pixel centres), or null without bogs.
static func build_mask(bogs: Array, origin: Vector2, size: Vector2) -> Image:
	if bogs.is_empty():
		return null
	var w := maxi(1, ceili(size.x / PX_M))
	var h := maxi(1, ceili(size.y / PX_M))
	var img := Image.create_empty(w, h, false, Image.FORMAT_R8)
	var any := false
	for b: Variant in bogs:
		if not (b is Dictionary) or not (b as Dictionary).get("poly") is Array:
			continue
		var poly := PackedVector2Array()
		for p: Variant in (b as Dictionary).poly:
			poly.append(Vector2(float(p[0]), float(p[1])))
		if poly.size() < 3:
			continue
		var lo := Vector2(INF, INF)
		var hi := Vector2(-INF, -INF)
		for p in poly:
			lo = lo.min(p)
			hi = hi.max(p)
		var x0 := clampi(floori((lo.x - origin.x) / PX_M) - 1, 0, w - 1)
		var x1 := clampi(ceili((hi.x - origin.x) / PX_M) + 1, 0, w - 1)
		var z0 := clampi(floori((lo.y - origin.y) / PX_M) - 1, 0, h - 1)
		var z1 := clampi(ceili((hi.y - origin.y) / PX_M) + 1, 0, h - 1)
		for iz in range(z0, z1 + 1):
			for ix in range(x0, x1 + 1):
				var c := origin + Vector2(ix + 0.5, iz + 0.5) * PX_M
				if Geometry2D.is_point_in_polygon(c, poly):
					img.set_pixel(ix, iz, Color.WHITE)
					any = true
	return img if any else null


## Sets bog_mask / bog_on on the terrain material from the map features; returns true when a mask was applied.
static func apply(m: ShaderMaterial, features: Dictionary, origin: Vector2, size: Vector2) -> bool:
	var bogs: Variant = features.get("bogs", [])
	var img := build_mask(bogs if bogs is Array else [], origin, size)
	m.set_shader_parameter("bog_on", 1.0 if img != null else 0.0)
	if img == null:
		return false
	m.set_shader_parameter("bog_mask", ImageTexture.create_from_image(img))
	return true
