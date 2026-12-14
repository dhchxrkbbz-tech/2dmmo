class_name ThirdCamera
extends Camera3D
## Third-person over-the-shoulder orbit camera (C-050, replaces the fixed isometric camera D-01).
## `yaw` is the heading of the camera's forward vector on the ground (atan2(x, z), same convention as the aim yaw),
## `pitch` is the downward look angle. The pivot sits at head height; the camera is pushed out behind the character
## and slightly to the right (shoulder). A spring arm shortens the distance when the segment pivot -> camera
## would enter terrain or a solid prop footprint (analytic, the client has no physics bodies); it snaps in at once
## and eases back out. The crosshair is the screen centre: `aim_target` marches that ray against the ground.
## With a `ground_fn` the focus height follows the terrain, damped so slopes and steps do not jitter (D-49).

const DEFAULT_YAW := PI * 1.25
const DEFAULT_PITCH := deg_to_rad(16.0)
const MIN_PITCH := deg_to_rad(-8.0)
const MAX_PITCH := deg_to_rad(70.0)
const SENSITIVITY := 0.0028  ## rad per pixel of mouse motion
const MIN_DIST := 2.2
const MAX_DIST := 14.0
const DEFAULT_DIST := 6.0
const ZOOM_STEP := 0.8
const PIVOT_H := 1.6
const SHOULDER := 0.7  ## lateral offset of the camera to the right
const ARM_STEP := 0.25
const ARM_MARGIN := 0.35
const ARM_MIN := 0.5
const ARM_OUT_RATE := 4.0
const GROUND_CLEAR := 0.4
const PROP_CLEAR_H := 4.0  ## solid footprints only block the camera this far above the ground
const AIM_RANGE := 45.0
const AIM_STEP := 1.5
const Y_RATE := 5.0
const Y_MAX_SPEED := 8.0
const Y_SNAP := 12.0

var yaw := DEFAULT_YAW
var pitch := DEFAULT_PITCH
var distance := DEFAULT_DIST
var ground_fn := Callable()  ## (Vector2 world xz) -> float world y; optional
var blocked_fn := Callable()  ## (Vector3 world point) -> bool, true inside a solid prop footprint (a tapered trunk at that height); optional
var cut_fn := Callable()  ## (Vector3 from, Vector3 to) -> bool, true when a deck floor or underside cuts the segment; optional
var _focus_y := 0.0
var _y_ready := false
var _arm := DEFAULT_DIST


func _init() -> void:
	fov = 62.0
	near = 0.1
	far = 700.0


func zoom(dir: int) -> void:
	distance = clampf(distance + dir * ZOOM_STEP, MIN_DIST, MAX_DIST)


func rotate_by(dx: float, dy: float) -> void:
	yaw = wrapf(yaw - dx * SENSITIVITY, 0.0, TAU)
	pitch = clampf(pitch + dy * SENSITIVITY, MIN_PITCH, MAX_PITCH)


## `dt <= 0` places the camera without damping (first frame, teleports).
func follow(target: Vector3, dt: float = 0.0) -> void:
	var goal := target.y
	if ground_fn.is_valid():
		goal = float(ground_fn.call(Vector2(target.x, target.z)))
	var first := not _y_ready or dt <= 0.0
	if first:
		_focus_y = goal
		_y_ready = true
	else:
		_focus_y = smooth_y(_focus_y, goal, dt)
	var pivot := Vector3(target.x, _focus_y + PIVOT_H, target.z)
	var fwd := forward_of(yaw, pitch)
	var goal_arm := arm_length(pivot, fwd, distance, ground_fn, blocked_fn, cut_fn)
	if first or goal_arm < _arm:
		_arm = goal_arm
	else:
		_arm = lerpf(_arm, goal_arm, 1.0 - exp(-ARM_OUT_RATE * dt))
	global_transform = Transform3D(Basis.looking_at(fwd, Vector3.UP), pivot + right_of(yaw) * SHOULDER - fwd * _arm)


