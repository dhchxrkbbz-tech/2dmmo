extends SceneTree
## Unit test: godot --headless --path client -s res://tests/raid_test.gd

var _fails := 0


func _init() -> void:
	_run.call_deferred()


func _check(ok: bool, what: String) -> void:
	print(("PASS " if ok else "FAIL ") + what)
	if not ok:
		_fails += 1


func _party(n: int, raid: bool) -> Dictionary:
	var ms := []
	for i in n:
		var m := {"char_id": 100 + i, "name": "P%d" % i, "class": "warrior", "level": 20, "online": true, "hp": 100, "hp_max": 100, "region": "r"}
		if raid:
			m["group"] = i / 5 + 1
		ms.append(m)
	var d := {"id": 3, "leader": 100, "members": ms}
	if raid:
		d["raid"] = true
	return d


func _run() -> void:
	var r := RaidState.new()
	_check(not r.in_party(), "starts outside a party")
	r.apply_party(_party(7, true))
	_check(r.in_party() and r.raid and r.members.size() == 7 and r.is_leader(100) and not r.is_leader(101), "raid roster")
	var cells := r.layout()
	_check(cells[0].col == 0 and cells[0].row == 0 and cells[4].row == 4 and cells[5].col == 1 and cells[5].row == 0 and cells[6].row == 1, "groups become columns")
	r.apply_party(_party(3, false))
	_check(not r.raid and r.layout()[2].col == 0 and r.layout()[2].row == 2, "plain party is one column")
	r.apply_party(_party(6, true))
	r.apply_update({"id": 3, "members": [{"char_id": 101, "hp": 0, "hp_max": 100}, {"char_id": 102, "hp": 40, "hp_max": 80}]})
	_check(RaidState.member_state(r.members[1]) == "dead" and is_equal_approx(RaidState.hp_frac(40, 80), 0.5), "party_update dead and hp fraction")
	r.members[2]["online"] = false
	_check(RaidState.member_state(r.members[2]) == "offline" and r.online_count() == 5, "offline state and count")
	r.apply_update({"id": 99, "members": [{"char_id": 100, "hp": 1, "hp_max": 1}]})
	_check(int(r.members[0].hp) == 100, "update for another party ignored")
	r.apply_party({"id": null})
	_check(not r.in_party() and r.members.is_empty(), "party cleared")

	var m := RaidState.new()
	m.apply_mark({"src": 9, "kind": "spread", "targets": [1, 2], "radius": 6.0, "resolve_tick": 180}, 100.0)
	m.apply_mark({"src": 9, "kind": "stack", "targets": [2], "radius": 5.0, "resolve_tick": 160}, 100.0)
	_check(m.marks.size() == 2 and m.mark_of(2).kind == "stack" and m.mark_of(1).kind == "spread" and m.mark_of(3).is_empty(), "marks per target, earliest wins")
	_check(is_equal_approx(RaidState.mark_left(m.marks[0], 120.0), 3.0) and RaidState.mark_left(m.marks[0], 500.0) == 0.0, "mark countdown")
	m.expire(165.0)
	_check(m.marks.size() == 1, "stack expired after resolve")
	m.apply_mark({"src": 5, "kind": "fixate", "targets": [1], "radius": 4.0, "resolve_tick": 400}, 200.0)
	m.apply_mark({"src": 5, "kind": "fixate", "targets": [2], "radius": 4.0, "resolve_tick": 420}, 210.0)
	var fix := m.marks.filter(func(x: Dictionary) -> bool: return x.kind == "fixate")
	_check(fix.size() == 1 and fix[0].targets == [2], "fixate retarget replaces the old mark")
	m.apply_mark({"src": 1, "kind": "bogus", "targets": [1]}, 0.0)
	_check(m.marks.size() == 2, "unknown kind ignored")
	m.clear_marks()
	_check(m.marks.is_empty(), "marks cleared")

	var now := 1_700_000_000.0
	var until := int(now) + 2 * 86400 + 5 * 3600
	var txt := RaidState.lockout_text(until, now)
	_check(txt.begins_with("Locked until ") and txt.ends_with("(in 2d 5h)") and "UTC" in txt, "lockout text days: " + txt)
	_check(RaidState.lockout_text(int(now) + 5400, now).ends_with("(in 1h 30m)"), "lockout text hours")
	_check(RaidState.lockout_text(int(now) - 1, now) == "", "past lockout is empty")
	m.apply_lockouts([{"raid": "ashen_sanctum", "until": until}])
	_check(m.locked_until("ashen_sanctum", now) == until and m.locked_until("ashen_sanctum", float(until) + 1) == 0 and m.locked_until("x", now) == 0, "lockout lookup")
	m.apply_lockout({"raid": "ashen_sanctum", "until": until + 10})
	_check(m.lockouts.ashen_sanctum == until + 10, "lockout event updates")

	var p := RaidState.new()
	_check(DungeonState.group_status("ashen_sanctum", p).begins_with("Raid required"), "raid status without party")
	p.apply_party(_party(3, false))
	_check("convert" in DungeonState.group_status("ashen_sanctum", p), "raid status needs conversion")
	p.apply_party(_party(7, true))
	_check(DungeonState.group_status("ashen_sanctum", p) == "Raid: 7/10 online (5 needed to start)", "raid status ready")
	_check(DungeonState.group_status("sunken_bastion", RaidState.new()).begins_with("Party required"), "party dungeon needs a party")
	quit(1 if _fails > 0 else 0)
