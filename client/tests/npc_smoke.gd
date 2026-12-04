extends SceneTree
## Headless integration test against a running server with HAELION_DEV_CHEATS=1 (gold seeded via dev_set_level; formerly a DB trigger:
## CREATE TRIGGER g AFTER INSERT ON characters BEGIN UPDATE characters SET gold=5000 WHERE id=NEW.id; END):
## godot --headless --path client -s res://tests/npc_smoke.gd
## A walker connection moves the character next to an NPC and logs out; the same character then
## enters through the World scene and uses the NPC through click/T and the NPC panel.

const NetClient := preload("res://net/net_client.gd")

var _fails := 0
var _user := ""
var _char_id := 0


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


func _walk_to(walker: Node, enter: Dictionary, target: Vector2) -> void:
	var shadow := Predictor.new(MoveStep.build(RegionData.load_region(str(enter.region))), RegionData.player_speed(), float(enter.self.pos[0]), float(enter.self.pos[1]))
	for i in 1200:
		var d := target - shadow.pos
		if d.length() < 0.3:
			break
		d = d.normalized()
		var inp := shadow.input(d.x, d.y)
		walker.send("input", {"seq": inp.seq, "move": [inp.mx, inp.mz], "yaw": 0.0, "act": null, "target": null})
		await create_timer(0.05).timeout


## Walks the character next to `proto`, then enters the World scene there.
func _visit(proto: String, side: float) -> World:
	var walker: Node = NetClient.new()
	root.add_child(walker)
	await _connect(walker)
	await _req(walker, "login", {"user": _user, "pass": "secret123"})
	var r: Array = await _req(walker, "enter_world", {"char_id": _char_id})
	var p: Array = GameData.npcs()[proto].pos
	await _walk_to(walker, r[1], Vector2(float(p[0]) + side, float(p[1])))
	await _wait(0.3)
	walker.close()
	walker.queue_free()
	await _wait(1.0)
	var net: Node = root.get_node("Net")
	await _connect(net)
	await _req(net, "login", {"user": _user, "pass": "secret123"})
	var inv_msgs := []
	net.on("inventory", func(d: Dictionary) -> void: inv_msgs.append(d))
	r = await _req(net, "enter_world", {"char_id": _char_id})
	var world := preload("res://world/world.tscn").instantiate() as World
	world.setup(r[1])
	world.net = net
	root.add_child(world)
	await _wait(1.0)
	if not inv_msgs.is_empty():
		world.state.apply_inventory(inv_msgs[0])
	return world


func _leave(world: World) -> void:
	world.queue_free()
	await process_frame
	root.get_node("Net").close()
	await _wait(1.0)


func _npc_id(world: World, proto: String) -> int:
	for id in world._npc_pos:
		if world.views[id].proto == proto:
			return id
	return -1


func _first_bag_index(st: PlayerState, base: String, except_uid: Variant = null) -> int:
	for i in st.bag.size():
		if st.bag[i] != null and str(st.bag[i].base) == base and (except_uid == null or st.bag[i].uid != except_uid):
			return i
	return -1


func _error_code(net: Node, t: String, d: Dictionary) -> String:
	var box := []
	net.request_errors(t, d, func(e: Dictionary) -> void: box.append(str(e.code)))
	var deadline := Time.get_ticks_msec() + 3000
	while box.is_empty() and Time.get_ticks_msec() < deadline:
		await process_frame
	return box[0] if not box.is_empty() else "none"


