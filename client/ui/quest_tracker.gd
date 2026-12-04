class_name QuestTracker
extends RichTextLabel
## HUD list of tracked quests (top right, under the minimap and zone label) with live objective progress.

var _quests: QuestState


func setup(quests: QuestState) -> void:
	_quests = quests
	bbcode_enabled = true
	fit_content = true
	scroll_active = false
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	custom_minimum_size.x = 280
	add_theme_font_size_override("normal_font_size", 14)
	add_theme_color_override("font_outline_color", Color.BLACK)
	add_theme_constant_override("outline_size", 4)
	set_anchors_and_offsets_preset(Control.PRESET_TOP_RIGHT, Control.PRESET_MODE_MINSIZE, 16)
	offset_top = MapView.MINI_SIZE.y + 52.0
	grow_horizontal = Control.GROW_DIRECTION_BEGIN
	quests.changed.connect(refresh)
	refresh()


func refresh() -> void:
	var blocks := []
	for id in _quests.tracked:
		blocks.append(_quests.tracker_bbcode(id))
	text = "\n\n".join(blocks)
	visible = not blocks.is_empty()
