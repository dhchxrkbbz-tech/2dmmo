extends SceneTree
## Unit test: chat command parsing, log cap, formatting, bubble. godot --headless --path client -s res://tests/chat_test.gd

var _fails := 0


func _init() -> void:
	_run.call_deferred()


func _check(ok: bool, what: String) -> void:
	print(("PASS " if ok else "FAIL ") + what)
	if not ok:
		_fails += 1


func _run() -> void:
	var r := ChatState.parse("hello", "say", "")
	_check(r.action == "send" and r.d == {"ch": "say", "text": "hello"}, "plain text goes to the default channel")
	r = ChatState.parse("hello", "party", "")
	_check(r.d.ch == "party", "default channel respected")
	r = ChatState.parse("/g hi all", "say", "")
	_check(r.action == "send" and r.d == {"ch": "global", "text": "hi all"}, "/g sends global")
	r = ChatState.parse("/p", "say", "")
	_check(r.action == "channel" and r.ch == "party", "/p alone switches the default channel")
	r = ChatState.parse("/w Bob  how are you", "say", "")
	_check(r.action == "send" and r.d == {"ch": "whisper", "text": "how are you", "to": "Bob"}, "/w name text")
	r = ChatState.parse("/w Bob", "say", "")
	_check(r.action == "error", "/w without text is a usage error")
	r = ChatState.parse("/r thanks", "say", "")
	_check(r.action == "error", "/r without a previous whisper is an error")
	r = ChatState.parse("/r thanks", "say", "Alice")
	_check(r.d == {"ch": "whisper", "text": "thanks", "to": "Alice"}, "/r replies to the last whisper")
	r = ChatState.parse("/dance", "say", "")
	_check(r.action == "error", "unknown command is an error")
	r = ChatState.parse("   ", "say", "")
	_check(r.action == "none", "blank input ignored")
	r = ChatState.parse("x".repeat(201), "say", "")
	_check(r.action == "error", "over-long message rejected locally")

	var c := ChatState.new()
	c.my_name = "Me"
	c.on_chat({"ch": "whisper", "from": "Alice", "from_id": 7, "text": "psst"})
	_check(c.last_whisper == "Alice", "incoming whisper sets /r target")
	_check(c.char_id_of("ALICE") == 7 and c.char_id_of("nobody") == -1, "char ids remembered by name")
	c.on_chat({"ch": "whisper", "from": "me", "from_id": 1, "text": "yo", "to": "Bob"})
	_check(c.last_whisper == "Alice" and c.lines[1].mine, "own whisper echo does not change /r target")
	_check(ChatState.format_line(c.lines[1], false).contains("To Bob: yo"), "own whisper shown as To")
	_check(ChatState.format_line(c.lines[0], false).contains("From [url=7|Alice]Alice[/url]: psst"), "incoming whisper shown as From, name clickable")
	_check(ChatState.format_line({"ch": "say", "from": "A", "text": "[b]x[/b]"}, false).contains("[lb]b]"), "bbcode escaped")
	for i in 250:
		c.add_system("line %d" % i)
	_check(c.lines.size() == ChatState.MAX_LINES and c.lines[-1].text == "line 249", "log capped at %d lines" % ChatState.MAX_LINES)
	_check(ChatState.error_text("MUTED", "") != "" and ChatState.error_text("PLAYER_OFFLINE", "").contains("online"), "error texts")

	var view := Node3D.new()
	root.add_child(view)
	var b := ChatBubble.show_on(view, "hi")
	var b2 := ChatBubble.show_on(view, "hello again")
	await process_frame
	var n := 0
	for ch in view.get_children():
		if ch is ChatBubble and not ch.is_queued_for_deletion():
			n += 1
	_check(n == 1 and not is_instance_valid(b) and b2.text == "hello again", "one bubble per entity, newest wins")
	quit(1 if _fails > 0 else 0)