## Unit forward vector for a heading and a downward pitch.
static func forward_of(h: float, p: float) -> Vector3:
	return Vector3(sin(h) * cos(p), -sin(p), cos(h) * cos(p))


static func right_of(h: float) -> Vector3:
	return Vector3(-cos(h), 0.0, sin(h))


## Spring-arm length: the free distance from the pivot back along -fwd, at most `want`.
static func arm_length(pivot: Vector3, fwd: Vector3, want: float, ground: Callable, blocked: Callable, cut: Callable = Callable()) -> float:
	var t := ARM_STEP
	var prev := pivot
	while t <= want:
		var p := pivot + right_of(atan2(fwd.x, fwd.z)) * SHOULDER - fwd * t
		if cut.is_valid() and bool(cut.call(prev, p)):
			return maxf(t - ARM_STEP - ARM_MARGIN, ARM_MIN)
		prev = p
		var xz := Vector2(p.x, p.z)
		var g := float(ground.call(xz)) if ground.is_valid() else -INF
		if p.y < g + GROUND_CLEAR:
			return maxf(t - ARM_MARGIN, ARM_MIN)
		if blocked.is_valid() and p.y < g + PROP_CLEAR_H and bool(blocked.call(p)):
			return maxf(t - ARM_MARGIN, ARM_MIN)
		t += ARM_STEP
	return want


## Ground axes of the current heading: [forward, right].
func axes() -> Array:
	return ground_axes(yaw)


## Crosshair ray: origin and direction of the screen centre.
func aim_ray() -> Array:
	return [global_position, -global_transform.basis.z]


## World point under the crosshair: first terrain hit along the ray, else the point at AIM_RANGE.
static func aim_target(origin: Vector3, dir: Vector3, ground: Callable, max_range: float = AIM_RANGE) -> Vector3:
	var hit: Variant = aim_hit(origin, dir, ground, max_range)
	return hit if hit != null else origin + dir * max_range


## First terrain hit along the ray within `max_range`, or null (sky / out of range).
static func aim_hit(origin: Vector3, dir: Vector3, ground: Callable, max_range: float = AIM_RANGE) -> Variant:
	if not ground.is_valid():
		return null
	var prev := 0.0
	var t := AIM_STEP
	while t <= max_range:
		var p := origin + dir * t
		if p.y <= float(ground.call(Vector2(p.x, p.z))):
			var lo := prev
			var hi := t
			for i in 6:
				var mid := (lo + hi) * 0.5
				var q := origin + dir * mid
				if q.y <= float(ground.call(Vector2(q.x, q.z))):
					hi = mid
				else:
					lo = mid
			return origin + dir * hi
		prev = t
		t += AIM_STEP
	return null


## Nearest entity the crosshair ray passes within `radius` of (body centre `chest` m above its feet), as
## [id, Vector2 ground position], else null. `ents`: id -> Vector3 feet position.
static func aim_entity(origin: Vector3, dir: Vector3, ents: Dictionary, radius: float = 0.8, chest: float = 1.0, max_range: float = AIM_RANGE) -> Variant:
	var best: Variant = null
	var best_t := INF
	for id in ents:
		var c: Vector3 = ents[id] + Vector3(0, chest, 0)
		var t := (c - origin).dot(dir)
		if t < 1.0 or t > max_range or t >= best_t:
			continue
		if (origin + dir * t).distance_to(c) <= radius:
			best_t = t
			best = [id, Vector2(c.x, c.z)]
	return best


## Exponential damping with a speed cap; large jumps (teleport, region change) snap.
static func smooth_y(cur: float, goal: float, dt: float, rate: float = Y_RATE, max_speed: float = Y_MAX_SPEED) -> float:
	if absf(goal - cur) > Y_SNAP:
		return goal
	var step := (goal - cur) * (1.0 - exp(-rate * dt))
	var cap := max_speed * dt
	return cur + clampf(step, -cap, cap)


## Ground-plane (xz) unit vectors for camera-relative movement: [forward, right].
static func ground_axes(h: float = DEFAULT_YAW) -> Array:
	var f := Vector2(sin(h), cos(h))
	return [f, Vector2(-f.y, f.x)]
