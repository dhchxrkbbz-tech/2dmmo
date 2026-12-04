extends SceneTree
## Unit test: dispatcher robustness, in-memory credentials, reconnect policy and ConnectionGuard flow.
## godot --headless --path client -s res://tests/robust_test.gd

class Listener extends Node:
	func on(_d: Dictionary) -> void:
		pass


class FakeNet extends Node:
	signal disconnected(code: int, reason: String)
	signal connected
	signal server_error(code: String, msg: String, rid: int)
	var intentional_close := false
	var creds := true
	var script_results: Array = []  ## per connect_to_server call: "fail" | "ok" | "hang"
	var calls := 0
	var relogin_ok := true

	func connect_to_server(_url: String = "") -> Error:
		calls += 1
		match script_results.pop_front() if not script_results.is_empty() else "hang":
			"fail":
				disconnected.emit.call_deferred(-1, "")
			"ok":
				connected.emit.call_deferred()
		return OK

	func abort() -> void:
		pass

	func is_ready() -> bool:
		return false

	func has_credentials() -> bool:
		return creds

	func relogin(cb: Callable) -> void:
		cb.call("login_ok" if relogin_ok else "error", {})


var _fails := 0
var _restored := 0
var _login_texts: Array = []


func _init() -> void:
	_run.call_deferred()


func _check(ok: bool, what: String) -> void:
	print(("PASS " if ok else "FAIL ") + what)
	if not ok:
		_fails += 1


func _guard(net: FakeNet) -> Array:
	var dialog := ConnectionDialog.new()
	root.add_child(dialog)
	var g := ConnectionGuard.new()
	root.add_child(g)
	g.delay_scale = 0.01
	g.setup(net, dialog)
	g.session_restored.connect(func() -> void: _restored += 1)
	g.login_required.connect(func(t: String) -> void: _login_texts.append(t))
	return [g, dialog]


func _wait(sec: float) -> void:
	await create_timer(sec).timeout


func _run() -> void:
	var net := NetClient.new()
	root.add_child(net)
	var seen := []
	net.on("known", func(d: Dictionary) -> void: seen.append(d))
	var dead := Listener.new()
	net.on("freed", dead.on)
	dead.free()
	var once := func(_d: Dictionary) -> void: pass
	net.on("known", once)
	net.on("known", func(_d: Dictionary) -> void: net.off("known", once))
	for text in ["", "not json", "[]", "5", "{}", '{"t": 5}', '{"t": null}', '{"t": "mystery_type", "d": {"x": 1}}', '{"t": "mystery", "d": 7, "rid": {"a": 1}}',
			'{"t": "mystery", "rid": [1]}', '{"t": "error", "d": {"code": [1], "msg": {}}}', '{"t": "hello_ok", "d": {"tick_rate": [20]}}',
			'{"t": "known", "d": {"a": 1}, "rid": "abc"}', '{"t":"freed","d":{}}', '{"t": "known", "d": {"a": 2}}']:
		net._dispatch(text)
	_check(seen.size() == 2 and seen[1].a == 2, "malformed and unknown messages are ignored, known ones still dispatch")
	_check(net.tick_rate == 20, "bad tick_rate keeps the previous value")

	_check(not net.has_credentials(), "no credentials before login")
	net.request("login", {"user": "bob", "pass": "pw123456"}, func(_t: String, _d: Dictionary) -> void: pass)
	_check(not net.has_credentials(), "credentials not stored before login_ok")
	net._dispatch('{"t":"login_ok","d":{"account_id":1,"token":"x"},"rid":%d}' % (net._next_rid - 1))
	_check(net.has_credentials(), "credentials kept in memory after login_ok")
	net.close()
	_check(not net.has_credentials() and net.intentional_close, "close() forgets them and marks the close intentional")
	_check(not FileAccess.file_exists("user://settings.cfg") or not FileAccess.get_file_as_string("user://settings.cfg").contains("pw123456"), "password is never persisted")

	_check(ReconnectPolicy.delay_for(0) == 1.0 and ReconnectPolicy.delay_for(1) == 2.0 and ReconnectPolicy.delay_for(2) == 4.0 and ReconnectPolicy.delay_for(3) == 8.0 and ReconnectPolicy.MAX_TRIES == 5, "backoff 1, 2, 4, 8 s, 5 tries")
	_check(not ReconnectPolicy.can_retry(4001) and ReconnectPolicy.can_retry(1013), "4001 never auto-reconnects")
	var texts := {}
	for c in [1008, 1009, 1011, 1013, 4001, 1006]:
		texts[ReconnectPolicy.close_text(c)] = true
	_check(texts.size() == 6 and ReconnectPolicy.close_text(1013).contains("full") and ReconnectPolicy.close_text(4001).contains("kicked"), "each close code has its own text")

	var fake := FakeNet.new()
	root.add_child(fake)
	var parts := _guard(fake)
	var guard: ConnectionGuard = parts[0]
	var dialog: ConnectionDialog = parts[1]
	fake.script_results = ["fail", "fail", "ok"]
	fake.disconnected.emit(1013, "")
	await process_frame
	_check(dialog.is_open() and dialog.reason_text().contains("full"), "modal shows the close code meaning")
	await _wait(1.0)
	_check(fake.calls == 3 and _restored == 1 and not dialog.is_open() and not guard.is_reconnecting(), "reconnects after two failures, logs in again, modal closes")
	_check(_login_texts.is_empty(), "restored session goes to character select, not the login screen")

	fake.calls = 0
	fake.script_results = ["fail", "fail", "fail", "fail", "fail", "ok"]
	fake.disconnected.emit(1006, "")
	await _wait(1.0)
	_check(fake.calls == 5 and dialog.is_open() and dialog.status_text().contains("Could not reconnect"), "gives up after 5 tries")
	guard.retry_now()
	await _wait(0.5)
	_check(fake.calls == 6 and _restored == 2 and not dialog.is_open(), "Retry now starts over and succeeds")

	fake.calls = 0
	fake.disconnected.emit(4001, "")
	await _wait(0.3)
	_check(fake.calls == 0 and dialog.is_open() and dialog.reason_text().contains("kicked"), "admin kick: no auto reconnect")
	dialog.hide_dialog()

	var fake2 := FakeNet.new()
	root.add_child(fake2)
	fake2.creds = false
	var parts2 := _guard(fake2)
	fake2.script_results = ["ok"]
	_login_texts.clear()
	fake2.connected.emit()
	_check(_login_texts == [""], "first connect shows the login screen")
	fake2.disconnected.emit(1011, "")
	await _wait(0.5)
	_check(_login_texts.size() == 2 and _login_texts[1].contains("log in again"), "no credentials: back to login after reconnect")

	var fake3 := FakeNet.new()
	root.add_child(fake3)
	var parts3 := _guard(fake3)
	fake3.server_error.emit("PROTO_MISMATCH", "", -1)
	_check(parts3[1].is_open() and parts3[1].reason_text().contains("update"), "PROTO_MISMATCH asks for an update")
	fake3.disconnected.emit(1008, "")
	await _wait(0.2)
	_check(fake3.calls == 0, "no reconnect after PROTO_MISMATCH")
	quit(1 if _fails > 0 else 0)
