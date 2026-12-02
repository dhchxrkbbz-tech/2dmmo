extends SceneTree
## Unit tests: godot --headless --path client -s res://tests/npc_test.gd

var _fails := 0
var _sent := []


class FakeNet:
	extends Node
	var log := []

	func request_errors(t: String, d: Dictionary, _cb: Callable, _ttl: int = 0) -> void:
		log.append([t, d])


func _check(ok: bool, what: String) -> void:
	print(("PASS " if ok else "FAIL ") + what)
	if not ok:
		_fails += 1


func _init() -> void:
	var p := NpcDialog.parse({"id": 12.0, "name": "Brenna", "roles": ["vendor"], "dialog": "Hi",
		"stock": [{"base": "sword_t1", "rarity": "common", "price": 40.0}]})
	_check(p.id == 12 and p.name == "Brenna" and p.stock[0].price == 40 and p.stock[0].base == "sword_t1", "dialog parse")
	_check(NpcDialog.parse({"id": 1, "name": "X", "roles": ["trainer"], "dialog": ""}).stock.is_empty(), "no stock without vendor")
	_check(NpcDialog.services(["vendor"]) == ["buy", "sell"], "vendor services")
	_check(NpcDialog.services(["enhancer", "crafter"]) == ["enhance", "salvage"], "blacksmith services")
	_check(NpcDialog.services(["trainer"]) == ["respec"], "trainer services")
	_check(NpcDialog.services(["quest_giver"]).is_empty(), "quest giver offers no item service")
	var it := {"uid": 5, "base": "sword_t1", "rarity": "common", "bound": false}
	_check(NpcDialog.accepts("sell", it, "bag") and not NpcDialog.accepts("sell", it, "equip") and not NpcDialog.accepts("sell", {"bound": true, "uid": 1}, "bag"), "sell rules")
	_check(NpcDialog.accepts("salvage", it, "bag") and not NpcDialog.accepts("salvage", it, "equip"), "salvage rules")
	_check(NpcDialog.accepts("enhance", it, "equip") and not NpcDialog.accepts("enhance", {}, "bag"), "enhance rules")
	_check(NpcDialog.stock_item(p.stock[0]).base == "sword_t1" and NpcDialog.radius_of("scout_tavian") == 3.5 and NpcDialog.radius_of("merchant_brenna") == 3.0, "stock item and radius")
	_check(NpcDialog.display_name("trainer_selene") == "Selene the Mage", "npc display name")
	_check(NpcDialog.hover_id({4: Vector2(1, 1), 5: Vector2(9, 9)}, Vector2(1.5, 1)) == 4 and NpcDialog.hover_id({4: Vector2(1, 1)}, Vector2(5, 5)) == -1, "hover pick")

	var net := FakeNet.new()
	root.add_child(net)
	var state := PlayerState.new()
	var panel := NpcWindow.new()
	root.add_child(panel)
	var quests := QuestState.new()
	panel.setup(state, net, quests)
	panel.open(NpcDialog.parse({"id": 7, "name": "Doran", "roles": ["enhancer", "crafter"], "dialog": "x"}))
	_check(panel.is_open() and panel.has_item_services() and panel.tab == "item" and not panel._tab_buttons.has("buy") and not panel._tab_buttons.has("respec"), "blacksmith window layout")
	_check(panel._service_buttons.enhance.visible and panel._service_buttons.salvage.visible and not panel._service_buttons.sell.visible, "blacksmith buttons")
	var bag := []
	bag.resize(30)
	bag.fill(null)
	bag[0] = {"uid": 5.0, "base": "sword_t1", "rarity": "common", "ilvl": 1, "affixes": [], "enhance": 0, "bound": false}
	state.apply_inventory({"gold": 10, "bag": bag, "equip": {}})
	panel.set_item(bag[0], "bag")
	panel.use_item_service("enhance")
	panel.use_item_service("sell")
	_check(net.log == [["enhance", {"uid": 5}]], "enhance request only (sell not offered for this item/NPC): %s" % [net.log])
	state.apply_event({"k": "enhance", "uid": 5.0, "ok": true, "level": 1})
	_check(panel.result_text() == "Enhanced to +1!", "enhance success text '%s'" % panel.result_text())
	state.apply_event({"k": "enhance", "uid": 5.0, "ok": false, "level": 1})
	_check(panel.result_text() == "The enhancement failed.", "enhance fail text")
	state.apply_event({"k": "inv", "bag": {"0": null}, "equip": {}})
	_check(panel.item.is_empty(), "item cleared when it leaves the inventory")
	panel.open(NpcDialog.parse({"id": 3, "name": "Brenna", "roles": ["vendor"], "dialog": "x",
		"stock": [{"base": "sword_t1", "rarity": "common", "price": 40}, {"base": "enhance_shard", "rarity": "common", "price": 10}]}))
	_check(panel.tab == "buy" and panel._tab_buttons.has("item") and panel._tab_buttons.item.text == "Sell" and panel._service_buttons.sell.visible and not panel._service_buttons.enhance.visible, "vendor layout")
	_check(panel._stock_rows.get_child_count() == 2 and panel._qty_spins.has(1) and not panel._qty_spins.has(0), "qty spinner only for materials")
	net.log.clear()
	panel.buy(0)
	panel.buy(1, 5)
	panel.open(NpcDialog.parse({"id": 9, "name": "Selene", "roles": ["trainer"], "dialog": "x"}))
	panel.respec()
	_check(net.log == [["buy", {"npc": 3, "index": 0}], ["buy", {"npc": 3, "index": 1, "qty": 5}], ["respec", {}]], "buy/respec requests: %s" % [net.log])
	_check(panel.tab == "respec" and not panel.has_item_services(), "trainer window layout")
	var parsed := NpcDialog.parse({"id": 4, "name": "Maren", "roles": ["quest_giver"], "dialog": "x",
		"quests": {"available": ["main_bones_in_the_grass"], "turn_in": [], "active": ["daily_skeleton_patrol"]}})
	_check(NpcDialog.tabs(parsed, false) == ["quests"] and parsed.quests.active == ["daily_skeleton_patrol"], "quest-only NPC gets a quests tab")
	var smith := NpcDialog.parse({"id": 1, "name": "D", "roles": ["crafter"], "dialog": "", "recipes": ["r"]})
	_check(NpcDialog.tabs(smith, true).has("craft") and not NpcDialog.tabs(smith, false).has("craft"), "craft tab only with a hook")
	panel.open(parsed)
	_check(panel.tab == "quests" and panel._quest_list.get_child_count() == 2, "quest list lists available and active")
	net.log.clear()
	panel.accept_quest("main_bones_in_the_grass")
	panel.turn_in_quest("main_bone_charms", 1)
	_check(net.log == [["quest_accept", {"quest": "main_bones_in_the_grass"}], ["quest_turn_in", {"quest": "main_bone_charms", "choice": 1}]], "quest requests: %s" % [net.log])
	panel.show_quest("main_bone_charms", "turn_in")
	var act := panel._quest_detail.find_child("Act", true, false) as Button
	_check(act != null and act.disabled and act.text == "Complete", "choice reward must be picked before completing")
	panel._reward_pick.select(2)
	panel._reward_pick.item_selected.emit(2)
	_check(not act.disabled, "choice picked enables Complete")
	panel.close()
	_check(not panel.is_open(), "close")
	_check(ErrorText.readable("NOT_NEAR_NPC") != "" and not ErrorText.readable("NOT_NEAR_NPC").begins_with("Unexpected"), "NOT_NEAR_NPC text")
	quit(1 if _fails > 0 else 0)
