extends SceneTree
## Unit test: friends/trade state models and the player menu. godot --headless --path client -s res://tests/social_test.gd

var _fails := 0
var _picked: Array = []


func _init() -> void:
	_run.call_deferred()


func _check(ok: bool, what: String) -> void:
	print(("PASS " if ok else "FAIL ") + what)
	if not ok:
		_fails += 1


func _pick2(a: int, b: String) -> void:
	_picked.append([a, b])


func _run() -> void:
	var f := FriendsState.new()
	var asked := []
	var made := []
	f.request_received.connect(func(n: String) -> void: asked.append(n))
	f.became_friend.connect(func(n: String) -> void: made.append(n))
	f.apply_list({"list": [
		{"char_id": 1, "name": "Zed", "class": "warrior", "level": 5, "online": false, "status": "accepted"},
		{"char_id": 2, "name": "Amy", "class": "ranger", "level": 7, "online": true, "status": "accepted"},
		{"char_id": 3, "name": "Out", "class": "cleric", "level": 2, "online": false, "status": "pending_out"},
	]})
	_check(f.sorted().map(func(x: Dictionary) -> String: return x.name) == ["Amy", "Zed", "Out"], "sort: online, offline, outgoing")
	f.apply_event({"k": "friend", "char_id": 1, "online": true})
	_check(f.friends[1].online and f.friends[1].name == "Zed", "online-only event merges into the entry")
	f.apply_event({"k": "friend", "char_id": 9, "online": true})
	_check(not f.friends.has(9), "partial event for an unknown friend ignored")
	f.apply_event({"k": "friend", "char_id": 4, "name": "Bob", "class": "warrior", "level": 3, "online": true, "status": "pending_in"})
	_check(asked == ["Bob"] and f.sorted()[0].name == "Bob" and f.pending_in_count() == 1, "incoming request announced and sorted first")
	f.apply_event({"k": "friend", "char_id": 4, "status": "accepted"})
	_check(made == ["Bob"] and f.friends[4].level == 3, "accept announced, fields kept")
	f.apply_event({"k": "friend", "char_id": 3, "status": "accepted"})
	_check(made == ["Bob", "Out"], "outgoing request accepted")
	f.apply_event({"k": "friend", "char_id": 2, "status": "removed"})
	_check(not f.friends.has(2) and f.find_by_name("zed").char_id == 1, "removed; lookup by name ignores case")

	var t := TradeState.new()
	var reasons := []
	t.ended.connect(func(r: String) -> void: reasons.append(r))
	t.on_request({"from_id": 8, "from": "Eve"})
	_check(t.request.from_id == 8 and not t.request_expired(), "incoming request stored")
	t.request["expires_ms"] = Time.get_ticks_msec() - 1
	_check(t.request_expired(), "request expires")
	t.apply_trade({"id": 1, "with_id": 8, "with": "Eve",
		"mine": {"items": [{"uid": 10, "qty": 3}], "gold": 5, "locked": false, "confirmed": false},
		"theirs": {"items": [], "gold": 0, "locked": false, "confirmed": false}})
	_check(t.active and t.request.is_empty() and t.mine_has(10.0), "trade push opens, clears the request, uid float-safe")
	_check(t.offer_with({"uid": 11}, 5) == {"items": [{"uid": 10, "qty": 3}, {"uid": 11}], "gold": 5}, "adding an item keeps the rest")
	_check(t.offer_with({"uid": 10}, 5).is_empty(), "duplicate item not re-added")
	_check(t.offer_without(10, 5) == {"items": [], "gold": 5}, "removing an item")
	_check(t.offer_gold(9) == {"items": [{"uid": 10, "qty": 3}], "gold": 9}, "gold change keeps items")
	_check(t.can_lock() and not t.can_confirm(), "lock available, confirm not yet")
	t.apply_trade({"id": 1, "with_id": 8, "with": "Eve",
		"mine": {"items": [], "gold": 0, "locked": true, "confirmed": false},
		"theirs": {"items": [], "gold": 0, "locked": true, "confirmed": false}})
	_check(not t.can_lock() and t.can_confirm(), "confirm needs both locked")
	t.apply_trade({"id": null, "reason": "distance"})
	_check(not t.active and reasons == ["distance"] and TradeState.REASONS.has("distance"), "trade end reports the reason")
	t.apply_trade({"id": null, "reason": "cancelled"})
	_check(reasons.size() == 1, "end without an active trade is silent")
	var bases := {"sword": {}, "charm": {"quest_item": true}}
	_check(TradeState.tradeable({"base": "sword", "bound": false}, bases) and not TradeState.tradeable({"base": "sword", "bound": true}, bases) \
		and not TradeState.tradeable({"base": "charm"}, bases), "bound and quest items are not tradeable")
	var many := TradeState.new()
	many.apply_trade({"id": 2, "mine": {"items": range(8).map(func(i: int) -> Dictionary: return {"uid": i, "qty": 1}), "gold": 0}, "theirs": {}})
	_check(many.offer_with({"uid": 99}, 0).is_empty(), "offer capped at 8 items")

	var m := PlayerMenu.new()
	root.add_child(m)
	m.add_entry("A", _pick2)
	m.add_entry("B", func(a: int) -> void: _picked.append([a]))
	m.add_entry("C", func() -> void: _picked.append([]))
	_check(m.entry_labels() == ["A", "B", "C"], "entries registered")
	m.open(7, "Neo", Vector2(10, 10), 3)
	_check(m.is_open(), "menu opens")
	m._pick(m._entries[0].callable)
	m._pick(m._entries[1].callable)
	m._pick(m._entries[2].callable)
	_check(_picked == [[7, "Neo"], [7], []] and not m.is_open(), "entries receive as many args as they declare")
	quit(1 if _fails > 0 else 0)
