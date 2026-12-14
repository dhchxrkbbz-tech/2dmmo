class_name TargetState
extends RefCounted
## Own target selection and auto-attack switch (protocol 2). The server keeps both (`snap.combat`); the client sends
## `select` / `auto` as sticky input fields. A change is repeated on a few consecutive inputs (the server queue drops the
## oldest), and the belief follows the click at once so the body-follow and backpedal prediction match the server.

const RESEND := 3  ## inputs a select / auto change is sent on
const CONFIRM_INPUTS := 20  ## inputs to wait for the server to confirm a select before falling back to its value

var id := 0  ## selected entity id, 0 = none
var auto := false  ## server's auto-attack switch
var pause := ""  ## why the auto-attack waits: range, los, facing, target, "" = running or not selected

var _confirmed := 0
var _select_left := 0
var _select_val: Variant = null
var _auto_left := 0
var _auto_val := false
var _await_left := 0


func locked_on() -> bool:
	return id != 0


## Click on an entity: selects it (the server decides about the auto-attack from its relation).
func select(entity_id: int) -> void:
	if entity_id <= 0:
		return
	id = entity_id
	_select_val = entity_id
	_select_left = RESEND
	_await_left = CONFIRM_INPUTS


## Esc: clears the selection; returns false when there was nothing to clear.
func clear() -> bool:
	if id == 0:
		return false
	id = 0
	pause = ""
	_select_val = null
	_select_left = RESEND
	_await_left = CONFIRM_INPUTS
	return true


## Key 1: flips the auto-attack switch.
func toggle_auto() -> void:
	_auto_val = not auto
	auto = _auto_val
	_auto_left = RESEND


## The entity left the world (or died): the server drops the selection by itself.
func forget(entity_id: int) -> void:
	if id == entity_id:
		id = 0
		pause = ""
		_select_left = 0
		_await_left = 0
	if _confirmed == entity_id:
		_confirmed = 0


## `snap.combat` of the server. A target value that disagrees with a select still in flight is an older state.
func apply(combat: Dictionary) -> void:
	if combat.has("auto") and _auto_left == 0:
		auto = bool(combat.auto)
	pause = str(combat.get("pause", "")) if combat.get("pause") != null else ""
	if combat.has("target"):
		var t: int = 0 if combat.target == null else int(combat.target)
		_confirmed = t
		if _await_left == 0 or t == id:
			id = t
			_await_left = 0
			_select_left = 0
	if id == 0:
		pause = ""


## Region change / respawn: nothing is selected any more.
func reset() -> void:
	id = 0
	auto = false
	pause = ""
	_confirmed = 0
	_select_left = 0
	_auto_left = 0
	_await_left = 0


## Sticky fields of the next input; call exactly once per sent input.
func fields() -> Dictionary:
	var f := {}
	if _select_left > 0:
		f["select"] = _select_val
		_select_left -= 1
	if _auto_left > 0:
		f["auto"] = _auto_val
		_auto_left -= 1
	if _await_left > 0:
		_await_left -= 1
		if _await_left == 0:
			id = _confirmed
	return f
