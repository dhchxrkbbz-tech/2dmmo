extends SceneTree
## Headless integration test against a running server:
## godot --headless --path client -s res://tests/inventory_smoke.gd
## Drives the inventory panel through its drag-and-drop handlers and checks the UI follows server events.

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


func _key(code: Key) -> void:
	for down in [true, false]:
		var e := InputEventKey.new()
		e.physical_keycode = code
		e.pressed = down
		Input.parse_input_event(e)


func _click(pos: Vector2) -> void:
	var e := InputEventMouseButton.new()
	e.button_index = MOUSE_BUTTON_LEFT
	e.pressed = true
	e.position = pos
	e.global_position = pos
	root.push_input(e)
	var up := e.duplicate() as InputEventMouseButton
	up.pressed = false
	root.push_input(up)


func _drag(panel: InventoryPanel, from: ItemSlot, to: ItemSlot) -> void:
	var data: Variant = from._get_drag_data(Vector2.ZERO)
	_check(data != null and to._can_drop_data(Vector2.ZERO, data), "drag %s -> %s accepted" % [from.ref, to.ref])
	to._drop_data(Vector2.ZERO, data)
	await _wait(0.4)


func _run() -> void:
	root.size = Vector2i(1280, 720)
	var net: Node = root.get_node("Net")
	net.connect_to_server()
	while not net.is_ready():
		await process_frame
	await _req(net, "register", {"user": "iv%d" % (randi() % 100000000), "pass": "secret123"})
	var r: Array = await _req(net, "char_create", {"name": "Iv%d" % (randi() % 1000000), "class": "warrior"})
	var inv_msgs := []
	net.on("inventory", func(d: Dictionary) -> void: inv_msgs.append(d))
	r = await _req(net, "enter_world", {"char_id": int(r[1].char.id)})
	await process_frame
	var world := preload("res://world/world.tscn").instantiate() as World
	world.setup(r[1])
	world.net = net
	root.add_child(world)
	await _wait(1.0)
	var st: PlayerState = world.state
	if not inv_msgs.is_empty():
		st.apply_inventory(inv_msgs[0])
	var panel: InventoryPanel = world.inventory_panel
	_check(not panel.visible, "inventory hidden initially")
	_key(KEY_I)
	await process_frame
	await process_frame
	_check(panel.visible, "I opens the inventory")
	_check(panel.equip_slot("weapon").item.get("base", "") == "sword_t1" and panel.equip_slot("offhand").item.get("base", "") == "shield_t1", "starter items shown equipped")
	_check(panel.equip_slot("weapon").tooltip_bb.contains(str(GameData.items().bases.sword_t1.name)), "tooltip text built")

	await process_frame
	_check(panel.get_global_rect().position.x > 400 and root.size.x == 1280, "panel laid out on a 1280 wide viewport: %s" % panel.get_global_rect())
	world.target.reset()
	world.pick_override = 424242
	_click(panel.global_position + panel.size / 2.0)
	_check(not world.target.locked_on(), "click on the panel does not select a target")
	_click(Vector2(20, 20))
	_check(world.target.id == 424242, "click outside the panel selects the entity under the crosshair")
	world.pick_override = World.NO_PICK
	world.target.reset()

	await _drag(panel, panel.equip_slot("weapon"), panel.bag_slot(3))
	var sword_uid := -1
	for it in st.bag:
		if it != null:
			sword_uid = int(it.uid)
	_check(not st.equip.has("weapon") and sword_uid != -1, "unequip: weapon left equipment, now in bag")
	_check(panel.equip_slot("weapon").item.is_empty() and not panel.bag_slot(0).item.is_empty(), "UI follows server (bag slot 0 filled)")

	await _drag(panel, panel.bag_slot(0), panel.bag_slot(7))
	_check(st.bag[0] == null and st.bag[7] != null and int(st.bag[7].uid) == sword_uid, "move_item: sword at slot 7")
	_check(int(panel.bag_slot(7).item.get("uid", -2)) == sword_uid, "UI shows sword at slot 7")

	await _drag(panel, panel.bag_slot(7), panel.equip_slot("weapon"))
	_check(int(st.equip.get("weapon", {}).get("uid", -2)) == sword_uid and st.bag[7] == null, "equip: sword back in weapon slot")

	var shield_uid := str(int(st.equip.offhand.uid))
	panel.activate({"kind": "equip", "slot": "offhand"})
	await _wait(0.4)
	_check(not st.equip.has("offhand") and not st.find_item(shield_uid).is_empty(), "double-click unequip: shield in bag")
	var idx := -1
	for i in st.bag.size():
		if st.bag[i] != null and str(int(st.bag[i].uid)) == shield_uid:
			idx = i
	await _drag(panel, panel.bag_slot(idx), panel.trash_slot())
	_check(panel._confirm_row.visible and not st.find_item(shield_uid).is_empty(), "destroy asks for confirmation, nothing changed yet")
	panel.cancel_destroy()
	_check(not st.find_item(shield_uid).is_empty(), "cancel keeps the item")
	await _drag(panel, panel.bag_slot(idx), panel.trash_slot())
	panel.confirm_destroy()
	await _wait(0.4)
	_check(st.find_item(shield_uid).is_empty() and panel.bag_slot(idx).item.is_empty(), "drop_item: shield destroyed")

	panel._send({"t": "move_item", "d": {"uid": "nope", "to": 1}})
	await _wait(0.4)
	_check(panel._msg.text.begins_with(ErrorText.readable("INVALID_INPUT").left(20)), "server error shown: '%s'" % panel._msg.text)
	_check(panel._gold.text == "Gold: %d" % st.gold, "gold label '%s'" % panel._gold.text)
	world.char_panel._pending["str"] = 5
	world.char_panel._on_apply()
	await _wait(0.4)
	_check(world.char_panel._msg.text.begins_with(ErrorText.readable("INVALID_INPUT").left(20)), "character panel still shows the respec error after the send() switch")
	net.close()
	quit(1 if _fails > 0 else 0)
