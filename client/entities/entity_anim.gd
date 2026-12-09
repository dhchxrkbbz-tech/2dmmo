class_name EntityAnim
extends RefCounted
## V-002 animation layer for rigged views: locomotion blend space (velocity relative to facing),
## one-shots (upper-body or full), life transition (alive / dead / pose loop), plus the pure selection
## rules (blend position, clip picks, IK and lean rules) that the unit tests cover.

const WALK_SPEED := 5.0  ## balance.player.move_speed_mps: the walk clip
const RUN_SPEED := 8.0  ## walk x balance.player.sprint_mult: the run clip
const DEADZONE := 0.25
const BLEND_RATE := 10.0
const LOCO_2D := {
	"idle": Vector2(0, 0), "walk": Vector2(0, 0.5), "run": Vector2(0, 1), "backpedal": Vector2(0, -0.5),
	"strafe_left": Vector2(-0.6, 0), "strafe_right": Vector2(0.6, 0),
}
const LOCO_1D := {"idle": 0.0, "walk": 0.5, "run": 1.0}
## Mocap sets (anims_mocap.glb) carry a true walk, run at move speed and sprint at sprint speed.
const MOCAP_WALK_SPEED := 1.6  ## mirrors tools/blender/mocap/clips.py WALK_SPEED
const LOCO_MOCAP := {
	"idle": 0.0, "walk": 0.5 * MOCAP_WALK_SPEED / WALK_SPEED, "run": 0.5, "sprint": 1.0,
}
const REQUIRED := ["idle", "walk", "run"]
const ATTACK_CHAIN := [["attack_1", "attack"], ["attack_2", "attack"], ["attack_3", "pounce", "attack"]]
const WEAPON_CHAIN := {
	"bow": [["shoot", "attack"]], "staff": [["cast", "attack"]], "tome": [["cast", "attack"]],
	"mace": [["attack_3", "attack"], ["attack_1", "attack"]],
}
const WEAPON_LIB := "res://assets/generated/characters/anims_weapons.glb"
const WEAPON_LIB_NAME := "weapons"
const MOCAP_LIB := "res://assets/generated/characters/anims_mocap.glb"
const MOCAP_LIB_NAME := "mocap"
const MOCAP_LOOPED := ["idle", "walk", "run", "sprint", "bow_hold", "swim"]
const WEAPON_ATTACK := {"sword": "attack_sword", "mace": "attack_mace", "bow": "attack_bow"}
const WEAPON_CAST := {"staff": "cast_staff"}
const ABILITY_CLIPS := ["shield_bash", "cleave", "piercing_shot", "arrow_rain", "smite", "heal_circle"]
const BOW_CLIPS := ["attack_bow", "piercing_shot", "arrow_rain"]
## Impact (or arrow release) second per clip; mirrors tools/blender/hae/weapon_anims.py CLIPS.
const IMPACT_S := {
	"attack_sword": 0.267, "attack_mace": 0.467, "attack_bow": 0.567, "cast_staff": 0.4, "shield_bash": 0.2,
	"cleave": 0.3, "piercing_shot": 0.4, "arrow_rain": 0.6, "smite": 0.4, "heal_circle": 0.6,
}
## Clips that leave a swing trail, and the gear slot whose model carries it.
const TRAIL_SLOT := {
	"attack_sword": "weapon", "attack_mace": "weapon", "cast_staff": "weapon", "cleave": "weapon", "smite": "weapon",
	"shield_bash": "offhand",
}
const COMBO_WINDOW_MS := 1200
const HIT_CLIPS := ["hit", "hit_2"]
const DEATH_CLIPS := ["death", "death_2", "death_3"]
const UPPER_BONES := ["Spine", "Chest", "UpperChest", "Neck", "Head", "UpperArm", "LowerArm", "Hand", "Shoulder"]
const MAX_LEAN_PITCH := 7.0
const MAX_LEAN_ROLL := 9.0
const LEAN_PITCH_K := 0.9
const LEAN_ROLL_K := 1.4

static var _lib_cache := {}

var tree: AnimationTree
var avail := {}  ## short clip name -> full animation name
var has_2d := false
var upper_ok := false
var _bt: AnimationNodeBlendTree