func _run() -> void:
	_user = "ns%d" % (randi() % 100000000)
	var net: Node = root.get_node("Net")
	await _connect(net)
	await _req(net, "register", {"user": _user, "pass": "secret123"})
	var r: Array = await _req(net, "char_create", {"name": "Ns%d" % (randi() % 1000000), "class": "warrior"})
	_char_id = int(r[1].char.id)
	net.close()
	await _wait(1.0)

	var world := await _visit("merchant_brenna", -1.5)
	var st: PlayerState = world.state
	var panel: NpcWindow = world.npc_panel
	root.get_node("Net").send("dev_set_level", {"level": 1, "gold": 5000})
	await _wait(1.0)
	_check(world._npc_pos.size() == 4 and _npc_id(world, "blacksmith_doran") >= 0, "4 city NPC entities rendered")
	var merchant := _npc_id(world, "merchant_brenna")
	var mv: EntityView = world.views[merchant]
	_check(mv.get_child_count() >= 2 and mv.proto == "merchant_brenna", "merchant view has model and name label")
	_check(st.gold == 5000, "seeded gold %d" % st.gold)
	world.set_aim(world._npc_pos[merchant])
	_check(world.hovered_npc() == merchant, "mouse hover picks the merchant")
	_check(world.click_npc(), "LMB on the NPC is consumed (no attack)")
	await _wait(0.5)
	_check(panel.is_open() and panel.services() == ["buy", "sell"] and panel._stock_rows.get_child_count() == 13, "merchant dialog opens with stock")
	panel.close()
	world.talk_nearest()
	await _wait(0.5)
	_check(panel.is_open() and panel.npc_id == merchant, "T talks to the nearest NPC")
	var gold0 := st.gold
	panel.buy(0)
	panel.buy(0)
	panel.buy(1)
	panel.buy(11, 10)
	await _wait(0.6)
	_check(_first_bag_index(st, "sword_t1") >= 0 and _first_bag_index(st, "bow_t1") >= 0 and _first_bag_index(st, "enhance_shard") >= 0, "bought items arrived in the bag")
	_check(st.gold == gold0 - 40 - 40 - 40 - 100, "gold after buying: %d" % st.gold)
	var bow_idx := _first_bag_index(st, "bow_t1")
	var bow: Dictionary = st.bag[bow_idx]
	var before_sale := st.gold
	world.inventory_panel.activate({"kind": "bag", "idx": bow_idx})
	_check(panel.item.get("uid") == bow.uid and panel.item_where == "bag", "double click moves the bag item into the NPC slot")
	panel.use_item_service("sell")
	await _wait(0.5)
	_check(st.find_item(bow.uid).is_empty() and st.gold > before_sale and panel.item.is_empty(), "sold the bow (+%d gold)" % (st.gold - before_sale))
	var sword_uid: Variant = st.bag[_first_bag_index(st, "sword_t1")].uid
	_check(await _error_code(net, "enhance", {"uid": int(sword_uid)}) == "NOT_NEAR_NPC", "enhance at the merchant -> NOT_NEAR_NPC")
	_check(await _error_code(net, "respec", {}) == "NOT_NEAR_NPC", "respec at the merchant -> NOT_NEAR_NPC")
	panel.buy(99)
	await _wait(0.5)
	_check(panel._msg.text != "", "bad buy index shows an error message: '%s'" % panel._msg.text)
	await _leave(world)

	world = await _visit("blacksmith_doran", 1.5)
	st = world.state
	panel = world.npc_panel
	var smith := _npc_id(world, "blacksmith_doran")
	world.set_aim(world._npc_pos[smith])
	world.click_npc()
	await _wait(0.5)
	_check(panel.is_open() and panel.services() == ["enhance", "salvage"], "blacksmith offers enhance and salvage")
	var sword_idx := _first_bag_index(st, "sword_t1")
	sword_uid = st.bag[sword_idx].uid
	panel.set_item(st.bag[sword_idx], "bag")
	var enh: Array = []
	st.enhance_done.connect(func(u: String, ok: bool, lv: int) -> void: enh.append([u, ok, lv]))
	panel.use_item_service("enhance")
	await _wait(0.5)
	_check(enh.size() == 1 and enh[0][1] == true and enh[0][2] == 1, "enhance +1 event ok: %s" % [enh])
	_check(panel.result_text() == "Enhanced to +1!" and int(st.find_item(sword_uid).enhance) == 1, "panel shows enhance result '%s'" % panel.result_text())
	var spare_idx := _first_bag_index(st, "sword_t1", sword_uid)
	_check(spare_idx >= 0, "second sword present")
	var spare: Dictionary = st.bag[spare_idx]
	panel.set_item(spare, "bag")
	panel.use_item_service("salvage")
	await _wait(0.5)
	_check(st.find_item(spare.uid).is_empty() and panel.item.is_empty(), "salvage consumed the spare sword")
	var sell_code := await _error_code(world.net, "sell", {"uid": int(sword_uid)})
	_check(sell_code == "NOT_NEAR_NPC", "sell at the blacksmith -> NOT_NEAR_NPC (%s)" % sell_code)
	await _leave(world)

	world = await _visit("trainer_selene", 1.5)
	panel = world.npc_panel
	var trainer := _npc_id(world, "trainer_selene")
	world.set_aim(world._npc_pos[trainer])
	world.click_npc()
	await _wait(0.5)
	_check(panel.is_open() and panel.services() == ["respec"], "trainer offers respec")
	var stats_evs: Array = []
	world.net.on("ev", func(d: Dictionary) -> void:
		for ev in d.list:
			if ev.k == "stats":
				stats_evs.append(ev))
	panel.respec()
	await _wait(0.6)
	_check(not stats_evs.is_empty() and panel._msg.text == "", "respec at the trainer succeeded (stats event, no error)")
	await _leave(world)
	quit(1 if _fails > 0 else 0)
