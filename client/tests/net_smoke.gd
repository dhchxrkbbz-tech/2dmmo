extends SceneTree
## Headless smoke test against a running server: godot --headless --path client -s res://tests/net_smoke.gd

var _net: Node
var _fails := 0


func _init() -> void:
	_run.call_deferred()


func _check(ok: bool, what: String) -> void:
	print(("PASS " if ok else "FAIL ") + what)
	if not ok:
		_fails += 1


func _req(t: String, d: Dictionary) -> Array:
	var box := []
	_net.request(t, d, func(rt: String, rd: Dictionary) -> void: box.append([rt, rd]))
	var deadline := Time.get_ticks_msec() + 5000
	while box.is_empty() and Time.get_ticks_msec() < deadline:
		await process_frame
	return box[0] if not box.is_empty() else ["timeout", {}]


func _run() -> void:
	_net = root.get_node("Net")
	_net.connect_to_server()
	var deadline := Time.get_ticks_msec() + 5000
	while not _net.is_ready() and Time.get_ticks_msec() < deadline:
		await process_frame
	_check(_net.is_ready(), "hello_ok")
	var user := "smoke%d" % (randi() % 1000000)
	var r: Array = await _req("register", {"user": user, "pass": "secret123"})
	_check(r[0] == "login_ok", "register -> login_ok (%s)" % r[0])
	r = await _req("login", {"user": user, "pass": "secret123"})
	_check(r[0] == "login_ok", "login -> login_ok")
	r = await _req("login", {"user": user, "pass": "wrongpass"})
	_check(r[0] == "error" and r[1].code == "BAD_CREDENTIALS", "bad login -> BAD_CREDENTIALS")
	r = await _req("login", {"user": user, "pass": "secret123"})
	r = await _req("char_list", {})
	_check(r[0] == "char_list_ok" and r[1].chars.is_empty(), "char_list empty")
	r = await _req("char_create", {"name": "Smoke%d" % (randi() % 10000), "class": "warrior"})
	_check(r[0] == "char_create_ok", "char_create")
	var cid := int(r[1].char.id)
	r = await _req("enter_world", {"char_id": cid})
	_check(r[0] == "world_enter", "enter_world -> world_enter")
	var snaps := []
	_net.on("snap", func(d: Dictionary) -> void: snaps.append(d))
	for i in 6:
		_net.send("input", {"seq": i + 1, "move": [1, 0], "yaw": 0.0, "act": null, "target": null})
		await create_timer(0.05).timeout
	await create_timer(0.3).timeout
	_check(not snaps.is_empty(), "received snap (%d)" % snaps.size())
	_net.close()
	quit(1 if _fails > 0 else 0)
