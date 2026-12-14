class_name Hud
extends CanvasLayer
## In-world HUD: auto-attack toggle and ability bar (cooldown wipes, greyed when unusable), target frame, own HP bar. Purely display.

const SLOT := 56.0
const AUTO_KEY := "1"
const ABILITY_KEY_LABELS := ["2", "3", "4", "5", "6", "7", "8", "9"]
const GREYED := Color(0.45, 0.45, 0.5, 0.8)
const TARGET_W := 300.0
const PAUSE_TEXTS := {"range": "Auto-attack paused: out of range", "los": "Auto-attack paused: no line of sight",
	"facing": "Auto-attack paused: turn to face the target", "target": "Auto-attack paused: cannot attack this target"}
const HOSTILE_BAR := Color(0.75, 0.12, 0.1)
const FRIENDLY_BAR := Color(0.25, 0.6, 0.9)
const XP_W := 240.0

var _slots: Array = []  ## {ab, cd, time, panel}
var _auto_panel: Panel
var _auto_label: Label
var _target_box: Control
var _t_name: Label
var _t_fill: ColorRect
var _t_hp: Label
var _t_status: Label
var _t_tag: Label
var _hp_fill: ColorRect
var _hp_text: Label
var _st_back: ColorRect
var _st_fill: ColorRect
var _st_alpha := 0.0
var _dead: Label
var _xp_fill: ColorRect
var _xp_text: Label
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
	_build_hp(root)
	_build_xp(root)
	_build_stamina(root)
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
		s.cd.size.y = SLOT * frac
		s.cd.position.y = SLOT - s.cd.size.y
		s.time.text = "%.1f" % (_combat.remaining_ticks(ab, now_tick) / CombatState.TICK_RATE) if frac > 0.0 else ""
	var frac_hp := clampf(float(hp) / float(maxi(hp_max, 1)), 0.0, 1.0)
	_hp_fill.size.x = 240.0 * frac_hp
	_hp_text.text = "%d / %d" % [hp, hp_max]
	_dead.visible = dead


## Slim stamina bar above the XP bar; visible only while below max or draining, fades out when full.
func set_stamina(frac: float, active: bool, dt: float) -> void:
	_st_fill.size.x = XP_W * frac
	var want := 1.0 if active or frac < 0.999 else 0.0
	_st_alpha = move_toward(_st_alpha, want, dt * (6.0 if want > _st_alpha else 1.5))
	_st_back.modulate.a = _st_alpha
	_st_fill.color = Color(0.85, 0.35, 0.2) if frac < 0.2 else Color(0.9, 0.78, 0.25)


func stamina_alpha() -> float:
	return _st_alpha


func _build_stamina(root: Control) -> void:
	_st_back = ColorRect.new()
	_st_back.color = Color(0.1, 0.1, 0.1, 0.85)
	_st_back.custom_minimum_size = Vector2(XP_W, 6)
	_st_back.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_st_back.modulate.a = 0.0
	root.add_child(_st_back)
	_st_fill = ColorRect.new()
	_st_fill.color = Color(0.9, 0.78, 0.25)
	_st_fill.size = Vector2(XP_W, 6)
	_st_fill.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_st_back.add_child(_st_fill)
	_st_back.set_anchors_and_offsets_preset(Control.PRESET_BOTTOM_LEFT, Control.PRESET_MODE_MINSIZE, 16)
	_st_back.position.y -= 46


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
	_xp_text.text = "Lv %d  MAX" % level if xp_next <= 0 else "Lv %d  %d / %d XP" % [level, xp, xp_next]


func _build_xp(root: Control) -> void:
	var back := ColorRect.new()
	back.color = Color(0.1, 0.1, 0.1, 0.85)
	back.custom_minimum_size = Vector2(XP_W, 12)
	back.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.add_child(back)
	_xp_fill = ColorRect.new()
	_xp_fill.color = Color(0.55, 0.35, 0.85)
	_xp_fill.size = Vector2(0, 12)
	_xp_fill.mouse_filter = Control.MOUSE_FILTER_IGNORE
	back.add_child(_xp_fill)
	_xp_text = Label.new()
	_xp_text.size = Vector2(XP_W, 12)
	_xp_text.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_xp_text.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	_xp_text.add_theme_font_size_override("font_size", 10)
	back.add_child(_xp_text)
	back.set_anchors_and_offsets_preset(Control.PRESET_BOTTOM_LEFT, Control.PRESET_MODE_MINSIZE, 16)
	back.position.y -= 28


