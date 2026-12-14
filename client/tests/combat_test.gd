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
	buf.press("ab2")
	_check(buf.has_pending() and buf.take() == "ab2", "latest press wins")
	_check(buf.take() == "" and not buf.has_pending(), "press consumed once")

	var specs := GameData.abilities()
	var cs := CombatState.new(["shield_bash", "cleave"], specs)
	_check(cs.ability_id("ab2") == "cleave" and cs.ability_id("ab3") == "" and cs.ability_id("attack") == "", "ability slot mapping")
	_check(CombatState.act_name(0) == "ab1" and CombatState.act_name(7) == "ab8", "bar index to input act name")
	_check(cs.act_ready("ab1", 100.0) and not cs.act_ready("ab3", 0.0), "ready without cd events; empty slot never ready")
	cs.apply_cd({"k": "cd", "ab": "shield_bash", "ready_tick": 260})
	_check(not cs.act_ready("ab1", 150.0) and cs.act_ready("ab1", 259.5), "cooldown gates act until ready_tick (slack 1)")
	_check(is_equal_approx(cs.cooldown_fraction("shield_bash", 180.0), 0.5), "cooldown fraction 8 s total, 80 ticks left = 0.5")
	_check(cs.cooldown_fraction("shield_bash", 300.0) == 0.0, "fraction 0 after ready")
	_check(cs.lock_ticks("ab1") == 4 and cs.lock_ticks("ab3") == 0, "lock ticks from the cast time (0.2 s = 4 ticks)")

	var long_bar := ["a", "b", "c", "d", "e", "f", "g", "h", "i", "j"]
	_check(CombatState.new(long_bar, specs).abilities.size() == 8, "the bar holds at most 8 abilities")
	var mage: Array = GameData.classes().mage.loadout.bar
	var ms := CombatState.new(mage, specs)
	_check(ms.abilities == mage and ms.ability_id("ab%d" % mage.size()) == mage.back(), "mage loadout bar maps to ab1..abN")

	var tgt := {"smite": specs.smite, "cleave": specs.cleave, "heal": specs.heal_circle, "nova": specs.frost_nova}
	var foe := {"friend": false, "player": false, "reach": 3.0, "front": true}
	_check(CombatState.use_block(tgt.smite, {}) == "target", "enemy ability without a target: target")
	_check(CombatState.use_block(tgt.smite, foe) == "" and CombatState.use_block(tgt.smite, {"friend": false, "reach": 14.5, "front": true}) == "range", "projectile: in range ok, 14.5 m of 14 is out of range")
	_check(CombatState.use_block(tgt.cleave, {"friend": false, "reach": 1.0, "front": false}) == "facing", "behind the body: facing")
	_check(CombatState.use_block(tgt.smite, {"friend": true, "player": true, "reach": 2.0, "front": true}) == "target", "a friend is no valid enemy target")
	_check(CombatState.use_block(tgt.nova, {}) == "" and CombatState.use_block(tgt.nova, foe) == "", "self-centred circle needs no target")
	_check(CombatState.use_block(tgt.heal, {}) == "", "heal without a target heals yourself")
	_check(CombatState.use_block(tgt.heal, {"friend": true, "player": true, "reach": 12.0, "front": false}) == "range", "heal on a friend: range only")
	_check(CombatState.use_block(tgt.heal, {"friend": true, "player": true, "reach": 5.0, "front": false}) == "", "heal ignores facing")
	_check(CombatState.use_block(tgt.heal, {"friend": true, "player": false, "reach": 99.0, "front": false}) == "", "heal on an NPC falls back to the caster")
	quit(1 if _fails > 0 else 0)
