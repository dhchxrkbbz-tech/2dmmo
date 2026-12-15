class_name EntityView
extends Node3D
## Visual for a player or mob: rigged GLB + class weapons on sockets, animation from server
## state, HP bar, hit flash. Mobs use the mobs.json `model` GLB and `scale` (fallback: tinted humanoid_base).

const MODEL := "res://assets/generated/characters/humanoid_base.glb"
const MOB_MODEL := "res://assets/generated/mobs/%s.glb"
const NPC_MODEL := "res://assets/generated/npcs/%s.glb"
const NPC_TINTS := {
	"npc_merchant": Color(0.95, 0.8, 0.45), "npc_blacksmith": Color(0.75, 0.6, 0.55), "npc_mage": Color(0.6, 0.65, 1.0),
	"npc_guard": Color(0.65, 0.75, 0.85), "npc_elder": Color(0.85, 0.85, 0.85),
}
const NAME_Y := 2.3
const NPC_NAME_COLOR := Color(0.55, 0.9, 1.0)
const MARKER_COLORS := {"available": Color(1.0, 0.85, 0.2), "ready": Color(1.0, 0.85, 0.2), "active": Color(0.6, 0.6, 0.6)}
const WEAPON_DIR := "res://assets/generated/weapons/%s.glb"
const ARMOR_DIR := "res://assets/generated/armor/%s.glb"
const ARMOR_SLOTS := ["helmet", "chest", "gloves", "boots"]
const BodyZones := preload("res://entities/body_zones.gd")
const CloakRig := preload("res://entities/cloak_rig.gd")
const SOCKET_FOR_TYPE := {
	"sword": "Socket_WeaponR", "wand": "Socket_WeaponR", "staff": "Socket_WeaponR",
	"bow": "LeftHand", "shield": "Socket_ShieldL", "tome": "Socket_ShieldL", "quiver": "Socket_Back",
}
const ANIM_FOR_STATE := {
	"idle": "idle", "move": "run", "attack": "attack", "cast": "cast", "dead": "death", "swim": "swim",
}
const LOOPED := ["idle", "run", "talk", "walk", "backpedal", "strafe_left", "strafe_right", "block", "sit", "idle_2", "emote_wave", "emote_cheer"]
const ARROW_MODEL := "res://assets/generated/projectiles/projectile_arrow.glb"
const RING_Y := 0.06
const RING_WIDTH := 0.14
const SIDESTEP_M := 0.45
const SIDESTEP_S := 0.12
const BODY_HEIGHT := {"player": 1.85, "npc": 1.8, "mob": 1.6}
const PLAYER_RADIUS := 0.4
const MOB_RADIUS := 0.5  ## balance.body.mob_radius_m, times the mob scale
## Per-type grip on the attach bone. Bow: inverse of the hero's LeftHand basis at full draw (attack_bow 0.567 s), so the
## bow stands upright in the fist with the string (-Z) toward the body; the origin (grip) sits 8 cm along the hand.
static var GRIP_FOR_TYPE := {
	"staff": Transform3D(Basis(Vector3(1, 0, 0), deg_to_rad(50.0)), Vector3.ZERO),
	"shield": Transform3D(Basis.IDENTITY, Vector3(0, 0.12, 0)),
	"bow": Transform3D(Basis(Vector3(0.64, 0.26, 0.72), Vector3(0.76, -0.11, -0.64), Vector3(-0.09, 0.96, -0.27)).orthonormalized(), Vector3(0, 0.08, 0)),
}
## Arrow in RightHand: the hero's RightHand basis at full draw mapped so the -Z tip points forward and +Y up.
## Bow carried while not drawing: held in the model frame (upright, string toward the body) and leaned so the lower
## limb points down-forward, whatever the hand bone does in idle / run.
const BOW_CARRY_TILT := 62.0
const BOW_CARRY_GRIP := Vector3(-0.011, 0.094, -0.019)  ## fist centre in the LeftHand bone frame
const BOW_GRIP_MIX_RATE := 10.0
const BOW_DRAW_TAIL := 0.2
static var ARROW_BASIS := Basis(Vector3(-0.35, 0.36, 0.87), Vector3(0.70, 0.71, -0.01), Vector3(-0.62, 0.60, -0.50))
const ARROW_OFFSET := Vector3(0, 0.06, 0)
## WPN-002 draw: string between the fingers in the RightHand bone frame. While drawing the bow is aimed along the
## line from the string fingers to the bow fist, the arrow lies on that line (nock on the string, tip past the
## riser) and BowString pulls the bow's String bone to the fingers.
const STRING_POINT := Vector3(0, 0.09, 0)
const AIM_MIN_DRAW := 0.15  ## metres between fingers and fist below which the bow keeps facing forward
const TRAIL_LEAD := 0.1
const TRAIL_TIME := 0.25
const MOTION_RATE := 12.0
const TELEPORT_SPEED := 30.0
const HIT_BLOCKED := ["attack", "cast", "dead"]
const MOB_TINT := Color(0.62, 0.78, 0.55)
const BAR_W := 1.0
const BAR_H := 0.12
const ELITE_BAR_SCALE := 1.4
const ELITE_COLOR := Color(1.0, 0.78, 0.2)
const NIGHT_COLOR := Color(0.6, 0.7, 1.0)
const WINDUP_COLOR := Color(1.0, 0.45, 0.1, 0.0)
const BAR_Y := 2.25
const FAR_STEP := 1.0 / 15.0
const NOTIFIER_AABB := AABB(Vector3(-1.5, -0.2, -1.5), Vector3(3.0, 3.5, 3.0))

