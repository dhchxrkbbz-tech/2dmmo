class_name ProceduralPose
extends SkeletonModifier3D
## V-002 procedural layer on top of the animation: IK foot placement against a ground sampler,
## breathing (chest scale) and secondary motion (spring lag on tail/hair/cape bones).

const LEGS := [["LeftUpperLeg", "LeftLowerLeg", "LeftFoot"], ["RightUpperLeg", "RightLowerLeg", "RightFoot"]]
const SPRING_PREFIX := ["Tail", "Hair", "Cape", "Cloth"]
const BREATH_HZ := 0.28
const BREATH_AMP := 0.012
const PELVIS_LIMIT := 0.3
const PLANT_HEIGHT := 0.04
const PLANT_FADE := 0.2
const SPRING_STIFF := 60.0
const SPRING_DAMP := 7.0
const SPRING_GAIN := 0.05
const SPRING_MAX := 0.5
const MIN_ERROR := 0.004
const IK_FADE := 0.15
const ENGAGE_ERROR := 0.025  ## ground must differ from the entity origin by this much before the leg IK runs

var ground := Callable()  ## (Vector2 world xz) -> float world y; invalid = IK off
var ik_on := false  ## target; `ik_weight` follows it over IK_FADE seconds
var ik_weight := 0.0
var forward := Vector3(0, 0, 1)  ## world-space facing; the knee always bends toward it
var base_y := 0.0  ## world y of the entity origin
var local_velocity := Vector3.ZERO
var _t := randf() * 10.0
var _spring := Vector2.ZERO
var _spring_v := Vector2.ZERO
var _spring_bones: Array = []
var _chest := -1
var _hips := -1
var _legs: Array = []
var _ready_done := false


func _prepare(sk: Skeleton3D) -> void:
	_ready_done = true
	_chest = sk.find_bone("Chest")
	_hips = sk.find_bone("Hips")
	for leg: Array in LEGS:
		var ids := [sk.find_bone(leg[0]), sk.find_bone(leg[1]), sk.find_bone(leg[2])]
		if not -1 in ids:
			_legs.append(ids)
	for i in sk.get_bone_count():
		var bn := sk.get_bone_name(i)
		for p: String in SPRING_PREFIX:
			if bn.begins_with(p):
				_spring_bones.append(i)
				break


func _process_modification_with_delta(delta: float) -> void:
	var sk := get_skeleton()
	if sk == null:
		return
	if not _ready_done:
		_prepare(sk)
	_t += delta
	_breathe(sk)
	_secondary(sk, delta)
	ik_weight = move_toward(ik_weight, 1.0 if ik_on and ground.is_valid() else 0.0, delta / IK_FADE)
	if ik_weight > 0.0 and ground.is_valid() and _legs.size() == 2:
		_feet(sk)


func _breathe(sk: Skeleton3D) -> void:
	if _chest < 0:
		return
	var calm := clampf(1.0 - Vector2(local_velocity.x, local_velocity.z).length() / 1.5, 0.0, 1.0)
	var k := 1.0 + BREATH_AMP * calm * sin(_t * TAU * BREATH_HZ * 4.0)
	sk.set_bone_pose_scale(_chest, sk.get_bone_pose_scale(_chest) * Vector3(k, k, 1.0 + (k - 1.0) * 0.5))


func _secondary(sk: Skeleton3D, delta: float) -> void:
	if _spring_bones.is_empty():
		return
	var target := Vector2(clampf(-local_velocity.z * SPRING_GAIN, -SPRING_MAX, SPRING_MAX),
		clampf(local_velocity.x * SPRING_GAIN, -SPRING_MAX, SPRING_MAX))
	var dt := minf(delta, 0.05)
	_spring_v += ((target - _spring) * SPRING_STIFF - _spring_v * SPRING_DAMP) * dt
	_spring += _spring_v * dt
	var depth := 1.0
	for i: int in _spring_bones:
		var g := sk.get_bone_global_pose(i)
		g.basis = Basis(Quaternion(Vector3(1, 0, 0), _spring.x * depth) * Quaternion(Vector3(0, 0, 1), _spring.y * depth)) * g.basis
		sk.set_bone_global_pose(i, g)
		depth += 0.4


func _feet(sk: Skeleton3D) -> void:
	var gt := sk.global_transform
	var inv := gt.affine_inverse()
	var feet: Array = []
	for ids: Array in _legs:
		var fw := gt * sk.get_bone_global_pose(ids[2]).origin
		feet.append({"h": fw.y - base_y, "gy": float(ground.call(Vector2(fw.x, fw.z)))})
	var d0: float = feet[0].gy - base_y
	var d1: float = feet[1].gy - base_y
	if absf(d0) < ENGAGE_ERROR and absf(d1) < ENGAGE_ERROR:
		return
	var pole := (gt.basis.inverse() * forward).normalized()
	var w0 := _plant(feet[0].h)
	var w1 := _plant(feet[1].h)
	var pelvis := clampf(minf(d0, d1), -PELVIS_LIMIT, PELVIS_LIMIT) * maxf(w0, w1) * ik_weight
	if _hips >= 0 and absf(pelvis) > MIN_ERROR:
		var hp := sk.get_bone_global_pose(_hips)
		hp.origin += gt.basis.inverse() * Vector3(0, pelvis, 0)
		sk.set_bone_global_pose(_hips, hp)
	for i in 2:
		var ids: Array = _legs[i]
		var fp := sk.get_bone_global_pose(ids[2])
		var fw := gt * fp.origin
		var want := lerpf(fw.y, float(feet[i].gy) + float(feet[i].h), _plant(feet[i].h) * ik_weight)
		var target := inv * Vector3(fw.x, want, fw.z)
		_solve(sk, ids, target, pole)


static func _plant(h: float) -> float:
	return clampf(1.0 - (h - PLANT_HEIGHT) / PLANT_FADE, 0.0, 1.0)


## Analytic two-bone solve in skeleton space, knee toward `pole`; the foot keeps its animated orientation.
static func _solve(sk: Skeleton3D, ids: Array, target: Vector3, pole: Vector3) -> void:
	var up := sk.get_bone_global_pose(ids[0])
	var lo := sk.get_bone_global_pose(ids[1])
	var ft := sk.get_bone_global_pose(ids[2])
	var a := up.origin
	var l1 := a.distance_to(lo.origin)
	var l2 := lo.origin.distance_to(ft.origin)
	var to := target - a
	var d := clampf(to.length(), absf(l1 - l2) + 0.001, l1 + l2 - 0.001)
	var dir := to.normalized()
	var perp := pole - dir * pole.dot(dir)
	if perp.length() < 0.0001:
		return
	var x := (l1 * l1 - l2 * l2 + d * d) / (2.0 * d)
	var knee := a + dir * x + perp.normalized() * sqrt(maxf(l1 * l1 - x * x, 0.0))
	up.basis = Basis(Quaternion((lo.origin - a).normalized(), (knee - a).normalized())) * up.basis
	sk.set_bone_global_pose(ids[0], up)
	lo = sk.get_bone_global_pose(ids[1])
	var foot_now := sk.get_bone_global_pose(ids[2]).origin
	lo.basis = Basis(Quaternion((foot_now - lo.origin).normalized(), (a + dir * d - lo.origin).normalized())) * lo.basis
	sk.set_bone_global_pose(ids[1], lo)
	var fixed := sk.get_bone_global_pose(ids[2])
	fixed.basis = ft.basis
	sk.set_bone_global_pose(ids[2], fixed)
