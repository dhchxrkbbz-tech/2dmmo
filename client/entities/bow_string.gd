class_name BowString
extends SkeletonModifier3D
## WPN-002: on the bow's own Skeleton3D, pulls the `String` bone to the archer's string fingers while drawing
## (after the bow clip has bent the limbs), then springs it back to rest on release.

const MAX_DRAW := 0.8  ## metres from the rest string, the bow GLB's DRAW plus slack
const FADE_IN := 0.12
const SPRING_TIME := 0.45
const SPRING_DAMP := 25.0
const SPRING_FREQ := 38.0

var hand: Callable  ## () -> Vector3, the string point in world space
var _bone := -1
var _rest := Vector3.ZERO  ## rest pose position (parent space)
var _drawing := false
var _w := 0.0
var _spring_t := -1.0
var _last := Vector3.ZERO


func _ready() -> void:
	var sk := get_skeleton()
	if sk != null:
		_bone = sk.find_bone("String")
		if _bone >= 0:
			_rest = sk.get_bone_rest(_bone).origin


func draw() -> void:
	_drawing = true
	_spring_t = -1.0


func release() -> void:
	if _drawing:
		_drawing = false
		_spring_t = 0.0


func _process_modification_with_delta(delta: float) -> void:
	var sk := get_skeleton()
	if sk == null or _bone < 0:
		return
	if _drawing and hand.is_valid():
		_w = minf(1.0, _w + delta / FADE_IN)
		var p := target_local(sk, hand.call())
		_last = sk.get_bone_pose_position(_bone).lerp(p, _w)
		sk.set_bone_pose_position(_bone, _last)
	elif _spring_t >= 0.0:
		_spring_t += delta
		_w = 0.0
		var k := exp(-SPRING_DAMP * _spring_t) * cos(SPRING_FREQ * _spring_t)
		sk.set_bone_pose_position(_bone, _rest + (_last - _rest) * k)
		if _spring_t > SPRING_TIME:
			_spring_t = -1.0


## World point -> String bone pose position (parent space), clamped in the bow model frame.
func target_local(sk: Skeleton3D, world: Vector3) -> Vector3:
	var p := clamp_draw(sk.global_transform.affine_inverse() * world, sk.get_bone_global_rest(_bone).origin)
	var parent := sk.get_bone_parent(_bone)
	return (sk.get_bone_global_pose(parent).affine_inverse() * p) if parent >= 0 else p


## Bow model frame: the string never crosses the riser (-Z is toward the archer) and stretches at most MAX_DRAW.
static func clamp_draw(p: Vector3, rest: Vector3) -> Vector3:
	var d := p - rest
	d.z = minf(d.z, 0.0)
	return rest + d.limit_length(MAX_DRAW)
