class_name ArenaState
extends RefCounted
## Arena queue, match phases and result plus the PvP zone / kill events (docs/PROTOCOL.md 6.15, 6.16).
## Queue state is driven only by the server's `arena_queue` messages.

signal changed
signal cancelled(reason: String)
signal ended(result: Dictionary)
signal zone_changed(on: bool)
signal killed(gold: int, kills: int)

const MODES := ["1v1", "3v3"]
const RESULT_MS := 6000
const FOUND_GRACE_MS := 3000
const START_RATING := 1500

var ratings := {}  ## mode -> rating (CharState.arena, updated by `ended`)
var queued_mode := ""
var queued_since_ms := 0
var found := {}  ## {match, mode, expires_ms} of the pending proposal, or {}
var accepted := false  ## this client accepted the pending proposal
var in_match := false
var mode := ""
var team := -1  ## arena team (0 or 1), -1 outside a match
var phase := ""  ## "countdown" | "fight" | "ended" | ""
var until_tick := 0.0
var phase_ms := 0  ## when the current phase message arrived
var result := {}  ## {winner (null = draw), old, new, outcome: 1 win | 0 draw | -1 loss, mode, at_ms}

var _net: Node


func attach(net: Node) -> void:
	_net = net
	net.on("arena_queue", on_queue)
	net.on("arena_found", on_found)
	net.on("arena_cancelled", on_cancelled)
	net.on("ev", _on_ev)


func detach() -> void:
	if _net != null:
		_net.off("arena_queue", on_queue)
		_net.off("arena_found", on_found)
		_net.off("arena_cancelled", on_cancelled)
		_net.off("ev", _on_ev)
		_net = null


## `d`: the enter_world reply or a `region_change` (CharState `self.arena` and the optional `arena` field).
func apply_enter(d: Dictionary) -> void:
	var rated: Dictionary = d.get("self", {}).get("arena", {})
	for m in rated:
		ratings[str(m)] = int(rated[m])
	var arena: Dictionary = d.get("arena", {})
	in_match = not arena.is_empty()
	if in_match:
		mode = str(arena.get("mode", ""))
		team = int(arena.get("team", -1))
		found = {}
		queued_mode = ""
	else:
		mode = ""
		team = -1
		phase = ""
		until_tick = 0.0
	changed.emit()


func rating(m: String) -> int:
	return int(ratings.get(m, START_RATING))


func is_queued() -> bool:
	return queued_mode != ""


func on_queue(d: Dictionary) -> void:
	var m := str(d.get("mode", ""))
	if str(d.get("state", "")) == "queued":
		queued_mode = m
		queued_since_ms = Time.get_ticks_msec()
		found = {}
	elif queued_mode == m:
		queued_mode = ""
	changed.emit()


func on_found(d: Dictionary) -> void:
	queued_mode = ""
	accepted = false
	found = {"match": int(d.get("match", -1)), "mode": str(d.get("mode", "")), "accept_s": float(d.get("accept_s", 20.0)),
		"expires_ms": Time.get_ticks_msec() + int(float(d.get("accept_s", 20.0)) * 1000.0)}
	changed.emit()


func on_cancelled(d: Dictionary) -> void:
	found = {}
	accepted = false
	changed.emit()
	cancelled.emit(str(d.get("reason", "")))


## Seconds left to accept the pending proposal (0 when none or past due).
func found_remaining() -> float:
	if found.is_empty():
		return 0.0
	return maxf(0.0, float(int(found.expires_ms) - Time.get_ticks_msec()) / 1000.0)


func found_stale() -> bool:
	return not found.is_empty() and Time.get_ticks_msec() > int(found.expires_ms) + FOUND_GRACE_MS


func result_visible() -> bool:
	return not result.is_empty() and Time.get_ticks_msec() - int(result.at_ms) < RESULT_MS


func apply_event(ev: Dictionary) -> void:
	match str(ev.get("k", "")):
		"arena":
			_on_arena(ev)
		"pvp_zone":
			zone_changed.emit(bool(ev.get("on", false)))
		"pvp_kill":
			killed.emit(int(ev.get("gold", 0)), int(ev.get("kills", 0)))


func _on_ev(d: Dictionary) -> void:
	for ev in d.get("list", []):
		apply_event(ev)


func _on_arena(ev: Dictionary) -> void:
	var st := str(ev.get("state", ""))
	phase = st
	phase_ms = Time.get_ticks_msec()
	if ev.has("until_tick"):
		until_tick = float(ev.until_tick)
	if st == "ended":
		var winner: Variant = ev.get("winner")
		var r: Dictionary = ev.get("rating", {})
		var outcome := 0 if winner == null else (1 if team >= 0 and int(winner) == team else -1)
		result = {"winner": winner, "old": int(r.get("old", 0)), "new": int(r.get("new", 0)), "outcome": outcome,
			"mode": mode, "at_ms": phase_ms}
		if mode != "" and r.has("new"):
			ratings[mode] = int(r.new)
		changed.emit()
		ended.emit(result)
		return
	in_match = true
	found = {}
	queued_mode = ""
	result = {}
	if ev.has("team"):
		team = int(ev.team)
	changed.emit()
