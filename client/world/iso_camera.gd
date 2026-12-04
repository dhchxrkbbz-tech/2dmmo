class_name IsoCamera
extends Camera3D
## Fixed isometric 3/4 camera (D-01): constant yaw/pitch, limited zoom, follows a target.
## With a `ground_fn` the focus height follows the terrain, damped so slopes and steps do not jitter (D-49).

const YAW := PI / 4.0
const PITCH := deg_to_rad(50.0)
const MIN_DIST := 12.0
const MAX_DIST := 30.0
const ZOOM_STEP := 1.5
const Y_RATE := 5.0
const Y_MAX_SPEED := 8.0
const Y_SNAP := 12.0

var distance := 20.0
var ground_fn := Callable()  ## (Vector2 world xz) -> float world y; optional
var _focus_y := 0.0
var _y_ready := false


func _init() -> void:
	fov = 30.0
	far = 200.0


func zoom(dir: int) -> void:
	distance = clampf(distance + dir * ZOOM_STEP, MIN_DIST, MAX_DIST)


## `dt <= 0` places the camera without damping (first frame, teleports).
func follow(target: Vector3, dt: float = 0.0) -> void:
	var goal := target.y
	if ground_fn.is_valid():
		goal = float(ground_fn.call(Vector2(target.x, target.z)))
	if not _y_ready or dt <= 0.0:
		_focus_y = goal
		_y_ready = true
	else:
		_focus_y = smooth_y(_focus_y, goal, dt)
	var focus := Vector3(target.x, _focus_y, target.z)
	var off := Vector3(sin(YAW) * cos(PITCH), sin(PITCH), cos(YAW) * cos(PITCH)) * distance
	global_position = focus + off
	look_at(focus)


## Exponential damping with a speed cap; large jumps (teleport, region change) snap.
static func smooth_y(cur: float, goal: float, dt: float, rate: float = Y_RATE, max_speed: float = Y_MAX_SPEED) -> float:
	if absf(goal - cur) > Y_SNAP:
		return goal
	var step := (goal - cur) * (1.0 - exp(-rate * dt))
	var cap := max_speed * dt
	return cur + clampf(step, -cap, cap)


## Ground-plane (xz) unit vectors for camera-relative movement: [forward, right].
static func ground_axes() -> Array:
	var f := Vector2(-sin(YAW), -cos(YAW))
	return [f, Vector2(-f.y, f.x)]
