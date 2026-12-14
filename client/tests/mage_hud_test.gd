extends SceneTree
## Unit tests: the mage (class, loadouts, weapon models) and the target-lock HUD (bar mapping, target frame, auto slot).
## godot --headless --path client -s res://tests/mage_hud_test.gd

var _fails := 0


func _init() -> void:
	_run.call_deferred()


func _check(ok: bool, what: String) -> void:
	print(("PASS " if ok else "FAIL ") + what)
	if not ok:
		_fails += 1


func _run() -> void:
	_mage_data()
	_hud()
	await _views()
	quit(1 if _fails > 0 else 0)


func _mage_data() -> void:
	var cls := GameData.classes()
	_check(cls.has("mage") and not cls.has("cleric"), "class id mage, no cleric")
	var classes: Dictionary = load("res://ui/char_select.gd").CLASSES
	_check(classes.has("mage") and not classes.has("cleric") and classes.mage == "Mage", "character creation offers the Mage")
	_check(FriendsPanel.CLASSES.has("mage") and PartyFrames.class_color("mage") != PartyFrames.DEFAULT_COLOR, "friends list and party frames know the mage")
	var types: Dictionary = GameData.items().types
	_check(types.wand.slot == "weapon" and types.staff.get("two_handed", false) and types.tome.slot == "offhand" and not types.has("mace"), "item types: wand, two-handed staff, tome; no mace")
	for t in ["wand", "staff", "tome", "sword", "bow", "shield", "quiver"]:
		_check(EntityView.SOCKET_FOR_TYPE.has(t), "socket for " + t)
	_check(not EntityView.SOCKET_FOR_TYPE.has("mace"), "no mace socket left")
	_check(cls.mage.weapon == "wand" and cls.mage.weapon_basic.has("wand") and cls.mage.weapon_basic.has("staff"), "mage weapon choice wand or staff (weapon_basic)")
	var bar: Array = cls.mage.loadout.bar
	_check(bar.size() >= 1 and bar.size() <= 8, "mage bar has %d abilities" % bar.size())
	var all_known := true
	for ab in bar:
		all_known = all_known and GameData.abilities().has(ab)
	_check(all_known, "every mage bar ability exists")
	for c in cls:
		_check(cls[c].loadout.bar.size() <= CombatState.MAX_BAR, "%s bar fits the 8 keys" % c)
	_check(ItemInfo.GLYPHS.has("wand") and not ItemInfo.GLYPHS.has("mace"), "item glyphs: wand")
	_check(ItemInfo.STAT_NAMES.has("dodge") and "dodge" in ItemInfo.PERCENT_STATS, "item stat dodge shown as a percentage")
	for id in ["weapon_wand_t1", "weapon_wand_t2", "weapon_staff_t1", "offhand_tome_t1"]:
		var found := false
		for b in GameData.items().bases.values():
			found = found or str(b.model) == id
		_check(found, "item base uses model " + id)
	_check(EntityView.WAND_STAND_IN.size() == 2 and ResourceLoader.exists(EntityView.WEAPON_DIR % EntityView.WAND_STAND_IN.weapon_wand_t1), "wand stand-in model (mace) exists")
	var p := CharacterPanel.new()
	root.add_child(p)
	var st := PlayerState.new()
	p.setup(st, null)
	st.derived = {"attack": 10, "dodge": 0.075}
	p._refresh()
	_check(CharacterPanel.DERIVED.has("dodge") and p._derived_vals["dodge"].text == "7.5%", "character panel shows derived.dodge (%s)" % p._derived_vals["dodge"].text)
	p.free()


