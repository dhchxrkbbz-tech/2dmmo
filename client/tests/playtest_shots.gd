extends SceneTree
## Hero with a bow at idle / walking / idle on a slope, front + side + game camera (needs a real renderer).
## godot --path client -s res://tests/playtest_shots.gd -- <tag>   -> docs/art_review/playtest_1209/<tag>.jpg

const OUT := "res://../docs/art_review/playtest_1209/"
const CELL := Vector2i(300, 400)
const CAMS := [[0.0, 8.0, 5.0, 1.1], [90.0, 8.0, 5.0, 1.1], [45.0, 45.0, 5.5, 0.9]]
const CASES := ["idle", "walk", "slope", "attack"]

var _cams: Array = []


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
	for c: Array in CAMS:
		var sv := SubViewport.new()
		sv.size = CELL
		sv.world_3d = root.world_3d
		sv.render_target_update_mode = SubViewport.UPDATE_ALWAYS
		root.add_child(sv)
		var cam := Camera3D.new()
		cam.fov = 30.0
		sv.add_child(cam)
		_cams.append(cam)


func _aim(v: Node3D) -> void:
	for i in CAMS.size():
		var c: Array = CAMS[i]
		var yaw := deg_to_rad(c[0])
		var pitch := deg_to_rad(c[1])
		var target := v.position + Vector3(0, c[3], 0)
		(_cams[i] as Camera3D).look_at_from_position(target + Vector3(sin(yaw) * cos(pitch), sin(pitch), cos(yaw) * cos(pitch)) * c[2], target)


func _snap(v: Node3D) -> Array:
	_aim(v)
	await process_frame
	await RenderingServer.frame_post_draw
	var out := []
	for cam: Camera3D in _cams:
		var img := (cam.get_parent() as SubViewport).get_texture().get_image()
		img.convert(Image.FORMAT_RGB8)
		out.append(img)
	return out


func _run() -> void:
	var tag := OS.get_cmdline_user_args()[0] if OS.get_cmdline_user_args().size() > 0 else "shot"
	_stage()
	DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path(OUT))
	var cols := []
	for kind: String in CASES:
		EntityView.ground_fn = (func(p: Vector2) -> float: return 0.5 * p.x) if kind == "slope" else Callable()
		var v := EntityView.new()
		root.add_child(v)
		v.setup("player", "")
		v.set_equipment({"weapon": "weapon_bow_t1", "offhand": "offhand_quiver_t1"})
		v.position = Vector3(0, 0.0, 0)
		v.rotation.y = 0.0
		await create_timer(0.8).timeout
		if kind == "walk":
			v.set_state("move")
			var last := Time.get_ticks_msec()
			var t0 := last
			while Time.get_ticks_msec() - t0 < 1500:
				await process_frame
				var now := Time.get_ticks_msec()
				v.position.z += 4.0 * (now - last) / 1000.0
				last = now
		elif kind == "attack":
			v.set_state("attack")
			await create_timer(0.3).timeout
		cols.append(await _snap(v))
		v.queue_free()
		await process_frame
	EntityView.ground_fn = Callable()
	var sheet := Image.create(CELL.x * cols.size(), CELL.y * CAMS.size(), false, Image.FORMAT_RGB8)
	for ci in cols.size():
		for ri in CAMS.size():
			sheet.blit_rect(cols[ci][ri], Rect2i(Vector2i.ZERO, CELL), Vector2i(ci * CELL.x, ri * CELL.y))
	var path := ProjectSettings.globalize_path(OUT) + "%s.jpg" % tag
	sheet.save_jpg(path, 0.85)
	print("saved ", path)
	quit(0)
