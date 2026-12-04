class_name ChatState
extends RefCounted
## Chat log and input-command parsing (docs/PROTOCOL.md 6.11). UI-free so it can be unit tested.

signal line_added(line: Dictionary)

const MAX_LINES := 200
const MAX_TEXT := 200
const COLORS := {
	"say": "F0F0F0",
	"party": "6FA8FF",
	"global": "FFB347",
	"whisper": "FF8AD8",
	"system": "FFE066",
}
const PREFIX := {"say": "[Say]", "party": "[Party]", "global": "[Global]", "whisper": "[Whisper]", "system": "[System]"}
const COMMANDS := {"s": "say", "say": "say", "p": "party", "party": "party", "g": "global", "global": "global"}
const ERROR_TEXTS := {
	"RATE_LIMITED": "You are chatting too fast. Please wait a moment.",
	"PLAYER_OFFLINE": "That player is not online.",
	"NOT_IN_PARTY": "You are not in a party.",
	"MUTED": "You are muted and cannot chat right now.",
	"INVALID_INPUT": "That message could not be sent.",
}

var lines: Array = []
var default_channel := "say"
var last_whisper := ""  ## name of the last player who whispered us, for /r
var my_name := ""
var my_char_id := -1
var char_ids := {}  ## lower-case name -> char id of everybody seen in the log

var _net: Node


func attach(net: Node) -> void:
	_net = net
	net.on("chat", on_chat)


func detach() -> void:
	if _net != null:
		_net.off("chat", on_chat)
		_net = null


func on_chat(d: Dictionary) -> void:
	var ch := str(d.get("ch", "say"))
	var line := {"ch": ch, "from": str(d.get("from", "")), "from_id": int(d.get("from_id", -1)), "text": str(d.get("text", "")), "to": str(d.get("to", ""))}
	if line.from != "" and line.from_id >= 0:
		char_ids[line.from.to_lower()] = line.from_id
	line["mine"] = line.from != "" and line.from.to_lower() == my_name.to_lower()
	if ch == "whisper" and line.from != "" and not line.mine:
		last_whisper = line.from
	add_line(line)


func char_id_of(player_name: String) -> int:
	return int(char_ids.get(player_name.to_lower(), -1))


func add_system(text: String) -> void:
	add_line({"ch": "system", "from": "", "from_id": -1, "text": text, "to": ""})


func add_line(line: Dictionary) -> void:
	line["time"] = Time.get_time_string_from_system().left(5)
	lines.append(line)
	if lines.size() > MAX_LINES:
		lines.pop_front()
	line_added.emit(line)


## Result of an input line: {"action": "send", "d": {...}} | {"action": "channel", "ch": str} |
## {"action": "error", "text": str} | {"action": "none"}.
static func parse(input: String, default_ch: String, last_whisper_from: String) -> Dictionary:
	var text := input.strip_edges()
	if text == "":
		return {"action": "none"}
	if not text.begins_with("/"):
		return _send(default_ch, text, "")
	var parts := text.split(" ", false, 1)
	var cmd := parts[0].substr(1).to_lower()
	var rest := parts[1].strip_edges() if parts.size() > 1 else ""
	if COMMANDS.has(cmd):
		return _send(COMMANDS[cmd], rest, "") if rest != "" else {"action": "channel", "ch": COMMANDS[cmd]}
	if cmd == "w" or cmd == "whisper" or cmd == "t" or cmd == "tell":
		var wp := rest.split(" ", false, 1)
		if wp.size() < 2:
			return {"action": "error", "text": "Usage: /w <name> <message>"}
		return _send("whisper", wp[1], wp[0])
	if cmd == "r" or cmd == "reply":
		if last_whisper_from == "":
			return {"action": "error", "text": "Nobody has whispered you yet."}
		return _send("whisper", rest, last_whisper_from) if rest != "" else {"action": "error", "text": "Usage: /r <message>"}
	return {"action": "error", "text": "Unknown command '/%s'. Use /s /p /g /w /r." % cmd}


static func _send(ch: String, text: String, to: String) -> Dictionary:
	if text.length() > MAX_TEXT:
		return {"action": "error", "text": "Message is too long (max %d characters)." % MAX_TEXT}
	var d := {"ch": ch, "text": text}
	if to != "":
		d["to"] = to
	return {"action": "send", "d": d}


## BBCode for a log line; player-supplied text is escaped.
static func format_line(line: Dictionary, with_time: bool = true) -> String:
	var ch := str(line.get("ch", "say"))
	var col: String = COLORS.get(ch, COLORS.say)
	var text := escape(str(line.get("text", "")))
	var who := escape(str(line.get("from", "")))
	if int(line.get("from_id", -1)) >= 0 and who != "" and not line.get("mine", false):
		who = "[url=%d|%s]%s[/url]" % [int(line.from_id), who, who]
	var body := text
	if ch == "whisper":
		body = "To %s: %s" % [escape(str(line.get("to", ""))), text] if line.get("mine", false) else "From %s: %s" % [who, text]
	elif ch != "system":
		body = "%s: %s" % [who, text]
	var t := "[color=#808080]%s[/color] " % line.get("time", "") if with_time and line.has("time") else ""
	return "%s[color=#%s]%s %s[/color]" % [t, col, PREFIX.get(ch, ""), body]


static func escape(s: String) -> String:
	return s.replace("[", "[lb]")


static func error_text(code: String, msg: String) -> String:
	return ERROR_TEXTS.get(code, ErrorText.readable(code, msg))
