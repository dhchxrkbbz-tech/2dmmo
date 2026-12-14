class_name Hud
extends CanvasLayer
## In-world HUD: hotbar with painted ability icons and radial cooldowns, auto-attack slot, target frame, player frame
## (name, level, HP, stamina, XP, in-combat marker). Purely display; the dark panels with gold and blue accents match the item slots.

const SLOT := 56.0
const AUTO_KEY := "1"
const ABILITY_KEY_LABELS := ["2", "3", "4", "5", "6", "7", "8", "9"]
const ICON_DIR := "res://assets/generated/icons/abilities/%s.png"
const GREYED := Color(0.45, 0.45, 0.5, 0.8)
const TARGET_W := 320.0
const TARGET_BAR_W := 300.0
const PAUSE_TEXTS := {"range": "Auto-attack paused: out of range", "los": "Auto-attack paused: no line of sight",
	"facing": "Auto-attack paused: turn to face the target", "target": "Auto-attack paused: cannot attack this target"}
const HOSTILE_BAR := Color(0.75, 0.12, 0.1)
const FRIENDLY_BAR := Color(0.25, 0.6, 0.9)
const XP_W := 264.0
const PLAYER_W := 288.0
const PANEL_BG := Color(0.07, 0.07, 0.09, 0.88)
const GOLD := Color(0.85, 0.7, 0.3, 0.95)
const GOLD_DIM := Color(0.5, 0.42, 0.22, 0.9)
const BLUE := Color(0.35, 0.6, 0.9, 0.9)
const AMBER := Color(1.0, 0.62, 0.2)
const ELITE_COLOR := Color(1.0, 0.78, 0.2)
const BOSS_COLOR := Color(1.0, 0.4, 0.3)
const HP_EASE := 10.0  ## 1 / s, how fast the shown HP follows
const COMBAT_COLOR := Color(1.0, 0.35, 0.28)
const CALM_COLOR := Color(0.45, 0.8, 0.5, 0.7)

var _slots: Array = []  ## {ab, pie, time, panel, border}
var _auto_panel: Control
var _auto_border: Panel
var _auto_on := false
var _target_box: PanelContainer
var _t_name: Label
var _t_level: Label
var _t_fill: ColorRect
var _t_hp: Label
var _t_status: Label
var _t_tag: Label
var _hp_fill: ColorRect
var _hp_text: Label
var _hp_shown := -1.0
var _hp_goal := 0.0
var _st_back: ColorRect
var _st_fill: ColorRect
var _st_alpha := 0.0
var _dead: Label
var _xp_fill: ColorRect
var _xp_text: Label
var _p_name: Label
var _p_level: Label
var _combat_mark: Control
var _in_combat := false
var _combat: CombatState
var _msg: Label
var _msg_tween: Tween
var _loading: ColorRect
var _banner: Label
var _banner_tween: Tween
var _zone: Label


func setup(combat: CombatState) -> void:
	_combat = combat
	var root := Control.new()
	root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.set_anchors_preset(Control.PRESET_FULL_RECT)
	add_child(root)
	_build_hotbar(root)
	_build_target(root)
	_build_player(root)
	_dead = Label.new()
	_dead.text = "You died. Respawning..."
	_dead.add_theme_font_size_override("font_size", 28)
	_dead.set_anchors_and_offsets_preset(Control.PRESET_CENTER)
	_dead.visible = false
	root.add_child(_dead)
	_msg = Label.new()
	_msg.add_theme_font_size_override("font_size", 20)
	_msg.add_theme_color_override("font_color", Color(1, 0.55, 0.45))
	_msg.add_theme_color_override("font_outline_color", Color.BLACK)
	_msg.add_theme_constant_override("outline_size", 6)
	_msg.set_anchors_and_offsets_preset(Control.PRESET_CENTER_TOP)
	_msg.offset_top = 90.0
	_msg.grow_horizontal = Control.GROW_DIRECTION_BOTH
	_msg.modulate.a = 0.0
	root.add_child(_msg)
	_banner = Label.new()
	_banner.add_theme_font_size_override("font_size", 34)
	_banner.add_theme_color_override("font_color", Color("#F0DDA0"))
	_banner.add_theme_color_override("font_outline_color", Color.BLACK)
	_banner.add_theme_constant_override("outline_size", 8)
	_banner.set_anchors_and_offsets_preset(Control.PRESET_CENTER_TOP)
	_banner.offset_top = 140.0
	_banner.grow_horizontal = Control.GROW_DIRECTION_BOTH
	_banner.modulate.a = 0.0
	_banner.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.add_child(_banner)
	_zone = Label.new()
	_zone.add_theme_font_size_override("font_size", 16)
	_zone.add_theme_color_override("font_outline_color", Color.BLACK)
	_zone.add_theme_constant_override("outline_size", 5)
	_zone.set_anchors_and_offsets_preset(Control.PRESET_TOP_RIGHT, Control.PRESET_MODE_MINSIZE, 16)
	_zone.offset_top = MapView.MINI_SIZE.y + 24.0
	_zone.offset_bottom = _zone.offset_top + 24.0
	_zone.grow_horizontal = Control.GROW_DIRECTION_BEGIN
	_zone.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.add_child(_zone)
	_loading = ColorRect.new()
	_loading.color = Color(0, 0, 0, 0.85)
	_loading.set_anchors_preset(Control.PRESET_FULL_RECT)
	_loading.visible = false
	var loading_l := Label.new()
	loading_l.text = "Loading..."
	loading_l.add_theme_font_size_override("font_size", 28)
	loading_l.set_anchors_and_offsets_preset(Control.PRESET_CENTER)
	loading_l.grow_horizontal = Control.GROW_DIRECTION_BOTH
	_loading.add_child(loading_l)
	root.add_child(_loading)