func _hud() -> void:
	var specs := GameData.abilities()
	for n in [3, 5, 8]:
		var ids: Array = ["shield_bash", "cleave", "piercing_shot", "arrow_rain", "smite", "heal_circle", "frost_nova", "fireball"].slice(0, n)
		var h := Hud.new()
		root.add_child(h)
		h.setup(CombatState.new(ids, specs))
		_check(h.bar_size() == n, "bar with %d abilities shows %d slots" % [n, h.bar_size()])
		h.free()
	var combat := CombatState.new(["smite", "heal_circle", "frost_nova"], specs)
	var hud := Hud.new()
	root.add_child(hud)
	hud.setup(combat)
	hud.set_bar_blocks(["range", "", "target"])
	_check(hud.slot_greyed(0) and not hud.slot_greyed(1) and hud.slot_greyed(2), "range / no target grey a slot out")
	hud.set_bar_blocks(["facing", "", ""])
	_check(not hud.slot_greyed(0), "facing does not grey it")
	_check(Hud.ABILITY_KEY_LABELS[0] == "2" and Hud.ABILITY_KEY_LABELS[7] == "9" and Hud.AUTO_KEY == "1", "keys: 1 auto-attack, 2-9 abilities")
	hud.set_auto(true, false)
	_check(hud.auto_lit(), "auto slot lit")
	hud.set_auto(false, false)
	_check(not hud.auto_lit(), "auto slot dark")
	_check(hud.target_text() == "", "no target frame without a selection")
	hud.set_target({"name": "Skeleton Warrior", "level": 3, "rank": "elite", "hp": 50, "hp_max": 100, "hostile": true, "auto": true, "pause": "range"})
	_check(hud.target_text() == "Skeleton Warrior  Lv 3", "target frame: name and level (%s)" % hud.target_text())
	_check(hud.target_status() == Hud.PAUSE_TEXTS.range, "target frame explains the paused auto-attack (%s)" % hud.target_status())
	_check(hud._t_tag.text == "ELITE" and is_equal_approx(hud._t_fill.size.x, Hud.TARGET_BAR_W * 0.5) and hud._t_hp.text == "50 / 100", "elite tag and HP bar")
	hud.set_target({"name": "Boss", "level": 0, "rank": "boss", "hp": 100, "hp_max": 100, "hostile": true, "auto": true, "pause": null})
	_check(hud._t_tag.text == "BOSS" and hud.target_text() == "Boss" and hud.target_status() == "", "boss tag, unknown level hidden, no pause text")
	hud.set_target({"name": "Brenna", "level": 0, "rank": "", "hp": 1, "hp_max": 1, "hostile": false, "auto": false, "pause": "range"})
	_check(hud.target_status() == "" and hud._t_fill.color == Hud.FRIENDLY_BAR, "friendly target: blue bar, no auto text")
	hud.set_target({})
	_check(hud.target_text() == "", "frame hidden again")
	for why in ["target", "range", "los", "facing", "cd", "busy"]:
		_check(CombatState.REASONS.has(why), "deny message for " + why)
	hud.free()


func _views() -> void:
	var p := EntityView.new()
	root.add_child(p)
	p.setup("player", "mage")
	p.set_equipment({"weapon": "weapon_wand_t1", "offhand": "offhand_tome_t1"})
	_check(p._gear.has("weapon") and p._gear.has("offhand"), "mage wand + tome attached")
	if p._gear.has("weapon"):
		var inst := (p._gear.weapon.node as Node).get_child(0) as Node3D
		_check(is_equal_approx(inst.scale.x, EntityView.WAND_STAND_IN_SCALE), "wand stand-in scaled to %.2f" % inst.scale.x)
	p.set_equipment({"weapon": "weapon_staff_t1"})
	_check(p._gear.has("weapon") and not p._gear.has("offhand"), "two-handed staff replaces the off-hand")
	_check(p.body_radius() == 0.4 and p.entity_kind == "player", "player body radius")
	_check(not p.is_selected(), "no ring by default")
	p.set_selected(PvpMarks.COLOR_HOSTILE)
	_check(p.is_selected() and p._ring.visible, "selection ring shown")
	p.set_selected(null)
	_check(not p.is_selected(), "selection ring removed")
	p.start_action("attack", 0.3)
	var serial := p._action_serial
	p.cancel_action()
	_check(p._action_serial == serial + 1, "cancel bumps the serial so a delayed clip does not play")
	p.queue_free()
	var m := EntityView.new()
	root.add_child(m)
	m.setup("mob", "skeleton_warrior")
	_check(m.body_radius() == 0.5 * m.body_scale and m.entity_kind == "mob" and m.display_name() != "", "mob radius and name (%s)" % m.display_name())
	m.sidestep(Vector3(0, 0, 5))
	var peak := 0.0
	for i in 12:
		await create_timer(0.03).timeout
		peak = maxf(peak, m._step_offset.length())
	_check(peak > 0.1 and peak <= EntityView.SIDESTEP_M + 0.01, "side-step moves the model sideways (peak %.2f m)" % peak)
	await create_timer(0.6).timeout
	_check(m._step_offset.length() < 0.001 and m._model.position.length() < 0.001, "and returns")
	m.queue_free()
