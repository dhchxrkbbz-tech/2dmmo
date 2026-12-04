class_name ConnectionGuard
extends Node
## Watches the connection: on loss shows the modal, reconnects with backoff (ReconnectPolicy), and
## after a reconnect logs in again if the session's credentials are still in memory. The caller then
## shows the character select (never enters the world by itself) or the login screen.

signal session_restored
signal login_required(text: String)

const CONNECT_TIMEOUT_S := 8.0

var delay_scale := 1.0  ## tests shrink the waits
var _net: Node
var _dialog: ConnectionDialog
var _attempt := 0
var _gen := 0  ## bumped to cancel pending timers
var _reconnecting := false
var _ever_connected := false
var _fatal := false
var _reason := ""
var _lost_in_session := false  ## the connection was lost after having been connected (not a failed first connect)
var _after_connect := ""  ## login-screen text to show once a client-initiated reconnect succeeds


func setup(net: Node, dialog: ConnectionDialog) -> void:
	_net = net
	_dialog = dialog
	net.disconnected.connect(_on_disconnected)
	net.connected.connect(_on_connected)
	net.server_error.connect(_on_server_error)
	dialog.retry_requested.connect(retry_now)
	dialog.quit_requested.connect(func() -> void: get_tree().quit())


## First connection of the session; failures go through the same retry flow as a lost connection.
func start() -> void:
	_fatal = false
	_attempt = 0
	_gen += 1
	if _net.connect_to_server() != OK:
		_on_disconnected(-1, "")


func retry_now() -> void:
	if _fatal:
		return
	_reconnecting = true
	_attempt = 0
	_try()


func is_reconnecting() -> bool:
	return _reconnecting


func attempts() -> int:
	return _attempt


func _on_disconnected(code: int, reason: String) -> void:
	print("[net] disconnected code=%d reason=%s" % [code, reason])
	if _fatal:
		return
	if _net.intentional_close:
		_after_connect = "Logged out."
		login_required.emit("Connecting...")
		start()
		return
	if _reconnecting:
		_schedule_retry()
		return
	_reason = ReconnectPolicy.close_text(code, reason, _ever_connected)
	_lost_in_session = _ever_connected
	_reconnecting = true
	_attempt = 0
	var can_retry := ReconnectPolicy.can_retry(code)
	_dialog.show_lost(_reason, "", can_retry)
	if can_retry:
		_schedule_retry()
	else:
		_reconnecting = false


func _on_connected() -> void:
	_ever_connected = true
	_gen += 1
	var was_reconnecting := _reconnecting
	_reconnecting = false
	_attempt = 0
	_dialog.hide_dialog()
	if was_reconnecting and _net.has_credentials():
		_net.relogin(func(t: String, _d: Dictionary) -> void:
			if t == "login_ok":
				session_restored.emit()
			else:
				login_required.emit("Your session expired. Please log in again."))
		return
	var text := "Reconnected. Please log in again." if was_reconnecting and _lost_in_session else _after_connect
	_after_connect = ""
	login_required.emit(text)


func _on_server_error(code: String, _msg: String, rid: int) -> void:
	if code != "PROTO_MISMATCH" or rid >= 0:
		return
	_fatal = true
	_gen += 1
	_reconnecting = false
	_net.abort()
	_dialog.show_lost(ReconnectPolicy.OUTDATED_TEXT, "", false)


func _schedule_retry() -> void:
	_gen += 1
	if _attempt >= ReconnectPolicy.MAX_TRIES:
		_dialog.show_lost(_reason, "Could not reconnect after %d tries." % ReconnectPolicy.MAX_TRIES, true)
		return
	var delay := ReconnectPolicy.delay_for(_attempt)
	_dialog.show_lost(_reason, "Reconnecting in %d s (attempt %d/%d)..." % [ceili(delay), _attempt + 1, ReconnectPolicy.MAX_TRIES], true)
	var g := _gen
	await get_tree().create_timer(delay * delay_scale).timeout
	if g == _gen:
		_try()


func _try() -> void:
	_gen += 1
	var g := _gen
	_attempt += 1
	_dialog.show_lost(_reason, "Connecting (attempt %d/%d)..." % [_attempt, ReconnectPolicy.MAX_TRIES], true)
	if _net.connect_to_server() != OK:
		_schedule_retry()
		return
	await get_tree().create_timer(CONNECT_TIMEOUT_S * delay_scale).timeout
	if g == _gen and _reconnecting and not _net.is_ready():
		_net.abort()
		_schedule_retry()