func refresh(now_tick: float, hp: int, hp_max: int, dead: bool) -> void:
	for s in _slots:
		var ab: String = s.ab
		var frac := _combat.cooldown_fraction(ab, now_tick) if ab != "" else 0.0
		s.pie.frac = frac
		s.time.text = "%.1f" % (_combat.remaining_ticks(ab, now_tick) / CombatState.TICK_RATE) if frac > 0.0 else ""
	_hp_goal = clampf(float(hp) / float(maxi(hp_max, 1)), 0.0, 1.0)
	if _hp_shown < 0.0:
		_hp_shown = _hp_goal
		_show_hp()
	_hp_text.text = "%d / %d" % [hp, hp_max]
	_dead.visible = dead


func _process(delta: float) -> void:
	if _hp_shown >= 0.0 and not is_equal_approx(_hp_shown, _hp_goal):
		_hp_shown = move_toward(_hp_shown, _hp_goal, maxf(absf(_hp_goal - _hp_shown) * (1.0 - exp(-HP_EASE * delta)), 0.0005))
		_show_hp()


func _show_hp() -> void:
	_hp_fill.size.x = XP_W * _hp_shown
	_hp_fill.color = Color(0.75, 0.12, 0.1) if _hp_shown > 0.25 else Color(0.9, 0.2, 0.12)


## HP fraction as drawn (eases toward the real value).
func hp_shown() -> float:
	return _hp_shown


## Own name and level for the player frame.
func set_player(char_name: String, level: int) -> void:
	_p_name.text = char_name
	_p_level.text = "Lv %d" % level


## Small marker on the player frame: red crossed swords in combat, a calm green dot out of it (faster HP regeneration).
func set_in_combat(on: bool) -> void:
	_in_combat = on
	_combat_mark.queue_redraw()


func in_combat() -> bool:
	return _in_combat


## Slim stamina bar in the player frame; dim while full, bright while below max or draining.
func set_stamina(frac: float, active: bool, dt: float) -> void:
	_st_fill.size.x = XP_W * frac
	var want := 1.0 if active or frac < 0.999 else 0.0
	_st_alpha = move_toward(_st_alpha, want, dt * (6.0 if want > _st_alpha else 1.5))
	_st_back.modulate.a = 0.35 + 0.65 * _st_alpha
	_st_fill.color = Color(0.85, 0.35, 0.2) if frac < 0.2 else Color(0.9, 0.78, 0.25)


func stamina_alpha() -> float:
	return _st_alpha


## Short-lived notice near the top of the screen (server errors, pickup failures).
func show_message(text: String) -> void:
	_msg.text = text
	_msg.modulate.a = 1.0
	if _msg_tween != null:
		_msg_tween.kill()
	_msg_tween = create_tween()
	_msg_tween.tween_interval(1.5)
	_msg_tween.tween_property(_msg, "modulate:a", 0.0, 0.5)


