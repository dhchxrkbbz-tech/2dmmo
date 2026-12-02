extends SceneTree
## Headless integration test against a running server:
## godot --headless --path client -s res://tests/equipment_smoke.gd
## Client A (raw net) unequips and re-equips gear; client B (World scene) must see A's attachments change.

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


func _connect(net: Node) -> void:
	net.connect_to_server()
	while not net.is_ready():
		await process_frame


func _other(world: World) -> EntityView:
	for id in world.views:
		if id != world.my_id and world.views[id].proto == "warrior":
			return world.views[id]
	return null


func _run() -> void:
	root.size = Vector2i(1280, 720)
	var b: Node = root.get_node("Net")
	await _connect(b)
	await _req(b, "register", {"user": "eqb%d" % (randi() % 100000000), "pass": "secret123"})
	var r: Array = await _req(b, "char_create", {"name": "Eb%d" % (randi() % 1000000), "class": "ranger"})
	r = await _req(b, "enter_world", {"char_id": int(r[1].char.id)})
	var world := preload("res://world/world.tscn").instantiate() as World
	world.setup(r[1])
	world.net = b
	root.add_child(world)
	await _wait(1.0)
	var own: EntityView = world.views[world.my_id]
	_check(own.gear_nodes().has("weapon") and own.gear_nodes().has("offhand"), "own starter kit shown %s" % [own.gear_nodes().keys()])

	var a: Node = NetClient.new()
	root.add_child(a)
	await _connect(a)
	await _req(a, "register", {"user": "eqa%d" % (randi() % 100000000), "pass": "secret123"})
	r = await _req(a, "char_create", {"name": "Ea%d" % (randi() % 1000000), "class": "warrior"})
	var inv := []
	a.on("inventory", func(d: Dictionary) -> void: inv.append(d))
	r = await _req(a, "enter_world", {"char_id": int(r[1].char.id)})
	await _wait(1.0)
	var view := _other(world)
	_check(view != null, "B sees A")
	if view == null:
		quit(1)
		return
	var g := view.gear_nodes()
	_check(g.has("weapon") and g.weapon.bone_name == "Socket_WeaponR" and g.has("offhand") and g.offhand.bone_name == "Socket_ShieldL", "A sword and shield visible to B")
	var shield_uid := int(inv[0].equip.offhand.uid) if not inv.is_empty() else 0
	var u: Array = await _req(a, "unequip", {"slot": "offhand"})
	await _wait(0.5)
	g = view.gear_nodes()
	_check(not g.has("offhand") and g.has("weapon"), "shield removed on B after unequip (%s)" % [u[0]])
	var e: Array = await _req(a, "equip", {"uid": shield_uid})
	await _wait(0.5)
	g = view.gear_nodes()
	_check(g.has("offhand"), "shield back on B after equip (%s)" % [e])
	print("RESULT ", "OK" if _fails == 0 else "FAILED")
	quit(_fails)