func _build_hotbar(root: Control) -> void:
	var bar := HBoxContainer.new()
	bar.mouse_filter = Control.MOUSE_FILTER_IGNORE
	bar.add_theme_constant_override("separation", 6)
	root.add_child(bar)
	_auto_panel = _slot(AUTO_KEY, "Auto", "")
	_auto_panel.mouse_filter = Control.MOUSE_FILTER_PASS
	_auto_panel.tooltip_text = "Auto-attack [%s]\nAttacks the selected enemy at your weapon's pace." % AUTO_KEY
	_auto_label = _slots.back().time
	_slots.pop_back()
	bar.add_child(_auto_panel)
	for i in _combat.abilities.size():
		var ab: String = _combat.abilities[i]
		var title := GameData.ability_name(ab)
		var slot := _slot(ABILITY_KEY_LABELS[i], title, ab)
		slot.mouse_filter = Control.MOUSE_FILTER_PASS
		slot.tooltip_text = slot_tooltip(title, ABILITY_KEY_LABELS[i], GameData.abilities().get(ab, {}))
		bar.add_child(slot)
	bar.set_anchors_and_offsets_preset(Control.PRESET_CENTER_BOTTOM, Control.PRESET_MODE_MINSIZE, 16)


## Target frame (top centre): name, level, elite / boss tag, HP bar and the reason the auto-attack waits.
func _build_target(root: Control) -> void:
	_target_box = Control.new()
	_target_box.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_target_box.visible = false
	_target_box.anchor_left = 0.5
	_target_box.anchor_right = 0.5
	_target_box.offset_left = -TARGET_W / 2.0
	_target_box.offset_right = TARGET_W / 2.0
	_target_box.offset_top = 100.0
	root.add_child(_target_box)
	var back := ColorRect.new()
	back.color = Color(0.08, 0.08, 0.1, 0.85)
	back.size = Vector2(TARGET_W, 20)
	back.position.y = 22
	back.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_target_box.add_child(back)
	_t_fill = ColorRect.new()
	_t_fill.color = HOSTILE_BAR
	_t_fill.size = Vector2(TARGET_W, 20)
	_t_fill.mouse_filter = Control.MOUSE_FILTER_IGNORE
	back.add_child(_t_fill)
	_t_hp = Label.new()
	_t_hp.size = Vector2(TARGET_W, 20)
	_t_hp.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_t_hp.add_theme_font_size_override("font_size", 12)
	back.add_child(_t_hp)
	_t_name = _outlined_label(Vector2(TARGET_W - 70, 22), 16, HORIZONTAL_ALIGNMENT_LEFT)
	_target_box.add_child(_t_name)
	_t_tag = _outlined_label(Vector2(70, 22), 14, HORIZONTAL_ALIGNMENT_RIGHT)
	_t_tag.position.x = TARGET_W - 70
	_target_box.add_child(_t_tag)
	_t_status = _outlined_label(Vector2(TARGET_W, 18), 13, HORIZONTAL_ALIGNMENT_CENTER)
	_t_status.position.y = 44
	_target_box.add_child(_t_status)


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
	_t_name.text = str(info.name) + ("  Lv %d" % level if level > 0 else "")
	var hostile := bool(info.get("hostile", false))
	_t_fill.color = HOSTILE_BAR if hostile else FRIENDLY_BAR
	var hp_max := maxi(int(info.get("hp_max", 1)), 1)
	_t_fill.size.x = TARGET_W * clampf(float(info.hp) / float(hp_max), 0.0, 1.0)
	_t_hp.text = "%d / %d" % [int(info.hp), hp_max] if hostile or int(info.hp_max) > 1 else ""
	_t_tag.text = {"elite": "Elite", "boss": "Boss"}.get(str(info.get("rank", "")), "")
	_t_tag.add_theme_color_override("font_color", Color(1.0, 0.78, 0.2) if str(info.get("rank", "")) == "elite" else Color(1.0, 0.4, 0.3))
	_t_status.text = PAUSE_TEXTS.get(str(info.get("pause", "")), "") if bool(info.get("auto", false)) else ""
	_t_status.add_theme_color_override("font_color", Color(1.0, 0.7, 0.3))


