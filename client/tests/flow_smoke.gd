extends SceneTree
## Headless UI flow test against a running server: godot --headless --path client -s res://tests/flow_smoke.gd

var _fails := 0
var net: Node


func _init() -> void:
	_run.call_deferred()


func _check(ok: bool, what: String) -> void:
	print(("PASS " if ok else "FAIL ") + what)
	if not ok:
		_fails += 1


func _wait(cond: Callable, ms: int = 5000) -> bool:
	var end := Time.get_ticks_msec() + ms
	while not cond.call() and Time.get_ticks_msec() < end:
		await process_frame
	return cond.call()


func _run() -> void:
	net = root.get_node("Net")
	var main: Node = load("res://main.tscn").instantiate()
	root.add_child(main)
	_check(await _wait(func() -> bool: return net.is_ready() and _is(main.screen, "LoginScreen")), "login screen after connect")
	var login = main.screen
	login.submit(false, "ab", "short")
	_check(login._status.text.begins_with("Username"), "client-side username validation")
	var user := "flow%d" % (randi() % 1000000)
	login.submit(false, user, "nosuchpass1")
	await _wait(func() -> bool: return login._status.text.begins_with("Wrong"))
	_check(login._status.text == "Wrong username or password.", "BAD_CREDENTIALS readable")
	login.submit(true, user, "secret123")
	_check(await _wait(func() -> bool: return _is(main.screen, "CharSelect")), "register -> char select")
	var cs = main.screen
	_check(await _wait(func() -> bool: return cs._list.get_child_count() > 0 and cs._status != null), "char list shown")
	cs.create("x", "warrior")
	_check(cs._status.text.begins_with("Name must"), "client-side name validation")
	cs.create("Flowhero", "ranger")
	_check(await _wait(func() -> bool: return cs.chars.size() == 1), "character created")
	cs.create("flowhero", "cleric")
	await _wait(func() -> bool: return cs._status.text.begins_with("That name"))
	_check(cs._status.text.begins_with("That name is already taken"), "NAME_TAKEN readable")
	cs.enter(int(cs.chars[0].id))
	_check(await _wait(func() -> bool: return _is(main.screen, "World")), "enter world -> World scene")
	_check(str(main.screen.enter_data.get("region", "")) != "", "world_enter data passed")
	net.close()
	quit(1 if _fails > 0 else 0)


func _is(node: Node, cls: String) -> bool:
	return node != null and node.get_script() != null and node.get_script().get_global_name() == cls
