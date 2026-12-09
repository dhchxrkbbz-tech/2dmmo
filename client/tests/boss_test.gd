extends SceneTree
## Unit test: godot --headless --path client -s res://tests/boss_test.gd

var _fails := 0


func _init() -> void:
	_run.call_deferred()


func _check(ok: bool, what: String) -> void:
	print(("PASS " if ok else "FAIL ") + what)
	if not ok:
		_fails += 1


func _run() -> void:
	_telegraph()
	_boss()
	_dungeon()
	_views()
	quit(1 if _fails > 0 else 0)


func _telegraph() -> void:
	var circle := Telegraph.parse({"shape": "circle", "src": 7, "pos": [10, 20], "yaw": 0.0, "resolve_tick": 140, "radius": 4.0}, 100.0)
	_check(circle.pos == Vector2(10, 20) and circle.radius == 4.0 and circle.resolve == 140.0, "parse circle")
	_check(Telegraph.parse({"shape": "star"}, 0.0).is_empty(), "unknown shape ignored")
	_check(is_equal_approx(Telegraph.progress(circle, 100.0), 0.0) and is_equal_approx(Telegraph.progress(circle, 120.0), 0.5), "progress half way")
	_check(Telegraph.progress(circle, 500.0) == 1.0 and Telegraph.progress(circle, 50.0) == 0.0, "progress clamped")
	var late := Telegraph.parse({"shape": "circle", "pos": [0, 0], "resolve_tick": 90, "radius": 1.0}, 100.0)
	_check(Telegraph.progress(late, 100.0) == 1.0, "past resolve is full")
	_check(not Telegraph.is_expired(circle, 141.0) and Telegraph.is_expired(circle, 143.0), "expires shortly after resolve")
	var pts := Telegraph.outline(circle)
	var ok := true
	for p in pts:
		ok = ok and is_equal_approx(p.length(), 4.0)
	_check(pts.size() == Telegraph.ARC_STEPS and ok, "circle outline on radius")
	var cone := Telegraph.parse({"shape": "cone", "pos": [0, 0], "yaw": 1.0, "resolve_tick": 10, "length": 6.0, "angle": 90.0}, 0.0)
	var cp := Telegraph.outline(cone)
	_check(cp[0] == Vector2.ZERO and cp.size() == Telegraph.ARC_STEPS + 2, "cone fan from apex")
	_check(cp[1].is_equal_approx(Vector2(sin(-PI / 4), cos(-PI / 4)) * 6.0) and cp[-1].is_equal_approx(Vector2(sin(PI / 4), cos(PI / 4)) * 6.0), "cone spans angle about +Z")
	var line := Telegraph.parse({"shape": "line", "pos": [0, 0], "yaw": 0.0, "resolve_tick": 10, "length": 8.0, "width": 2.0}, 0.0)
	var lp := Telegraph.outline(line)
	_check(lp.size() == 4 and lp[2] == Vector2(1, 8) and lp[0] == Vector2(-1, 0), "line rectangle from attacker")
	_check(Telegraph.fill_scale(line, 0.5) == Vector3(1, 1, 0.5) and Telegraph.fill_scale(circle, 0.5) == Vector3(0.5, 1, 0.5), "fill scale per shape")
	_check(Telegraph.color_for(-1, -1) == Telegraph.COLOR_HOSTILE and Telegraph.color_for(0, 0) == Telegraph.COLOR_FRIENDLY and Telegraph.color_for(1, 1) == Telegraph.COLOR_FRIENDLY and Telegraph.color_for(1, 0) == Telegraph.COLOR_HOSTILE and Telegraph.color_for(-1, 0) == Telegraph.COLOR_HOSTILE, "team colours")
	for sp in [circle, cone, line]:
		var t := Telegraph.new()
		root.add_child(t)
		t.setup(sp, Telegraph.COLOR_HOSTILE)
		_check(t.get_child_count() == 2 and (t.get_child(0) as MeshInstance3D).mesh.get_surface_count() == 1, "decal built for " + sp.shape)
		var alive := t.update(float(sp.start) + 1.0)
		_check(alive and t._fill.scale.x > 0.0, "decal fills " + sp.shape)
		_check(not t.update(float(sp.resolve) + 10.0), "decal expires " + sp.shape)
		t.free()


