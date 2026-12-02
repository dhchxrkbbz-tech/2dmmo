class_name JsonCodec
extends RefCounted
## Envelope codec {"t", "d", "rid"?} (D-05: swappable later, e.g. MessagePack).


func encode(t: String, d: Dictionary, rid: int = -1) -> String:
	var msg := {"t": t, "d": d}
	if rid >= 0:
		msg["rid"] = rid
	return JSON.stringify(msg)


## Returns {} on malformed input.
func decode(text: String) -> Dictionary:
	var msg = JSON.parse_string(text)
	if typeof(msg) != TYPE_DICTIONARY or typeof(msg.get("t")) != TYPE_STRING:
		return {}
	if typeof(msg.get("d")) != TYPE_DICTIONARY:
		msg["d"] = {}
	return msg
