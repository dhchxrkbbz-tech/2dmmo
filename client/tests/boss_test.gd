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
	_boss()
	_dungeon()
	_views()
	quit(1 if _fails > 0 else 0)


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