func _boss() -> void:
	var b := BossState.new()
	_check(not b.active and b.enrage_left(0.0) == -1.0, "idle at start")
	b.apply({"k": "boss", "id": 9, "phase": 1, "enrage_tick": 3600})
	_check(b.active and b.id == 9 and b.phase == 1, "pull engages")
	_check(is_equal_approx(b.enrage_left(3000.0), 30.0) and not b.enraged(3000.0), "enrage countdown")
	_check(b.enraged(3600.0) and b.enrage_left(4000.0) == 0.0, "enraged")
	_check(BossState.clock_text(61.2) == "1:02" and BossState.clock_text(30.0) == "0:30", "clock text")
	b.apply({"k": "boss", "id": 9, "phase": 2, "enrage_tick": 3600})
	_check(b.phase == 2 and b.active and not b.reset_flag, "phase change")
	b.apply({"k": "boss", "id": 9, "phase": 0, "enrage_tick": 0})
	_check(not b.active and b.reset_flag and b.phase == 0, "phase 0 resets")
	b.apply({"k": "boss", "id": 9, "phase": 1, "enrage_tick": 100})
	_check(b.active and not b.reset_flag, "re-pull clears reset")
	b.clear(5)
	_check(b.active, "other death ignored")
	b.clear(9)
	_check(not b.active, "boss death clears")
	_check(BossState.phase_marks("whisper_lich") == [0.6, 0.3], "phase marks from data")

	var bar := BossBar.new()
	root.add_child(bar)
	bar.show_boss("whisper_lich")
	_check(bar.shown and bar.name_text() == "Whisper Lich" and bar.mark_count() == 2, "bar shows name and marks")
	var s := BossState.new()
	s.apply({"k": "boss", "id": 1, "phase": 2, "enrage_tick": 1200})
	bar.update(500, 1000, s, 1000.0, 0.0)
	_check(bar.phase == 2 and bar.phase_text() == "Phase 2" and bar.enrage_text() == "Enrage 0:10" and not bar.enraged, "bar phase and enrage clock")
	bar.update(500, 1000, s, 1300.0, 0.0)
	_check(bar.enraged and bar.enrage_text() == "ENRAGED", "bar enraged")
	s.apply({"k": "boss", "id": 1, "phase": 0})
	bar.show_reset(10.0)
	_check(bar.reset_shown and bar.phase_text() == "Boss reset" and bar.visible, "bar reset notice")
	bar.update(1, 1000, s, 0.0, 11.0)
	_check(bar.visible, "reset notice held")
	bar.update(1, 1000, s, 0.0, 14.0)
	_check(not bar.visible and not bar.shown, "reset notice hides")
	bar.free()


func _dungeon() -> void:
	_check(DungeonState.nearby("haelion", Vector2(598, 768)) == "crypt_of_whispers", "portal detected")
	_check(DungeonState.nearby("haelion", Vector2(598, 774)) == "" and DungeonState.nearby("arena_ring", Vector2(598, 768)) == "", "outside portal radius / wrong region")
	_check(DungeonState.title("crypt_of_whispers") == "Crypt of Whispers" and DungeonState.info("crypt_of_whispers").begins_with("Solo"), "title and info")
	var st := DungeonState.new()
	st.set_instance("crypt_of_whispers#3")
	_check(st.in_dungeon() and st.dungeon_id() == "crypt_of_whispers", "instance parsed")
	var panel := DungeonPanel.new()
	root.add_child(panel)
	panel.refresh("crypt_of_whispers", DungeonState.new(), 0.0)
	_check(panel.is_active() and panel.title_text() == "Crypt of Whispers", "enter prompt at portal")
	var entered := []
	panel.enter_pressed.connect(func(id: String) -> void: entered.append(id))
	panel.press()
	_check(entered == ["crypt_of_whispers"], "enter emits dungeon id")
	panel.refresh("", DungeonState.new(), 0.0)
	_check(not panel.is_active(), "hidden away from portal")
	var left := []
	panel.leave_pressed.connect(func() -> void: left.append(1))
	panel.refresh("", st, 0.0)
	panel.press()
	_check(panel.is_active() and left.size() == 1 and entered.size() == 1, "leave prompt inside")
	st.apply_event({"k": "dungeon", "id": "crypt_of_whispers", "status": "expelled", "in_s": 30}, 100.0)
	panel.refresh("", st, 110.0)
	_check(panel.info_text() == "Leaving in 20 s", "expel countdown")
	st.apply_event({"k": "dungeon", "status": "cleared"}, 0.0)
	st.expel_at = -1.0
	panel.refresh("", st, 0.0)
	_check(panel.info_text() == "Dungeon cleared", "cleared info")
	panel.free()


func _views() -> void:
	var elite := EntityView.new()
	elite.setup("mob", "grave_knight")
	_check(elite.rank == "elite" and elite._bar_w > EntityView.BAR_W, "elite bar wider")
	var boss := EntityView.new()
	boss.setup("mob", "whisper_lich")
	_check(boss.rank == "boss" and boss._bar == null, "boss has no floating bar")
	var mob := EntityView.new()
	mob.setup("mob", "wolf")
	root.add_child(mob)
	mob.set_state("cast")
	_check(mob._windup_tween != null, "mob cast shows windup")
	mob.set_state("idle")
	_check(mob._windup_tween == null, "windup ends")
	var pl := EntityView.new()
	pl.setup("player", "warrior")
	pl.set_state("cast")
	_check(pl._windup_tween == null, "players no windup")
	elite.free()
	boss.free()
	pl.free()
	var gen := EntityView.new()
	gen.setup("mob", "wolf")
	gen.set_mob_flags({"elite": true, "name": "Grikk", "night": true})
	_check(gen.rank == "elite" and gen._bar_w > EntityView.BAR_W and gen._flag_label.text.contains("Grikk"), "generated elite frame and name")
	gen.free()
	mob.free()
