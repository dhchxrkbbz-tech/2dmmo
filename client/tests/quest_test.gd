extends SceneTree
## Unit tests: godot --headless --path client -s res://tests/quest_test.gd

var _fails := 0


func _check(ok: bool, what: String) -> void:
	print(("PASS " if ok else "FAIL ") + what)
	if not ok:
		_fails += 1


func _init() -> void:
	var q := QuestState.new()
	var changes := []
	q.status_changed.connect(func(id: String, st: String) -> void: changes.append([id, st]))
	q.apply_log({"active": [{"id": "main_bones_in_the_grass", "progress": [2.0]}], "completed": ["main_road_warning"]})
	_check(q.active.has("main_bones_in_the_grass") and q.active.main_bones_in_the_grass == [2] and q.completed.has("main_road_warning"), "quest_log applied")
	_check(q.tracked == ["main_bones_in_the_grass"] and not q.is_ready("main_bones_in_the_grass"), "active quest tracked, not ready")
	q.apply_event({"k": "quest", "id": "main_bones_in_the_grass", "status": "active", "progress": [4]})
	_check(q.progress_of("main_bones_in_the_grass", 0) == 4 and changes.is_empty(), "progress event updates without status change")
	q.apply_event({"k": "quest", "id": "main_bones_in_the_grass", "status": "ready", "progress": [5]})
	_check(q.is_ready("main_bones_in_the_grass") and changes == [["main_bones_in_the_grass", "ready"]], "ready event: %s" % [changes])
	q.apply_event({"k": "quest", "id": "main_bones_in_the_grass", "status": "completed", "progress": [5]})
	_check(q.active.is_empty() and q.completed.has("main_bones_in_the_grass") and q.tracked.is_empty() and q.order.is_empty(), "completed leaves the log")
	q.apply_event({"k": "quest", "id": "daily_skeleton_patrol", "status": "active", "progress": [0]})
	q.apply_event({"k": "quest", "id": "daily_skeleton_patrol", "status": "abandoned", "progress": []})
	_check(q.active.is_empty() and not q.completed.has("daily_skeleton_patrol"), "abandoned removed, not completed")
	q.apply_event({"k": "quest", "id": "nonexistent", "status": "active", "progress": [0]})
	_check(q.active.is_empty(), "unknown quest ignored")

	var m := QuestState.new()
	m.apply_log({"active": [], "completed": []})
	_check(m.marker("elder_maren", 1) == "available" and m.marker("merchant_brenna", 1) == "", "available marker on the giver only")
	_check(m.marker("scout_tavian", 1) == "available", "daily/side giver shows available")
	m.apply_event({"k": "quest", "id": "main_road_warning", "status": "active", "progress": [0]})
	var solo := QuestState.new({"q": {"name": "Q", "type": "side", "giver": "a", "turn_in": "b", "min_level": 1, "objectives": [{"type": "kill", "mob": "x", "count": 2}], "rewards": {}}})
	solo.apply_log({"active": [{"id": "q", "progress": [1]}], "completed": []})
	_check(solo.marker("a", 1) == "active" and solo.marker("b", 1) == "active" and solo.marker("c", 1) == "", "in progress: grey on giver and turn-in NPC")
	solo.apply_event({"k": "quest", "id": "q", "status": "ready", "progress": [2]})
	_check(solo.marker("b", 1) == "ready" and solo.marker("a", 1) == "active", "ready only on the turn-in NPC")
	m.apply_event({"k": "quest", "id": "main_road_warning", "status": "ready", "progress": [1]})
	_check(m.marker("scout_tavian", 1) == "ready", "ready marker on the turn-in NPC")
	_check(not m.available("main_bone_charms", 5) and not m.available("main_bones_in_the_grass", 5), "prerequisite gates availability")
	m.apply_event({"k": "quest", "id": "main_road_warning", "status": "completed", "progress": [1]})
	_check(m.available("main_bones_in_the_grass", 1) and not m.available("main_road_warning", 1) and not m.available("main_bone_charms", 1), "next chain quest unlocks, level gate holds")

	var t := QuestState.new()
	t.apply_log({"active": [{"id": "main_bones_in_the_grass", "progress": [3]}, {"id": "side_ruins_scouting", "progress": [0]}], "completed": []})
	var bb := t.tracker_bbcode("main_bones_in_the_grass")
	_check(bb.contains("Bones in the Grass") and bb.contains("Kill Skeleton Warrior: 3/5") and not bb.contains("turn in"), "tracker text: %s" % bb)
	t.apply_event({"k": "quest", "id": "main_bones_in_the_grass", "status": "ready", "progress": [5]})
	_check(t.tracker_bbcode("main_bones_in_the_grass").contains("(turn in)") and t.tracker_bbcode("main_bones_in_the_grass").contains(QuestState.COLOR_DONE), "tracker ready formatting")
	var shapes := Travel.area_shapes("haelion")
	var pts := t.objective_points(shapes)
	_check(pts.size() == 1 and pts[0].pos == Vector2(598, 750) and pts[0].radius == 60.0 and t.objective_points({}).is_empty(), "explore objective point per zone")
	_check(QuestState.objective_text({"type": "explore", "zone": "old_ruins"}, 0) == "Explore Old Ruins", "explore text uses the zone")
	t.apply_event({"k": "quest", "id": "side_ruins_scouting", "status": "ready", "progress": [1]})
	_check(t.objective_points(shapes).is_empty(), "finished explore has no point")
	t.toggle_track("side_ruins_scouting")
	_check(not t.tracked.has("side_ruins_scouting"), "untrack")
	var many := []
	for id in ["main_bones_in_the_grass", "side_ruins_scouting", "side_gate_supplies", "side_bandit_ledger", "side_howling_hills", "side_eastern_watch", "side_zealot_purge"]:
		many.append({"id": id, "progress": [0]})
	t.apply_log({"active": many, "completed": []})
	_check(t.tracked.size() == QuestState.MAX_TRACKED, "tracker capped at %d" % QuestState.MAX_TRACKED)
	var talk := QuestState.objective_text({"type": "talk", "npc": "elder_maren"}, 0)
	_check(talk.begins_with("Speak to "), "talk objective text '%s'" % talk)
	_check(QuestState.objective_text({"type": "collect", "item": "skeleton_charm", "count": 3}, 7) == "Collect Bone Charm: 3/3", "collect text clamps")
	var rewards: Dictionary = GameData.quests().main_bone_charms.rewards
	var rw := QuestState.reward_lines(rewards)
	_check(rw.size() == 2 and rw[0].text == "%d XP" % int(rewards.xp) and QuestState.choice_lines(rewards).size() == 2, "reward lines")

	var ev := EntityView.new()
	root.add_child(ev)
	ev.set_marker("available")
	_check(ev.marker == "available" and ev._marker != null and ev._marker.text == "!", "entity marker !")
	ev.set_marker("ready")
	_check(ev.marker == "ready" and ev._marker.text == "?", "entity marker ?")
	ev.set_marker("")
	_check(ev.marker == "", "entity marker cleared")
	quit(1 if _fails > 0 else 0)