var proto := ""
var hp := 0
var hp_max := 0
var state := "idle"
var show_bar := true
var rank := ""
var _flagged_elite := false
var _flagged_night := false
var _flag_label: Label3D

var _anim: AnimationPlayer
var _talking := false
var marker := ""
var _marker: Label3D
var _hit := false
var _current := ""
var _meshes: Array = []
var _flash_mat: StandardMaterial3D
var _flash_tween: Tween
var _bar: Node3D
var _bar_w := BAR_W
var _windup_mat: StandardMaterial3D
var _windup_tween: Tween
var _fill: MeshInstance3D
var _mark_label: Label3D
var _skeleton: Skeleton3D
var _far := false
var _far_acc := 0.0
var _gear := {}  ## slot -> {"model": id, "node": Node, "extra": Node (cloak attachment, optional)}
var _body_mats: Array = []  ## zone-masking ShaderMaterials of the body mesh(es)
var _hair: Node3D
var _zone_mask := 0
var _cloak: BoneAttachment3D  ## transient: cloak attachment produced by the last _attach
var _ea: EntityAnim  ## animation tree layer; null = plain AnimationPlayer playback (old clip sets)
var _pose: ProceduralPose
var _model: Node3D
var _on_screen := true
var _motion_acc := 0.0
var _prev_pos := Vector3.ZERO
var _prev_yaw := 0.0
var _local_vel := Vector3.ZERO
var _world_vel := Vector3.ZERO  ## smoothed world velocity; the local one follows a lagged yaw so an aim snap does not spike the blend
var _blend_yaw := 0.0
var _blend := Vector2.ZERO
var _lean := Vector2.ZERO
var _combo := 0
var _combo_ms := 0
var _ea_state := "idle"
var _pose_clip := ""
var _weapon_type := ""
var _bow_draw_until := 0  ## msec; the draw grip is used until then, the carry grip otherwise
var _bow_mix := 0.0  ## 0 carry, 1 draw
var _fire_serial := 0
var _arrow: BoneAttachment3D
var _bow_string: BowString
var _windup_until := 0  ## msec; a mob stands in its windup pose until then
var entity_kind := ""  ## player | mob | npc
var body_scale := 1.0  ## mob scale: the body size (and the server body radius) grows with it
var _action_serial := 0  ## bumps on every action start / cancel; a delayed clip only plays for its own serial
var _ring: MeshInstance3D
var _ring_mat: StandardMaterial3D
var _step_tween: Tween
var _step_offset := Vector3.ZERO  ## side-step shift of the model, applied after the animation each frame
var _trans := ""  ## running locomotion transition clip (run_start / run_stop)
var _trans_until := 0  ## msec
var run_speed := EntityAnim.RUN_SPEED
var swim_mult := 0.7  ## balance.terrain.swim_mult: the blend reaches full run at this fraction of the speed

static var ground_fn := Callable()  ## (Vector2 world xz) -> float world y; set by the world for IK feet
static var floor_fn := Callable()  ## (Vector2 world xz, float reference y) -> float world y: the floor of a body at that height (decks)
var floor_y := NAN  ## floor under the feet while on a deck or falling (set by the world), NAN on the terrain

static var _scenes := {}
static var _model_types := {}
static var _warned := {}


func setup(kind: String, proto_id: String = "") -> void:
	set_process(false)
	proto = proto_id
	entity_kind = kind
	var scene: PackedScene = null
	var tint := false
	var tint_color := MOB_TINT
	var scale_factor := 1.0
	if kind == "npc":
		var model_id := str(GameData.npcs().get(proto_id, {}).get("model", ""))
		var npc_path := NPC_MODEL % model_id
		scene = load(npc_path) as PackedScene if ResourceLoader.exists(npc_path) else null
		if scene == null:
			scene = load(MODEL) as PackedScene
			tint_color = NPC_TINTS.get(model_id, Color.WHITE)
			tint = true
	elif kind == "mob":
		var spec: Dictionary = GameData.mobs().get(proto_id, {})
		rank = str(spec.get("rank", "normal"))
		var model_name := str(spec.get("model", "mob_%s" % proto_id))
		var path := MOB_MODEL % model_name
		if not ResourceLoader.exists(path):
			path = MOB_MODEL % ("mob_" + model_name)
		scale_factor = float(spec.get("scale", 1.0))
		body_scale = scale_factor
		scene = load(path) as PackedScene if ResourceLoader.exists(path) else null
		if scene == null:
			scene = load(MODEL) as PackedScene
			tint = true
	else:
		scene = load(MODEL) as PackedScene
	if scene == null:
		return
	var model := scene.instantiate() as Node3D
	add_child(model)
	_anim = _find_player(model)
	if _anim != null:
		for n in _anim.get_animation_list():
			if _short(n) in LOOPED:
				_anim.get_animation(n).loop_mode = Animation.LOOP_LINEAR
		_anim.animation_finished.connect(_on_anim_finished)
		_setup_tree(model)
		var vis := VisibleOnScreenNotifier3D.new()
		vis.aabb = NOTIFIER_AABB
		vis.screen_entered.connect(_set_animating.bind(true))
		vis.screen_exited.connect(_set_animating.bind(false))
		add_child(vis)
	if tint:
		model.scale = Vector3.ONE * (1.0 if kind == "npc" else 0.9) * scale_factor
		_tint(model, tint_color)
	else:
		model.scale = Vector3.ONE * scale_factor
	_model = model
	if kind == "player":
		_skeleton = _find_skeleton(model)
	_collect_meshes(model)
	if kind == "player":
		_hair = model.find_child("Hair", true, false) as Node3D
		for mi: MeshInstance3D in _meshes:
			if mi.skin != null and _hair != mi and not (_hair != null and _hair.is_ancestor_of(mi)):
				_body_mats.append_array(BodyZones.prepare(mi, _skeleton))
	if kind == "npc":
		_build_name(NpcDialog.display_name(proto_id))
	elif rank != "boss":
		_build_bar()
		if rank == "elite":
			_build_name(Travel.pretty(proto_id), ELITE_COLOR, BAR_Y + 0.28)
	set_state("idle")


