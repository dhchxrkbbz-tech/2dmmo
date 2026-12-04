extends SceneTree
## Live test: HAELION_URL=ws://127.0.0.1:17801 godot --headless --path client -s res://tests/trade_menu_smoke.gd
## The world menu trades by EntState.char_id: B is neither a friend nor a chat partner of A.

var _fails := 0


func _init() -> void:
	_run.call_deferred()


func _check(ok: bool, what: String) -> void:
	print(("PASS " if ok else "FAIL ") + what)
	if not ok:
		_fails += 1


func _until(cond: Callable, sec: float = 5.0) -> bool:
	var deadline := Time.get_ticks_msec() + int(sec * 1000)
	while not cond.call() and Time.get_ticks_msec() < deadline:
		await create_timer(0.05).timeout
	return cond.call()


func _req(net: Node, t: String, d: Dictionary) -> Array:
	var box := []
	net.request(t, d, func(rt: String, rd: Dictionary) -> void: box.append([rt, rd]))
	await _until(func() -> bool: return not box.is_empty(), 5.0)
	return box[0] if not box.is_empty() else ["timeout", {}]


func _join(net: Node, cname: String) -> Dictionary:
	net.connect_to_server()
	await _until(func() -> bool: return net.is_ready())
	await _req(net, "register", {"user": "tm%d" % (randi() % 100000000), "pass": "secret123"})
	var r: Array = await _req(net, "char_create", {"name": cname, "class": "warrior"})
	var e: Array = await _req(net, "enter_world", {"char_id": int(r[1].char.id)})
	return {"enter": e[1], "char_id": int(r[1].char.id)}


func _run() -> void:
	root.size = Vector2i(1280, 720)
	var a: Node = root.get_node("Net")
	var b: Node = load("res://net/net_client.gd").new()
	root.add_child(b)
	var tag := randi() % 1000000
	var ja: Dictionary = await _join(a, "Ta%d" % tag)
	var world := preload("res://world/world.tscn").instantiate() as World
	world.setup(ja.enter)
	world.net = a
	root.add_child(world)
	var jb: Dictionary = await _join(b, "Tb%d" % tag)
	var b_req := []
	b.on("trade_request", func(d: Dictionary) -> void: b_req.append(d))
	await _until(func() -> bool: return world.views.has(world.my_id))
	_check(await _until(func() -> bool: return world._players.size() == 1), "B visible to A")
	var bid: int = world._players.keys()[0]
	_check(await _until(func() -> bool: return world._char_ids.get(bid, -1) == jb.char_id), "EntState.char_id tracked")
	_check(world.friends_panel.friends.find_by_name("Tb%d" % tag).is_empty() and world._char_id_of("Tb%d" % tag) == -1, "B is unknown to the friend list and chat log")
	var bp: Vector3 = world.views[bid].position
	world.set_aim(Vector2(bp.x + 0.3, bp.z))
	_check(world.click_player(Vector2(100, 100)) and world.player_menu._char_id == jb.char_id, "menu opens with the char id from the entity")
	world._menu_trade(bid, "Tb%d" % tag, world.player_menu._char_id)
	_check(await _until(func() -> bool: return b_req.size() == 1 and int(b_req[0].from_id) == ja.char_id), "B received the trade request")
	world._menu_trade(bid, "Tb%d" % tag, -1)
	_check(world.hud.message_text().begins_with("Cannot trade"), "no char id and unknown name: the fallback explains instead of sending")
	quit(1 if _fails > 0 else 0)
