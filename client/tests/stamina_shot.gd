extends SceneTree
## Windowed screenshot of the stamina bar while sprinting.
## HAELION_URL=ws://127.0.0.1:7803 godot --path client -s res://tests/stamina_shot.gd -- <out.jpg>

const NetClient := preload("res://net/net_client.gd")


func _init() -> void:
	_run.call_deferred()


func _req(net: Node, t: String, d: Dictionary) -> Array:
	var box := []
	net.request(t, d, func(rt: String, rd: Dictionary) -> void: box.append([rt, rd]))
	var deadline := Time.get_ticks_msec() + 5000
	while box.is_empty() and Time.get_ticks_msec() < deadline:
		await process_frame
	return box[0] if not box.is_empty() else ["timeout", {}]


func _run() -> void:
	var args := OS.get_cmdline_user_args()
	var out := args[0] if args.size() > 0 else "stamina_hud.jpg"
	var net: Node = root.get_node("Net")
	net.connect_to_server()
	while not net.is_ready():
		await process_frame
	var user := "sh%d" % (randi() % 100000000)
	await _req(net, "register", {"user": user, "pass": "secret123"})
	var r: Array = await _req(net, "char_create", {"name": "Sh%d" % (randi() % 1000000), "class": "ranger"})
	r = await _req(net, "enter_world", {"char_id": int(r[1].char.id)})
	var world := preload("res://world/world.tscn").instantiate() as World
	world.setup(r[1])
	world.net = net
	root.add_child(world)
	await create_timer(2.5).timeout
	world.sprint_override = true
	for cand in [Vector2(-1, 0), Vector2(1, 0), Vector2(0, 1), Vector2(0, -1)]:
		var probe: Vector2 = world.predictor.pos
		world.move_override = cand
		await create_timer(0.4).timeout
		if world.predictor.pos.distance_to(probe) > 1.5:
			break
	await create_timer(1.2).timeout
	print("stamina ", world.stamina.value, " alpha ", world.hud.stamina_alpha())
	await RenderingServer.frame_post_draw
	var img := root.get_texture().get_image()
	if img.get_width() > 1280:
		img.resize(1280, int(img.get_height() * 1280.0 / img.get_width()))
	img.convert(Image.FORMAT_RGB8)
	img.save_jpg(ProjectSettings.globalize_path("res://../docs/art_review/playtest_1209/" + out), 0.88)
	quit(0)
