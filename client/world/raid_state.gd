class_name RaidState
extends RefCounted
## Weekly raid lockouts (docs/PROTOCOL.md 6.10).
## The roster lives in PartyState.

var lockouts := {}  ## raid id -> unix time the lockout ends


func apply_lockouts(list: Array) -> void:
	lockouts = {}
	for e in list:
		lockouts[str((e as Dictionary).raid)] = int(e.until)


func apply_lockout(ev: Dictionary) -> void:
	lockouts[str(ev.raid)] = int(ev.until)


func locked_until(raid_id: String, now_unix: float) -> int:
	var u := int(lockouts.get(raid_id, 0))
	return u if float(u) > now_unix else 0


## "Locked until Wed 00:00 UTC (in 2d 5h)" or "" when `until` is already past.
static func lockout_text(until: int, now_unix: float) -> String:
	if float(until) <= now_unix:
		return ""
	var dt := Time.get_datetime_dict_from_unix_time(until)
	var days := ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]
	var left := int(float(until) - now_unix)
	var span := "%dd %dh" % [left / 86400, left % 86400 / 3600] if left >= 86400 else ("%dh %dm" % [left / 3600, left % 3600 / 60] if left >= 3600 else "%dm" % maxi(left / 60, 1))
	return "Locked until %s %02d:%02d UTC (in %s)" % [days[int(dt.weekday)], int(dt.hour), int(dt.minute), span]
