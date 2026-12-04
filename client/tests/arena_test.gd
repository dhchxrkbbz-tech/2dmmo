extends SceneTree
## Unit test: arena state, PvP marks and the arena UI. godot --headless --path client -s res://tests/arena_test.gd

var _fails := 0
var _tick := 100.0


class FakeNet:
	extends Node
	var log := []

	func request_errors(t: String, d: Dictionary, _cb: Callable, _ttl: int = 0) -> void:
		log.append([t, d])


func _init() -> void:
	_run.call_deferred()


func _check(ok: bool, what: String) -> void:
	print(("PASS " if ok else "FAIL ") + what)
	if not ok:
		_fails += 1


func _now() -> float:
	return _tick


func _run() -> void:
	var a := ArenaState.new()
	var cancels := []
	var results := []
	var zones := []
	var kills := []
	a.cancelled.connect(func(r: String) -> void: cancels.append(r))
	a.ended.connect(func(r: Dictionary) -> void: results.append(r))
	a.zone_changed.connect(func(on: bool) -> void: zones.append(on))
	a.killed.connect(func(g: int, k: int) -> void: kills.append([g, k]))
	a.apply_enter({"self": {"arena": {"1v1": 1520, "3v3": 1500}}})
	_check(a.rating("1v1") == 1520 and a.rating("3v3") == 1500 and not a.in_match, "ratings from CharState")
	a.on_queue({"mode": "1v1", "state": "queued", "rating": 1520})
	_check(a.is_queued() and a.queued_mode == "1v1", "queued")
	a.on_queue({"mode": "3v3", "state": "left"})
	_check(a.is_queued(), "leaving another mode keeps the queue")
	a.on_queue({"mode": "1v1", "state": "left"})
	_check(not a.is_queued(), "left the queue")
	a.on_queue({"mode": "1v1", "state": "queued"})
	a.on_found({"match": 3.0, "mode": "1v1", "accept_s": 20})
	_check(not a.is_queued() and a.found.match == 3 and a.found_remaining() > 19.0 and not a.found_stale(), "found replaces the queue, countdown starts")
	a.on_cancelled({"match": 3, "reason": "timeout"})
	_check(a.found.is_empty() and cancels == ["timeout"], "cancelled clears the proposal")
	a.on_queue({"mode": "1v1", "state": "queued"})
	a.on_found({"match": 4, "mode": "1v1", "accept_s": 20})
	a.apply_enter({"region": "arena_ring", "arena": {"mode": "1v1", "team": 1}, "self": {"arena": {"1v1": 1520}}})
	_check(a.in_match and a.team == 1 and a.mode == "1v1" and a.found.is_empty() and not a.is_queued(), "region_change with arena enters the match")
	a.apply_event({"k": "arena", "state": "countdown", "until_tick": 200, "team": 1})
	_check(a.phase == "countdown" and a.until_tick == 200.0 and a.team == 1, "countdown event")
	a.apply_event({"k": "arena", "state": "fight", "until_tick": 3800})
	_check(a.phase == "fight" and a.until_tick == 3800.0, "fight event")
	a.apply_event({"k": "arena", "state": "ended", "winner": 1, "rating": {"old": 1520, "new": 1536}})
	_check(results.size() == 1 and results[0].outcome == 1 and a.rating("1v1") == 1536 and a.result_visible(), "win result updates the rating")
	a.apply_event({"k": "arena", "state": "ended", "winner": 0, "rating": {"old": 1536, "new": 1520}})
	a.apply_event({"k": "arena", "state": "ended", "winner": null, "rating": {"old": 1520, "new": 1520}})
	_check(results[1].outcome == -1 and results[2].outcome == 0, "loss and draw outcomes")
	a.result["at_ms"] = Time.get_ticks_msec() - ArenaState.RESULT_MS - 1
	_check(not a.result_visible(), "result expires")
	a.apply_enter({"region": "greenvale", "self": {}})
	_check(not a.in_match and a.team == -1 and a.phase == "", "leaving the arena clears the match")
	a.apply_event({"k": "pvp_zone", "on": true})
	a.apply_event({"k": "pvp_kill", "id": 5, "gold": 12, "kills": 3})
	_check(zones == [true] and kills == [[12, 3]], "zone and kill events")

	_check(PvpMarks.relation(0, 0, true, false) == "team" and PvpMarks.relation(0, 1, true, true) == "foe", "arena: team decides, party ignored")
	_check(PvpMarks.relation(-1, -1, true, true) == "party" and PvpMarks.relation(-1, -1, true, false) == "foe" and PvpMarks.relation(-1, -1, false, false) == "", "open world: party, foe (pvp flag), neutral")
	_check(PvpMarks.name_color("foe") == Telegraph.COLOR_HOSTILE and PvpMarks.name_color("team") == Telegraph.COLOR_FRIENDLY and PvpMarks.name_color("party") != PvpMarks.name_color(""), "mark colours reuse the telegraph palette")
	_check(Telegraph.color_for(0, 0) == Telegraph.COLOR_FRIENDLY and Telegraph.color_for(-1, 0) == Telegraph.COLOR_HOSTILE, "team 0 is a real team")

	var v := EntityView.new()
	v.setup("player", "")
	v.set_mark("Rex", PvpMarks.name_color("foe"), PvpMarks.bar_color("foe"))
	v.set_mark("Rex", PvpMarks.name_color("party"), PvpMarks.bar_color("party"))
	_check(v.mark_label() != null and v.mark_label().text == "Rex" and v.mark_label().modulate == PvpMarks.name_color("party"), "name plate recoloured, not duplicated")
	var plates := v.get_children().filter(func(c: Node) -> bool: return c is Label3D)
	_check(plates.size() == 1, "one name plate")
	v.free()

	var net := FakeNet.new()
	root.add_child(net)
	var b := ArenaState.new()
	var panel := ArenaPanel.new()
	root.add_child(panel)
	panel.setup(b, net)
	_check(panel._buttons["1v1"].disabled == false and not panel._leave.visible, "idle panel: queue enabled")
	panel.queue("3v3")
	panel.leave_queue()
	_check(net.log == [["arena_queue", {"mode": "3v3"}], ["arena_leave_queue", {}]], "panel sends queue and leave")
	b.on_queue({"mode": "3v3", "state": "queued"})
	_check(panel._buttons["1v1"].disabled and panel._leave.visible and panel.status_text().contains("3v3"), "queued: buttons disabled, leave shown")

	var ov := ArenaOverlay.new()
	root.add_child(ov)
	ov.setup(b, net, _now)
	var toasts := []
	ov.toast = func(t: String) -> void: toasts.append(t)
	net.log.clear()
	b.on_found({"match": 9, "mode": "3v3", "accept_s": 20})
	_check(ov.found_shown(), "found popup shown")
	ov.accept()
	ov.decline()
	_check(net.log == [["arena_accept", {"match": 9}], ["arena_decline", {"match": 9}]] and b.accepted, "accept / decline answer the match")
	b.on_cancelled({"match": 9, "reason": "declined"})
	_check(not ov.found_shown() and toasts.size() == 1 and toasts[0].contains("declined"), "cancel closes the popup and toasts")
	b.apply_enter({"arena": {"mode": "3v3", "team": 0}, "self": {}})
	b.apply_event({"k": "arena", "state": "countdown", "until_tick": 200, "team": 0})
	_tick = 100.0
	_check(ov.countdown_text() == "5" and ov.team_text() == "Arena 3v3 - Team 1", "countdown: 100 ticks = 5 s; team indicator")
	_tick = 181.0
	_check(ov.countdown_text() == "1", "last second shows 1")
	b.apply_event({"k": "arena", "state": "fight", "until_tick": 3800})
	_tick = 200.0
	_check(ov.countdown_text() == "FIGHT!" and ov.team_text() == "Arena 3v3 - Team 1   3:00", "fight flash and round timer")
	b.apply_event({"k": "arena", "state": "ended", "winner": 0, "rating": {"old": 1500, "new": 1516}})
	ov._process(0.0)
	_check(ov.result_shown() and ov._result_title.text == "Victory!" and ov._result_rating.text.contains("1500 -> 1516 (+16)") and ov.team_text() == "", "result screen")
	ov.show_zone(true)
	_check(ov.zone_text().contains("PvP"), "PvP zone banner")
	b.killed.emit(15, 2)
	_check(toasts[-1].contains("+15 gold"), "pvp_kill toast")
	quit(1 if _fails > 0 else 0)
