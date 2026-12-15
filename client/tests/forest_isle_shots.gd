extends SceneTree
## Player-camera review shots on forest_isle (permanent forest dusk, offline: no server).
## python tests/godot_bg.py -s res://tests/forest_isle_shots.gd -- <out dir> <w> <h> <quality 0-3> <name:x,z,heading,distance,pitch[,y]> ...
## Env HAELION_OLD_LOOK=1 restores the pre-C-084 soft-decor shadows, shadow atlas and SSAO quality for before/after shots.
## Heading in degrees = the hero's facing (0 = +z, 90 = +x); the camera looks the opposite way, so face away from the subject. Distance / pitch of the third-person camera (pitch in degrees above the horizon).

const GEAR := {"helmet": "helmet_t1_a", "chest": "chest_t1_a", "gloves": "gloves_t1_a", "boots": "boots_t1_a", "weapon": "weapon_sword_t2", "offhand": "offhand_shield_t2"}

var _terrain: TerrainWorld
var _fade := OccluderFade.new()


func _init() -> void:
	_run.call_deferred()


func _run() -> void:
	var ua := OS.get_cmdline_user_args()
	AudioServer.set_bus_mute(0, true)
	var out_dir := ua[0]
	root.size = Vector2i(int(ua[1]), int(ua[2]))
	var q := Quality.preset(int(ua[3]))
	root.msaa_3d = Viewport.MSAA_2X if int(q.msaa) == 1 else (Viewport.MSAA_4X if int(q.msaa) == 2 else Viewport.MSAA_DISABLED)
	root.mesh_lod_threshold = LevelBuilder.MESH_LOD_THRESHOLD
	RenderingServer.global_shader_parameter_set("fx_quality", int(q.fx))
	var rig := SkyRig.new()
	root.add_child(rig)
	rig.set_forest(true)
	rig.apply_quality(q)
	var cam := ThirdCamera.new()
	root.add_child(cam)
	cam.current = true
	var level := LevelBuilder.build(RegionData.load_region("forest_isle"))
	root.add_child(level)
	_terrain = level.get_node("Terrain") as TerrainWorld
	_terrain.apply_quality(q)
	if OS.get_environment("HAELION_OLD_LOOK") != "":
		LevelBuilder.soft_shadows = true
		LevelBuilder.soft_range = 0.0
		RenderingServer.directional_shadow_atlas_set_size(4096, true)
		RenderingServer.environment_set_ssao_quality(RenderingServer.ENV_SSAO_QUALITY_MEDIUM, true, 0.5, 2, 50.0, 300.0)
	cam.ground_fn = func(p: Vector2) -> float: return _terrain.data.ground(p.x, p.y)
	EntityView.ground_fn = cam.ground_fn
	var hero := EntityView.new()
	root.add_child(hero)
	hero.setup("player", "")
	hero.set_equipment(GEAR)
	hero.set_state("idle")
	for i in range(4, ua.size()):
		var parts := ua[i].split(":")
		var v := parts[1].split(",")
		var pos := Vector2(float(v[0]), float(v[1]))
		var head := deg_to_rad(float(v[2]))
		hero.position = Vector3(pos.x, float(v[5]) if v.size() > 5 else _terrain.data.ground(pos.x, pos.y), pos.y)
		hero.rotation.y = head
		cam.yaw = head + PI
		cam.distance = float(v[3])
		cam.pitch = deg_to_rad(float(v[4]))
		for f in 420:
			_terrain.update_focus(Vector3(pos.x, 0, pos.y))
			cam.follow(hero.position, 0.05)
			if f == 0:
				cam.follow(hero.position, 10.0)
			rig.follow(hero.position)
			if f == 200:
				_fade.bind(level)
			if not parts[0].ends_with("_nf"):
				_fade.tick(0.05, cam.global_position, hero.position)
			await process_frame
		await RenderingServer.frame_post_draw
		root.get_texture().get_image().save_jpg(out_dir + "/" + parts[0] + ".jpg", 0.9)
		print("shot ", parts[0], " props=", _terrain.props.individual_count, "+", _terrain.props.batched_instances, " under=", _terrain.undergrowth.instance_count)
	quit()
