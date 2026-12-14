extends SceneTree
## Two screenshots against a server that serves the synthetic map "decktest" (tests/deck_world.py): the hero on the ramp
## (and the platform) and a fight with the combat HUD. Run through the hidden launcher:
## HAELION_URL=ws://127.0.0.1:17901 python client/tests/godot_bg.py -s res://tests/deck_shots.gd -- <deck.jpg> <hud.jpg>

const SHIFT := 60.0
const OUT_DIR := "res://../docs/art_review/client/"

var _held := {}


func _init() -> void:
	_run.call_deferred()


func _req(net: Node, t: String, d: Dictionary) -> Array:
	var box := []
	net.request(t, d, func(rt: String, rd: Dictionary) -> void: box.append([rt, rd]))
	var deadline := Time.get_ticks_msec() + 5000
	while box.is_empty() and Time.get_ticks_msec() < deadline:
		await process_frame
	return box[0] if not box.is_empty() else ["timeout", {}]


func _hold(code: Key, down: bool) -> void:
	if _held.get(code, false) == down:
		return
	_held[code] = down
	var e := InputEventKey.new()
	e.physical_keycode = code
	e.pressed = down
	Input.parse_input_event(e)


func _goto(world: World, target: Vector2, reach: float, secs: float = 14.0) -> void:
	var deadline := Time.get_ticks_msec() + int(secs * 1000.0)
	while Time.get_ticks_msec() < deadline and world.predictor.pos.distance_to(target) > reach:
		var d := target - world.predictor.pos
		var axes := ThirdCamera.ground_axes(world.camera.yaw)
		var fwd: float = d.normalized().dot(axes[0])
		var right: float = d.normalized().dot(axes[1])
		_hold(KEY_W, fwd > 0.3)
		_hold(KEY_S, fwd < -0.3)
		_hold(KEY_D, right > 0.3)
		_hold(KEY_A, right < -0.3)
		await process_frame
	for k in [KEY_W, KEY_S, KEY_A, KEY_D]:
		_hold(k, false)


func _shot(name: String) -> void:
	await RenderingServer.frame_post_draw
	var img := root.get_texture().get_image()
	if img.get_width() > 1280:
		img.resize(1280, int(img.get_height() * 1280.0 / img.get_width()))
	img.convert(Image.FORMAT_RGB8)
	DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path(OUT_DIR))
	img.save_jpg(ProjectSettings.globalize_path(OUT_DIR + name), 0.9)
	print("saved ", name)


func _run() -> void:
	var args := OS.get_cmdline_user_args()
	var net: Node = root.get_node("Net")
	net.connect_to_server()
	while not net.is_ready():
		await process_frame
	var user := "ds%d" % (randi() % 100000000)
	await _req(net, "register", {"user": user, "pass": "secret123"})
	var r: Array = await _req(net, "char_create", {"name": "Ds%d" % (randi() % 1000000), "class": "warrior"})
	r = await _req(net, "enter_world", {"char_id": int(r[1].char.id)})
	var world := preload("res://world/world.tscn").instantiate() as World
	world.setup(r[1])
	world.net = net
	root.add_child(world)
	await create_timer(1.5).timeout
	net.send("dev_set_level", {"level": 10})
	net.send("dev_goto", {"region": "decktest", "x": SHIFT - 20.0, "z": SHIFT + 15.0})
	await create_timer(3.0).timeout
	world.camera.yaw = PI * 0.5
	await _goto(world, Vector2(SHIFT - 2.0, SHIFT + 15.0), 0.4)
	world.camera.yaw = 0.0
	world.camera.pitch = deg_to_rad(20.0)
	world.camera.distance = 12.0
	await create_timer(1.2).timeout
	await _shot(args[0] if args.size() > 0 else "c075_deck_ramp.jpg")
	world.camera.yaw = PI * 0.5
	await _goto(world, Vector2(SHIFT + 16.0, SHIFT + 15.0), 0.4)
	world.camera.yaw = PI * 0.3
	world.camera.pitch = deg_to_rad(26.0)
	await create_timer(1.2).timeout
	await _shot("c075_deck_platform.jpg")
	net.send("dev_goto", {"region": "decktest", "x": 170.0, "z": 170.0})
	await create_timer(2.5).timeout
	world.camera.pitch = ThirdCamera.DEFAULT_PITCH
	world.camera.distance = ThirdCamera.DEFAULT_DIST
	net.send("dev_spawn", {"mob": "skeleton_warrior", "count": 1})
	await create_timer(2.0).timeout
	var mob_id := -1
	for id in world.views:
		if world.views[id].proto == "skeleton_warrior" and world.views[id].state != "dead":
			mob_id = id
			break
	world.pick_override = mob_id
	world.click_target()
	world.pick_override = World.NO_PICK
	world.hud.show_banner("Decktest Grove")
	var until := Time.get_ticks_msec() + 14000
	while Time.get_ticks_msec() < until and world.views.has(mob_id) and world.views[mob_id].hp > world.views[mob_id].hp_max * 0.55:
		var m: EntityView = world.views[mob_id]
		var to_mob := Vector2(m.position.x, m.position.z)
		world.camera.yaw = atan2(to_mob.x - world.predictor.pos.x, to_mob.y - world.predictor.pos.y)
		if world.predictor.pos.distance_to(to_mob) > 2.0:
			await _goto(world, to_mob, 1.8, 0.25)
		world.press_act("ab1")
		await create_timer(0.15).timeout
	world.press_act("ab2")
	await create_timer(0.35).timeout
	await _shot(args[1] if args.size() > 1 else "c077_combat_hud.jpg")
	quit(0)
