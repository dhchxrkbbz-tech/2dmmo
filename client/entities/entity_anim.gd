class_name EntityAnim
extends RefCounted
## V-002 animation layer for rigged views: locomotion blend space (velocity relative to facing),
## one-shots (upper-body or full), life transition (alive / dead / pose loop), plus the pure selection
## rules (blend position, clip picks, IK and lean rules) that the unit tests cover.

const RUN_SPEED := 5.0
const DEADZONE := 0.25
const BLEND_RATE := 10.0
const LOCO_2D := {
	"idle": Vector2(0, 0), "walk": Vector2(0, 0.5), "run": Vector2(0, 1), "backpedal": Vector2(0, -0.5),
	"strafe_left": Vector2(-0.6, 0), "strafe_right": Vector2(0.6, 0),
}
const LOCO_1D := {"idle": 0.0, "walk": 0.5, "run": 1.0}
const REQUIRED := ["idle", "walk", "run"]
const ATTACK_CHAIN := [["attack_1", "attack"], ["attack_2", "attack"], ["attack_3", "pounce", "attack"]]
const WEAPON_CHAIN := {
	"bow": [["shoot", "attack"]], "staff": [["cast", "attack"]], "tome": [["cast", "attack"]],
	"mace": [["attack_3", "attack"], ["attack_1", "attack"]],
}
const COMBO_WINDOW_MS := 1200
const HIT_CLIPS := ["hit", "hit_2"]
const DEATH_CLIPS := ["death", "death_2", "death_3"]
const UPPER_BONES := ["Spine", "Chest", "UpperChest", "Neck", "Head", "UpperArm", "LowerArm", "Hand", "Shoulder"]
const MAX_LEAN_PITCH := 7.0
const MAX_LEAN_ROLL := 9.0
const LEAN_PITCH_K := 0.9
const LEAN_ROLL_K := 1.4

var tree: AnimationTree
var avail := {}  ## short clip name -> full animation name
var has_2d := false
var upper_ok := false
var _bt: AnimationNodeBlendTree


static func blend_position(local_vel: Vector3, run_speed: float = RUN_SPEED) -> Vector2:
	## local_vel: velocity in the character's frame (+Z forward, +X left). Returns (strafe right+, forward+).
	if Vector2(local_vel.x, local_vel.z).length() < DEADZONE:
		return Vector2.ZERO
	return Vector2(clampf(-local_vel.x / run_speed, -1.0, 1.0), clampf(local_vel.z / run_speed, -1.0, 1.0))


static func pick(cands: Array, available: Dictionary) -> String:
	for c: String in cands:
		if available.has(c):
			return c
	return ""


static func attack_clip(weapon_type: String, combo: int, available: Dictionary) -> String:
	var chain: Array = WEAPON_CHAIN.get(weapon_type, ATTACK_CHAIN)
	return pick(chain[combo % chain.size()], available)


static func next_combo(prev: int, last_ms: int, now_ms: int) -> int:
	return prev + 1 if now_ms - last_ms <= COMBO_WINDOW_MS and last_ms > 0 else 0


static func dodge_clip(local_vel: Vector3, available: Dictionary) -> String:
	var want := "roll"
	if Vector2(local_vel.x, local_vel.z).length() >= DEADZONE and absf(local_vel.x) > absf(local_vel.z):
		want = "dodge_left" if local_vel.x > 0 else "dodge_right"
	elif local_vel.z < -DEADZONE:
		want = "dodge_back"
	return pick([want, "roll"], available)


static func variant(names: Array, available: Dictionary, seed_value: int) -> String:
	var have: Array = names.filter(func(n: String) -> bool: return available.has(n))
	return "" if have.is_empty() else have[absi(seed_value) % have.size()]


## Attack and cast play on the upper body only while moving; everything else takes the whole body.
static func shot_slot(kind: String, moving: bool) -> String:
	return "upper" if moving and kind in ["attack", "cast"] else "full"


## IK feet run only for visible, near, living views that are not mid-roll and have a ground sampler.
static func ik_active(far: bool, on_screen: bool, state: String, has_ground: bool) -> bool:
	return has_ground and on_screen and not far and state != "dead" and state != "dodge" and state != "swim"


## Body lean in degrees: x = pitch into acceleration, z = roll into turns (turn_rate rad/s, speed m/s).
static func lean_angles(local_accel: Vector3, turn_rate: float, speed: float) -> Vector2:
	return Vector2(clampf(local_accel.z * LEAN_PITCH_K, -MAX_LEAN_PITCH, MAX_LEAN_PITCH),
		clampf(-turn_rate * speed * LEAN_ROLL_K, -MAX_LEAN_ROLL, MAX_LEAN_ROLL))


static func can_build(clips: Dictionary) -> bool:
	for n: String in REQUIRED:
		if not clips.has(n):
			return false
	return true


