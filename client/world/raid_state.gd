class_name RaidState
extends RefCounted
## Party/raid roster from `party` and `party_update`, raid mechanic marks from `mark` events and
## weekly raid lockouts (docs/PROTOCOL.md 6.10, 6.12).

const TICK_RATE := 20.0
const MARK_AFTER_TICKS := 3.0
const GROUP_SIZE := 5
const MARK_NAMES := {"spread": "SPREAD", "stack": "STACK", "fixate": "FIXATED"}

var id := -1  ## party id, -1 when not in a party
var leader := -1  ## leader char id
var raid := false
var members: Array = []  ## {char_id, name, class, level, online, hp, hp_max, group}
var marks: Array = []  ## {src, kind, targets, radius, start, resolve}
var lockouts := {}  ## raid id -> unix time the lockout ends


func in_party() -> bool:
	return id >= 0


func apply_party(d: Dictionary) -> void:
	if d.get("id") == null:
		id = -1
		leader = -1
		raid = false
		members = []
		return
	id = int(d.id)
	leader = int(d.get("leader", -1))
	raid = bool(d.get("raid", false))
	members = []
	var i := 0
	for m in d.get("members", []):
		var e: Dictionary = (m as Dictionary).duplicate()
		e["group"] = int(e.get("group", i / GROUP_SIZE + 1))
		e["char_id"] = int(e.get("char_id", -1))
		members.append(e)
		i += 1


func apply_update(d: Dictionary) -> void:
	if int(d.get("id", -2)) != id:
		return
	for u in d.get("members", []):
		for m in members:
			if int(m.char_id) == int(u.get("char_id", -1)):
				m["hp"] = int(u.get("hp", m.get("hp", 0)))
				m["hp_max"] = int(u.get("hp_max", m.get("hp_max", 1)))


func is_leader(char_id: int) -> bool:
	return in_party() and leader == char_id


func online_count() -> int:
	var n := 0
	for m in members:
		if bool(m.get("online", true)):
			n += 1
	return n


## Cells for the frame grid: raid groups are columns (row = index within the group); a plain party is one column.
func layout() -> Array:
	var out := []
	var rows := {}
	for m in members:
		var col := int(m.group) - 1 if raid else 0
		var row: int = rows.get(col, 0)
		rows[col] = row + 1
		out.append({"member": m, "col": col, "row": row})
	return out


## "alive" / "dead" / "offline" for a roster entry.
static func member_state(m: Dictionary) -> String:
	if not bool(m.get("online", true)):
		return "offline"
	return "dead" if int(m.get("hp", 1)) <= 0 else "alive"


static func hp_frac(hp: int, hp_max: int) -> float:
	return clampf(float(hp) / float(maxi(hp_max, 1)), 0.0, 1.0)


func apply_mark(ev: Dictionary, start_tick: float) -> void:
	var kind := str(ev.get("kind", ""))
	if not MARK_NAMES.has(kind):
		return
	var src := int(ev.get("src", -1))
	if kind == "fixate":
		marks = marks.filter(func(m: Dictionary) -> bool: return not (m.kind == "fixate" and m.src == src))
	var targets := []
	for t in ev.get("targets", []):
		targets.append(int(t))
	marks.append({"src": src, "kind": kind, "targets": targets, "radius": float(ev.get("radius", 0.0)),
		"start": start_tick, "resolve": float(ev.get("resolve_tick", start_tick))})


func expire(now_tick: float) -> void:
	marks = marks.filter(func(m: Dictionary) -> bool: return now_tick < float(m.resolve) + MARK_AFTER_TICKS)


func clear_marks() -> void:
	marks = []


## Seconds until the mark resolves, 0 once due.
static func mark_left(m: Dictionary, now_tick: float) -> float:
	return maxf((float(m.resolve) - now_tick) / TICK_RATE, 0.0)


## Own mark kind for `entity_id` ("" if unmarked); the earliest-resolving mark wins.
func mark_of(entity_id: int) -> Dictionary:
	var best := {}
	for m in marks:
		if entity_id in m.targets and (best.is_empty() or float(m.resolve) < float(best.resolve)):
			best = m
	return best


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
