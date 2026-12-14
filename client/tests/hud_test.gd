extends SceneTree
## Headless unit test of the combat HUD (C-077): godot --headless --path client -s res://tests/hud_test.gd

var _fails := 0


func _init() -> void:
	_run.call_deferred()


func _check(ok: bool, what: String) -> void:
	print(("PASS " if ok else "FAIL ") + what)
	if not ok:
		_fails += 1


func _run() -> void:
	_icons()
	await _layout(Vector2i(1280, 720))
	await _layout(Vector2i(1920, 1080))
	await _states()
	_numbers()
	_chat()
	quit(1 if _fails > 0 else 0)


func _icons() -> void:
	var specs := GameData.abilities()
	var missing := []
	for ab in specs:
		if specs[ab] is Dictionary and specs[ab].has("class") and not ResourceLoader.exists(Hud.ICON_DIR % ab):
			missing.append(ab)
	_check(missing.is_empty() and ResourceLoader.exists(Hud.ICON_DIR % "auto_attack"), "every class ability and the auto-attack have an icon (missing %s)" % str(missing))
	var tex: Texture2D = load(Hud.ICON_DIR % "cleave")
	_check(tex != null and tex.get_width() == 128 and tex.get_height() == 128, "icons are 128 px")
	var tip := Hud.slot_tooltip("Shield Bash", "2", specs.shield_bash)
	_check(tip.contains("Cooldown: 8.0 s") and tip.contains("Range: 2.5 m") and tip.contains("Stuns for 1.5 s"), "tooltip: cooldown, range, effect (%s)" % tip.replace("\n", " | "))
	_check(Hud.slot_tooltip("Heal Circle", "3", specs.heal_circle).contains("Heals 25% of max HP"), "tooltip: heal")


func _hud(size: Vector2i) -> Hud:
	root.size = size
	var h := Hud.new()
	root.add_child(h)
	h.setup(CombatState.new(GameData.classes().mage.loadout.bar, GameData.abilities()))
	h.set_player("Aldric the Bold", 12)
	h.set_xp(12, 340, 900)
	return h


func _layout(size: Vector2i) -> void:
	var h := _hud(size)
	h.refresh(0.0, 80, 100, false)
	h.set_target({"name": "Skeleton Warrior Chieftain", "level": 9, "rank": "elite", "hp": 1234, "hp_max": 2000, "hostile": true, "auto": true, "pause": "range"})
	h.show_banner("Greenvale Crossroads")
	await process_frame
	await process_frame
	var screen := Rect2(Vector2.ZERO, Vector2(size))
	var player := h._p_name.get_parent().get_parent() as Control
	var bar := h._auto_panel.get_parent().get_parent() as Control
	var target := h._target_box
	var tag := "%dx%d: " % [size.x, size.y]
	_check(screen.encloses(player.get_global_rect()), tag + "player frame fully on screen %s" % str(player.get_global_rect()))
	_check(screen.encloses(bar.get_global_rect()), tag + "hotbar fully on screen %s" % str(bar.get_global_rect()))
	_check(screen.encloses(target.get_global_rect()), tag + "target frame fully on screen")
	_check(not player.get_global_rect().intersects(bar.get_global_rect()), tag + "player frame and hotbar do not overlap")
	_check(not target.get_global_rect().intersects(h._banner.get_global_rect()), tag + "target frame and zone banner do not overlap (%s / %s)" % [str(target.get_global_rect()), str(h._banner.get_global_rect())])
	_check(player.get_global_rect().position.y > size.y - 140, tag + "player frame sits at the bottom")
	var texts := [h._t_name, h._t_level, h._t_tag]
	var rects: Array = texts.map(func(l: Label) -> Rect2: return l.get_global_rect())
	_check(not rects[0].intersects(rects[1]) and not rects[1].intersects(rects[2]), tag + "target name, level and marker do not overlap")
	h.free()


func _states() -> void:
	var h := _hud(Vector2i(1280, 720))
	h.set_auto(false, false)
	var off := h._auto_border.get_theme_stylebox("panel") as StyleBoxFlat
	h.set_auto(true, false)
	var on := h._auto_border.get_theme_stylebox("panel") as StyleBoxFlat
	h.set_auto(true, true)
	var paused := h._auto_border.get_theme_stylebox("panel") as StyleBoxFlat
	_check(on.shadow_size > 0 and off.shadow_size == 0 and paused.shadow_size > 0, "auto slot glows when on, not when off")
	_check(on.border_color != paused.border_color and paused.border_color.r > paused.border_color.b and paused.border_color.g < on.border_color.g, "paused auto slot is amber")
	_check(h.auto_lit(), "auto slot on")
	h.set_auto(false, false)
	_check(not h.auto_lit(), "auto slot off")
	h.refresh(0.0, 100, 100, false)
	h.refresh(0.0, 40, 100, false)
	_check(is_equal_approx(h.hp_shown(), 1.0), "HP bar starts at the old value")
	for i in 90:
		h._process(1.0 / 60.0)
	_check(absf(h.hp_shown() - 0.4) < 0.01, "HP bar eases to the new value (%.3f)" % h.hp_shown())
	h.set_in_combat(true)
	_check(h.in_combat(), "in-combat marker on")
	h.set_in_combat(false)
	_check(not h.in_combat(), "in-combat marker off")
	h.free()


func _numbers() -> void:
	var holder := Node3D.new()
	root.add_child(holder)
	var before := holder.get_child_count()
	for i in 4:
		Vfx.number(holder, Vector3(0, 2, 0), "12", Vfx.Num.DEALT)
	var ys := holder.get_children().map(func(n: Node) -> float: return (n as Label3D).position.y)
	ys.sort()
	_check(holder.get_child_count() == before + 4 and ys[3] - ys[0] > 0.5, "stacked numbers rise apart (%.2f m)" % (ys[3] - ys[0]))
	var xs := holder.get_children().map(func(n: Node) -> float: return (n as Label3D).position.x)
	xs.sort()
	_check(xs[3] - xs[0] > 0.05, "numbers spread sideways")
	var sizes := {}
	for k in Vfx.Num.values():
		sizes[k] = float(Vfx.NUM_STYLE[k].pixel)
	_check(sizes[Vfx.Num.CRIT] > sizes[Vfx.Num.DEALT] and sizes[Vfx.Num.DEALT] < 0.008 and sizes[Vfx.Num.OTHER] < sizes[Vfx.Num.DEALT], "numbers: crits bigger, normal ones smaller than before")
	var colors := {}
	for k in Vfx.Num.values():
		colors[Vfx.NUM_STYLE[k].color] = true
	_check(colors.size() >= 7, "dealt, crit, taken, others, heal, miss and dodge have their own colours")
	holder.free()


func _chat() -> void:
	var box := ChatBox.new()
	root.add_child(box)
	_check(box.alpha_goal() < 0.2, "empty idle chat is nearly invisible (%.2f)" % box.alpha_goal())
	box._lines = 3
	_check(box.alpha_goal() > 0.3 and box.alpha_goal() < 1.0, "idle chat with old lines is dim")
	box._last_active_ms = Time.get_ticks_msec()
	_check(box.alpha_goal() == 1.0, "fresh chat is fully visible")
	box.free()
