extends SceneTree
## Headless integration test against a running server started with HAELION_DEV_CHEATS=1:
## godot --headless --path client -s res://tests/quest_smoke.gd
## Accepts "A Word at the Gate" from Elder Maren, talks to Scout Tavian near the Greenvale gate, turns it in,
## then accepts and abandons the next chain quest, and re-enters to check the persisted log.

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


func _connect(net: Node) -> void:
	net.connect_to_server()
	var deadline := Time.get_ticks_msec() + 5000
	while not net.is_ready() and Time.get_ticks_msec() < deadline:
		await process_frame


func _enter(net: Node, char_id: int) -> World:
	var logs := []
	net.on("quest_log", func(d: Dictionary) -> void: logs.append(d))
	var r: Array = await _req(net, "enter_world", {"char_id": char_id})
	var world := preload("res://world/world.tscn").instantiate() as World
	world.setup(r[1])
	world.net = net
	root.add_child(world)
	await _wait(1.0)
	if not logs.is_empty():
		world.quests.apply_log(logs[0])
	return world


func _goto(world: World, region: String, x: float, z: float) -> void:
	await _req(world.net, "dev_goto", {"region": region, "x": x, "z": z})
	var deadline := Time.get_ticks_msec() + 5000
	while Time.get_ticks_msec() < deadline and (str(world.enter_data.region) != region or world._server_pos == null or Vector2(world._server_pos[0], world._server_pos[1]).distance_to(Vector2(x, z)) > 3.0):
		await process_frame
	await _wait(1.0)


func _npc_id(world: World, proto: String) -> int:
	for id in world._npc_pos:
		if world.views[id].proto == proto:
			return id
	return -1


func _run() -> void:
	var user := "qs%d" % (randi() % 100000000)
	var net: Node = root.get_node("Net")
	await _connect(net)
	await _req(net, "register", {"user": user, "pass": "secret123"})
	var r: Array = await _req(net, "char_create", {"name": "Qs%d" % (randi() % 1000000), "class": "warrior"})
	var char_id := int(r[1].char.id)
	var events := []
	net.on("ev", func(d: Dictionary) -> void:
		for ev in d.list:
			if ev.k in ["quest", "gold", "xp", "level"]:
				events.append(ev))
	var world := await _enter(net, char_id)
	var q: QuestState = world.quests
	var panel: NpcWindow = world.npc_panel

	await _goto(world, "haelion", 649.0, 1306.5)
	var maren := _npc_id(world, "elder_maren")
	_check(maren >= 0 and world.views[maren].marker == "available", "Maren shows the ! marker")
	world.set_aim(world._npc_pos[maren])
	world.click_npc()
	await _wait(0.5)
	_check(panel.is_open() and panel.tab == "quests" and panel._quest_list.get_child_count() == 1, "dialog opens on the quests tab with one quest")
	panel.accept_quest("main_road_warning")
	await _wait(0.8)
	_check(q.active.has("main_road_warning") and not q.is_ready("main_road_warning"), "quest accepted (active, not ready)")
	_check(world.views[maren].marker == "active" and world.quest_tracker.visible and world.quest_tracker.text.contains("Speak to"), "marker turns grey, tracker lists the objective")
	_check(panel.is_open() and panel._quest_list.get_child(0).text.begins_with("?"), "dialog list refreshed to in-progress")
	panel.close()

	await _goto(world, "haelion", 708.0, 1148.0)
	var tavian := _npc_id(world, "scout_tavian")
	world.talk_nearest()
	await _wait(0.8)
	_check(tavian >= 0 and q.is_ready("main_road_warning"), "talking to Tavian completes the talk objective")
	_check(panel.is_open() and world.views[tavian].marker == "ready", "Tavian shows the turn-in ? marker")
	events.clear()
	panel.turn_in_quest("main_road_warning")
	await _wait(0.8)
	var kinds := events.map(func(e: Dictionary) -> String: return str(e.k))
	_check(not q.active.has("main_road_warning") and q.completed.has("main_road_warning"), "quest completed in the state")
	_check(kinds.has("quest") and kinds.has("gold") and kinds.has("xp") and world.state.gold == 10, "reward events: %s, gold %d" % [kinds, world.state.gold])
	_check(world.quest_tracker.text == "" and not world.quest_tracker.visible, "tracker empties after turn-in")
	var next_ids := []
	for c in panel._quest_list.get_children():
		next_ids.append(c.text)
	_check(next_ids.any(func(t: String) -> bool: return t.contains("Bones in the Grass")), "next chain quest is offered: %s" % [next_ids])

	panel.accept_quest("main_bones_in_the_grass")
	await _wait(0.6)
	var key := InputEventKey.new()
	key.physical_keycode = KEY_L
	key.pressed = true
	world._unhandled_input(key)
	_check(world.quest_log.visible and world.quest_log.selected == "main_bones_in_the_grass", "L opens the quest log on the active quest")
	panel.close()
	world.quest_log.abandon("main_bones_in_the_grass")
	await _wait(0.6)
	_check(q.active.is_empty() and not q.completed.has("main_bones_in_the_grass"), "abandon removes the quest")

	await _req(net, "dev_loot", {"base": "skeleton_charm"})
	await _wait(0.6)
	world.pickup_nearest()
	await _wait(0.8)
	var got := false
	for it in world.state.bag:
		got = got or (it != null and str(it.base) == "skeleton_charm")
	_check(got, "quest item picked up through the normal loot path")

	world.queue_free()
	await process_frame
	net.close()
	await _wait(1.0)
	await _connect(net)
	await _req(net, "login", {"user": user, "pass": "secret123"})
	world = await _enter(net, char_id)
	_check(world.quests.completed.has("main_road_warning") and world.quests.active.is_empty(), "quest_log restores completed quests on re-entry")
	quit(1 if _fails > 0 else 0)
