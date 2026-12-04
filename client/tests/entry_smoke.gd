extends SceneTree
## Headless integration test against a running server started with HAELION_DEV_CHEATS=1:
## godot --headless --path client -s res://tests/entry_smoke.gd
## Setup client accepts a quest and logs out. Then the real entry path (main.tscn: login -> char select ->
## world, no manual message replay) must deliver `inventory` and `quest_log` to the World that main creates.

const NetClient := preload("res://net/net_client.gd")

var _fails := 0


func _init() -> void:
	_run.call_deferred()


func _check(ok: bool, what: String) -> void:
	print(("PASS " if ok else "FAIL ") + what)
	if not ok:
		_fails += 1


func _until(cond: Callable, ms: int = 5000) -> bool:
	var end := Time.get_ticks_msec() + ms
	while not cond.call() and Time.get_ticks_msec() < end:
		await process_frame
	return cond.call()


func _req(net: Node, t: String, d: Dictionary) -> Array:
	var box := []
	net.request(t, d, func(rt: String, rd: Dictionary) -> void: box.append([rt, rd]))
	await _until(func() -> bool: return not box.is_empty())
	return box[0] if not box.is_empty() else ["timeout", {}]


func _is(node: Node, cls: String) -> bool:
	return node != null and node.get_script() != null and node.get_script().get_global_name() == cls


func _setup_character(user: String) -> int:
	var net: Node = NetClient.new()
	root.add_child(net)
	net.connect_to_server()
	await _until(func() -> bool: return net.is_ready())
	await _req(net, "register", {"user": user, "pass": "secret123"})
	var r: Array = await _req(net, "char_create", {"name": "En%d" % (randi() % 1000000), "class": "warrior"})
	var char_id := int(r[1].char.id)
	r = await _req(net, "enter_world", {"char_id": char_id})
	var world := preload("res://world/world.tscn").instantiate() as World
	world.setup(r[1])
	world.net = net
	root.add_child(world)
	await create_timer(0.5).timeout
	await _req(net, "dev_goto", {"region": "haelion_city", "x": -2.5, "z": -4.0})
	await create_timer(1.0).timeout
	world.talk_nearest()
	await create_timer(0.5).timeout
	world.npc_panel.accept_quest("main_road_warning")
	await _until(func() -> bool: return world.quests.active.has("main_road_warning"))
	var accepted: bool = world.quests.active.has("main_road_warning")
	world.queue_free()
	net.close()
	await create_timer(1.5).timeout
	net.queue_free()
	return char_id if accepted else -1


func _run() -> void:
	var user := "en%d" % (randi() % 100000000)
	var char_id := await _setup_character(user)
	_check(char_id >= 0, "setup client accepted main_road_warning")
	var net: Node = root.get_node("Net")
	var main: Node = load("res://main.tscn").instantiate()
	root.add_child(main)
	await _until(func() -> bool: return net.is_ready() and _is(main.screen, "LoginScreen"))
	main.screen.submit(false, user, "secret123")
	_check(await _until(func() -> bool: return _is(main.screen, "CharSelect")), "login -> char select")
	var cs = main.screen
	await _until(func() -> bool: return cs.chars.size() == 1)
	cs.enter(char_id)
	_check(await _until(func() -> bool: return _is(main.screen, "World")), "char select -> World")
	var world: World = main.screen
	await create_timer(1.0).timeout
	_check(world.state.equip.has("weapon"), "inventory reached the World (starter weapon equipped)")
	_check(world.quests.active.has("main_road_warning") and world.quests.order == ["main_road_warning"], "quest_log reached the World (accepted quest present)")
	_check(world.quest_tracker.visible, "tracker shows the restored quest")
	net.close()
	quit(1 if _fails > 0 else 0)