## Snapshot flags of generated mobs: `elite` + `name` (gold frame and name), `night` (moon-marked blue name).
func set_mob_flags(e: Dictionary) -> void:
	if proto == "" or rank == "boss":
		return
	if e.get("elite", false) == true and not _flagged_elite:
		_flagged_elite = true
		rank = "elite"
		if _bar != null:
			_bar.queue_free()
			_bar = null
		_build_bar()
		_flag_label = _build_name(str(e.get("name", Travel.pretty(proto))), ELITE_COLOR, BAR_Y + 0.28)
	if e.get("night", false) == true and not _flagged_night:
		_flagged_night = true
		if _flag_label != null:
			_flag_label.text = "☾ " + _flag_label.text
		else:
			_flag_label = _build_name("☾ " + Travel.pretty(proto), NIGHT_COLOR, BAR_Y + 0.28)
			_flag_label.modulate = NIGHT_COLOR


func _setup_tree(model: Node3D) -> void:
	var sk := _find_skeleton(model)
	var idle := ""
	for n in _anim.get_animation_list():
		if _short(n) == "idle":
			idle = n
	EntityAnim.add_weapon_library(_anim, sk, idle)
	EntityAnim.add_mocap_library(_anim, sk, idle)
	var clips := EntityAnim.clip_map(_anim.get_animation_list())
	var ea := EntityAnim.new()
	if not ea.setup(model, _anim, sk, clips):
		return
	_ea = ea
	set_process(true)
	_prev_pos = position
	_prev_yaw = rotation.y
	if sk != null:
		_pose = ProceduralPose.new()
		sk.add_child(_pose)


func _mixer() -> AnimationMixer:
	return _ea.tree if _ea != null else _anim


## Off-screen views stop animating; resumes where it left off.
func _set_animating(on: bool) -> void:
	_on_screen = on
	_mixer().active = on
	if _pose != null and not on:
		_pose.ik_on = false
		_pose.ik_weight = 0.0


## Far views advance their animation at FAR_STEP intervals instead of every frame.
func set_far(far: bool) -> void:
	if _anim == null or far == _far:
		return
	_far = far
	_far_acc = 0.0
	_motion_acc = 0.0
	_mixer().callback_mode_process = AnimationMixer.ANIMATION_CALLBACK_MODE_PROCESS_MANUAL if far else AnimationMixer.ANIMATION_CALLBACK_MODE_PROCESS_IDLE
	set_process(far or _ea != null)


func _process(delta: float) -> void:
	if _ea != null:
		_motion_acc += delta
		if _far and _motion_acc < FAR_STEP:
			return
		var dt := _motion_acc
		_motion_acc = 0.0
		_update_motion(dt)
		if _weapon_type == "bow" and _on_screen:
			_update_bow_grip(dt)
		if _far and _on_screen:
			_ea.tree.advance(dt)
		return
	_far_acc += delta
	if _far_acc >= FAR_STEP:
		if _anim != null and _anim.active:
			_anim.advance(_far_acc)
		_far_acc = 0.0


## Locomotion blend, lean and IK inputs from the measured velocity versus the facing.
func _update_motion(dt: float) -> void:
	if dt <= 0.0:
		return
	var raw := (position - _prev_pos) / dt
	_prev_pos = position
	var turn := angle_difference(_prev_yaw, rotation.y) / dt
	_prev_yaw = rotation.y
	if raw.length() > TELEPORT_SPEED:
		raw = Vector3.ZERO
	var w := 1.0 - exp(-MOTION_RATE * dt)
	var prev_local := _local_vel
	_world_vel = _world_vel.lerp(raw, w)
	_blend_yaw = lerp_angle(_blend_yaw, rotation.y, w)
	_local_vel = Basis(Vector3.UP, _blend_yaw).inverse() * _world_vel
	_model.position = _step_offset
	if not _on_screen:
		return
	_update_transition(Vector2(prev_local.x, prev_local.z).length(), _local_vel)
	_blend = _blend.lerp(EntityAnim.blend_position(_local_vel, run_speed), 1.0 - exp(-EntityAnim.BLEND_RATE * dt))
	_ea.set_loco(_blend)
	var lean := EntityAnim.lean_angles((_local_vel - prev_local) / dt, turn, Vector2(_local_vel.x, _local_vel.z).length()) if state != "dead" else Vector2.ZERO
	_lean = _lean.lerp(lean, w)
	_model.rotation = Vector3(deg_to_rad(_lean.x), 0.0, deg_to_rad(_lean.y))
	if _pose != null:
		_pose.local_velocity = _local_vel
		_pose.base_y = global_position.y
		_pose.forward = global_basis * Vector3(0, 0, 1)
		_pose.ground = floor_fn.bind(floor_y) if (not is_nan(floor_y) and floor_fn.is_valid()) else ground_fn
		_pose.ik_on = EntityAnim.ik_active(_far, _on_screen, state, ground_fn.is_valid())


