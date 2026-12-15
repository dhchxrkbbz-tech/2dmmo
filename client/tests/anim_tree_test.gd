extends SceneTree
## Headless unit test: godot --headless --path client -s res://tests/anim_tree_test.gd

var _fails := 0


func _init() -> void:
	_run.call_deferred()


func _check(ok: bool, what: String) -> void:
	print(("PASS " if ok else "FAIL ") + what)
	if not ok:
		_fails += 1


func _run() -> void:
	# locomotion blend: local +Z forward, +X left
	_check(EntityAnim.blend_position(Vector3.ZERO) == Vector2.ZERO, "standing -> idle point")
	_check(EntityAnim.blend_position(Vector3(0, 0, 8)).is_equal_approx(Vector2(0, 1)), "sprint speed -> run")
	_check(EntityAnim.blend_position(Vector3(0, 0, 5)).is_equal_approx(Vector2(0, 0.5)), "walk speed -> walk")
	_check(EntityAnim.blend_position(Vector3(0, 0, -5)).is_equal_approx(Vector2(0, -0.5)), "backpedal")
	_check(EntityAnim.blend_position(Vector3(2.5, 0, 0)).x < 0, "moving left -> strafe_left side")
	_check(EntityAnim.blend_position(Vector3(-2.5, 0, 0)).x > 0, "moving right -> strafe_right side")
	_check(EntityAnim.blend_position(Vector3(0, 0, 0.1)) == Vector2.ZERO, "deadzone")
	_check(EntityAnim.blend_position(Vector3(0, 0, 50)).y == 1.0, "clamped")
	# one-shot selection
	var all := {}
	for n in ["attack", "attack_1", "attack_2", "attack_3", "shoot", "cast", "pounce", "roll", "dodge_left", "dodge_right", "dodge_back", "death", "death_2"]:
		all[n] = n
	_check(EntityAnim.attack_clip("sword", 0, all) == "attack_1", "combo 1")
	_check(EntityAnim.attack_clip("sword", 1, all) == "attack_2", "combo 2")
	_check(EntityAnim.attack_clip("sword", 2, all) == "attack_3", "combo 3")
	_check(EntityAnim.attack_clip("sword", 3, all) == "attack_1", "combo wraps")
	_check(EntityAnim.attack_clip("bow", 0, all) == "shoot", "bow shoots")
	_check(EntityAnim.attack_clip("staff", 1, all) == "cast", "staff casts")
	_check(EntityAnim.attack_clip("wand", 0, all) == "cast", "wand casts")
	_check(EntityAnim.attack_clip("sword", 0, {"attack": "attack"}) == "attack", "old clip set falls back")
	_check(EntityAnim.attack_clip("", 2, {"attack": "a", "pounce": "p"}) == "pounce", "wolf third attack pounces")
	_check(EntityAnim.next_combo(1, 1000, 1500) == 2, "combo continues in window")
	_check(EntityAnim.next_combo(2, 1000, 3000) == 0, "combo resets after window")
	_check(EntityAnim.next_combo(0, 0, 100) == 0, "first attack")
	# mocap merge: a mocap clip overrides the same-named procedural one, the rest fall back
	var cm := EntityAnim.clip_map(PackedStringArray(["idle", "run", "mocap/idle", "mocap/sprint", "weapons/attack_sword"]))
	_check(cm["idle"] == "mocap/idle" and cm["run"] == "run" and cm["sprint"] == "mocap/sprint" and cm["attack_sword"] == "weapons/attack_sword", "clip_map prefers mocap")
	_check(EntityAnim.clip_map(PackedStringArray(["mocap/idle", "idle"]))["idle"] == "mocap/idle", "clip_map order independent")
	_check(EntityAnim.short_name("mocap/Armature|Run") == "run", "short clip name")
	_check(EntityAnim.windup_clip({"idle": 1, "block": 1, "windup": 1}) == "windup" and EntityAnim.windup_clip({"idle": 1, "block": 1}) == "block" and EntityAnim.windup_clip({"idle": 1}) == "idle", "windup pose pick")
	_check(EntityAnim.loco_transition(0.1, 0.9, 0.9) == "run_start", "start from standing")
	_check(EntityAnim.loco_transition(0.1, 0.9, -0.9) == "", "no start clip when backing off")
	_check(EntityAnim.loco_transition(5.0, 1.5, 1.5) == "run_stop" and EntityAnim.loco_transition(5.0, 4.0, 4.0) == "", "stop only out of a run")
	_check(EntityAnim.transition_broken("run_start", 0.2) and not EntityAnim.transition_broken("run_start", 3.0), "start dropped when stopping")
	_check(EntityAnim.transition_broken("run_stop", 3.0) and not EntityAnim.transition_broken("run_stop", 0.3), "stop dropped when moving again")
	_check(EntityAnim.shot_slot("attack", true) == "upper", "attack while moving is upper body")
	_check(EntityAnim.shot_slot("attack", false) == "full", "attack standing is full body")
	_check(EntityAnim.variant(EntityAnim.DEATH_CLIPS, all, 1) == "death_2", "death variant by seed")
	_check(EntityAnim.variant(EntityAnim.HIT_CLIPS, {}, 1) == "", "no hit clips")
	# IK rules
	_check(EntityAnim.ik_active(false, true, "idle", true), "ik on: near, visible")
	_check(not EntityAnim.ik_active(true, true, "idle", true), "ik off when far")
	_check(not EntityAnim.ik_active(false, false, "idle", true), "ik off off-screen")
	_check(not EntityAnim.ik_active(false, true, "dead", true), "ik off when dead")
	_check(not EntityAnim.ik_active(false, true, "move", false), "ik off without ground sampler")
	# weapon clips
	var wk := all.duplicate()
	for n in ["attack_sword", "attack_mace", "attack_bow", "cast_staff", "cleave", "smite"]:
		wk[n] = n
	_check(EntityAnim.attack_clip("sword", 0, wk) == "attack_sword", "sword clip")
	_check(EntityAnim.attack_clip("sword", 1, wk) == "attack_2", "sword combo alternates")
	_check(EntityAnim.attack_clip("staff", 0, wk) == "cast_staff" and EntityAnim.attack_clip("wand", 0, wk) == "cast_staff", "staff and wand attack with the cast clip")
	_check(EntityAnim.attack_clip("bow", 3, wk) == "attack_bow", "bow clip")
	_check(EntityAnim.cast_clip("staff", wk) == "cast_staff" and EntityAnim.cast_clip("wand", wk) == "cast_staff" and EntityAnim.cast_clip("sword", wk) == "cast", "cast clip per weapon")
	_check(EntityAnim.cast_clip("staff", all) == "cast", "staff cast falls back")
	_check(EntityAnim.ability_clip("cleave", wk) == "cleave" and EntityAnim.ability_clip("cleave", all) == "" and EntityAnim.ability_clip("nope", wk) == "", "ability clips")
	_check(EntityAnim.impact_delay("cleave") == 0.3 and EntityAnim.impact_delay("idle") < 0.0, "impact times")
	_check(EntityAnim.bow_clip(PackedStringArray(["RESET", "Bow_Draw", "bow_release"]), "draw") == "Bow_Draw", "bow clip lookup")
	_check(EntityAnim.bow_clip(PackedStringArray(["RESET"]), "hold") == "", "missing bow clip")
	# lean
	_check(EntityAnim.lean_angles(Vector3(0, 0, 3), 0.0, 0.0).x > 0, "accelerating leans forward")
	_check(EntityAnim.lean_angles(Vector3.ZERO, 3.0, 5.0).y < 0, "left turn rolls toward +X")
	_check(EntityAnim.lean_angles(Vector3(0, 0, 99), 99.0, 9.0).abs().x <= EntityAnim.MAX_LEAN_PITCH, "lean clamped")
	_check(EntityAnim.can_build({"idle": 1, "walk": 1, "run": 1}) and not EntityAnim.can_build({"idle": 1, "run": 1}), "tree needs the V-002 set")
	# real models
	for spec in [["player", ""], ["mob", "forest_wolf"]]:
		var v := EntityView.new()
		root.add_child(v)
		v.setup(spec[0], spec[1])
		_check(v._ea != null, "%s builds the animation tree" % spec[0])
		if v._ea != null:
			v.set_state("attack")
			v.set_state("dead")
			_check(v.current_animation() == "death", "%s dead state" % spec[0])
			v.set_state("idle")
			v.set_far(true)
			v.set_far(false)
		v.queue_free()
	var p := EntityView.new()
	root.add_child(p)
	p.setup("player", "")
	_check(p._ea.avail.has("attack_sword") and p._ea.avail.has("heal_circle"), "weapon library merged")
	for ab in EntityAnim.ABILITY_CLIPS:
		var anim := p._anim.get_animation(p._ea.avail[ab])
		_check(anim.length > 0.4 and anim.get_track_count() > 10 and EntityAnim.impact_delay(ab) < anim.length, "%s clip ok (len %.2f tracks %d)" % [ab, anim.length, anim.get_track_count()])
	var idle0 := p._anim.get_animation(p._ea.avail["idle"])
	_check(EntityAnim.track_prefix(p._anim.get_animation(p._ea.avail["cleave"])) == EntityAnim.track_prefix(idle0), "weapon tracks share the skeleton path")
	p.start_action("cleave", 0.0)
	p.start_action("nope", 0.0)
	# mocap library (anims_mocap.glb)
	var mo := p._ea.avail
	_check(p._anim.has_animation_library(EntityAnim.MOCAP_LIB_NAME), "mocap library merged")
	for n in ["idle", "walk", "run", "sprint", "jump", "roll", "dodge_left", "dodge_right", "leap", "run_start", "run_stop", "bow_draw", "bow_hold", "bow_release"]:
		_check(mo.has(n) and str(mo[n]).begins_with("mocap/"), "mocap overrides %s" % n)
	for n in EntityAnim.MOCAP_LOOPED:
		_check(p._anim.get_animation(mo[n]).loop_mode == Animation.LOOP_LINEAR, "mocap %s loops" % n)
	_check(str(mo["attack_sword"]).begins_with("weapons/") and not str(mo["hit"]).begins_with("mocap/") and not str(mo["death_3"]).begins_with("mocap/"), "melee attacks, hit and death_3 stay from the old sets")
	_check(EntityAnim.track_prefix(p._anim.get_animation(mo["run"])) == EntityAnim.track_prefix(idle0), "mocap tracks share the skeleton path")
	_check(p._ea.loco_points()["sprint"] == 1.0 and p._ea.loco_points()["run"] == 0.5, "mocap blend points: run at move speed, sprint at 1")
	var jump := p._anim.get_animation(mo["jump"])
	var hips := jump.find_track(NodePath(EntityAnim.track_prefix(jump) + ":Hips"), Animation.TYPE_POSITION_3D)
	var drift := 0.0
	if hips >= 0:
		for k in jump.track_get_key_count(hips):
			var v: Vector3 = jump.track_get_key_value(hips, k)
			drift = maxf(drift, Vector2(v.x, v.z).length())
	_check(hips >= 0 and drift < 0.15, "jump is in place (hips drift %.3f m)" % drift)
	_check(jump.length > 0.8 and jump.length < 1.4, "jump length %.2f s" % jump.length)
	for n in EntityAnim.BOW_CLIPS:
		var ba := p._anim.get_animation(mo[n])
		_check(str(mo[n]).begins_with("mocap/") and EntityAnim.impact_delay(n) < ba.length - 0.2, "mocap %s releases at %.3f of %.2f s" % [n, EntityAnim.impact_delay(n), ba.length])
	# WPN-002 string and aim helpers
	_check(EntityView.aim_basis(Vector3(0, 0, 1)).is_equal_approx(Basis.IDENTITY), "aim basis forward is identity")
	_check(EntityView.aim_basis(Vector3(1, 0, 0)).y.is_equal_approx(Vector3.UP), "aim basis stays upright")
	_check(BowString.clamp_draw(Vector3(0, 0, 0.3), Vector3.ZERO).z <= 0.0, "string never crosses the riser")
	_check(BowString.clamp_draw(Vector3(0, 0, -3.0), Vector3.ZERO).length() <= BowString.MAX_DRAW + 0.001, "draw length clamped")
	# mob windup (cast event): the pose holds (pose slot, no locomotion), the swing at its end ends it
	var mob := EntityView.new()
	root.add_child(mob)
	mob.setup("mob", "skeleton_warrior")
	if mob._ea != null:
		mob.play_windup(0.5)
		var life: AnimationNodeTransition = mob._ea._bt.get_node("Life")
		var pose_anim: AnimationNodeAnimation = mob._ea._bt.get_node("PoseAnim")
		_check(mob._windup_active() and str(pose_anim.animation) == str(mob._ea.avail[EntityAnim.windup_clip(mob._ea.avail)]) and str(mob._ea.tree.get("parameters/Life/transition_request")) == "pose" and life != null, "windup holds the pose slot with the windup clip")
		mob.start_action("attack", 0.0)
		_check(not mob._windup_active(), "the swing ends the windup")
		mob.play_windup(0.5)
		mob.cancel_action()
		_check(not mob._windup_active(), "cancel (target gone) leaves the windup pose")
		mob.play_windup(0.0)
		_check(not mob._windup_active(), "zero windup ignored")
	mob.queue_free()
	for n in ["hit_2", "death", "death_2", "swim"]:
		_check(str(mo.get(n, "")).begins_with("mocap/"), "mocap overrides %s" % n)
	var dz := p._anim.get_animation(mo["death"])
	_check(dz.loop_mode == Animation.LOOP_NONE and dz.length > 1.0, "death holds its last frame (%.2f s)" % dz.length)
	p.play_jump()
	p.set_state("idle")
	# fall / landing clips
	for n in ["fall", "land_soft", "land_hard"]:
		_check(mo.has(n) and str(mo[n]).begins_with("weapons/"), "%s clip from the weapon library" % n)
	_check(p._anim.get_animation(mo["fall"]).loop_mode == Animation.LOOP_LINEAR, "fall loops")
	var ls := p._anim.get_animation(mo["land_soft"]).length
	var lh := p._anim.get_animation(mo["land_hard"]).length
	_check(ls > 0.3 and ls < 0.45 and lh > 0.7 and lh < 0.9, "land lengths %.2f / %.2f s" % [ls, lh])
	_check(EntityAnim.land_clip(1.0, 4.0, mo) == "land_soft" and EntityAnim.land_clip(4.0, 4.0, mo) == "land_hard" and EntityAnim.land_clip(9.0, 4.0, mo) == "land_hard", "land clip by drop height")
	_check(EntityAnim.land_clip(9.0, 4.0, {"land_soft": "x"}) == "land_soft" and EntityAnim.land_clip(1.0, 4.0, {}) == "", "land clip fallbacks")
	p.set_state("fall")
	_check(p._base_pose() == "fall" and str(p._ea.tree.get("parameters/Life/transition_request")) == "pose" and str((p._ea._bt.get_node("PoseAnim") as AnimationNodeAnimation).animation) == str(mo["fall"]), "fall state holds the fall loop in the pose slot")
	p.play_land(2.0)
	_check(str((p._ea._bt.get_node("FullAnim") as AnimationNodeAnimation).animation) == str(mo["land_soft"]), "small drop fires land_soft")
	p.set_state("idle")
	_check(p._base_pose() != "fall", "leaving fall returns to locomotion")
	p.play_land(8.0)
	_check(str((p._ea._bt.get_node("FullAnim") as AnimationNodeAnimation).animation) == str(mo["land_hard"]), "big drop fires land_hard")
	p.set_state("dead")
	p.play_land(8.0)
	p.set_state("idle")
	_check(p._ea.has_2d and p._ea.upper_ok, "humanoid: 2D blend space and upper-body filter")
	var sk: Skeleton3D = p._find_skeleton(p._model)
	var foot := sk.find_bone("LeftFoot")
	var before := (sk.global_transform * sk.get_bone_global_pose(foot).origin).y
	p._pose.ik_on = false
	p._pose._process_modification_with_delta(0.016)
	var off := (sk.global_transform * sk.get_bone_global_pose(foot).origin).y
	_check(absf(off - before) < 0.001, "ik disabled leaves the feet")
	p._pose.ground = func(_xz: Vector2) -> float: return 0.2
	p._pose.ik_on = true
	p._pose._process_modification_with_delta(0.016)
	_check(p._pose.ik_weight > 0.0 and p._pose.ik_weight < 0.5, "ik fades in, not a toggle (%.2f)" % p._pose.ik_weight)
	p._pose._process_modification_with_delta(0.2)
	var on := (sk.global_transform * sk.get_bone_global_pose(foot).origin).y
	_check(on - before > 0.08 and on - before < 0.3, "ik lifts the foot onto raised ground (%.3f)" % (on - before))
	_check(not is_nan(on), "ik result finite")
	p.queue_free()
	quit(1 if _fails > 0 else 0)
