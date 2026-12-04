class_name LoginScreen
extends ScreenBase
## Username/password entry; emits `authenticated` after login_ok.

signal authenticated

var _user: LineEdit
var _pass: LineEdit
var _buttons: Array[Button] = []


func _ready() -> void:
	var box := _build_frame("Haelion")
	_user = _add_field(box, "Username")
	_pass = _add_field(box, "Password", true)
	_pass.text_submitted.connect(func(_t: String) -> void: submit(false))
	_user.text_submitted.connect(func(_t: String) -> void: _pass.grab_focus())
	_add_status(box)
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 10)
	box.add_child(row)
	_buttons.append(_add_button(row, "Log in", func() -> void: submit(false)))
	_buttons.append(_add_button(row, "Register", func() -> void: submit(true)))
	for b in _buttons:
		b.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_user.grab_focus()
	var ver := Label.new()
	ver.text = version_text()
	ver.add_theme_font_size_override("font_size", 12)
	ver.modulate = Color(1, 1, 1, 0.6)
	ver.set_anchors_and_offsets_preset(Control.PRESET_BOTTOM_RIGHT, Control.PRESET_MODE_MINSIZE, 8)
	add_child(ver)


static func version_text() -> String:
	return "Haelion %s" % ProjectSettings.get_setting("application/config/version")


func validate(user: String, pw: String) -> String:
	if RegEx.create_from_string("^[A-Za-z0-9_]{3,20}$").search(user) == null:
		return "Username must be 3-20 characters: letters, digits or underscore."
	if pw.length() < 8 or pw.length() > 128:
		return "Password must be 8-128 characters."
	return ""


## Without arguments reads the form fields.
func submit(register: bool, user: String = "", pw: String = "") -> void:
	if user == "" and _user != null:
		user = _user.text.strip_edges()
		pw = _pass.text
	var problem := validate(user, pw)
	if problem != "":
		show_error(problem)
		return
	if not Net.is_ready():
		show_error("Not connected to the server.")
		return
	_set_busy(true)
	show_info("Registering..." if register else "Logging in...")
	Net.request("register" if register else "login", {"user": user, "pass": pw}, _on_reply)


func _on_reply(t: String, d: Dictionary) -> void:
	_set_busy(false)
	if _reply_error(t, d):
		return
	if t == "login_ok":
		authenticated.emit()


func _set_busy(busy: bool) -> void:
	for b in _buttons:
		b.disabled = busy
