class_name TargetPick
extends RefCounted
## Click targeting (protocol 2): the entity under the screen-centre crosshair. A generous pick: the aim ray is tested
## against a vertical capsule around each body, the nearest hit along the ray wins, and terrain, a deck or a solid prop footprint
## between the camera and the hit hides the entity.

const PAD := 0.35  ## metres added to the body radius (generous pick)
const MAX_RANGE := 60.0
const STEP := 0.5  ## occlusion march step
const PROP_CLEAR_H := 4.0  ## solid footprints only hide things this far above the ground (as the camera arm)


## Distance along the ray (unit `dir`) to the capsule from `feet` (radius `r`, total height `h`), or -1 on a miss.
## The capsule axis runs from feet + r to feet + h - r.
static func capsule_hit(origin: Vector3, dir: Vector3, feet: Vector3, r: float, h: float) -> float:
	var a := feet + Vector3(0, r, 0)
	var v := Vector3(0, maxf(h - 2.0 * r, 0.0), 0)
	var w0 := origin - a
	var bb := dir.dot(v)
	var cc := v.dot(v)
	var dd := dir.dot(w0)
	var ee := v.dot(w0)
	var s := 0.0
	if cc > 1e-9:
		var denom := cc - bb * bb
		s = clampf((ee - bb * dd) / denom, 0.0, 1.0) if absf(denom) > 1e-9 else clampf(ee / cc, 0.0, 1.0)
	var t := maxf(s * bb - dd, 0.0)
	if cc > 1e-9:
		s = clampf((ee + t * bb) / cc, 0.0, 1.0)
	var dist := (w0 + dir * t - v * s).length()
	if dist > r:
		return -1.0
	return maxf(t - sqrt(r * r - dist * dist), 0.0)


## True when terrain or a solid footprint lies between `origin` and the point `t` metres along `dir`.
static func occluded(origin: Vector3, dir: Vector3, t: float, ground: Callable, blocked: Callable, cut: Callable = Callable()) -> bool:
	if cut.is_valid() and bool(cut.call(origin, origin + dir * t)):
		return true
	var d := STEP
	while d < t - 0.25:
		var p := origin + dir * d
		var xz := Vector2(p.x, p.z)
		var g := float(ground.call(xz)) if ground.is_valid() else 0.0
		if ground.is_valid() and p.y < g:
			return true
		if blocked.is_valid() and p.y < g + PROP_CLEAR_H and bool(blocked.call(p)):
			return true
		d += STEP
	return false


## Nearest pickable entity id along the ray, or -1. `ents`: id -> {feet: Vector3, radius: float, height: float}.
static func pick(origin: Vector3, dir: Vector3, ents: Dictionary, ground: Callable = Callable(), blocked: Callable = Callable(), cut: Callable = Callable()) -> int:
	var best := -1
	var best_t := INF
	for id in ents:
		var e: Dictionary = ents[id]
		var t := capsule_hit(origin, dir, e.feet, float(e.radius) + PAD, float(e.height) + PAD)
		if t < 0.0 or t > MAX_RANGE or t >= best_t:
			continue
		if occluded(origin, dir, t, ground, blocked, cut):
			continue
		best_t = t
		best = id
	return best
