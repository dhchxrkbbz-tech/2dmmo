class_name CombatState
extends RefCounted
## Display-side cooldown bookkeeping from server `cd` events. The server decides; this only
## mirrors it so the HUD and the input path can skip presses that are certain to be ignored.

const TICK_RATE := 20.0
const READY_SLACK := 1.0  ## ticks of tolerance for the estimated server tick

var abilities: Array = []  ## ability ids in hotbar order (ab1..)
var ready_tick := {}  ## ability id -> server tick it can be used again
var dodge_back: Array = []  ## server ticks at which each spent dodge charge returns
var _specs: Dictionary
var _charges: int
var _recharge_ticks: float
var _dodge_ticks: int


func _init(ids: Array, specs: Dictionary, balance: Dictionary) -> void:
	abilities = ids
	_specs = specs
	var d: Dictionary = balance.get("dodge", {})
	_charges = int(d.get("charges", 2))
	_recharge_ticks = float(d.get("recharge_s", 4.0)) * TICK_RATE
	_dodge_ticks = roundi(float(d.get("duration_s", 0.4)) * TICK_RATE)


func dodge_ticks() -> int:
	return _dodge_ticks


## `ev_tick` is the tick of the `ev` message carrying the event.
func apply_cd(ev: Dictionary, ev_tick: int) -> void:
	var ab := str(ev.get("ab", ""))
	if ab == "dodge":
		dodge_back.append(float(ev_tick) + _recharge_ticks)
	else:
		ready_tick[ab] = int(ev.get("ready_tick", 0))


func ability_id(act: String) -> String:
	if act.length() == 3 and act.begins_with("ab"):
		var i := act.substr(2).to_int() - 1
		if i >= 0 and i < abilities.size():
			return abilities[i]
	return ""


func remaining_ticks(ab: String, now: float) -> float:
	return maxf(0.0, float(ready_tick.get(ab, 0)) - now)


## 1 = just used, 0 = ready.
func cooldown_fraction(ab: String, now: float) -> float:
	var total := float(_specs.get(ab, {}).get("cooldown_s", 0.0)) * TICK_RATE
	return clampf(remaining_ticks(ab, now) / total, 0.0, 1.0) if total > 0.0 else 0.0


func dodge_charges(now: float) -> int:
	var spent := 0
	for t in dodge_back:
		if float(t) > now:
			spent += 1
	return maxi(0, _charges - spent)


func max_charges() -> int:
	return _charges


## 0..1 progress of the charge that returns next (1 when all charges are available).
func dodge_progress(now: float) -> float:
	var nxt := INF
	for t in dodge_back:
		if float(t) > now:
			nxt = minf(nxt, float(t))
	return 1.0 if nxt == INF else clampf(1.0 - (nxt - now) / _recharge_ticks, 0.0, 1.0)


func act_ready(act: String, now: float) -> bool:
	if act == "dodge":
		return dodge_charges(now + READY_SLACK) > 0
	if act == "attack":
		return true
	var ab := ability_id(act)
	return ab != "" and remaining_ticks(ab, now + READY_SLACK) <= 0.0


## Ticks the server locks movement after an act (cast time; dodge duration).
func lock_ticks(act: String) -> int:
	if act == "dodge":
		return _dodge_ticks
	var ab := ability_id(act)
	return roundi(float(_specs.get(ab, {}).get("cast_time_s", 0.0)) * TICK_RATE) if ab != "" else 0
