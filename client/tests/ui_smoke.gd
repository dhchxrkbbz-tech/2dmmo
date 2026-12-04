extends SceneTree
## Live test: godot --headless --path client -s res://tests/ui_smoke.gd
## World hotkeys for the new panels: Esc closes the top-most panel or opens settings, O friends, Enter chat.

var _fails := 0


func _init() -> void:
	_run.call_deferred()


func _check(ok: bool, what: String) -> void:
	print(("PASS " if ok else "FAIL ") + what)
	if not ok:
		_fails += 1


func _until(cond: Callable, sec: float = 4.0) -> bool:
	var deadline := Time.get_ticks_msec() + int(sec * 1000)
	while not cond.call() and Time.get_ticks_msec() < deadline:
		await create_timer(0.05).timeout
	return cond.call()


func _req(net: Node, t: String, d: Dictionary) -> Array:
	var box := []
	net.request(t, d, func(rt: String, rd: Dictionary) -> void: box.append([rt, rd]))
	await _until(func() -> bool: return not box.is_empty(), 5.0)
	return box[0] if not box.is_empty() else ["timeout", {}]


func _key(code: Key) -> void:
	for down in [true, false]:
		var e := InputEventKey.new()
		e.physical_keycode = code
		e.keycode = code
		e.pressed = down
		Input.parse_input_event(e)
	await create_timer(0.1).timeout


func _run() -> void:
	root.size = Vector2i(1280, 720)
	var net: Node = root.get_node("Net")
	net.connect_to_server()
	await _until(func() -> bool: return net.is_ready())
	await _req(net, "register", {"user": "ui%d" % (randi() % 100000000), "pass": "secret123"})
	var r: Array = await _req(net, "char_create", {"name": "Ui%d" % (randi() % 1000000), "class": "cleric"})
	r = await _req(net, "enter_world", {"char_id": int(r[1].char.id)})
	var world := preload("res://world/world.tscn").instantiate() as World
	world.setup(r[1])
	world.net = net
	root.add_child(world)
	await _until(func() -> bool: return world.views.has(world.my_id))

	_check(not world.settings_menu.visible and not world.friends_panel.visible, "panels hidden initially")
	await _key(KEY_ESCAPE)
	_check(world.settings_menu.visible, "Esc with nothing open opens settings")
	await _key(KEY_ESCAPE)
	_check(not world.settings_menu.visible, "Esc closes settings")
	await _key(KEY_O)
	_check(world.friends_panel.visible, "O opens friends")
	await _key(KEY_I)
	await _key(KEY_ESCAPE)
	_check(world.friends_panel.visible != world.inventory_panel.visible or (not world.friends_panel.visible and not world.inventory_panel.visible), "Esc closes one panel at a time")
	await _key(KEY_ESCAPE)
	await _key(KEY_ESCAPE)
	_check(not world.friends_panel.visible and not world.inventory_panel.visible, "panels closed by Esc")
	_check(world.settings_menu.visible, "Esc with nothing left open opens settings again")
	world.settings_menu.close()
	await _key(KEY_ENTER)
	_check(world.chat_box.is_typing(), "Enter focuses the chat input")
	await _key(KEY_ESCAPE)
	_check(not world.chat_box.is_typing() and not world.settings_menu.visible, "Esc leaves the chat input without opening settings")
	quit(1 if _fails > 0 else 0)
