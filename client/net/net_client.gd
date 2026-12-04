class_name NetClient
extends Node
## Autoload `Net`: WebSocket connection, hello handshake, message dispatch (docs/PROTOCOL.md).

signal connected  ## emitted after hello_ok
signal disconnected(code: int, reason: String)
signal message(t: String, d: Dictionary)
signal server_error(code: String, msg: String, rid: int)

const PROTO := 1
const CLIENT_ID := "haelion/1.0"
const CLOSE_KICKED := 4001
const ERROR_TTL_MS := 5000
const DEFAULT_URL := "ws://127.0.0.1:7777"

var tick_rate := 20
var codec := JsonCodec.new()
var intentional_close := false  ## close() was called by the client (log out), not a lost connection

var _ws := WebSocketPeer.new()
var _state := WebSocketPeer.STATE_CLOSED
var _ready := false
var _next_rid := 1
var _pending := {}  ## rid -> Callable(t: String, d: Dictionary)
var _expiry := {}  ## rid -> tick (msec) after which an error-only request is forgotten
var _handlers := {}  ## t -> Array[Callable(d: Dictionary)]
var _creds := {}  ## login credentials of this session, memory only (never written to disk)


## Connects to `url`; by default the HAELION_URL environment variable (tests, alternate port) or DEFAULT_URL.
func connect_to_server(url: String = "") -> Error:
	if url == "":
		url = OS.get_environment("HAELION_URL") if OS.has_environment("HAELION_URL") else DEFAULT_URL
	abort()
	intentional_close = false
	_ws = WebSocketPeer.new()
	var err := _ws.connect_to_url(url)
	if err == OK:
		_state = WebSocketPeer.STATE_CONNECTING
	return err


## Client-initiated close (log out / quit): forgets the credentials; `disconnected` still fires.
func close() -> void:
	intentional_close = true
	_creds.clear()
	if _state != WebSocketPeer.STATE_CLOSED:
		_ws.close()


## Drops the socket silently (no `disconnected`), e.g. before a new connection attempt.
func abort() -> void:
	if _state != WebSocketPeer.STATE_CLOSED:
		_ws.close()
	_state = WebSocketPeer.STATE_CLOSED
	_ready = false
	_pending.clear()
	_expiry.clear()


func has_credentials() -> bool:
	return not _creds.is_empty()


## Logs in again with the credentials of this session; `callback(t, d)` as in `request`.
func relogin(callback: Callable) -> void:
	request("login", _creds.duplicate(), callback)


func is_ready() -> bool:
	return _ready


## Subscribe to every message of type `t`.
func on(t: String, handler: Callable) -> void:
	if not _handlers.has(t):
		_handlers[t] = []
	_handlers[t].append(handler)


func off(t: String, handler: Callable) -> void:
	if _handlers.has(t):
		_handlers[t].erase(handler)


func send(t: String, d: Dictionary = {}) -> void:
	_send_raw(t, d, -1)


## Sends with a rid; `callback(t, d)` gets the matching reply (including `error`).
func request(t: String, d: Dictionary, callback: Callable) -> void:
	if (t == "login" or t == "register") and d.has("user") and d.has("pass"):
		var creds := {"user": d.user, "pass": d.pass}
		var inner := callback
		callback = func(rt: String, rd: Dictionary) -> void:
			if rt == "login_ok":
				_creds = creds
			inner.call(rt, rd)
	var rid := _next_rid
	_next_rid += 1
	_pending[rid] = callback
	_send_raw(t, d, rid)


## Sends with a rid for actions whose success arrives as events: only an `error` reply reaches
## `on_error(d)`; the registration is dropped after `ttl_ms`.
func request_errors(t: String, d: Dictionary, on_error: Callable, ttl_ms: int = ERROR_TTL_MS) -> void:
	var rid := _next_rid
	_next_rid += 1
	_pending[rid] = func(rt: String, rd: Dictionary) -> void:
		if rt == "error":
			on_error.call(rd)
	_expiry[rid] = Time.get_ticks_msec() + ttl_ms
	_send_raw(t, d, rid)


func _send_raw(t: String, d: Dictionary, rid: int) -> void:
	if _state != WebSocketPeer.STATE_OPEN:
		push_warning("Net: send '%s' while not connected" % t)
		return
	_ws.send_text(codec.encode(t, d, rid))


func _process(_delta: float) -> void:
	_expire_requests()
	if _state == WebSocketPeer.STATE_CLOSED:
		return
	_ws.poll()
	var s := _ws.get_ready_state()
	if s != _state:
		_state = s
		if s == WebSocketPeer.STATE_OPEN:
			_send_raw("hello", {"proto": PROTO, "client": CLIENT_ID}, -1)
		elif s == WebSocketPeer.STATE_CLOSED:
			_ready = false
			_pending.clear()
			_expiry.clear()
			disconnected.emit(_ws.get_close_code(), _ws.get_close_reason())
			return
	while _state == WebSocketPeer.STATE_OPEN and _ws.get_available_packet_count() > 0:
		_dispatch(_ws.get_packet().get_string_from_utf8())


func _expire_requests() -> void:
	if _expiry.is_empty():
		return
	var now := Time.get_ticks_msec()
	for rid in _expiry.keys():
		if now >= _expiry[rid]:
			_expiry.erase(rid)
			_pending.erase(rid)


func _dispatch(text: String) -> void:
	var msg := codec.decode(text)
	if msg.is_empty():
		push_warning("Net: malformed message")
		return
	var t: String = msg.t
	var d: Dictionary = msg.d
	var rid_v: Variant = msg.get("rid", -1)
	var rid := int(rid_v) if typeof(rid_v) in [TYPE_INT, TYPE_FLOAT] else -1
	if t == "hello_ok":
		var rate: Variant = d.get("tick_rate", tick_rate)
		tick_rate = int(rate) if typeof(rate) in [TYPE_INT, TYPE_FLOAT] and rate > 0 else tick_rate
		_ready = true
		connected.emit()
	elif t == "error":
		server_error.emit(str(d.get("code", "")), str(d.get("msg", "")), rid)
	if rid >= 0 and _pending.has(rid):
		var cb: Callable = _pending[rid]
		_pending.erase(rid)
		_expiry.erase(rid)
		cb.call(t, d)
	for h in _handlers.get(t, []).duplicate():
		if h.is_valid():
			h.call(d)
	message.emit(t, d)
