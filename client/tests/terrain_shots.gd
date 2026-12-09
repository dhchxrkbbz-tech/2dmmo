extends SceneTree
## Water and grass review shots over the haelion terrain.
## godot --path client --rendering-method forward_plus -s res://tests/terrain_shots.gd -- [water|grass|all]   (real renderer)
## Writes docs/art_review/water/*.jpg and docs/art_review/grass/*.jpg.

const OUT := "res://../docs/art_review/%s/%s.jpg"
## [folder, name, x, z, height above ground, heading deg (0 = +z, 90 = +x), pitch deg (negative = look down), time, weather]
const SHOTS := [
	["water", "river", 850.0, 1142.0, 4.0, 80.0, -12.0, 0.45, "clear"],
	["water", "river_dusk", 850.0, 1142.0, 4.0, 80.0, -10.0, 0.80, "clear"],
	["water", "sea", 1462.0, 905.0, 5.0, 80.0, -6.0, 0.5, "clear"],
	["water", "lake", 900.0, 345.0, 4.0, 180.0, -8.0, 0.45, "clear"],
	["water", "waterfall", 899.0, 402.0, 3.0, 193.0, 8.0, 0.45, "clear"],
	["water", "river_rain", 850.0, 1142.0, 4.0, 80.0, -12.0, 0.45, "rain"],
	["grass", "meadow", 805.0, 1225.0, 1.7, 90.0, -9.0, 0.45, "clear"],
	["grass", "meadow_low", 805.0, 1225.0, 0.9, 90.0, 0.0, 0.5, "clear"],
	["grass", "meadow_far", 805.0, 1225.0, 6.0, 90.0, -20.0, 0.45, "clear"],
]


func _init() -> void:
	_run.call_deferred()


func _run() -> void:
	var which := "all"
	var ua := OS.get_cmdline_user_args()
	if ua.size() > 0:
		which = ua[0]
	root.size = Vector2i(1280, 720)
	var region := RegionData.load_region("haelion")
	var rig := SkyRig.new()
	root.add_child(rig)
	rig.apply_quality(Quality.preset(Quality.DEFAULT))
	root.msaa_3d = Viewport.MSAA_2X
	root.mesh_lod_threshold = LevelBuilder.MESH_LOD_THRESHOLD
	RenderingServer.global_shader_parameter_set("fx_quality", 2)
	var level: Node = LevelBuilder.build(region)
	root.add_child(level)
	var terrain := level.get_node_or_null("Terrain") as TerrainWorld
	var cam := Camera3D.new()
	cam.fov = 65.0
	cam.far = 700.0
	root.add_child(cam)
	cam.current = true
	for shot in SHOTS:
		if which != "all" and which != shot[0] and which != shot[1]:
			continue
		var pos := Vector2(float(shot[2]), float(shot[3]))
		cam.position = Vector3(pos.x, terrain.data.ground(pos.x, pos.y) + float(shot[4]), pos.y)
		var h := deg_to_rad(float(shot[5]))
		var p := deg_to_rad(float(shot[6]))
		cam.look_at(cam.position + Vector3(sin(h) * cos(p), sin(p), cos(h) * cos(p)))
		rig.clock.set_time(float(shot[7]), Time.get_ticks_msec())
		rig.weather.on_weather({"kind": shot[8], "intensity": 1.0, "fade_s": 0.0, "wind": {"dir": [1, 0.3], "strength": 0.5}}, true)
		rig.refresh(Time.get_ticks_msec())
		for i in 260:
			terrain.update_focus(Vector3(pos.x, 0, pos.y))
			await process_frame
		for i in 20:
			await process_frame
		await RenderingServer.frame_post_draw
		root.get_texture().get_image().save_jpg(ProjectSettings.globalize_path(OUT % [shot[0], shot[1]]), 0.9)
		print("shot ", shot[1])
	quit()