## Mocap start / stop one-shots on idle <-> run changes; dropped when the player contradicts them.
func _update_transition(prev_speed: float, vel: Vector3) -> void:
	var speed := Vector2(vel.x, vel.z).length()
	var now := Time.get_ticks_msec()
	if _trans != "":
		if now > _trans_until or state not in ["idle", "move"]:
			_trans = ""
		elif EntityAnim.transition_broken(_trans, speed):
			_ea.stop_full()
			_trans = ""
		return
	if state not in ["idle", "move"] or _hit or _windup_active():
		return
	var clip := EntityAnim.loco_transition(prev_speed, speed, vel.z)
	if clip != "" and _ea.fire("full", clip):
		_trans = clip
		_trans_until = now + int(_clip_length(clip) * 1000.0)


func set_state(s: String) -> void:
	var was := state
	state = s
	run_speed = EntityAnim.RUN_SPEED * (swim_mult if s == "swim" else 1.0)
	if s in HIT_BLOCKED:
		_hit = false
	if _bar != null:
		_bar.visible = show_bar and s != "dead" and hp_max > 0
	if s == "dead":
		_show_arrow(false)
	_set_windup(s == "cast" and rank != "")
	if s == "fall" and was != "fall" and not (_ea != null and _ea.avail.has("fall")):
		play_jump()
	for slot: String in ["weapon", "offhand"]:
		if _gear.has(slot):
			(_gear[slot].node as Node3D).visible = s != "swim"
	_refresh_clip()


## Clip for a state; a hit reaction and the NPC talk loop only override idle-like states.
static func clip_for(s: String, talking: bool, hit: bool) -> String:
	if hit and not s in HIT_BLOCKED:
		return "hit"
	if talking and s == "idle":
		return "talk"
	return ANIM_FOR_STATE.get(s, "idle")


## One-shot hit reaction, then back to the state clip.
func hit() -> void:
	if _anim == null or state in HIT_BLOCKED or not _has_clip("hit"):
		return
	if _ea != null:
		_ea.fire("full", EntityAnim.variant(EntityAnim.HIT_CLIPS, _ea.avail, Time.get_ticks_msec() % 997))
		return
	_hit = true
	_current = ""
	_refresh_clip()


func set_talking(on: bool) -> void:
	_talking = on
	_refresh_clip()


func _has_clip(clip: String) -> bool:
	for n in _anim.get_animation_list():
		if _short(n) == clip:
			return true
	return false


func _refresh_tree() -> void:
	var prev := _ea_state
	_ea_state = state
	_current = clip_for(state, _talking, false)
	if state != prev:
		if state == "dead":
			_ea.set_dead(true, EntityAnim.variant(EntityAnim.DEATH_CLIPS, _ea.avail, get_instance_id()))
			return
		if prev == "dead":
			_ea.set_dead(false)
			_ea.fire("full", "revive")
	if state != "dead":
		_ea.set_pose(_windup_clip() if _windup_active() else _base_pose())


## Looping pose over locomotion: talking, swimming (in-place stroke when the set has one) or the set pose.
func _base_pose() -> String:
	if state == "swim" and _ea.avail.has("swim"):
		return "swim"
	if state == "fall" and _ea.avail.has("fall"):
		return "fall"
	return "talk" if _talking and state == "idle" else _pose_clip


## Server telegraph (S-055 basic attack): stand still in a windup pose (windup, else block, else idle) for
## `seconds`; never walk or run meanwhile. The swing that follows ends it early.
func play_windup(seconds: float) -> void:
	if _ea == null or state == "dead" or seconds <= 0.0 or _windup_clip() == "":
		return
	_windup_until = Time.get_ticks_msec() + int(seconds * 1000.0)
	if _trans != "":
		_ea.stop_full()
		_trans = ""
	_ea.set_pose(_windup_clip())
	get_tree().create_timer(seconds).timeout.connect(_end_windup.bind(_windup_until))


func _end_windup(until: int) -> void:
	if until == _windup_until and _ea != null:
		_windup_until = 0
		_refresh_tree()


func _windup_active() -> bool:
	return _windup_until > 0 and Time.get_ticks_msec() < _windup_until


func _windup_clip() -> String:
	return EntityAnim.windup_clip(_ea.avail) if _ea != null else ""


## Server `cast` event: the swing / cast clip starts so that its impact falls on the end of the windup (`windup_s`);
## a mob stands in its windup pose and strikes at the end. `ab` is "attack" or an ability id.
func start_action(ab: String, windup_s: float) -> void:
	if _ea == null or state == "dead":
		return
	_action_serial += 1
	var serial := _action_serial
	var lead := windup_s
	if entity_kind == "mob":
		play_windup(windup_s)
	else:
		lead = maxf(windup_s - maxf(EntityAnim.impact_delay(_action_clip(ab)), 0.0), 0.0)
	if lead <= 0.0 or not is_inside_tree():
		_play_action(ab)
		return
	get_tree().create_timer(lead).timeout.connect(func() -> void:
		if serial == _action_serial and is_instance_valid(self):
			_play_action(ab))