## Full-screen overlay while a region swap is in progress; it swallows mouse input.
func set_loading(on: bool) -> void:
	_loading.visible = on


func is_loading() -> bool:
	return _loading.visible


## Region name banner: fades in, holds, fades out.
func show_banner(text: String) -> void:
	_banner.text = text
	_banner.modulate.a = 1.0
	if _banner_tween != null:
		_banner_tween.kill()
	_banner_tween = create_tween()
	_banner_tween.tween_interval(2.5)
	_banner_tween.tween_property(_banner, "modulate:a", 0.0, 1.0)


func banner_text() -> String:
	return _banner.text if _banner.modulate.a > 0.0 else ""


## Safe-zone / PvP indicator; an empty text hides it.
func set_zone(text: String, danger: bool) -> void:
	_zone.text = text
	_zone.add_theme_color_override("font_color", Color(1, 0.35, 0.3) if danger else Color(0.5, 0.9, 0.5))


func zone_text() -> String:
	return _zone.text


func message_text() -> String:
	return _msg.text if _msg.modulate.a > 0.0 else ""


func set_xp(level: int, xp: int, xp_next: int) -> void:
	_xp_fill.size.x = XP_W * (1.0 if xp_next <= 0 else clampf(float(xp) / float(xp_next), 0.0, 1.0))
	_xp_text.text = "MAX" if xp_next <= 0 else "%d / %d XP" % [xp, xp_next]
	_p_level.text = "Lv %d" % level


## Player frame (bottom left, inside 12 px of the corner): name, level, in-combat marker, HP, stamina and XP bars.
func _build_player(root: Control) -> void:
	var panel := PanelContainer.new()
	panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	panel.add_theme_stylebox_override("panel", _box(PANEL_BG, GOLD_DIM, 4, 2, 8))
	panel.anchor_top = 1.0
	panel.anchor_bottom = 1.0
	panel.offset_left = 12.0
	panel.offset_bottom = -12.0
	panel.offset_top = -12.0 - 92.0
	panel.offset_right = 12.0 + PLAYER_W
	root.add_child(panel)
	var col := Control.new()
	col.custom_minimum_size = Vector2(XP_W, 76)
	col.mouse_filter = Control.MOUSE_FILTER_IGNORE
	panel.add_child(col)
	_p_name = _outlined_label(Vector2(XP_W - 90, 20), 15, HORIZONTAL_ALIGNMENT_LEFT)
	_p_name.clip_text = true
	_p_name.add_theme_color_override("font_color", Color("#F0DDA0"))
	col.add_child(_p_name)
	_p_level = _outlined_label(Vector2(56, 20), 13, HORIZONTAL_ALIGNMENT_RIGHT)
	_p_level.position.x = XP_W - 90 + 4
	col.add_child(_p_level)
	_combat_mark = Control.new()
	_combat_mark.custom_minimum_size = Vector2(20, 20)
	_combat_mark.size = Vector2(20, 20)
	_combat_mark.position = Vector2(XP_W - 22, 1)
	_combat_mark.mouse_filter = Control.MOUSE_FILTER_PASS
	_combat_mark.tooltip_text = "In combat: HP regenerates slowly.\nOut of combat it regenerates much faster."
	_combat_mark.draw.connect(_draw_combat_mark)
	col.add_child(_combat_mark)
	var back := _bar_back(Vector2(XP_W, 22))
	back.position.y = 24
	col.add_child(back)
	_hp_fill = ColorRect.new()
	_hp_fill.color = Color(0.75, 0.12, 0.1)
	_hp_fill.size = Vector2(XP_W, 22)
	_hp_fill.mouse_filter = Control.MOUSE_FILTER_IGNORE
	back.add_child(_hp_fill)
	_hp_text = _outlined_label(Vector2(XP_W, 22), 13, HORIZONTAL_ALIGNMENT_CENTER)
	_hp_text.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	back.add_child(_hp_text)
	_st_back = _bar_back(Vector2(XP_W, 6))
	_st_back.position.y = 50
	col.add_child(_st_back)
	_st_fill = ColorRect.new()
	_st_fill.color = Color(0.9, 0.78, 0.25)
	_st_fill.size = Vector2(XP_W, 6)
	_st_fill.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_st_back.add_child(_st_fill)
	var xp_back := _bar_back(Vector2(XP_W, 12))
	xp_back.position.y = 60
	col.add_child(xp_back)
	_xp_fill = ColorRect.new()
	_xp_fill.color = Color(0.55, 0.35, 0.85)
	_xp_fill.size = Vector2(0, 12)
	_xp_fill.mouse_filter = Control.MOUSE_FILTER_IGNORE
	xp_back.add_child(_xp_fill)
	_xp_text = Label.new()
	_xp_text.size = Vector2(XP_W, 12)
	_xp_text.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_xp_text.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	_xp_text.add_theme_font_size_override("font_size", 9)
	_xp_text.add_theme_color_override("font_outline_color", Color.BLACK)
	_xp_text.add_theme_constant_override("outline_size", 3)
	xp_back.add_child(_xp_text)


