extends SceneTree
## Rendered review sheets of the hero holding each weapon (front + game camera per moment).
## godot --path client -s res://tests/grip_shots.gd -- <tag> [weapon_id ...]   (needs a real renderer, not --headless)
## Writes docs/art_review/weapons/grip/<tag>_<weapon>.jpg; real-time pacing, one weapon at a time.

const OUT := "res://../docs/art_review/weapons/grip/"
const CELL := Vector2i(360, 460)
const SETS := {
	"weapon_sword_t1": {"off": "offhand_shield_t2", "state": "attack", "clip": "attack_sword"},
	"weapon_sword_t2": {"off": "offhand_shield_t2", "state": "attack", "clip": "attack_sword"},
	"weapon_mace_t1": {"off": "offhand_tome_t2", "state": "attack", "clip": "attack_mace"},
	"weapon_mace_t2": {"off": "offhand_tome_t2", "state": "attack", "clip": "attack_mace"},
	"weapon_staff_t1": {"off": "", "state": "cast", "clip": "cast_staff"},
	"weapon_staff_t2": {"off": "", "state": "cast", "clip": "cast_staff"},
	"weapon_bow_t1": {"off": "offhand_quiver_t1", "state": "attack", "clip": "attack_bow"},
	"weapon_bow_t2": {"off": "offhand_quiver_t1", "state": "attack", "clip": "attack_bow"},
}
const CAMS := {
	"front": {"yaw": 0.0, "pitch": 8.0, "dist": 5.6, "fov": 30.0, "y": 1.2},
	"game": {"yaw": 45.0, "pitch": 50.0, "dist": 6.0, "fov": 30.0, "y": 1.0},
	"side": {"yaw": 90.0, "pitch": 8.0, "dist": 5.6, "fov": 30.0, "y": 1.2},
}

var _views := {}


func _init() -> void:
	_run.call_deferred()


func _stage() -> void:
	var env := WorldEnvironment.new()
	env.environment = Environment.new()
	env.environment.background_mode = Environment.BG_COLOR
	env.environment.background_color = Color(0.33, 0.35, 0.40)
	env.environment.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.environment.ambient_light_color = Color(0.7, 0.72, 0.8)
	env.environment.ambient_light_energy = 0.6
	root.add_child(env)
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-50, 35, 0)
	sun.light_energy = 1.3
	root.add_child(sun)
	for name: String in CAMS:
		var c: Dictionary = CAMS[name]
		var sv := SubViewport.new()
		sv.size = CELL
		sv.world_3d = root.world_3d
		sv.render_target_update_mode = SubViewport.UPDATE_ALWAYS
		root.add_child(sv)
		var cam := Camera3D.new()
		cam.fov = c.fov
		sv.add_child(cam)
		var yaw := deg_to_rad(c.yaw)
		var pitch := deg_to_rad(c.pitch)
		var target := Vector3(0, c.y, 0)
		cam.position = target + Vector3(sin(yaw) * cos(pitch), sin(pitch), cos(yaw) * cos(pitch)) * c.dist
		cam.look_at_from_position(cam.position, target)
		_views[name] = sv


func _snap(names: Array) -> Array:
	await process_frame
	await RenderingServer.frame_post_draw
	var out := []
	for n: String in names:
		out.append((_views[n] as SubViewport).get_texture().get_image())
	return out


func _hand_cam(side: String, yaw_deg: float, v: EntityView) -> Image:
	var sk := v._skeleton
	var bone := sk.find_bone(side + "Hand")
	var target := sk.global_transform * sk.get_bone_global_pose(bone).origin
	var sv: SubViewport = _views["front"]
	var cam := sv.get_child(0) as Camera3D
	var yaw := deg_to_rad(yaw_deg)
	cam.fov = 30.0
	cam.look_at_from_position(target + Vector3(sin(yaw) * 0.95, 0.15, cos(yaw) * 0.95), target)
	await process_frame
	await RenderingServer.frame_post_draw
	return sv.get_texture().get_image()


func _wait(sec: float) -> void:
	await create_timer(sec).timeout


func _run() -> void:
	var args := OS.get_cmdline_user_args()
	var tag := args[0] if args.size() > 0 else "shot"
	var only: Array = Array(args).slice(1)
	_stage()
	DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path(OUT))
	var cams := ["front", "game", "side"]
	var detail := tag.ends_with("detail")
	for wid: String in SETS:
		if not only.is_empty() and not wid in only:
			continue
		var spec: Dictionary = SETS[wid]
		var v := EntityView.new()
		root.add_child(v)
		v.setup("player", "")
		v.set_equipment({"weapon": wid, "offhand": spec.off})
		await _wait(0.6)
		if detail:
			await _detail_sheet(v, wid, spec, tag)
			v.queue_free()
			await process_frame
			continue
		var shots := {}
		var cols := []
		shots["idle"] = await _snap(cams)
		cols.append("idle")
		var clip: String = spec.clip
		var imp := EntityAnim.impact_delay(clip)
		var moments := [["wind", imp * 0.55], ["impact", imp], ["follow", imp + 0.22]]
		if clip == "attack_bow":
			moments = [["draw", imp * 0.5], ["hold", imp * 0.9], ["release", imp + 0.05], ["follow", imp + 0.25]]
		v.set_state(spec.state)
		var t0 := Time.get_ticks_msec()
		for m: Array in moments:
			var wait: float = float(m[1]) - (Time.get_ticks_msec() - t0) / 1000.0
			if wait > 0.0:
				await _wait(wait)
			shots[m[0]] = await _snap(cams)
			cols.append(m[0])
		var sheet := Image.create(CELL.x * cols.size(), CELL.y * cams.size(), false, Image.FORMAT_RGB8)
		for ci in cols.size():
			var col: Array = shots[cols[ci]]
			for ri in cams.size():
				var img: Image = col[ri]
				img.convert(Image.FORMAT_RGB8)
				sheet.blit_rect(img, Rect2i(Vector2i.ZERO, CELL), Vector2i(ci * CELL.x, ri * CELL.y))
		var path := ProjectSettings.globalize_path(OUT) + "%s_%s.jpg" % [tag, wid.trim_prefix("weapon_")]
		sheet.save_jpg(path, 0.88)
		print("saved ", path)
		v.queue_free()
		await process_frame
	quit(0)


## Hand close-ups (right and left hand, two yaws) at idle and mid-action.
func _detail_sheet(v: EntityView, wid: String, spec: Dictionary, tag: String) -> void:
	var imp := EntityAnim.impact_delay(spec.clip)
	var cells := []
	for phase in ["idle", "action"]:
		if phase == "action":
			v.set_state(spec.state)
			await _wait(imp * 0.9)
		for yaw in [0.0, 90.0]:
			for side in ["Right", "Left"]:
				cells.append(await _hand_cam(side, yaw, v))
	var sheet := Image.create(CELL.x * 4, CELL.y * 2, false, Image.FORMAT_RGB8)
	for i in cells.size():
		var img: Image = cells[i]
		img.convert(Image.FORMAT_RGB8)
		var phase_i := i / 4
		var in_phase := i % 4
		sheet.blit_rect(img, Rect2i(Vector2i.ZERO, CELL), Vector2i((phase_i * 2 + in_phase / 2) * CELL.x, (in_phase % 2) * CELL.y))
	sheet.save_jpg(ProjectSettings.globalize_path(OUT) + "%s_%s.jpg" % [tag, wid.trim_prefix("weapon_")], 0.88)