## Server `miss` with `why: gone`: a swing that has not started yet is dropped, a mob leaves its windup pose.
func cancel_action() -> void:
	_action_serial += 1
	if _windup_until > 0 and _ea != null:
		_windup_until = 0
		_ea.set_pose(_base_pose())


func _action_clip(ab: String) -> String:
	var clip := EntityAnim.ability_clip(ab, _ea.avail) if ab != "attack" else ""
	return clip if clip != "" else EntityAnim.attack_clip(_weapon_type, _combo, _ea.avail)


func _play_action(ab: String) -> void:
	if _ea == null or state == "dead":
		return
	if _windup_until > 0:
		_windup_until = 0
		_ea.set_pose(_base_pose())
	if ab == "attack":
		var now := Time.get_ticks_msec()
		_combo = EntityAnim.next_combo(_combo, _combo_ms, now)
		_combo_ms = now
	var clip := _action_clip(ab)
	var moving := Vector2(_local_vel.x, _local_vel.z).length() >= EntityAnim.DEADZONE
	if clip != "" and _ea.fire(EntityAnim.shot_slot("cast", moving), clip):
		_after_fire(clip)


## Short side-step away from `from` (a dodged hit): the model slides sideways and back, the root keeps following the server.
func sidestep(from: Vector3) -> void:
	if _model == null or state == "dead":
		return
	var away := global_position - from
	away.y = 0.0
	var side := Vector3(away.z, 0.0, -away.x)
	if side.length_squared() < 1e-6:
		return
	var local := global_basis.inverse() * side.normalized() * SIDESTEP_M
	if _step_tween != null:
		_step_tween.kill()
	_step_tween = create_tween()
	_step_tween.tween_property(self, "_step_offset", local, SIDESTEP_S).set_ease(Tween.EASE_OUT)
	_step_tween.tween_property(self, "_step_offset", Vector3.ZERO, SIDESTEP_S * 2.0).set_ease(Tween.EASE_IN_OUT)


## Selection ring under the feet in `color`; null removes it.
func set_selected(color: Variant) -> void:
	if color == null:
		if _ring != null:
			_ring.visible = false
		return
	if _ring == null:
		_build_ring()
	_ring_mat.albedo_color = color
	_ring.visible = true


func is_selected() -> bool:
	return _ring != null and _ring.visible


func _build_ring() -> void:
	var r := body_radius() + 0.3
	var m := TorusMesh.new()
	m.inner_radius = r - RING_WIDTH
	m.outer_radius = r
	m.rings = 40
	m.ring_segments = 6
	_ring = MeshInstance3D.new()
	_ring.mesh = m
	_ring.scale = Vector3(1.0, 0.12, 1.0)
	_ring.position.y = RING_Y
	_ring.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_ring_mat = StandardMaterial3D.new()
	_ring_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_ring_mat.render_priority = 2
	_ring.material_override = _ring_mat
	add_child(_ring)


## Body radius as the server counts it (players 0.4 m, mobs 0.5 m times their scale).
func body_radius() -> float:
	return MOB_RADIUS * body_scale if entity_kind == "mob" else PLAYER_RADIUS


func body_height() -> float:
	return float(BODY_HEIGHT.get(entity_kind, 1.8)) * body_scale


## Name shown on the target frame.
func display_name() -> String:
	if _mark_label != null:
		return _mark_label.text
	if _flag_label != null:
		return _flag_label.text
	if entity_kind == "npc":
		return NpcDialog.display_name(proto)
	return Travel.pretty(proto)


## Schedules the swing trail and the bow draw/release sync for a freshly fired weapon or ability clip.
func _after_fire(clip: String) -> void:
	_fire_serial += 1
	var serial := _fire_serial
	var impact := EntityAnim.impact_delay(clip)
	if impact < 0.0 or not is_inside_tree():
		return
	if clip in EntityAnim.BOW_CLIPS:
		impact = minf(impact, _clip_length(clip))
		_bow_draw_until = Time.get_ticks_msec() + int((_clip_length(clip) + BOW_DRAW_TAIL) * 1000.0)
		_bow_draw(impact)
		get_tree().create_timer(impact).timeout.connect(_bow_release.bind(clip, serial))
	if EntityAnim.TRAIL_SLOT.has(clip) and _on_screen and not _far:
		get_tree().create_timer(maxf(impact - TRAIL_LEAD, 0.0)).timeout.connect(_start_trail.bind(clip, serial))


func _clip_length(clip: String) -> float:
	if _ea == null or _anim == null or not _ea.avail.has(clip) or not _anim.has_animation(_ea.avail[clip]):
		return EntityAnim.impact_delay(clip) + 0.3
	return _anim.get_animation(_ea.avail[clip]).length


func _start_trail(clip: String, serial: int) -> void:
	if serial != _fire_serial or not _gear.has(EntityAnim.TRAIL_SLOT[clip]):
		return
	var att := _gear[EntityAnim.TRAIL_SLOT[clip]].node as Node
	var w := (att.get_child(0) if att.get_child_count() > 0 else att) as Node3D
	Vfx.swing_trail(w, TRAIL_TIME, clip in EntityAnim.ABILITY_CLIPS)


