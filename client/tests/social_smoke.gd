extends SceneTree
## Live test (needs HAELION_DEV_CHEATS=1): godot --headless --path client -s res://tests/social_smoke.gd
## Client A drives the friends panel and trade window; client B is a bare connection answering on the wire.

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


func _join(net: Node, cname: String) -> Dictionary:
	net.connect_to_server()
	await _until(func() -> bool: return net.is_ready())
	await _req(net, "register", {"user": "so%d" % (randi() % 100000000), "pass": "secret123"})
	var r: Array = await _req(net, "char_create", {"name": cname, "class": "warrior"})
	var e: Array = await _req(net, "enter_world", {"char_id": int(r[1].char.id)})
	return {"enter": e[1], "char_id": int(r[1].char.id)}


func _run() -> void:
	root.size = Vector2i(1280, 720)
	var a: Node = root.get_node("Net")
	var b: Node = load("res://net/net_client.gd").new()
	root.add_child(b)
	var a_name := "Sa%d" % (randi() % 1000000)
	var b_name := "Sb%d" % (randi() % 1000000)
	var ja: Dictionary = await _join(a, a_name)
	var world := preload("res://world/world.tscn").instantiate() as World
	world.setup(ja.enter)
	world.net = a
	root.add_child(world)
	var jb: Dictionary = await _join(b, b_name)
	var b_inbox := []
	b.on("ev", func(d: Dictionary) -> void: b_inbox.append_array(d.list))
	var b_trade := []
	b.on("trade", func(d: Dictionary) -> void: b_trade.append(d))
	var b_req := []
	b.on("trade_request", func(d: Dictionary) -> void: b_req.append(d))
	await _until(func() -> bool: return world.views.has(world.my_id))
	var state: PlayerState = world.state

	var fp: FriendsPanel = world.friends_panel
	fp.add_by_name(b_name)
	_check(await _until(func() -> bool: return fp.friends.friends.size() == 1 and fp.friends.sorted()[0].status == "pending_out"), "A shows outgoing request")
	_check(await _until(func() -> bool: return b_inbox.any(func(e: Dictionary) -> bool: return e.get("k") == "friend" and e.get("status") == "pending_in")), "B got pending_in")
	b.send("friend_accept", {"char_id": ja.char_id})
	_check(await _until(func() -> bool: return fp.friends.sorted()[0].status == "accepted"), "A sees the accepted friendship")
	_check(fp.friends.sorted()[0].online, "friend shown online")
	fp.add_by_name("NoSuchChar%d" % (randi() % 100000))
	await create_timer(0.5).timeout
	_check(fp._msg.text.contains("No character"), "PLAYER_NOT_FOUND text: '%s'" % fp._msg.text)

	a.send("dev_loot", {"base": "bone_dust", "qty": 5})
	a.send("dev_loot", {"gold": 50})
	_check(await _until(func() -> bool: return world.loots.size() >= 2), "loot dropped")
	for id in world.loots.keys():
		world.pickup(id)
	_check(await _until(func() -> bool: return Crafting.count_of(state.bag, "bone_dust") == 5 and state.gold >= 50), "A has 5 bone dust and gold")

	var tw: TradeWindow = world.trade_window
	fp.trade_hook.call(jb.char_id)
	_check(await _until(func() -> bool: return b_req.size() == 1), "B received trade_request")
	b.send("trade_accept", {"from_id": ja.char_id})
	_check(await _until(func() -> bool: return tw.visible and tw.trade.active), "trade window opens on both sides' accept")
	var idx := -1
	for i in PlayerState.BAG_SIZE:
		if state.bag[i] != null and state.bag[i].base == "bone_dust":
			idx = i
	var slot := tw.bag_slot(idx)
	var data: Variant = slot._get_drag_data(Vector2.ZERO)
	_check(data != null and tw.mine_slot(0)._can_drop_data(Vector2.ZERO, data), "bag item can be dragged into the offer")
	tw.mine_slot(0)._drop_data(Vector2.ZERO, data)
	_check(await _until(func() -> bool: return not tw.mine_slot(0).item.is_empty()), "offered item appears in my column")
	_check(await _until(func() -> bool: return not b_trade.is_empty() and b_trade[-1].theirs.items.size() == 1), "B sees the offer")
	tw._gold.value = 20
	_check(await _until(func() -> bool: return int(tw.trade.mine.gold) == 20, 3.0), "gold offer committed (debounced)")
	tw._lock.pressed.emit()
	_check(await _until(func() -> bool: return bool(tw.trade.mine.locked)), "locked")
	b.send("trade_lock", {})
	_check(await _until(func() -> bool: return tw.trade.can_confirm() and not tw._confirm.disabled), "confirm enabled after both lock")
	tw._confirm.pressed.emit()
	b.send("trade_confirm", {})
	_check(await _until(func() -> bool: return not tw.visible and Crafting.count_of(state.bag, "bone_dust") == 0), "trade completes, window closes, item gone")
	_check(state.gold <= 50 - 20 + 5, "gold left the bag (gold %d)" % state.gold)

	var bid := int(jb.enter.you)
	_check(await _until(func() -> bool: return world._players.has(bid)), "B tracked as another player")
	var bp: Vector3 = world.views[bid].position
	world.set_aim(Vector2(bp.x + 0.3, bp.z))
	_check(world.hovered_player() == bid and world.click_player(Vector2(100, 100)) and world.player_menu.is_open(), "RMB hover on a player opens the menu")
	_check(world.player_menu.entry_labels() .slice(0, 3) == ["Trade", "Add friend", "Whisper"], "menu entries registered")
	_check(world._names.get(bid, "") == b_name and world.player_menu._name == b_name and world.player_menu._char_id == jb.char_id, "menu knows the hovered player's name and (friend) char id")
	_check(world.entity_named(b_name.to_upper()) == bid, "entity lookup by name ignores case")
	world.player_menu.close()
	world.set_aim(Vector2(bp.x + 30.0, bp.z))
	_check(world.hovered_player() == -1, "no hover away from players")
	b.send("trade_request", {"char_id": ja.char_id})
	_check(await _until(func() -> bool: return world.trade_prompt.visible), "incoming request shows the prompt")
	world.trade_prompt.decline()
	_check(await _until(func() -> bool: return not world.trade_prompt.visible), "decline hides the prompt")
	fp.trade_hook.call(jb.char_id)
	b.send("trade_accept", {"from_id": ja.char_id})
	await _until(func() -> bool: return tw.visible)
	tw.cancel()
	_check(await _until(func() -> bool: return not tw.visible), "cancel closes the window")
	quit(1 if _fails > 0 else 0)