static func blend_position(local_vel: Vector3, run_speed: float = RUN_SPEED) -> Vector2:
	## local_vel: velocity in the character's frame (+Z forward, +X left). Returns (strafe right+, forward+).
	## Walk speed lands on the walk clip (0.5), `run_speed` on the run clip (1.0).
	var l := Vector2(local_vel.x, local_vel.z).length()
	if l < DEADZONE:
		return Vector2.ZERO
	var walk := run_speed * WALK_SPEED / RUN_SPEED
	var m := 0.5 * l / walk if l <= walk else 0.5 + 0.5 * (l - walk) / (run_speed - walk)
	return Vector2(-local_vel.x, local_vel.z) / l * minf(m, 1.0)


static func pick(cands: Array, available: Dictionary) -> String:
	for c: String in cands:
		if available.has(c):
			return c
	return ""


static func attack_clip(weapon_type: String, combo: int, available: Dictionary) -> String:
	var own: String = WEAPON_ATTACK.get(weapon_type, "")
	if own != "" and available.has(own) and not (weapon_type == "sword" and combo % 2 == 1 and available.has("attack_2")):
		return own
	var chain: Array = WEAPON_CHAIN.get(weapon_type, ATTACK_CHAIN)
	return pick(chain[combo % chain.size()], available)


static func cast_clip(weapon_type: String, available: Dictionary) -> String:
	return pick([WEAPON_CAST.get(weapon_type, "cast"), "cast", "attack"], available)


static func ability_clip(ab: String, available: Dictionary) -> String:
	return ab if ab in ABILITY_CLIPS and available.has(ab) else ""


## Seconds from clip start to its impact moment; -1 when the clip has none.
static func impact_delay(clip: String) -> float:
	return IMPACT_S.get(clip, -1.0)


## First bow clip name containing `kind` (draw, hold, release), exact "bow_<kind>" first; "" when absent.
static func bow_clip(names: PackedStringArray, kind: String) -> String:
	for n: String in names:
		if n.to_lower() == "bow_" + kind or n.to_lower() == kind:
			return n
	for n: String in names:
		if n != "RESET" and kind in n.to_lower():
			return n
	return ""


static func next_combo(prev: int, last_ms: int, now_ms: int) -> int:
	return prev + 1 if now_ms - last_ms <= COMBO_WINDOW_MS and last_ms > 0 else 0


## Per-class dodge clip (warrior leap, ranger roll, cleric blink arrival); a class without an entry rolls.
const DODGE_BY_CLASS := {"warrior": "leap", "ranger": "roll", "cleric": "cast"}


static func dodge_clip(local_vel: Vector3, available: Dictionary, class_id: String = "") -> String:
	var want: String = DODGE_BY_CLASS.get(class_id, "roll")
	if want == "cast":
		return pick([want, "roll"], available)
	if Vector2(local_vel.x, local_vel.z).length() >= DEADZONE and absf(local_vel.x) > absf(local_vel.z):
		want = "dodge_left" if local_vel.x > 0 else "dodge_right"
	elif local_vel.z < -DEADZONE:
		want = "dodge_back"
	return pick([want, "pounce", "roll"] if want == "leap" else [want, "roll"], available)


## Locomotion transitions (mocap run_start / run_stop) from the smoothed planar speed of the last two updates:
## a forward start from standing, or a sharp drop out of a run. "" when neither.
const START_FROM := 0.5  ## m/s: below this the body counts as standing
const START_FWD := 0.8  ## m/s forward needed in the update that crosses START_FROM
const STOP_FROM := 3.5  ## m/s: a stop only follows a run
const STOP_TO := 2.0


static func loco_transition(prev_speed: float, speed: float, forward: float) -> String:
	if prev_speed < START_FROM and speed >= START_FROM and forward >= START_FWD * speed:
		return "run_start"
	if prev_speed >= STOP_FROM and speed < STOP_TO:
		return "run_stop"
	return ""


## A playing transition is dropped once the player contradicts it (stops while starting, moves while stopping).
static func transition_broken(clip: String, speed: float) -> bool:
	return (clip == "run_start" and speed < START_FROM) or (clip == "run_stop" and speed > STOP_TO)


## Telegraph pose before a mob's basic attack: its own windup clip, else the guard pose, else idle.
static func windup_clip(available: Dictionary) -> String:
	return pick(["windup", "block", "idle"], available)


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


static func track_prefix(anim: Animation) -> String:
	for i in anim.get_track_count():
		var p := str(anim.track_get_path(i))
		if ":" in p:
			return p.get_slice(":", 0)
	return ""


static func _first_player(n: Node) -> AnimationPlayer:
	if n is AnimationPlayer:
		return n
	for c in n.get_children():
		var r := _first_player(c)
		if r != null:
			return r
	return null


