class_name PartyInvitePrompt
extends PanelContainer
## Top-centre toast for an incoming party invitation with Accept / Decline; expires after 60 s.

var toast: Callable  ## (text) -> void
var _net: Node
var _party: PartyState
var _label: Label


func setup(party: PartyState, net: Node) -> void:
	_party = party
	_net = net
	visible = false
	mouse_filter = Control.MOUSE_FILTER_STOP
	var box := VBoxContainer.new()
	add_child(box)
	_label = Label.new()
	box.add_child(_label)
	var row := HBoxContainer.new()
	row.alignment = BoxContainer.ALIGNMENT_CENTER
	box.add_child(row)
	var yes := Button.new()
	yes.text = "Accept"
	yes.pressed.connect(accept)
	row.add_child(yes)
	var no := Button.new()
	no.text = "Decline"
	no.pressed.connect(decline)
	row.add_child(no)
	set_anchors_and_offsets_preset(Control.PRESET_CENTER_TOP, Control.PRESET_MODE_MINSIZE, 150)
	party.invited.connect(_on_invite)
	party.invite_cleared.connect(func() -> void: visible = false)


func accept() -> void:
	_answer("party_accept")


func decline() -> void:
	_answer("party_decline")


func _answer(t: String) -> void:
	if _party.invite.is_empty():
		return
	Sfx.play("ui_click")
	_net.request_errors(t, {"party": _party.invite.party}, func(e: Dictionary) -> void:
		var code := str(e.get("code", ""))
		if toast.is_valid():
			toast.call(PartyFrames.ERRORS.get(code, ErrorText.readable(code, str(e.get("msg", ""))))))
	_party.clear_invite()


func _on_invite(_id: int, from_name: String) -> void:
	_label.text = "%s invited you to a party." % from_name
	visible = true
	Sfx.play("ui_open")


func _process(_delta: float) -> void:
	if visible and _party.invite_expired():
		_party.clear_invite()
