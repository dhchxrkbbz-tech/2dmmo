extends SceneTree
## Unit test: godot --headless --path client -s res://tests/raid_test.gd

var _fails := 0


func _init() -> void:
	_run.call_deferred()


func _check(ok: bool, what: String) -> void:
	print(("PASS " if ok else "FAIL ") + what)
	if not ok:
		_fails += 1


func _party(n: int, raid: bool) -> PartyState:
	var ms := []
	for i in n:
		ms.append({"char_id": 100 + i, "name": "P%d" % i, "class": "warrior", "level": 20, "online": i != 2, "hp": 100, "hp_max": 100, "region": "r"})
	var p := PartyState.new()
	p.apply_party({"id": 3, "leader": 100, "members": ms, "raid": raid})
	return p


func _run() -> void:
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

	_check(DungeonState.group_status("ashen_sanctum", PartyState.new()).begins_with("Raid required"), "raid status without party")
	_check("convert" in DungeonState.group_status("ashen_sanctum", _party(3, false)), "raid status needs conversion")
	_check(DungeonState.group_status("ashen_sanctum", _party(7, true)) == "Raid: 6/10 online (5 needed to start)", "raid status ready counts online only")
	_check(DungeonState.group_status("sunken_bastion", PartyState.new()).begins_with("Party required"), "party dungeon needs a party")
	var f := PartyFrames.new()
	var ps := _party(5, true)
	ps.members[1]["hp"] = 0
	f.setup(ps, null)
	ps.changed.emit()
	f.set_marks({101: "spread", 102: "stack"})
	_check(f.marked_kind(101) == "spread" and f.marked_kind(100) == "", "frame mark border state")
	_check(f.frame_text(101) == "P1 (dead)" and f.frame_text(100) == "P0", "dead frame text")
	f.free()
	quit(1 if _fails > 0 else 0)
