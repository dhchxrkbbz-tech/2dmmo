class_name ErrorText
extends RefCounted
## Maps server error codes (docs/PROTOCOL.md) to player-facing English text.

const TEXTS := {
	"BAD_CREDENTIALS": "Wrong username or password.",
	"NAME_TAKEN": "That name is already taken.",
	"INVALID_INPUT": "Invalid input. Check the values and try again.",
	"CHAR_LIMIT": "You have reached the maximum number of characters (4).",
	"RATE_LIMITED": "Too many requests. Please wait a moment and try again.",
	"INTERNAL_ERROR": "Something went wrong on the server. Please try again.",
	"NOT_AUTHENTICATED": "Please log in first.",
	"ALREADY_IN_WORLD": "This account is already in the world.",
	"PROTO_MISMATCH": "This client is out of date. Please update the game.",
	"BANNED": "This account is banned.",
	"MUTED": "You are muted and cannot chat right now.",
	"BAD_MESSAGE": "The server could not understand the request.",
	"UNKNOWN_TYPE": "The server could not understand the request.",
	"NOT_IN_WORLD": "You are not in the world.",
	"NOT_NEAR_NPC": "You need to be next to the right NPC for that.",
	"LEVEL_TOO_LOW": "Your level is too low.",
	"WRONG_CLASS": "Your class cannot use that.",
	"BAG_FULL": "Your bag is full.",
	"TOO_FAR": "You are too far away.",
	"MAX_LEVEL": "Already at the maximum level.",
	"NOT_ENOUGH_GOLD": "Not enough gold.",
	"NOT_ENOUGH_MATERIALS": "Not enough materials.",
}


static func readable(code: String, msg: String = "") -> String:
	if TEXTS.has(code):
		var text: String = TEXTS[code]
		if (code == "INVALID_INPUT" or code == "NAME_TAKEN") and msg != "":
			return "%s (%s)" % [text, msg]
		return text
	return msg if msg != "" else "Unexpected server error (%s)." % code
