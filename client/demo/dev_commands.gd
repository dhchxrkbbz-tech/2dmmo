class_name DevCommands
extends RefCounted
## Server dev cheats with a local fallback (V-009). The cheats only exist with HAELION_DEV_CHEATS=1; on an error
## reply (UNKNOWN_TYPE, INVALID_INPUT, ...) `local` is called so the demo still shows the look.


## Sends `t`/`d` through `net.request_errors`; `local` is called with the error dict on failure.
static func send(net: Object, t: String, d: Dictionary, local: Callable) -> void:
	if net == null or not net.has_method("request_errors"):
		local.call({"code": "NO_NET", "msg": ""})
		return
	net.request_errors(t, d, func(e: Dictionary) -> void: local.call(e))


static func time_args(t: float) -> Dictionary:
	return {"t": clampf(t, 0.0, 1.0)}


## dev_weather payload from a timeline event.
static func weather_args(e: Dictionary) -> Dictionary:
	var d := {"kind": str(e.get("kind", "clear")), "intensity": clampf(float(e.get("intensity", 1.0)), 0.0, 1.0)}
	if e.has("wind"):
		d["wind"] = e.wind
	if e.has("fade_s"):
		d["fade_s"] = float(e.fade_s)
	return d


## Waits for the broadcast a cheat should cause (`world_time` / `weather`); expires into the local fallback.
class Watch extends RefCounted:
	var kind := ""
	var deadline_ms := 0
	var args := {}
	var done := false

	func _init(k: String, a: Dictionary, now_ms: int, timeout_ms: int = 1500) -> void:
		kind = k
		args = a
		deadline_ms = now_ms + timeout_ms

	## true when a message of `t` satisfies this watch.
	func arrive(t: String) -> bool:
		if not done and t == kind:
			done = true
			return true
		return false

	func expired(now_ms: int) -> bool:
		return not done and now_ms >= deadline_ms
