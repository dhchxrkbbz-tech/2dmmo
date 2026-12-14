class_name CombatState
extends RefCounted
## Display-side combat bookkeeping (protocol 2): the ability bar (`loadout.bar` = ab1..), cooldowns from server `cd`
## events and the use rules the server applies to an ability key (range, target, facing). The server decides; this only
## mirrors it so the HUD and the input path can skip presses that are certain to be refused.

const TICK_RATE := 20.0
const READY_SLACK := 1.0  ## ticks of tolerance for the estimated server tick
const MAX_BAR := 8
const REASONS := {
	"target": "No target", "range": "Out of range", "los": "No line of sight", "facing": "Face the target",
	"cd": "Not ready", "busy": "Busy",
}

var abilities: Array = []  ## ability ids in bar order (ab1..)
var ready_tick := {}  ## ability id -> server tick it can be used again
var _specs: Dictionary


func _init(ids: Array, specs: Dictionary) -> void:
	abilities = ids.slice(0, MAX_BAR)
	_specs = specs


func apply_cd(ev: Dictionary) -> void:
	ready_tick[str(ev.get("ab", ""))] = int(ev.get("ready_tick", 0))


## `ab1`..`ab8` of a bar index (0-based).
static func act_name(index: int) -> String:
	return "ab%d" % (index + 1)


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


func act_ready(act: String, now: float) -> bool:
	var ab := ability_id(act)
	return ab != "" and remaining_ticks(ab, now + READY_SLACK) <= 0.0


## Ticks the server holds the caster still for an ability key (its cast time); 0 = instant (the slow window applies).
func lock_ticks(act: String) -> int:
	var ab := ability_id(act)
	return roundi(float(_specs.get(ab, {}).get("cast_time_s", 0.0)) * TICK_RATE) if ab != "" else 0


## Why the server would refuse an ability now (mirrors CombatSystem.act), or "". `sel` is {} without a selection, else
## {friend: bool, player: bool, reach: float (metres to the body edge), front: bool}. Line of sight is only known to the server.
static func use_block(spec: Dictionary, sel: Dictionary) -> String:
	var shape := str(spec.get("shape", ""))
	if shape == "circle" and str(spec.get("centre", "")) == "self":
		return ""
	var friend := not sel.is_empty() and bool(sel.get("friend", false))
	if spec.has("heal_pct"):
		if not friend or not bool(sel.get("player", false)):
			return ""
		return "range" if float(sel.reach) > float(spec.get("range", 0.0)) else ""
	if sel.is_empty() or friend:
		return "target"
	if float(sel.reach) > float(spec.get("range", 0.0)):
		return "range"
	return "" if bool(sel.get("front", true)) else "facing"
