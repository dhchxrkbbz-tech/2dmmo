extends SceneTree
## Headless unit test: godot --headless --path client -s res://tests/entity_view_test.gd

var _fails := 0


func _init() -> void:
	_run.call_deferred()


func _check(ok: bool, what: String) -> void:
	print(("PASS " if ok else "FAIL ") + what)
	if not ok:
		_fails += 1


func _run() -> void:
	for id in ["whisper_lich", "drowned_warlord", "ashen_colossus"]:
		var want := float(GameData.mobs()[id].scale)
		var v := EntityView.new()
		v.setup("mob", id)
		var model := v.get_child(0) as Node3D
		_check(is_equal_approx(model.scale.x, want) or is_equal_approx(model.scale.x, want * 0.9), "%s scale %.1f" % [id, want])
		v.free()
	_check(EntityView.clip_for("idle", false, true) == "hit", "hit overrides idle")
	_check(EntityView.clip_for("move", false, true) == "hit", "hit overrides run")
	for s in ["attack", "cast", "dodge", "dead"]:
		_check(EntityView.clip_for(s, false, true) == EntityView.ANIM_FOR_STATE[s], "hit blocked during " + s)
	_check(EntityView.clip_for("idle", true, false) == "talk", "talk loop while idle")
	_check(EntityView.clip_for("move", true, false) == "run", "talk does not override run")
	_check(EntityView.clip_for("idle", true, true) == "hit", "hit beats talk")
	_check(EntityView.clip_for("idle", false, false) == "idle", "idle back after close")
	quit(1 if _fails > 0 else 0)
