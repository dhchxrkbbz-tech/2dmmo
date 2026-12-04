extends SceneTree
## Live test: HAELION_URL=ws://127.0.0.1:17801 godot --headless --path client -s res://tests/arena_smoke.gd (dev cheats on)
## Client A drives the arena UI in a World; client B is a bare connection. Covers 1v1 queue -> found ->
## decline -> queue again -> accept -> countdown -> fight -> B disconnects -> result with rating change,
## friend/foe marking in the arena, and the PvP zone banner.

var _fails := 0


func _init() -> void:
	_run.call_deferred()


func _check(ok: bool, what: String) -> void:
	print(("PASS " if ok else "FAIL ") + what)
	if not ok:
		_fails += 1


func _until(cond: Callable, sec: float = 5.0) -> bool:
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
	await _req(net, "register", {"user": "ar%d" % (randi() % 100000000), "pass": "secret123"})
	var r: Array = await _req(net, "char_create", {"name": cname, "class": "warrior"})
	var e: Array = await _req(net, "enter_world", {"char_id": int(r[1].char.id)})
	return {"enter": e[1], "char_id": int(r[1].char.id)}


func _run() -> void:
	root.size = Vector2i(1280, 720)
	var a: Node = root.get_node("Net")
	var b: Node = load("res://net/net_client.gd").new()
	root.add_child(b)
	var tag := randi() % 1000000
	var ja: Dictionary = await _join(a, "Aa%d" % tag)
	var world := preload("res://world/world.tscn").instantiate() as World
	world.setup(ja.enter)
	world.net = a
	root.add_child(world)
	var jb: Dictionary = await _join(b, "Ab%d" % tag)
	var bs := ArenaState.new()
	bs.attach(b)
	var b_accept := [false]
	var b_cancels := []
	bs.cancelled.connect(func(r: String) -> void: b_cancels.append(r))
	bs.changed.connect(func() -> void:
		if b_accept[0] and not bs.found.is_empty():
			b.send("arena_accept", {"match": bs.found.match}))
	await _until(func() -> bool: return world.views.has(world.my_id))
	var ar: ArenaState = world.arena
	var panel: ArenaPanel = world.arena_panel
	var ov: ArenaOverlay = world.arena_overlay
	_check(ar.rating("1v1") == 1500 and ar.rating("3v3") == 1500, "ratings from the enter reply")

	panel.queue("1v1")
	_check(await _until(func() -> bool: return ar.queued_mode == "1v1"), "A queued (state from arena_queue)")
	_check(panel.status_text().contains("Queued for 1v1"), "panel shows the queue: '%s'" % panel.status_text())
	b.send("arena_queue", {"mode": "1v1"})
	_check(await _until(func() -> bool: return ov.found_shown() and not bs.found.is_empty()), "match found popup on A, proposal on B")
	ov.decline()
	_check(await _until(func() -> bool: return not ov.found_shown() and not ar.is_queued() and world.hud.message_text().contains("declined")), "A declines: popup gone, A out of the queue, toast")
	_check(await _until(func() -> bool: return b_cancels == ["declined"] and bs.queued_mode == "1v1"), "B told, back in the queue")
	b.send("arena_leave_queue", {})
	_check(await _until(func() -> bool: return not bs.is_queued()), "B leaves the queue")

	b_accept[0] = true
	panel.queue("1v1")
	b.send("arena_queue", {"mode": "1v1"})
	_check(await _until(func() -> bool: return ov.found_shown()), "second match found")
	ov.accept()
	_check(await _until(func() -> bool: return ar.in_match and ar.phase == "countdown", 8.0), "accepted: both in the arena, countdown phase")
	_check(ar.team >= 0 and ar.mode == "1v1", "team %d known" % ar.team)
	_check(ov.countdown_text() != "" and ov.team_text().begins_with("Arena 1v1 - Team"), "countdown '%s' and team indicator '%s'" % [ov.countdown_text(), ov.team_text()])
	_check(await _until(func() -> bool: return world._players.size() == 1 and world._names.size() >= 1), "the opponent is visible")
	var bid: int = world._players.keys()[0]
	_check(world.relation_of(bid) == "foe", "opponent on the other team is marked foe")
	_check(await _until(func() -> bool: return world.views[bid].mark_label() != null), "name plate built")
	_check(world.views[bid].mark_label().modulate == Telegraph.COLOR_HOSTILE, "foe name plate is red")
	_check(await _until(func() -> bool: return ar.phase == "fight", 8.0), "fight starts after the countdown")
	_check(ov.countdown_text() == "FIGHT!" or ar.phase == "fight", "fight flash")
	b.close()
	_check(await _until(func() -> bool: return ar.phase == "ended", 6.0), "B leaves: the match ends")
	_check(not ar.result.is_empty() and ar.result.outcome == 1 and ar.result.new > ar.result.old, "A wins: rating %d -> %d" % [ar.result.get("old", 0), ar.result.get("new", 0)])
	_check(ar.rating("1v1") == int(ar.result.new), "local rating follows the result")
	await create_timer(0.2).timeout
	_check(ov.result_shown() and ov._result_title.text == "Victory!", "result screen shown")
	_check(await _until(func() -> bool: return not ar.in_match and str(world._region.get("id", "")) != "arena_ring", 10.0), "returned to the world after the match")
	_check(await _until(func() -> bool: return world.state.level > 0 and ar.rating("1v1") == int(ar.result.new)), "rating persists in CharState after return")

	a.send("dev_goto", {"region": "haelion", "x": 1400.0, "z": 250.0})
	_check(await _until(func() -> bool: return ov.zone_text().contains("PvP zone"), 8.0), "entering the wastes shows the PvP banner")
	_check(await _until(func() -> bool: return world.zone_state.pvp_on and world.hud.zone_text().begins_with("PvP"), 4.0), "HUD PvP indicator on")
	a.send("dev_goto", {"region": "haelion", "x": 700.0, "z": 1134.0})
	_check(await _until(func() -> bool: return ov.zone_text().contains("left the PvP"), 8.0), "leaving shows the exit message")
	quit(1 if _fails > 0 else 0)
