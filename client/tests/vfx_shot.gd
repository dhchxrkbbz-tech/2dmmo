extends SceneTree
## Windowed review render: godot --path client -s res://tests/vfx_shot.gd -- <out_dir>

func _init() -> void:
	_run.call_deferred()


func _run() -> void:
	var out := OS.get_cmdline_user_args()[0] if OS.get_cmdline_user_args().size() > 0 else "user://"
	var vp := root
	vp.size = Vector2i(1280, 720)
	var world := Node3D.new()
	root.add_child(world)
	var cam := Camera3D.new()
	world.add_child(cam)
	cam.position = Vector3(0, 9, 12)
	cam.look_at(Vector3(0, 0.5, 0))
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-50, 30, 0)
	world.add_child(sun)
	var env := WorldEnvironment.new()
	env.environment = Environment.new()
	env.environment.background_mode = Environment.BG_COLOR
	env.environment.background_color = Color(0.25, 0.3, 0.2)
	env.environment.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.environment.ambient_light_color = Color(0.7, 0.7, 0.7)
	world.add_child(env)
	var floor_mi := MeshInstance3D.new()
	var pm := PlaneMesh.new()
	pm.size = Vector2(40, 40)
	floor_mi.mesh = pm
	var fm := StandardMaterial3D.new()
	fm.albedo_color = Color(0.35, 0.42, 0.28)
	floor_mi.material_override = fm
	world.add_child(floor_mi)
	var dummy := MeshInstance3D.new()
	var cm := CapsuleMesh.new()
	dummy.mesh = cm
	dummy.position = Vector3(6, 1, -3)
	world.add_child(dummy)
	Vfx.cast(world, Vector3(-6, 0, 3), Vector3(6, 0, -3), {"shape": "projectile", "speed": 6.0}, "piercing_shot", "ranger", dummy)
	Vfx.cast(world, Vector3(-6, 0, 0), Vector3(0, 0, 0), {"shape": "projectile", "speed": 6.0}, "smite", "cleric", null)
	Vfx.cast(world, Vector3(-6, 0, -3), Vector3(0, 0, -3), {"shape": "projectile", "speed": 6.0, "owner": "mob"}, "acolyte_bolt", "x", null)
	Vfx.cast(world, Vector3.ZERO, Vector3(-3, 0, 3), {"shape": "circle", "radius": 3.0}, "arrow_rain", "ranger", null)
	Vfx.cast(world, Vector3.ZERO, Vector3(5, 0, 4), {"shape": "circle", "radius": 3.0, "heal_pct": 0.2}, "heal_circle", "cleric", null)
	var tg := TelegraphFx.new()
	world.add_child(tg)
	var sp := Telegraph.parse({"shape": "cone", "src": 1, "pos": [-2, -5], "yaw": 0.6, "resolve_tick": 30.0, "length": 5.0, "angle": 90.0}, 10.0)
	tg.setup(sp, Color(1, 0.25, 0.15))
	tg.update(22.0)
	var tg2 := TelegraphFx.new()
	world.add_child(tg2)
	tg2.setup(Telegraph.parse({"shape": "circle", "src": 1, "pos": [4, -6], "resolve_tick": 30.0, "radius": 2.5}, 10.0), Color(1, 0.25, 0.15))
	tg2.update(26.0)
	var wp := Node3D.new()
	var wm := MeshInstance3D.new()
	var bm := BoxMesh.new()
	bm.size = Vector3(0.08, 0.08, 1.2)
	wm.mesh = bm
	wm.position.z = 0.6
	wp.add_child(wm)
	world.add_child(wp)
	wp.position = Vector3(-4, 1.2, 6)
	Vfx.swing_trail(wp, 1.0, true)
	var tw := wp.create_tween()
	tw.tween_property(wp, "rotation:y", 2.4, 0.6)
	var shots := [0.55, 1.3, 2.6]
	var t0 := 0.0
	for i in shots.size():
		await create_timer(shots[i] - t0).timeout
		t0 = shots[i]
		await RenderingServer.frame_post_draw
		var img := root.get_texture().get_image()
		img.save_png("%s/vfx_%d.png" % [out, i])
	quit()
