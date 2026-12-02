extends SceneTree
## Headless integration test against a running server:
## godot --headless --path client -s res://tests/world_smoke.gd
## Part 1: prediction vs. acked server position (walking into a tree). Part 2: World scene + two clients.

const NetClient := preload("res://net/net_client.gd")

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


func _join(net: Node, cls: String) -> Dictionary:
	net.connect_to_server()
	var deadline := Time.get_ticks_msec() + 5000
	while not net.is_ready() and Time.get_ticks_msec() < deadline:
		await process_frame
	var user := "ws%d" % (randi() % 100000000)
	await _req(net, "register", {"user": user, "pass": "secret123"})
	var r: Array = await _req(net, "char_create", {"name": "Ws%d" % (randi() % 1000000), "class": cls})
	r = await _req(net, "enter_world", {"char_id": int(r[1].char.id)})
	return r[1]


func _key(code: Key, down: bool) -> void:
	var e := InputEventKey.new()
	e.physical_keycode = code
	e.pressed = down
	Input.parse_input_event(e)


func _run() -> void:
	var b_net: Node = NetClient.new()
	root.add_child(b_net)
	var enter_b: Dictionary = await _join(b_net, "warrior")
	_check(enter_b.has("you"), "client B entered world")
	var region := RegionData.load_region(str(enter_b.region))
	var sx := float(enter_b.self.pos[0])
	var sz := float(enter_b.self.pos[1])
	var start := Vector2(sx, sz)
	var col := MoveStep.build(region)
	var shadow := Predictor.new(col, RegionData.player_speed(), sx, sz)
	var b_last := {"ack": 0, "pos": Vector2(1e9, 1e9)}
	var b_seen := {}
	b_net.on("snap", func(d: Dictionary) -> void:
		for e in d.ents:
			b_seen[int(e.id)] = e
			if int(e.id) == int(enter_b.you) and e.has("pos"):
				b_last["pos"] = Vector2(e.pos[0], e.pos[1])
		b_last["ack"] = int(d.ack))
	var dl := sqrt(pow(5.0 - sx, 2) + pow(25.0 - sz, 2))
	var dx := (5.0 - sx) / dl
	var dz := (25.0 - sz) / dl
	var seq := 0
	for i in 160:
		var r := shadow.input(dx if i < 140 else 0.0, dz if i < 140 else 0.0)
		seq = r.seq
		b_net.send("input", {"seq": r.seq, "move": [r.mx, r.mz], "yaw": 0.0, "act": null, "target": null})
		await _wait(0.05)
	await _wait(0.5)
	var moved := shadow.pos.distance_to(start)
	_check(moved > 20.0, "B walked into tree region (%s)" % shadow.pos)
	_check(b_last.ack == seq, "B final seq acked (%s/%s)" % [b_last.ack, seq])
	var err: float = shadow.pos.distance_to(b_last.pos)
	_check(err <= 0.01, "predicted == server pos, err %.4f" % err)

	var net: Node = root.get_node("Net")
	var enter_a: Dictionary = await _join(net, "ranger")
	var world := preload("res://world/world.tscn").instantiate() as World
	world.setup(enter_a)
	world.net = net
	root.add_child(world)
	var a_server := {"pos": Vector2(1e9, 1e9)}
	net.on("snap", func(d: Dictionary) -> void:
		for e in d.ents:
			if int(e.id) == int(enter_a.you) and e.has("pos"):
				a_server["pos"] = Vector2(e.pos[0], e.pos[1]))
	await _wait(0.6)
	_check(world.views.has(int(enter_b.you)), "A sees B")
	_check(b_seen.has(int(enter_a.you)), "B sees A")
	_key(KEY_D, true)
	await _wait(1.5)
	var a_anim: String = world.views[world.my_id].current_animation()
	_key(KEY_D, false)
	await _wait(0.8)
	var last_seq: int = world.predictor.ack
	_check(last_seq > 20, "A inputs acked (%d)" % last_seq)
	var moved_a: float = world.predictor.pos.distance_to(Vector2(enter_a.self.pos[0], enter_a.self.pos[1]))
	_check(moved_a > 5.0, "A moved %.2f m" % moved_a)
	_check(a_anim == "run" and world.views[world.my_id].current_animation() == "idle", "A anim run -> idle (%s)" % a_anim)
	_check(world.predictor.pending.size() <= 3, "A pending small (%d)" % world.predictor.pending.size())
	var ea: float = world.predictor.pos.distance_to(a_server.pos)
	_check(ea <= 0.01, "A predicted == server pos, err %.4f" % ea)
	var bv: EntityView = world.views[int(enter_b.you)]
	var bpos := Vector2(bv.position.x, bv.position.z)
	_check(bpos.distance_to(shadow.pos) < 0.05, "A renders B at its server pos")
	b_net.close()
	await _wait(0.5)
	_check(not world.views.has(int(enter_b.you)), "gone removes B's view")
	net.close()
	quit(1 if _fails > 0 else 0)
