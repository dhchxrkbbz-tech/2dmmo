class_name ReconnectPolicy
extends RefCounted
## Backoff schedule and player-facing text for lost connections (close codes: docs/PROTOCOL.md 1).

const DELAYS := [1.0, 2.0, 4.0, 8.0, 8.0]  ## seconds before attempt 1..5
const MAX_TRIES := 5
const CLOSE_KICKED := 4001
const OUTDATED_TEXT := "This game version is out of date. Please update the client."


static func delay_for(attempt: int) -> float:
	return DELAYS[clampi(attempt, 0, DELAYS.size() - 1)]


## No automatic retry after an admin kick (4001).
static func can_retry(code: int) -> bool:
	return code != CLOSE_KICKED


static func close_text(code: int, reason: String = "", ever_connected: bool = true) -> String:
	match code:
		1008:
			return "You were disconnected for sending too many invalid requests or being too slow."
		1009:
			return "The server rejected a message that was too large."
		1011:
			return "The server ran into an internal error."
		1013:
			return "The server is full. Please try again in a moment."
		CLOSE_KICKED:
			return "You were kicked by a server administrator."
	if not ever_connected:
		return "Cannot reach the server."
	return "The connection to the server was lost." if reason == "" else "The connection to the server was lost (%s)." % reason
