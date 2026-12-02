class_name CharSelect
extends ScreenBase
## Lists the account's characters, creates new ones, enters the world.

signal entered(world_enter: Dictionary)
signal logged_out

const CLASSES := {"warrior": "Warrior", "ranger": "Ranger", "cleric": "Cleric"}
const MAX_CHARS := 4

var chars: Array = []
var _list: VBoxContainer
var _name: LineEdit
var _class: OptionButton
var _create_box: VBoxContainer
var _busy := false


func _ready() -> void:
	var box := _build_frame("Characters")
	_list = VBoxContainer.new()
	_list.add_theme_constant_override("separation", 6)
	box.add_child(_list)
	_create_box = VBoxContainer.new()
	_create_box.add_theme_constant_override("separation", 6)
	box.add_child(_create_box)
	var sub := Label.new()
	sub.text = "Create a character"
	_create_box.add_child(sub)
	_name = _add_field(_create_box, "Name")
	_name.text_submitted.connect(func(_t: String) -> void: _create_from_form())
	_class = OptionButton.new()
	for id in CLASSES:
		_class.add_item(CLASSES[id])
		_class.set_item_metadata(_class.item_count - 1, id)
	_create_box.add_child(_class)
	_add_button(_create_box, "Create", _create_from_form)
	_add_status(box)
	_add_button(box, "Log out", func() -> void: logged_out.emit())
	refresh()


func _create_from_form() -> void:
	create(_name.text.strip_edges(), str(_class.get_item_metadata(_class.selected)))


func refresh() -> void:
	Net.request("char_list", {}, func(t: String, d: Dictionary) -> void:
		if _reply_error(t, d):
			return
		chars = d.get("chars", [])
		_rebuild_list())


func _rebuild_list() -> void:
	for c in _list.get_children():
		c.queue_free()
	for ch in chars:
		var b := Button.new()
		var cls: String = CLASSES.get(ch.get("class", ""), str(ch.get("class", "")))
		b.text = "%s  -  %s, level %d" % [ch.name, cls, int(ch.get("level", 1))]
		var id := int(ch.id)
		b.pressed.connect(func() -> void: enter(id))
		_list.add_child(b)
	if chars.is_empty():
		var l := Label.new()
		l.text = "No characters yet."
		_list.add_child(l)
	_create_box.visible = chars.size() < MAX_CHARS


func validate_name(n: String) -> String:
	if RegEx.create_from_string("^[A-Za-z][A-Za-z0-9]{2,15}$").search(n) == null:
		return "Name must be 3-16 characters, start with a letter, letters and digits only."
	return ""


func create(char_name: String, cls: String) -> void:
	var problem := validate_name(char_name)
	if problem != "":
		show_error(problem)
		return
	if _busy:
		return
	_busy = true
	Net.request("char_create", {"name": char_name, "class": cls}, func(t: String, d: Dictionary) -> void:
		_busy = false
		if _reply_error(t, d):
			return
		chars.append(d.char)
		_name.text = ""
		show_info("Character created.")
		_rebuild_list())


func enter(char_id: int) -> void:
	if _busy:
		return
	_busy = true
	show_info("Entering world...")
	Net.request("enter_world", {"char_id": char_id}, func(t: String, d: Dictionary) -> void:
		_busy = false
		if _reply_error(t, d):
			return
		entered.emit(d))