func _bar_back(size: Vector2) -> ColorRect:
	var back := ColorRect.new()
	back.color = Color(0.03, 0.03, 0.04, 0.9)
	back.size = size
	back.custom_minimum_size = size
	back.mouse_filter = Control.MOUSE_FILTER_IGNORE
	return back


func _draw_combat_mark() -> void:
	var c := Vector2(10, 10)
	if _in_combat:
		for k in [-1.0, 1.0]:
			_combat_mark.draw_line(c + Vector2(-7 * k, 7), c + Vector2(7 * k, -7), COMBAT_COLOR, 2.5)
			_combat_mark.draw_line(c + Vector2(-5 * k, 3), c + Vector2(-2 * k, 6), COMBAT_COLOR, 2.0)
	else:
		_combat_mark.draw_circle(c, 4.0, CALM_COLOR)


static func _box(bg: Color, border: Color, radius: int, width: int, margin: int = 0) -> StyleBoxFlat:
	var sb := StyleBoxFlat.new()
	sb.bg_color = bg
	sb.border_color = border
	sb.set_border_width_all(width)
	sb.set_corner_radius_all(radius)
	sb.set_content_margin_all(margin)
	return sb


func _build_hotbar(root: Control) -> void:
	var back := PanelContainer.new()
	back.mouse_filter = Control.MOUSE_FILTER_IGNORE
	back.add_theme_stylebox_override("panel", _box(Color(0.05, 0.05, 0.07, 0.7), GOLD_DIM, 6, 2, 6))
	root.add_child(back)
	var bar := HBoxContainer.new()
	bar.mouse_filter = Control.MOUSE_FILTER_IGNORE
	bar.add_theme_constant_override("separation", 6)
	back.add_child(bar)
	_auto_panel = _slot(AUTO_KEY, "auto_attack", "", "Auto-attack")
	_auto_border = _slots.back().border
	_slots.pop_back()
	_auto_panel.tooltip_text = "Auto-attack [%s]\nAttacks the selected enemy at your weapon's pace." % AUTO_KEY
	bar.add_child(_auto_panel)
	for i in _combat.abilities.size():
		var ab: String = _combat.abilities[i]
		var title := GameData.ability_name(ab)
		var slot := _slot(ABILITY_KEY_LABELS[i], ab, ab, title)
		slot.tooltip_text = slot_tooltip(title, ABILITY_KEY_LABELS[i], GameData.abilities().get(ab, {}))
		bar.add_child(slot)
	back.set_anchors_and_offsets_preset(Control.PRESET_CENTER_BOTTOM, Control.PRESET_MODE_MINSIZE, 12)
	set_auto(false, false)