func _update_bow_grip(dt: float) -> void:
	if not _gear.has("weapon") or _skeleton == null:
		return
	var bone := _skeleton.find_bone("LeftHand")
	var node := _gear.weapon.node as Node
	if bone < 0 or node.get_child_count() == 0:
		return
	var want := 1.0 if Time.get_ticks_msec() < _bow_draw_until else 0.0
	_bow_mix = move_toward(_bow_mix, want, BOW_GRIP_MIX_RATE * dt)
	var hand := _skeleton.get_bone_global_pose(bone).basis.orthonormalized()
	var carry := Transform3D(hand.inverse() * Basis(Vector3(1, 0, 0), deg_to_rad(-BOW_CARRY_TILT)), BOW_CARRY_GRIP)
	if _bow_mix <= 0.0:
		(node.get_child(0) as Node3D).transform = carry
		return
	var aim := _bow_aim()
	var draw := Transform3D(hand.inverse() * aim_basis(aim.dir), BOW_CARRY_GRIP)
	(node.get_child(0) as Node3D).transform = carry.interpolate_with(draw, _bow_mix)
	if _arrow != null and _arrow.visible and _arrow.get_child_count() > 0:
		var rh := _skeleton.get_bone_global_pose(_skeleton.find_bone("RightHand"))
		var on_string := Transform3D(aim_basis(-aim.dir), aim.string)
		(_arrow.get_child(0) as Node3D).transform = rh.affine_inverse() * on_string


## Skeleton-space string point, bow fist and the unit aim from the string to the fist (model forward while the
## hands are still together).
func _bow_aim() -> Dictionary:
	var lh := _skeleton.get_bone_global_pose(_skeleton.find_bone("LeftHand"))
	var rh := _skeleton.get_bone_global_pose(_skeleton.find_bone("RightHand"))
	var fist := lh * BOW_CARRY_GRIP
	var string := rh * STRING_POINT
	var d := fist - string
	var k := clampf((d.length() - AIM_MIN_DRAW) / AIM_MIN_DRAW, 0.0, 1.0)
	var dir := Vector3(0, 0, 1).lerp(d.normalized() if d.length() > 0.001 else Vector3(0, 0, 1), k).normalized()
	return {"dir": dir, "string": string, "fist": fist}


## Upright basis whose +Z is `fwd` (bow: string side -Z toward the archer; arrow: tip along -Z).
static func aim_basis(fwd: Vector3) -> Basis:
	var z := fwd.normalized()
	var up := Vector3.UP if absf(z.y) < 0.98 else Vector3.BACK
	var x := up.cross(z).normalized()
	return Basis(x, z.cross(x), z)


## World position of the string fingers (BowString target).
func _string_point() -> Vector3:
	if _skeleton == null:
		return Vector3.ZERO
	return _skeleton.global_transform * (_skeleton.get_bone_global_pose(_skeleton.find_bone("RightHand")) * STRING_POINT)


func _bow_player() -> AnimationPlayer:
	if _weapon_type != "bow" or not _gear.has("weapon"):
		return null
	return _find_player(_gear.weapon.node)


func _bow_draw(impact: float) -> void:
	_show_arrow(true)
	var bp := _bow_player()
	if bp == null:
		return
	var names := bp.get_animation_list()
	var draw := EntityAnim.bow_clip(names, "draw")
	var hold := EntityAnim.bow_clip(names, "hold")
	if draw == "":
		return
	var dur := bp.get_animation(draw).length
	bp.play(draw, 0.05, dur / impact if dur > 0.0 and impact > 0.0 else 1.0)
	if hold != "":
		bp.get_animation(hold).loop_mode = Animation.LOOP_LINEAR
		bp.queue(hold)


func _bow_release(clip: String, serial: int) -> void:
	if serial != _fire_serial:
		return
	_show_arrow(false)
	var bp := _bow_player()
	if bp == null:
		return
	var rel := EntityAnim.bow_clip(bp.get_animation_list(), "release")
	if rel == "":
		return
	bp.play(rel, 0.0)
	var rest := "RESET" if bp.has_animation("RESET") else ""
	if rest != "":
		bp.queue(rest)


## Arrow in the right hand while drawing; silently skipped when the model or bone is missing.
func _show_arrow(on: bool) -> void:
	if _arrow == null and on and _skeleton != null and _skeleton.find_bone("RightHand") >= 0:
		var scene := _scene(ARROW_MODEL, "projectile_arrow")
		if scene != null:
			_arrow = BoneAttachment3D.new()
			_skeleton.add_child(_arrow)
			_arrow.bone_name = "RightHand"
			var inst := scene.instantiate() as Node3D
			inst.transform = Transform3D(ARROW_BASIS.orthonormalized(), ARROW_OFFSET)
			_arrow.add_child(inst)
	if _arrow != null:
		_arrow.visible = on
	if _bow_string != null and is_instance_valid(_bow_string):
		if on:
			_bow_string.draw()
		else:
			_bow_string.release()


func _on_anim_finished(n: StringName) -> void:
	if _short(str(n)) == "hit":
		_hit = false
		_refresh_clip()


## Pose loop (sit, block...) over locomotion; "" clears it. Talking uses the same slot.
func set_pose(clip: String) -> void:
	_pose_clip = clip
	_refresh_clip()


func play_emote(clip: String) -> void:
	if _ea != null and state != "dead":
		_ea.fire("full", clip)


## Server `jump` event: the in-place jump clip (takeoff, air, landing; EntState `jy` lifts the body).
## Silently skipped when the clip set has no jump.
func play_jump() -> void:
	if _ea != null and state != "dead" and state != "swim":
		_ea.fire("full", "jump")


