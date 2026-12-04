extends SceneTree
## Headless integration test against a running server started with HAELION_DEV_CHEATS=1:
## godot --headless --path client -s res://tests/craft_smoke.gd   (HAELION_URL selects the server)
## Seeds 10 bone dust + gold with dev_loot, opens the blacksmith's Craft tab and crafts Arcane Dust through the panel.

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


func _run() -> void:
	var net: Node = NetClient.new()
	root.add_child(net)
	net.connect_to_server()
	await _until(func() -> bool: return net.is_ready())
	await _req(net, "register", {"user": "cr%d" % (randi() % 100000000), "pass": "secret123"})
	var r: Array = await _req(net, "char_create", {"name": "Cr%d" % (randi() % 1000000), "class": "warrior"})
	r = await _req(net, "enter_world", {"char_id": int(r[1].char.id)})
	var world := preload("res://world/world.tscn").instantiate() as World
	world.setup(r[1])
	world.net = net
	root.add_child(world)
	await create_timer(0.5).timeout
	await _req(net, "dev_goto", {"region": "haelion_city", "x": -6.0, "z": 6.0})
	await create_timer(1.0).timeout
	var state: PlayerState = world.state
	net.send("dev_loot", {"base": "bone_dust", "qty": 10})
	net.send("dev_loot", {"gold": 50})
	await _until(func() -> bool: return world.loots.size() >= 2)
	for id in world.loots.keys():
		world.pickup(id)
	_check(await _until(func() -> bool: return Crafting.count_of(state.bag, "bone_dust") == 10 and state.gold >= 5), "10 bone dust and gold in the bag (gold %d)" % state.gold)
	var gold0 := state.gold
	world.talk_nearest()
	_check(await _until(func() -> bool: return world.npc_panel.is_open()), "blacksmith dialog open")
	world.npc_panel.select_tab("craft")
	var panel: CraftPanel = world.craft_panel
	_check(panel.can_craft("bone_to_dust") and not panel.can_craft("pelt_jerkin"), "Craft enabled only for affordable recipe")
	panel.craft("bone_to_dust")
	_check(await _until(func() -> bool: return Crafting.count_of(state.bag, "arcane_dust") == 1), "arcane dust crafted")
	_check(Crafting.count_of(state.bag, "bone_dust") == 0 and state.gold == gold0 - 5, "materials and 5 gold consumed (gold %d -> %d)" % [gold0, state.gold])
	_check(panel.result_text().begins_with("Crafted"), "result feedback: '%s'" % panel.result_text())
	panel.craft("bone_to_dust")
	await create_timer(0.5).timeout
	_check(world.npc_panel._msg.text == ErrorText.readable("NOT_ENOUGH_MATERIALS"), "readable error: '%s'" % world.npc_panel._msg.text)
	net.close()
	quit(1 if _fails > 0 else 0)