## Target frame (top centre): a panel with name, level, elite / boss marker, HP bar with numbers and the reason the auto-attack waits.
func _build_target(root: Control) -> void:
	_target_box = PanelContainer.new()
	_target_box.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_target_box.visible = false
	_target_box.anchor_left = 0.5
	_target_box.anchor_right = 0.5
	_target_box.offset_left = -TARGET_W / 2.0
	_target_box.offset_right = TARGET_W / 2.0
	_target_box.offset_top = 12.0
	_target_box.add_theme_stylebox_override("panel", _box(PANEL_BG, GOLD_DIM, 4, 2, 8))
	root.add_child(_target_box)
	var col := Control.new()
	col.custom_minimum_size = Vector2(TARGET_BAR_W, 66)
	col.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_target_box.add_child(col)
	_t_name = _outlined_label(Vector2(TARGET_BAR_W - 110, 22), 16, HORIZONTAL_ALIGNMENT_LEFT)
	_t_name.clip_text = true
	col.add_child(_t_name)
	_t_level = _outlined_label(Vector2(48, 22), 13, HORIZONTAL_ALIGNMENT_RIGHT)
	_t_level.position.x = TARGET_BAR_W - 110 + 2
	_t_level.add_theme_color_override("font_color", Color(0.85, 0.85, 0.9))
	col.add_child(_t_level)
	_t_tag = _outlined_label(Vector2(58, 22), 12, HORIZONTAL_ALIGNMENT_RIGHT)
	_t_tag.position.x = TARGET_BAR_W - 58
	col.add_child(_t_tag)
	var back := _bar_back(Vector2(TARGET_BAR_W, 22))
	back.position.y = 26
	col.add_child(back)
	_t_fill = ColorRect.new()
	_t_fill.color = HOSTILE_BAR
	_t_fill.size = Vector2(TARGET_BAR_W, 22)
	_t_fill.mouse_filter = Control.MOUSE_FILTER_IGNORE
	back.add_child(_t_fill)
	_t_hp = _outlined_label(Vector2(TARGET_BAR_W, 22), 13, HORIZONTAL_ALIGNMENT_CENTER)
	_t_hp.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	back.add_child(_t_hp)
	_t_status = _outlined_label(Vector2(TARGET_BAR_W, 16), 12, HORIZONTAL_ALIGNMENT_CENTER)
	_t_status.position.y = 50
	col.add_child(_t_status)


func _outlined_label(box: Vector2, font_size: int, align: HorizontalAlignment) -> Label:
	var l := Label.new()
	l.size = box
	l.horizontal_alignment = align
	l.mouse_filter = Control.MOUSE_FILTER_IGNORE
	l.add_theme_font_size_override("font_size", font_size)
	l.add_theme_color_override("font_outline_color", Color.BLACK)
	l.add_theme_constant_override("outline_size", 5)
	return l


## Shows the selected entity: {name, level (0 = unknown), rank, hp, hp_max, hostile, auto, pause}; {} hides the frame.
func set_target(info: Dictionary) -> void:
	_target_box.visible = not info.is_empty()
	if info.is_empty():
		return
	var level := int(info.get("level", 0))
	_t_name.text = str(info.name)
	_t_level.text = "Lv %d" % level if level > 0 else ""
	var hostile := bool(info.get("hostile", false))
	var rank := str(info.get("rank", ""))
	_t_fill.color = HOSTILE_BAR if hostile else FRIENDLY_BAR
	var hp_max := maxi(int(info.get("hp_max", 1)), 1)
	_t_fill.size.x = TARGET_BAR_W * clampf(float(info.hp) / float(hp_max), 0.0, 1.0)
	_t_hp.text = "%d / %d" % [int(info.hp), hp_max] if hostile or int(info.hp_max) > 1 else ""
	_t_tag.text = {"elite": "ELITE", "boss": "BOSS"}.get(rank, "")
	var accent := ELITE_COLOR if rank == "elite" else (BOSS_COLOR if rank == "boss" else (GOLD_DIM if hostile else BLUE))
	_t_tag.add_theme_color_override("font_color", accent)
	_target_box.add_theme_stylebox_override("panel", _box(PANEL_BG, accent, 4, 3 if rank != "" else 2, 8))
	_t_status.text = PAUSE_TEXTS.get(str(info.get("pause", "")), "") if bool(info.get("auto", false)) else ""
	_t_status.add_theme_color_override("font_color", AMBER)


func target_text() -> String:
	if not _target_box.visible:
		return ""
	return _t_name.text + ("  " + _t_level.text if _t_level.text != "" else "")


func target_status() -> String:
	return _t_status.text if _target_box.visible else ""


## Auto-attack slot: a glowing gold border while the switch is on, amber while it waits for range / facing, dim when off.
func set_auto(on: bool, paused: bool) -> void:
	_auto_on = on
	var color := GOLD_DIM
	var glow := 0
	if on:
		color = AMBER if paused else Color(1.0, 0.86, 0.35)
		glow = 7
	_auto_panel.modulate = Color(1, 1, 1) if on else GREYED
	var sb := _box(Color(0, 0, 0, 0), color, 5, 3 if on else 2)
	sb.shadow_color = Color(color.r, color.g, color.b, 0.75)
	sb.shadow_size = glow
	_auto_border.add_theme_stylebox_override("panel", sb)


func auto_lit() -> bool:
	return _auto_on


