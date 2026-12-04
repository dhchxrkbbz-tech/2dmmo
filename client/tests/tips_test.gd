extends SceneTree
## Unit test: godot --headless --path client -s res://tests/tips_test.gd
## Tip triggers fire once per character, persist, can be disabled; hotbar tooltips.

const TMP := "user://tips_test.cfg"

var _fails := 0


func _check(ok: bool, what: String) -> void:
	print(("PASS " if ok else "FAIL ") + what)
	if not ok:
		_fails += 1


func _init() -> void:
	DirAccess.remove_absolute(ProjectSettings.globalize_path(TMP))
	var tips := GameData.tips()
	var triggers := ["first_login", "first_combat", "first_dodge", "first_loot", "first_level_up", "first_npc", "first_quest", "first_dungeon", "first_party", "first_death"]
	var ts := TipState.new()
	ts.setup(tips, 5, TMP)
	var all_ok := true
	for t in triggers:
		all_ok = all_ok and not ts.fire(t).is_empty()
	_check(all_ok, "every trigger yields tips from tips.json")
	_check(ts.fire("first_login").is_empty() and ts.fire("nonsense").is_empty(), "once-only and unknown triggers")

	var again := TipState.new()
	again.setup(tips, 5, TMP)
	_check(again.has_seen("first_death") and again.fire("first_combat").is_empty(), "seen state persists")
	var other := TipState.new()
	other.setup(tips, 6, TMP)
	_check(not other.fire("first_combat").is_empty(), "seen is per character")
	other.set_disabled(true)
	var off := TipState.new()
	off.setup(tips, 7, TMP)
	_check(off.disabled and off.fire("first_combat").is_empty(), "disable persists and silences tips")

	var card := TipCard.new()
	root.add_child(card)
	card.setup(tips, 9, "user://tips_test_card.cfg")
	card.trigger("first_login")
	var n := card.queued()
	_check(card.visible and card.current_text() != "" and n >= 1, "card shows first tip, rest queued")
	card.dismiss()
	card.dismiss()
	_check(not card.visible, "dismiss walks through the queue then hides")
	card.trigger("first_combat")
	card.disable()
	card.trigger("first_loot")
	_check(not card.visible and card.queued() == 0, "don't-show-tips clears and blocks")

	_check(Hud.slot_tooltip("Cleave", "Q", {"cooldown_s": 6.0}) == "Cleave [Q]\nCooldown: 6.0 s", "slot tooltip with cooldown")
	_check(Hud.slot_tooltip("Attack", "LMB", {}) == "Attack [LMB]", "slot tooltip without cooldown")
	var help := HelpPanel.new()
	root.add_child(help)
	help.setup()
	help.toggle()
	_check(help.visible, "help panel toggles")
	for p in [TMP, "user://tips_test_card.cfg"]:
		DirAccess.remove_absolute(ProjectSettings.globalize_path(p))
	quit(1 if _fails > 0 else 0)
