extends SceneTree
## Sky review shots: dawn, noon, sunset, night, overcast and storm over the haelion terrain.
## godot --path client --rendering-method forward_plus -s res://tests/sky_shots.gd   (real renderer, not --headless)
## Writes docs/art_review/sky/*.jpg.

const OUT := "res://../docs/art_review/sky/%s.jpg"
const SPOT := Vector2(748, 1327)
const RISE := 45.0  ## camera height above the ground: a view over the roofs
## [name, world time, heading deg (0 = +z south, 90 = +x east), look-up deg, weather kind, intensity]
const SHOTS := [
	["dawn", 0.158, 90.0, 6.0, "clear", 0.0],
	["noon", 0.5, 250.0, 22.0, "clear", 0.0],
	["sunset", 0.835, -90.0, 5.0, "clear", 0.0],
	["night", 0.0, 10.0, 30.0, "clear", 0.0],
	["overcast", 0.5, 180.0, 14.0, "cloudy", 1.0],
	["storm", 0.55, 180.0, 12.0, "storm", 1.0],
]


func _init() -> void:
	_run.call_deferred()


func _run() -> void:
	root.size = Vector2i(1280, 720)
	var region := RegionData.load_region("haelion")
	var rig := SkyRig.new()
	root.add_child(rig)
	rig.apply_quality(Quality.preset(Quality.DEFAULT))
	root.msaa_3d = Viewport.MSAA_2X
	root.mesh_lod_threshold = LevelBuilder.MESH_LOD_THRESHOLD
	var level: Node = LevelBuilder.build(region)
	root.add_child(level)
	var terrain := level.get_node_or_null("Terrain") as TerrainWorld
	var cam := Camera3D.new()
	cam.fov = 70.0
	cam.far = 700.0
	root.add_child(cam)
	cam.current = true
	var gy := terrain.data.ground(SPOT.x, SPOT.y) + RISE
	cam.position = Vector3(SPOT.x, gy, SPOT.y)
	for i in 400:
		terrain.update_focus(Vector3(SPOT.x, 0, SPOT.y))
		await process_frame
	for shot in SHOTS:
		var h := deg_to_rad(float(shot[2]))
		var up := deg_to_rad(float(shot[3]))
		cam.look_at(cam.position + Vector3(sin(h) * cos(up), sin(up), cos(h) * cos(up)))
		rig.clock.set_time(float(shot[1]), Time.get_ticks_msec())
		rig.weather.hold = false
		rig.weather.on_weather({"kind": shot[4], "intensity": shot[5], "fade_s": 0.0, "wind": {"dir": [1, 0.3], "strength": 0.4}}, true)
		rig.refresh(Time.get_ticks_msec())
		for i in 12:
			await process_frame
		await RenderingServer.frame_post_draw
		root.get_texture().get_image().save_jpg(ProjectSettings.globalize_path(OUT % shot[0]), 0.9)
		print("shot ", shot[0])
	quit()
