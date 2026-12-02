extends SceneTree
## Unit tests: godot --headless --path client -s res://tests/combat_test.gd

var _fails := 0


func _check(ok: bool, what: String) -> void:
	print(("PASS " if ok else "FAIL ") + what)
	if not ok:
		_fails += 1


func _init() -> void:
	var buf := ActionBuffer.new()
	_check(buf.take() == "", "empty buffer yields no act")
	buf.press("ab1")
	buf.press("dodge")
	_check(buf.has_pending() and buf.take("attack") == "dodge", "latest press wins over held attack")
	_check(buf.take("attack") == "attack" and buf.take() == "", "press consumed once; held attack repeats")

	var specs := GameData.abilities()
	var cs := CombatState.new(["shield_bash", "cleave"], specs, GameData.balance())
	_check(cs.ability_id("ab2") == "cleave" and cs.ability_id("ab3") == "" and cs.ability_id("attack") == "", "ability slot mapping")
	_check(cs.act_ready("ab1", 100.0) and cs.act_ready("attack", 0.0) and not cs.act_ready("ab3", 0.0), "ready without cd events")
	cs.apply_cd({"k": "cd", "ab": "shield_bash", "ready_tick": 260}, 100)
	_check(not cs.act_ready("ab1", 150.0) and cs.act_ready("ab1", 259.5), "cooldown gates act until ready_tick (slack 1)")
	_check(is_equal_approx(cs.cooldown_fraction("shield_bash", 180.0), 0.5), "cooldown fraction 8 s total, 80 ticks left = 0.5")
	_check(cs.cooldown_fraction("shield_bash", 300.0) == 0.0, "fraction 0 after ready")
	_check(cs.lock_ticks("ab1") == 4 and cs.lock_ticks("dodge") == 8 and cs.lock_ticks("attack") == 0, "lock ticks from cast time / dodge duration")

	_check(cs.dodge_charges(100.0) == 2 and cs.dodge_progress(100.0) == 1.0, "two dodge charges at start")
	cs.apply_cd({"k": "cd", "ab": "dodge", "charges": 1, "ready_tick": 100}, 100)
	_check(cs.dodge_charges(110.0) == 1 and cs.act_ready("dodge", 110.0), "one charge left after a dodge")
	cs.apply_cd({"k": "cd", "ab": "dodge", "charges": 0, "ready_tick": 180}, 110)
	_check(cs.dodge_charges(120.0) == 0 and not cs.act_ready("dodge", 120.0), "no charges after two dodges")
	_check(is_equal_approx(cs.dodge_progress(140.0), 0.5), "next charge progress 0.5 after 40 of 80 ticks")
	_check(cs.dodge_charges(181.0) == 1 and cs.dodge_charges(191.0) == 2, "charges return 80 ticks after each use")
	quit(1 if _fails > 0 else 0)
