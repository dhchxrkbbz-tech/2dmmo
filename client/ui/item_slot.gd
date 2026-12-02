class_name ItemSlot
extends PanelContainer
## One bag/equipment/trash cell: rarity-colored frame, icon texture when present else a type glyph.
## Drag and drop decisions are delegated to the owner through `can_drop` / `drop` / `activate`.

const CELL := 48.0
const EMPTY_BORDER := Color(0.28, 0.28, 0.3)

var ref := {}  ## {kind:"bag",idx} | {kind:"equip",slot} | {kind:"trash"}
var item: Dictionary = {}
var tooltip_bb := ""
var can_drop: Callable  ## (data: Dictionary, ref: Dictionary) -> bool
var drop: Callable  ## (data: Dictionary, ref: Dictionary) -> void
var activate: Callable  ## (ref: Dictionary) -> void

var _icon: TextureRect
var _glyph: Label
var _count: Label


func _init(slot_ref: Dictionary = {}) -> void:
	ref = slot_ref
	custom_minimum_size = Vector2(CELL, CELL)
	_icon = TextureRect.new()
	_icon.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	_icon.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	_icon.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_icon)
	_glyph = Label.new()
	_glyph.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_glyph.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	_glyph.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_glyph)
	_count = Label.new()
	_count.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	_count.vertical_alignment = VERTICAL_ALIGNMENT_BOTTOM
	_count.add_theme_font_size_override("font_size", 11)
	_count.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_count)
	_paint(EMPTY_BORDER)


## Shows `it` (empty dict = empty cell). `placeholder` is the faint label of an empty cell.
func show_item(it: Dictionary, placeholder: String, tip: String, items: Dictionary = {}) -> void:
	item = it
	tooltip_bb = tip if not it.is_empty() else ""
	tooltip_text = tip if not it.is_empty() else placeholder
	if it.is_empty():
		_icon.texture = null
		_glyph.text = placeholder.left(3)
		_glyph.modulate = Color(1, 1, 1, 0.35)
		_count.text = ""
		_paint(EMPTY_BORDER)
		return
	var path := ItemInfo.icon_path(it)
	_icon.texture = load(path) if ResourceLoader.exists(path) else null
	_glyph.text = "" if _icon.texture != null else ItemInfo.glyph(it, items)
	_glyph.modulate = Color.WHITE
	var parts := []
	if int(it.get("enhance", 0)) > 0:
		parts.append("+%d" % int(it.enhance))
	if int(it.get("qty", 1)) > 1:
		parts.append("x%d" % int(it.qty))
	_count.text = " ".join(parts)
	_paint(ItemInfo.rarity_color(str(it.get("rarity", "common"))))


func _paint(border: Color) -> void:
	var sb := StyleBoxFlat.new()
	sb.bg_color = Color(0.1, 0.1, 0.12, 0.9)
	sb.border_color = border
	sb.set_border_width_all(2)
	sb.set_corner_radius_all(3)
	add_theme_stylebox_override("panel", sb)


func _get_drag_data(_at: Vector2) -> Variant:
	if item.is_empty():
		return null
	var preview := Label.new()
	preview.text = ItemInfo.display_name(item)
	preview.add_theme_color_override("font_color", ItemInfo.rarity_color(str(item.get("rarity", "common"))))
	if is_inside_tree() and get_viewport().gui_is_dragging():
		set_drag_preview(preview)
	else:
		preview.free()
	return {"ref": ref.duplicate(), "item": item}


func _can_drop_data(_at: Vector2, data: Variant) -> bool:
	return data is Dictionary and data.has("ref") and can_drop.is_valid() and can_drop.call(data, ref)


func _drop_data(_at: Vector2, data: Variant) -> void:
	drop.call(data, ref)


func _gui_input(event: InputEvent) -> void:
	if event is InputEventMouseButton and event.pressed and event.button_index == MOUSE_BUTTON_LEFT and event.double_click:
		if activate.is_valid() and not item.is_empty():
			activate.call(ref)


func _make_custom_tooltip(_for_text: String) -> Object:
	if tooltip_bb == "":
		return null
	var label := RichTextLabel.new()
	label.bbcode_enabled = true
	label.fit_content = true
	label.custom_minimum_size = Vector2(250, 0)
	label.text = tooltip_bb
	var box := PanelContainer.new()
	box.add_child(label)
	return box
