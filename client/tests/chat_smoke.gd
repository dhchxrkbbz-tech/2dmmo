extends SceneTree
## Live test: godot --headless --path client -s res://tests/chat_smoke.gd (server: HAELION_URL, default ws://127.0.0.1:7777)
## Two clients in the city: say/whisper/reply through the ChatBox UI, bubble, error toasts.

var _fails := 0


func _init() -> void:
	_run.call_deferred()


func _check(ok: bool, what: String) -> void:
	print(("PASS " if ok else "FAIL ") + what)
	if not ok:
		_fails += 1


func _wait(sec: float) -> void:
	await create_timer(sec).timeout


func _req(net: Node, t: String, d: Dictionary) -> Array:
	var box := []
	net.request(t, d, func(rt: String, rd: Dictionary) -> void: box.append([rt, rd]))
	var deadline := Time.get_ticks_msec() + 5000
	while box.is_empty() and Time.get_ticks_msec() < deadline:
		await process_frame
	return box[0] if not box.is_empty() else ["timeout", {}]


func _login(net: Node, cname: String) -> Dictionary:
	net.connect_to_server()
	while not net.is_ready():
		await process_frame
	await _req(net, "register", {"user": "ch%d" % (randi() % 100000000), "pass": "secret123"})
	var r: Array = await _req(net, "char_create", {"name": cname, "class": "ranger"})
	r = await _req(net, "enter_world", {"char_id": int(r[1].char.id)})
	return r[1]


func _run() -> void:
	root.size = Vector2i(1280, 720)
	var a: Node = root.get_node("Net")
	var b: Node = load("res://net/net_client.gd").new()
	root.add_child(b)
	var a_name := "Ca%d" % (randi() % 1000000)
	var b_name := "Cb%d" % (randi() % 1000000)
	var a_enter := await _login(a, a_name)
	var world := preload("res://world/world.tscn").instantiate() as World
	world.setup(a_enter)
	world.net = a
	root.add_child(world)
	await _login(b, b_name)
	var b_chat := []
	b.on("chat", func(d: Dictionary) -> void:
		if d.from == a_name:
			b_chat.append(d))
	var deadline := Time.get_ticks_msec() + 4000
	while not world.views.has(world.my_id) and Time.get_ticks_msec() < deadline:
		await _wait(0.1)
	var box: ChatBox = world.chat_box
	_check(box != null and box.chat.my_name == a_name, "chat box created with own identity")

	box.submit("hello city")
	await _wait(0.6)
	_check(b_chat.size() == 1 and b_chat[0].ch == "say" and b_chat[0].text == "hello city" and b_chat[0].from == a_name, "say reaches the other client")
	_check(box.chat.lines.size() >= 1 and box.chat.lines[-1].text == "hello city", "own say echoed into the log")
	var bubbles := 0
	for c in world.views[world.my_id].get_children():
		if c is ChatBubble:
			bubbles += 1
	_check(bubbles == 1, "speech bubble above own character")

	b.send("chat", {"ch": "say", "text": "hi from B"})
	await _wait(0.6)
	var bv: Node3D = world.views.get(world.entity_named(b_name))
	var b_bubbles := 0
	if bv != null:
		for c in bv.get_children():
			if c is ChatBubble:
				b_bubbles += 1
	_check(b_bubbles == 1 and box.chat.char_id_of(b_name) > 0, "speech bubble above another player (resolved by name), char id remembered")
	box.submit("/w %s psst" % b_name)
	await _wait(0.6)
	_check(b_chat.size() == 2 and b_chat[1].ch == "whisper" and b_chat[1].text == "psst", "whisper delivered")
	_check(box.chat.lines[-1].ch == "whisper" and box.chat.lines[-1].mine, "own whisper echo marked mine")

	b.send("chat", {"ch": "whisper", "text": "back at you", "to": a_name})
	await _wait(0.6)
	_check(box.chat.last_whisper == b_name, "incoming whisper sets reply target")
	box.submit("/r thanks")
	await _wait(0.6)
	_check(b_chat.size() == 3 and b_chat[2].text == "thanks" and b_chat[2].ch == "whisper", "/r replies")

	box.submit("/w Nobody%d hi" % (randi() % 100000))
	await _wait(0.6)
	_check(box.chat.lines[-1].ch == "system" and box.chat.lines[-1].text.contains("not online"), "PLAYER_OFFLINE shown as system line")
	await _wait(5.0)
	box.submit("/p")
	box.submit("not in a party")
	await _wait(0.6)
	_check(box.chat.lines[-1].ch == "system" and box.chat.lines[-1].text.contains("not in a party"), "NOT_IN_PARTY shown")
	await _wait(5.0)
	box.submit("/s")
	for i in 7:
		box.submit("spam %d" % i)
	await _wait(0.8)
	var limited := false
	for l in box.chat.lines:
		if l.ch == "system" and l.text.contains("too fast"):
			limited = true
	_check(limited, "RATE_LIMITED shown")
	quit(1 if _fails > 0 else 0)