## Server `fall` event: touchdown after a drop of `drop_m`; the clip is purely visual (input and movement stay server-driven).
func play_land(drop_m: float) -> void:
	if _ea == null or state == "dead" or state == "swim":
		return
	var safe: float = GameData.balance().get("fall", {}).get("safe_m", 4.0)
	_ea.fire("full", EntityAnim.land_clip(drop_m, safe, _ea.avail))


func _refresh_clip() -> void:
	if _anim == null:
		return
	if _ea != null:
		_refresh_tree()
		return
	for name in [clip_for(state, _talking, _hit), "run" if state == "swim" else "idle", "idle"]:
		if name == _current:
			return
		for n in _anim.get_animation_list():
			if _short(n) == name:
				_current = name
				_anim.play(n, 0.12)
				return


func set_hp(new_hp: int, new_max: int) -> void:
	hp = new_hp
	hp_max = new_max
	if _fill == null:
		return
	var f := clampf(float(hp) / float(maxi(hp_max, 1)), 0.0, 1.0)
	var q := _fill.mesh as QuadMesh
	q.size = Vector2(maxf(_bar_w * f, 0.001), BAR_H)
	q.center_offset = Vector3(-_bar_w * (1.0 - f) / 2.0, 0, 0.01)
	_bar.visible = show_bar and state != "dead" and hp_max > 0


func current_animation() -> String:
	return _current


func flash() -> void:
	if _meshes.is_empty():
		return
	if _flash_tween != null:
		_flash_tween.kill()
	if _flash_mat == null:
		_flash_mat = StandardMaterial3D.new()
		_flash_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		_flash_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_flash_mat.albedo_color = Color(1, 1, 1, 0.7)
	for m: MeshInstance3D in _meshes:
		m.material_overlay = _flash_mat
	_flash_tween = create_tween()
	_flash_tween.tween_property(_flash_mat, "albedo_color:a", 0.0, 0.18)
	_flash_tween.tween_callback(_clear_flash)


func _clear_flash() -> void:
	for m: MeshInstance3D in _meshes:
		m.material_overlay = _windup_mat if _windup_tween != null else null


func set_equipment(eq: Dictionary) -> void:
	if _skeleton == null:
		return
	_weapon_type = _type_of(str(eq.get("weapon", "")))
	for slot: String in ARMOR_SLOTS + ["weapon", "offhand"]:
		var id := str(eq.get(slot, ""))
		var cur: Dictionary = _gear.get(slot, {})
		if str(cur.get("model", "")) == id:
			continue
		if cur.has("node"):
			var old := cur.node as Node
			_meshes.erase(old)
			if cur.has("extra"):
				_free_cloak(cur.extra)
			old.free()
			_gear.erase(slot)
		if id != "":
			var node := _attach(slot, id)
			if node != null:
				_gear[slot] = {"model": id, "node": node}
				if _cloak != null:
					_gear[slot]["extra"] = _cloak
					_cloak = null
	_apply_zones()


func _free_cloak(att: Node) -> void:
	for mi in att.find_children("*", "MeshInstance3D", true, false):
		_meshes.erase(mi)
	att.free()


func zone_mask() -> int:
	return _zone_mask


func _apply_zones() -> void:
	var models := {}
	for slot: String in _gear:
		models[slot] = _gear[slot].model
	_zone_mask = BodyZones.mask_for(models)
	for m: ShaderMaterial in _body_mats:
		m.set_shader_parameter("hidden_mask", _zone_mask)
	if _hair != null:
		_hair.visible = not _gear.has("helmet")


func gear_nodes() -> Dictionary:
	var out := {}
	for slot: String in _gear:
		out[slot] = _gear[slot].node
	return out


func _attach(slot: String, id: String) -> Node:
	var armor := slot in ARMOR_SLOTS
	var path: String = ARMOR_DIR % id if armor else WEAPON_DIR % id
	var scene := _scene(path, id)
	if scene == null:
		return null
	var inst := scene.instantiate()
	if armor:
		var cloak := CloakRig.find(inst)
		var mi := _first_mesh(inst, cloak)
		if cloak != null and mi != null and slot == "chest":
			_cloak = CloakRig.attach(cloak, inst, _skeleton)
			if _cloak != null:
				_collect_meshes(_cloak)
		if mi != null:
			mi.get_parent().remove_child(mi)
			mi.owner = null
			_skeleton.add_child(mi)
			mi.skeleton = NodePath("..")
			_meshes.append(mi)
		inst.free()
		return mi
	var socket: String = SOCKET_FOR_TYPE.get(_type_of(id), "")
	if socket == "" or _skeleton.find_bone(socket) < 0:
		inst.free()
		return null
	var att := BoneAttachment3D.new()
	_skeleton.add_child(att)
	att.bone_name = socket
	att.add_child(inst)
	if inst is Node3D:
		(inst as Node3D).transform = GRIP_FOR_TYPE.get(_type_of(id), Transform3D.IDENTITY)
	if _type_of(id) == "bow":
		var bsk := _find_skeleton(inst)
		if bsk != null and bsk.find_bone("String") >= 0:
			_bow_string = BowString.new()
			_bow_string.hand = _string_point
			bsk.add_child(_bow_string)
	return att


static func _scene(path: String, id: String) -> PackedScene:
	if not _scenes.has(path):
		_scenes[path] = load(path) as PackedScene if ResourceLoader.exists(path) else null
		if _scenes[path] == null and not _warned.has(id):
			_warned[id] = true
			push_warning("Missing equipment model: %s" % id)
	return _scenes[path]


