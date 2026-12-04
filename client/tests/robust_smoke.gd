extends SceneTree
## Live test: godot --headless --path client -s res://tests/robust_smoke.gd (HAELION_URL, default ws://127.0.0.1:7777)
## Drops the socket under a logged-in session: the guard must reconnect and log in again by itself,
## and unknown server-bound types must not break the client.

var _fails := 0


func _init() -> void:
	_run.call_deferred()


func _check(ok: bool, what: String) -> void:
	print(("PASS " if ok else "FAIL ") + what)
	if not ok:
		_fails += 1


func _until(cond: Callable, sec: float = 8.0) -> bool:
	var deadline := Time.get_ticks_msec() + int(sec * 1000)
	while not cond.call() and Time.get_ticks_msec() < deadline:
		await create_timer(0.05).timeout
	return cond.call()


func _req(net: Node, t: String, d: Dictionary) -> Array:
	var box := []
	net.request(t, d, func(rt: String, rd: Dictionary) -> void: box.append([rt, rd]))
	await _until(func() -> bool: return not box.is_empty(), 5.0)
	return box[0] if not box.is_empty() else ["timeout", {}]


func _run() -> void:
	var net: Node = root.get_node("Net")
	var dialog := ConnectionDialog.new()
	root.add_child(dialog)
	var guard := ConnectionGuard.new()
	root.add_child(guard)
	guard.setup(net, dialog)
	var restored := []
	var login_screens := []
	guard.session_restored.connect(func() -> void: restored.append(1))
	guard.login_required.connect(func(t: String) -> void: login_screens.append(t))
	guard.start()
	_check(await _until(func() -> bool: return net.is_ready()), "connected")
	_check(login_screens == [""], "first connect asks for login")
	var user := "rb%d" % (randi() % 100000000)
	var r: Array = await _req(net, "register", {"user": user, "pass": "secret123"})
	_check(r[0] == "login_ok" and net.has_credentials(), "logged in, credentials in memory")

	var unknown := []
	net.on("some_future_message", func(d: Dictionary) -> void: unknown.append(d))
	net._dispatch('{"t":"some_future_message","d":{"v":1}}')
	net._dispatch('{"t":"another_unknown","d":[1,2]}')
	_check(unknown.size() == 1 and net.is_ready(), "unknown message types are harmless")
	r = await _req(net, "definitely_not_a_message", {})
	_check(r[0] == "error" and r[1].code == "UNKNOWN_TYPE" and net.is_ready(), "server UNKNOWN_TYPE reply does not break the client")

	net._ws.close(4000, "test drop")
	_check(await _until(func() -> bool: return dialog.is_open(), 3.0), "connection loss shows the modal")
	_check(await _until(func() -> bool: return restored.size() == 1), "reconnected and logged in again")
	_check(not dialog.is_open() and net.is_ready(), "modal closed after reconnect")
	r = await _req(net, "char_list", {})
	_check(r[0] == "char_list_ok", "session usable after relogin")

	net.close()
	_check(await _until(func() -> bool: return login_screens.size() >= 2 and net.is_ready()), "intentional close returns to a fresh login screen")
	_check(login_screens[-1] == "Logged out." and not net.has_credentials() and restored.size() == 1, "log out forgets the credentials, no auto login")
	quit(1 if _fails > 0 else 0)
