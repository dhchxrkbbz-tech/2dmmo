class_name DemoPath
extends RefCounted
## Cinematic camera path (V-009): Catmull-Rom through keypoints, evaluated by time. Pure; ground height and the
## player position are injected. Key: {"pos": [x, z], "h": above ground, "look": [x, z] | "player", "look_h", "dur": s from the previous key}.


static func total(keys: Array) -> float:
	var s := 0.0
	for i in range(1, keys.size()):
		s += maxf(0.001, float(keys[i].get("dur", 1.0)))
	return s


static func catmull(p0: Vector3, p1: Vector3, p2: Vector3, p3: Vector3, u: float) -> Vector3:
	var u2 := u * u
	var u3 := u2 * u
	return 0.5 * ((2.0 * p1) + (-p0 + p2) * u + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * u2 + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * u3)


static func _point(k: Dictionary, field: String, h_field: String, ground: Callable, player: Vector3) -> Vector3:
	var p: Variant = k.get(field, [0, 0])
	if p is String:
		return player
	var x := float(p[0])
	var z := float(p[1])
	var g := float(ground.call(Vector2(x, z))) if ground.is_valid() else 0.0
	return Vector3(x, g + float(k.get(h_field, 0.0)), z)


## {"pos": Vector3, "look": Vector3} at time `t` (clamped to the path); {} for fewer than two keys.
static func sample(keys: Array, t: float, ground: Callable, player: Vector3 = Vector3.ZERO) -> Dictionary:
	if keys.size() < 2:
		return {}
	t = clampf(t, 0.0, total(keys))
	var i := 0
	var start := 0.0
	while i < keys.size() - 2:
		var d := maxf(0.001, float(keys[i + 1].get("dur", 1.0)))
		if t < start + d:
			break
		start += d
		i += 1
	var dur := maxf(0.001, float(keys[i + 1].get("dur", 1.0)))
	var u := clampf((t - start) / dur, 0.0, 1.0)
	var out := {}
	for pair in [["pos", "h", "pos"], ["look", "look_h", "look"]]:
		var pts := []
		for j in [maxi(i - 1, 0), i, i + 1, mini(i + 2, keys.size() - 1)]:
			pts.append(_point(keys[j], pair[0], pair[1], ground, player))
		out[pair[2]] = catmull(pts[0], pts[1], pts[2], pts[3], u)
	return out