## Builds the tree on `host` (a node beside the AnimationPlayer's model). Returns false when the clip
## set is the old one; the caller then keeps plain AnimationPlayer playback.
func setup(host: Node, player: AnimationPlayer, skeleton: Skeleton3D, clips: Dictionary) -> bool:
	if not can_build(clips):
		return false
	avail = clips
	has_2d = clips.has("backpedal") and clips.has("strafe_left") and clips.has("strafe_right")
	_bt = AnimationNodeBlendTree.new()
	_bt.add_node("Loco", _loco())
	var upper := AnimationNodeOneShot.new()
	upper.fadein_time = 0.08
	upper.fadeout_time = 0.15
	upper_ok = _filter(upper, player, skeleton)
	var full := AnimationNodeOneShot.new()
	full.fadein_time = 0.08
	full.fadeout_time = 0.15
	_bt.add_node("Upper", upper)
	_bt.add_node("UpperAnim", AnimationNodeAnimation.new())
	_bt.add_node("Full", full)
	_bt.add_node("FullAnim", AnimationNodeAnimation.new())
	var life := AnimationNodeTransition.new()
	life.input_count = 3
	life.set_input_name(0, "alive")
	life.set_input_name(1, "dead")
	life.set_input_name(2, "pose")
	life.xfade_time = 0.2
	_bt.add_node("Life", life)
	_bt.add_node("DeadAnim", AnimationNodeAnimation.new())
	_bt.add_node("PoseAnim", AnimationNodeAnimation.new())
	_bt.connect_node("Upper", 0, "Loco")
	_bt.connect_node("Upper", 1, "UpperAnim")
	_bt.connect_node("Full", 0, "Upper")
	_bt.connect_node("Full", 1, "FullAnim")
	_bt.connect_node("Life", 0, "Full")
	_bt.connect_node("Life", 1, "DeadAnim")
	_bt.connect_node("Life", 2, "PoseAnim")
	_bt.connect_node("output", 0, "Life")
	tree = AnimationTree.new()
	host.add_child(tree)
	tree.root_node = tree.get_path_to(player.get_node(player.root_node))
	tree.anim_player = tree.get_path_to(player)
	tree.tree_root = _bt
	tree.active = true
	return true


func _loco() -> AnimationRootNode:
	if has_2d:
		var bs := AnimationNodeBlendSpace2D.new()
		bs.min_space = Vector2(-1, -1)
		bs.max_space = Vector2(1, 1)
		for n: String in LOCO_2D:
			if avail.has(n):
				bs.add_blend_point(_clip_node(n), LOCO_2D[n], -1, StringName(n))
		return bs
	var b1 := AnimationNodeBlendSpace1D.new()
	b1.min_space = 0.0
	b1.max_space = 1.0
	for n: String in LOCO_1D:
		if avail.has(n):
			b1.add_blend_point(_clip_node(n), LOCO_1D[n], -1, StringName(n))
	return b1


func _clip_node(n: String) -> AnimationNodeAnimation:
	var a := AnimationNodeAnimation.new()
	a.animation = StringName(avail[n])
	return a


## Restricts the upper one-shot to spine/arm/head bones; false when the track paths cannot be resolved.
func _filter(os: AnimationNodeOneShot, player: AnimationPlayer, skeleton: Skeleton3D) -> bool:
	if skeleton == null or not avail.has("idle"):
		return false
	var anim := player.get_animation(StringName(avail["idle"]))
	var prefix := ""
	for i in anim.get_track_count():
		var p := str(anim.track_get_path(i))
		if ":" in p:
			prefix = p.get_slice(":", 0)
			break
	if prefix == "":
		return false
	os.filter_enabled = true
	var any := false
	for i in skeleton.get_bone_count():
		var bn := skeleton.get_bone_name(i)
		for key: String in UPPER_BONES:
			if key in bn:
				os.set_filter_path(NodePath("%s:%s" % [prefix, bn]), true)
				any = true
				break
	return any


func set_loco(v: Vector2) -> void:
	tree.set("parameters/Loco/blend_position", v if has_2d else v.y)


## slot "upper" or "full"; clip is a short name. Returns false when the clip does not exist.
func fire(slot: String, clip: String) -> bool:
	if not avail.has(clip):
		return false
	if slot == "upper" and not upper_ok:
		slot = "full"
	var node := _bt.get_node("UpperAnim" if slot == "upper" else "FullAnim") as AnimationNodeAnimation
	node.animation = StringName(avail[clip])
	tree.set("parameters/%s/request" % ("Upper" if slot == "upper" else "Full"), AnimationNodeOneShot.ONE_SHOT_REQUEST_FIRE)
	return true


func set_dead(on: bool, clip: String = "death") -> void:
	if on and avail.has(clip):
		(_bt.get_node("DeadAnim") as AnimationNodeAnimation).animation = StringName(avail[clip])
	tree.set("parameters/Life/transition_request", "dead" if on and avail.has(clip) else "alive")


## A looping pose clip (talk, sit, block) over the locomotion; "" returns to locomotion.
func set_pose(clip: String) -> void:
	if clip != "" and avail.has(clip):
		(_bt.get_node("PoseAnim") as AnimationNodeAnimation).animation = StringName(avail[clip])
		tree.set("parameters/Life/transition_request", "pose")
	elif tree.get("parameters/Life/current_state") == "pose":
		tree.set("parameters/Life/transition_request", "alive")