func target_text() -> String:
	return _t_name.text if _target_box.visible else ""


func target_status() -> String:
	return _t_status.text if _target_box.visible else ""


## Auto-attack slot: lit while the switch is on (amber while it waits for range / facing), dark when off.
func set_auto(on: bool, paused: bool) -> void:
	_auto_panel.modulate = Color(1, 1, 1) if on and not paused else (Color(1.0, 0.75, 0.4) if on else GREYED)
	_auto_label.text = "ON" if on else ""


func auto_lit() -> bool:
	return _auto_label.text == "ON"


## Per-slot refusal reason from the local use rules ("" usable); target / range grey the slot out.
func set_bar_blocks(blocks: Array) -> void:
	for i in _slots.size():
		var reason: String = blocks[i] if i < blocks.size() else ""
		_slots[i].panel.modulate = GREYED if reason in ["target", "range"] else Color(1, 1, 1)


func slot_greyed(index: int) -> bool:
	return _slots[index].panel.modulate == GREYED


func bar_size() -> int:
	return _slots.size()


## Hover text of a hotbar slot: name, hotkey and cooldown when known.
static func slot_tooltip(title: String, key: String, spec: Dictionary) -> String:
	var t := "%s [%s]" % [title, key]
	if spec.has("cooldown_s"):
		t += "\nCooldown: %s s" % str(snappedf(float(spec.cooldown_s), 0.1))
	return t


func _slot(key: String, title: String, ab: String) -> Panel:
	var p := _panel(Vector2(SLOT, SLOT))
	var name_l := Label.new()
	name_l.text = title
	name_l.size = Vector2(SLOT, SLOT)
	name_l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	name_l.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	name_l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	name_l.add_theme_font_size_override("font_size", 10)
	p.add_child(name_l)
	var cd := ColorRect.new()
	cd.color = Color(0, 0, 0, 0.65)
	cd.mouse_filter = Control.MOUSE_FILTER_IGNORE
	cd.size = Vector2(SLOT, 0)
	p.add_child(cd)
	var key_l := Label.new()
	key_l.text = key
	key_l.position = Vector2(3, 0)
	key_l.add_theme_font_size_override("font_size", 11)
	key_l.add_theme_color_override("font_color", Color(1, 0.9, 0.5))
	p.add_child(key_l)
	var time := Label.new()
	time.size = Vector2(SLOT, SLOT)
	time.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	time.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	time.add_theme_font_size_override("font_size", 16)
	p.add_child(time)
	_slots.append({"ab": ab, "cd": cd, "time": time, "panel": p})
	return p


func _panel(size: Vector2) -> Panel:
	var p := Panel.new()
	p.custom_minimum_size = size
	p.mouse_filter = Control.MOUSE_FILTER_IGNORE
	return p


func _build_hp(root: Control) -> void:
	var back := ColorRect.new()
	back.color = Color(0.1, 0.1, 0.1, 0.85)
	back.custom_minimum_size = Vector2(240, 22)
	back.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.add_child(back)
	_hp_fill = ColorRect.new()
	_hp_fill.color = Color(0.75, 0.12, 0.1)
	_hp_fill.size = Vector2(240, 22)
	_hp_fill.mouse_filter = Control.MOUSE_FILTER_IGNORE
	back.add_child(_hp_fill)
	_hp_text = Label.new()
	_hp_text.size = Vector2(240, 22)
	_hp_text.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_hp_text.add_theme_font_size_override("font_size", 13)
	back.add_child(_hp_text)
	back.set_anchors_and_offsets_preset(Control.PRESET_BOTTOM_LEFT, Control.PRESET_MODE_MINSIZE, 16)