static func _type_of(model_id: String) -> String:
	if _model_types.is_empty():
		var bases: Dictionary = GameData.items().get("bases", {})
		for b: Dictionary in bases.values():
			_model_types[str(b.get("model", ""))] = str(b.get("type", ""))
	return _model_types.get(model_id, "")


func _first_mesh(n: Node, skip: Node = null) -> MeshInstance3D:
	if n == skip:
		return null
	if n is MeshInstance3D:
		return n
	for c in n.get_children():
		var r := _first_mesh(c, skip)
		if r != null:
			return r
	return null


func _build_bar() -> void:
	_bar = Node3D.new()
	_bar.position.y = BAR_Y
	_bar.visible = false
	add_child(_bar)
	var elite := rank == "elite"
	_bar_w = BAR_W * (ELITE_BAR_SCALE if elite else 1.0)
	var bg := _bar_quad(ELITE_COLOR if elite else Color(0.08, 0.08, 0.08), 0)
	(bg.mesh as QuadMesh).size = Vector2(_bar_w + (0.1 if elite else 0.06), BAR_H + (0.09 if elite else 0.05))
	_bar.add_child(bg)
	_fill = _bar_quad(Color(0.8, 0.15, 0.12), 1)
	(_fill.mesh as QuadMesh).size = Vector2(_bar_w, BAR_H)
	_bar.add_child(_fill)


## Quest marker above an NPC: "available" (!), "ready" (?) or "active" (grey ?); "" clears it.
func set_marker(kind: String) -> void:
	if marker == kind:
		return
	marker = kind
	if _marker != null:
		_marker.queue_free()
		_marker = null
	if kind == "":
		return
	var l := Label3D.new()
	l.text = "!" if kind == "available" else "?"
	l.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	l.no_depth_test = true
	l.pixel_size = 0.012
	l.font_size = 64
	l.outline_size = 14
	l.modulate = MARKER_COLORS[kind]
	l.position.y = NAME_Y + 0.55
	add_child(l)
	_marker = l


## Orange pulse over a mob that is winding up an attack (state "cast"); off for every other state.
func _set_windup(on: bool) -> void:
	if _windup_tween != null:
		_windup_tween.kill()
		_windup_tween = null
	if not on:
		if _windup_mat != null:
			for m: MeshInstance3D in _meshes:
				if m.material_overlay == _windup_mat:
					m.material_overlay = null
		return
	if _meshes.is_empty():
		return
	if _windup_mat == null:
		_windup_mat = StandardMaterial3D.new()
		_windup_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		_windup_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_windup_mat.albedo_color = WINDUP_COLOR
	for m: MeshInstance3D in _meshes:
		m.material_overlay = _windup_mat
	_windup_tween = create_tween().set_loops()
	_windup_tween.tween_property(_windup_mat, "albedo_color:a", 0.5, 0.25)
	_windup_tween.tween_property(_windup_mat, "albedo_color:a", 0.1, 0.25)


## Name plate and HP bar colour of another player (friend/foe marking, see PvpMarks). Idempotent.
func set_mark(text: String, name_color: Color, bar_color: Color) -> void:
	if _mark_label == null:
		_mark_label = _build_name(text, name_color)
	_mark_label.text = text
	_mark_label.modulate = name_color
	if _fill != null:
		(_fill.material_override as StandardMaterial3D).albedo_color = bar_color


func mark_label() -> Label3D:
	return _mark_label


func _build_name(text: String, color: Color = NPC_NAME_COLOR, y: float = NAME_Y) -> Label3D:
	var l := Label3D.new()
	l.text = text
	l.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	l.no_depth_test = true
	l.pixel_size = 0.006
	l.font_size = 48
	l.outline_size = 10
	l.modulate = color
	l.position.y = y
	add_child(l)
	return l


func _bar_quad(c: Color, prio: int) -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	var q := QuadMesh.new()
	q.size = Vector2(BAR_W, BAR_H)
	mi.mesh = q
	var m := StandardMaterial3D.new()
	m.albedo_color = c
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.billboard_mode = BaseMaterial3D.BILLBOARD_ENABLED
	m.no_depth_test = true
	m.render_priority = prio
	mi.material_override = m
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	return mi


func _short(n: String) -> String:
	return n.get_slice("/", n.get_slice_count("/") - 1).get_slice("|", n.get_slice_count("|") - 1).to_lower()


func _find_player(n: Node) -> AnimationPlayer:
	if n is AnimationPlayer:
		return n
	for c in n.get_children():
		var r := _find_player(c)
		if r != null:
			return r
	return null


func _find_skeleton(n: Node) -> Skeleton3D:
	if n is Skeleton3D:
		return n
	for c in n.get_children():
		var r := _find_skeleton(c)
		if r != null:
			return r
	return null


func _collect_meshes(n: Node) -> void:
	if n is MeshInstance3D:
		_meshes.append(n)
	for c in n.get_children():
		_collect_meshes(c)


func _tint(n: Node, color: Color) -> void:
	if n is MeshInstance3D:
		var mi := n as MeshInstance3D
		for i in mi.mesh.get_surface_count():
			var m := mi.get_active_material(i)
			if m is BaseMaterial3D:
				var c := (m as BaseMaterial3D).duplicate() as BaseMaterial3D
				c.albedo_color = c.albedo_color * color
				mi.set_surface_override_material(i, c)
	for c in n.get_children():
		_tint(c, color)