## Per-slot refusal reason from the local use rules ("" usable); target / range grey the slot out.
func set_bar_blocks(blocks: Array) -> void:
	for i in _slots.size():
		var reason: String = blocks[i] if i < blocks.size() else ""
		_slots[i].panel.modulate = GREYED if reason in ["target", "range"] else Color(1, 1, 1)


func slot_greyed(index: int) -> bool:
	return _slots[index].panel.modulate == GREYED


func bar_size() -> int:
	return _slots.size()


## Hover text of a hotbar slot: name, hotkey, cooldown, range, area, cast time and the effects when known.
static func slot_tooltip(title: String, key: String, spec: Dictionary) -> String:
	var t := "%s [%s]" % [title, key]
	if spec.has("cooldown_s"):
		t += "\nCooldown: %s s" % str(snappedf(float(spec.cooldown_s), 0.1))
	if spec.has("cost"):
		t += "\nCost: %s" % str(spec.cost)
	if float(spec.get("range", 0.0)) > 0.0:
		t += "\nRange: %s m" % str(snappedf(float(spec.range), 0.1))
	if float(spec.get("radius", 0.0)) > 0.0:
		t += "\nArea: radius %s m" % str(snappedf(float(spec.radius), 0.1))
	if float(spec.get("cast_time_s", 0.0)) > 0.0:
		t += "\nCast time: %s s" % str(snappedf(float(spec.cast_time_s), 0.1))
	if spec.has("heal_pct"):
		t += "\nHeals %d%% of max HP" % roundi(float(spec.heal_pct) * 100.0)
	for e in spec.get("effects", []):
		match str(e.get("type", "")):
			"stun":
				t += "\nStuns for %s s" % str(snappedf(float(e.get("duration_s", 0.0)), 0.1))
			"knockback":
				t += "\nKnocks back %s m" % str(snappedf(float(e.get("distance_m", 0.0)), 0.1))
	return t


## One hotbar slot: painted icon, radial cooldown, seconds, key number in the corner and a border panel (the glow of the auto slot).
func _slot(key: String, icon_id: String, ab: String, title: String) -> Control:
	var p := Control.new()
	p.custom_minimum_size = Vector2(SLOT, SLOT)
	p.mouse_filter = Control.MOUSE_FILTER_PASS
	var path := ICON_DIR % icon_id
	var icon := TextureRect.new()
	icon.set_anchors_preset(Control.PRESET_FULL_RECT)
	icon.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	icon.stretch_mode = TextureRect.STRETCH_SCALE
	icon.mouse_filter = Control.MOUSE_FILTER_IGNORE
	if ResourceLoader.exists(path):
		icon.texture = load(path)
	else:
		var fallback := _outlined_label(Vector2(SLOT, SLOT), 11, HORIZONTAL_ALIGNMENT_CENTER)
		fallback.text = title.left(4)
		fallback.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
		p.add_child(fallback)
	p.add_child(icon)
	var pie := CooldownPie.new()
	pie.set_anchors_preset(Control.PRESET_FULL_RECT)
	p.add_child(pie)
	var border := Panel.new()
	border.set_anchors_preset(Control.PRESET_FULL_RECT)
	border.mouse_filter = Control.MOUSE_FILTER_IGNORE
	border.add_theme_stylebox_override("panel", _box(Color(0, 0, 0, 0), GOLD_DIM, 5, 2))
	p.add_child(border)
	var time := _outlined_label(Vector2(SLOT, SLOT), 17, HORIZONTAL_ALIGNMENT_CENTER)
	time.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	time.add_theme_color_override("font_color", Color(1, 1, 1))
	p.add_child(time)
	var chip := Panel.new()
	chip.position = Vector2(3, 3)
	chip.size = Vector2(16, 16)
	chip.mouse_filter = Control.MOUSE_FILTER_IGNORE
	chip.add_theme_stylebox_override("panel", _box(Color(0.03, 0.03, 0.05, 0.85), GOLD_DIM, 3, 1))
	p.add_child(chip)
	var key_l := Label.new()
	key_l.text = key
	key_l.size = Vector2(16, 16)
	key_l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	key_l.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	key_l.add_theme_font_size_override("font_size", 11)
	key_l.add_theme_color_override("font_color", Color(1, 0.9, 0.5))
	chip.add_child(key_l)
	_slots.append({"ab": ab, "pie": pie, "time": time, "panel": p, "border": border})
	return p