## Clips of a bone-only library GLB (anims_weapons, anims_mocap) with their bone tracks re-rooted under
## `prefix` (the character's own skeleton path), so any humanoid GLB with the shared bone names plays them.
## `looped` clips get linear looping. Null when the file is missing.
static func _build_library(path: String, prefix: String, looped: Array = []) -> AnimationLibrary:
	if not ResourceLoader.exists(path):
		return null
	var scene := load(path) as PackedScene
	if scene == null:
		return null
	var root := scene.instantiate()
	var src := _first_player(root)
	var lib := AnimationLibrary.new()
	if src != null:
		for n in src.get_animation_list():
			var short := str(n).get_slice("|", str(n).get_slice_count("|") - 1)
			if short == "RESET":
				continue
			var a := src.get_animation(n).duplicate() as Animation
			if short in looped:
				a.loop_mode = Animation.LOOP_LINEAR
			for i in a.get_track_count():
				var p := str(a.track_get_path(i))
				if ":" in p:
					a.track_set_path(i, NodePath(prefix + ":" + p.substr(p.find(":") + 1)))
			lib.add_animation(StringName(short), a)
	root.free()
	return lib if lib.get_animation_list().size() > 0 else null


## Adds the weapon clip library to a humanoid player (needs the weapon socket bone). False when not applicable.
static func add_weapon_library(player: AnimationPlayer, skeleton: Skeleton3D, idle: String) -> bool:
	return _add_library(player, skeleton, idle, WEAPON_LIB, WEAPON_LIB_NAME, [])


## Adds the mocap clip library (anims_mocap.glb) to a humanoid player; its clips override the procedural ones
## of the same name through clip_map. False when not applicable or the file is missing (old clips stay).
static func add_mocap_library(player: AnimationPlayer, skeleton: Skeleton3D, idle: String) -> bool:
	return _add_library(player, skeleton, idle, MOCAP_LIB, MOCAP_LIB_NAME, MOCAP_LOOPED)


static func _add_library(player: AnimationPlayer, skeleton: Skeleton3D, idle: String, path: String,
		lib_name: String, looped: Array) -> bool:
	if skeleton == null or skeleton.find_bone("Socket_WeaponR") < 0 or idle == "" or not player.has_animation(idle):
		return false
	if player.has_animation_library(lib_name):
		return true
	var prefix := track_prefix(player.get_animation(idle))
	if prefix == "":
		return false
	var key := path + "|" + prefix
	if not _lib_cache.has(key):
		_lib_cache[key] = _build_library(path, prefix, looped)
	var lib: AnimationLibrary = _lib_cache[key]
	if lib == null:
		return false
	player.add_animation_library(lib_name, lib)
	return true


## Lower-case clip name without library prefix or Blender action path ("mocap/Run" -> "run").
static func short_name(n: String) -> String:
	return n.get_slice("/", n.get_slice_count("/") - 1).get_slice("|", n.get_slice_count("|") - 1).to_lower()


## Short clip name -> full animation name; a mocap clip wins over a same-named procedural one.
static func clip_map(names: PackedStringArray) -> Dictionary:
	var clips := {}
	for n: String in names:
		var s := short_name(n)
		if not clips.has(s) or n.begins_with(MOCAP_LIB_NAME + "/"):
			clips[s] = n
	return clips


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
		var fwd := loco_points()
		for n: String in LOCO_2D.keys() + ["sprint"]:
			if avail.has(n):
				var at: Vector2 = Vector2(0, fwd[n]) if fwd.has(n) else LOCO_2D[n]
				bs.add_blend_point(_clip_node(n), at, -1, StringName(n))
		return bs
	var b1 := AnimationNodeBlendSpace1D.new()
	b1.min_space = 0.0
	b1.max_space = 1.0
	var pts := loco_points()
	for n: String in pts:
		if avail.has(n):
			b1.add_blend_point(_clip_node(n), pts[n], -1, StringName(n))
	return b1


## Forward-axis blend points: the mocap set (with sprint) or the old walk/run pair.
func loco_points() -> Dictionary:
	return LOCO_MOCAP if avail.has("sprint") else LOCO_1D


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


## Cuts a running upper-body one-shot (attack / cast) so a full-body clip is not fought by it.
func stop_upper() -> void:
	tree.set("parameters/Upper/request", AnimationNodeOneShot.ONE_SHOT_REQUEST_ABORT)


## Cuts a running full-body one-shot (used to drop a start/stop transition the player overrode).
func stop_full() -> void:
	tree.set("parameters/Full/request", AnimationNodeOneShot.ONE_SHOT_REQUEST_ABORT)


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
