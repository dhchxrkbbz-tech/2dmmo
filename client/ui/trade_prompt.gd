class_name TradePrompt
extends PanelContainer
## Top-centre toast for an incoming trade request with Accept / Decline; expires after 30 s.

var toast: Callable  ## (text) -> void
var _net: Node
var _trade: TradeState
var _label: Label
var _accept: Button


func setup(net: Node, trade: TradeState) -> void:
	_net = net
	_trade = trade
	visible = false
	mouse_filter = Control.MOUSE_FILTER_STOP
	var box := VBoxContainer.new()
	add_child(box)
	_label = Label.new()
	box.add_child(_label)
	var row := HBoxContainer.new()
	row.alignment = BoxContainer.ALIGNMENT_CENTER
	box.add_child(row)
	_accept = Button.new()
	_accept.text = "Accept"
	_accept.pressed.connect(accept)
	row.add_child(_accept)
	var no := Button.new()
	no.text = "Decline"
	no.pressed.connect(decline)
	row.add_child(no)
	set_anchors_and_offsets_preset(Control.PRESET_CENTER_TOP, Control.PRESET_MODE_MINSIZE, 80)
	trade.request_received.connect(_on_request)
	trade.request_cleared.connect(func() -> void: visible = false)


func accept() -> void:
	_answer("trade_accept")


func decline() -> void:
	_answer("trade_decline")


func _answer(t: String) -> void:
	if _trade.request.is_empty():
		return
	Sfx.play("ui_click")
	_net.request_errors(t, {"from_id": _trade.request.from_id}, func(e: Dictionary) -> void:
		var code := str(e.get("code", ""))
		if toast.is_valid():
			toast.call(TradeWindow.ERRORS.get(code, ErrorText.readable(code, str(e.get("msg", ""))))))
	_trade.clear_request()


func _on_request(_id: int, from_name: String) -> void:
	_label.text = "%s wants to trade." % from_name
	_accept.disabled = _trade.active
	visible = true
	Sfx.play("ui_open")


func _process(_delta: float) -> void:
	if visible and _trade.request_expired():
		_trade.clear_request()
