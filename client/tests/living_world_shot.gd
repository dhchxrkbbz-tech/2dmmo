extends SceneTree
## Review shot of living-world mobs: animals, a generated elite and a night mob.
## godot --path client -s res://tests/living_world_shot.gd   (needs a real renderer, not --headless)
## Writes docs/art_review/playtest_1209/living_world.jpg.

const OUT := "res://../docs/art_review/playtest_1209/living_world.jpg"
const CAST := [
	["deer", {}], ["rabbit", {}], ["wild_boar", {}], ["tusker", {"night": true}],
	["goblin_raider", {"elite": true, "name": "Grikk the Cutpurse"}], ["forest_wolf", {"night": true}],
]


func _init() -> void:
	_run.call_deferred()


func _run() -> void:
	root.size = Vector2i(1280, 640)
	var env := WorldEnvironment.new()
	env.environment = Environment.new()
	env.environment.background_mode = Environment.BG_COLOR
	env.environment.background_color = Color(0.3, 0.42, 0.3)
	env.environment.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.environment.ambient_light_color = Color(0.75, 0.75, 0.8)
	root.add_child(env)
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-50, 35, 0)
	root.add_child(sun)
	for i in CAST.size():
		var v := EntityView.new()
		root.add_child(v)
		v.setup("mob", CAST[i][0])
		v.show_bar = true
		v.set_mob_flags(CAST[i][1])
		v.set_hp(60, 100)
		v.position = Vector3((i - (CAST.size() - 1) / 2.0) * 2.4, 0, 0)
	var cam := Camera3D.new()
	root.add_child(cam)
	cam.fov = 30.0
	cam.position = Vector3(0, 7.5, 11.0)
	cam.look_at(Vector3(0, 1.0, 0))
	for i in 20:
		await process_frame
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_jpg(ProjectSettings.globalize_path(OUT), 0.9)
	quit()
