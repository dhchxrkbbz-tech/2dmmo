class_name IsoCamera
extends Camera3D
## Fixed isometric 3/4 camera (D-01): constant yaw/pitch, limited zoom, follows a target.

const YAW := PI / 4.0
const PITCH := deg_to_rad(50.0)
const MIN_DIST := 12.0
const MAX_DIST := 30.0
const ZOOM_STEP := 1.5

var distance := 20.0


func _init() -> void:
	fov = 30.0
	far = 200.0


func zoom(dir: int) -> void:
	distance = clampf(distance + dir * ZOOM_STEP, MIN_DIST, MAX_DIST)


func follow(target: Vector3) -> void:
	var off := Vector3(sin(YAW) * cos(PITCH), sin(PITCH), cos(YAW) * cos(PITCH)) * distance
	global_position = target + off
	look_at(target)


## Ground-plane (xz) unit vectors for camera-relative movement: [forward, right].
static func ground_axes() -> Array:
	var f := Vector2(-sin(YAW), -cos(YAW))
	return [f, Vector2(-f.y, f.x)]
