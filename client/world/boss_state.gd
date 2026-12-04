class_name BossState
extends RefCounted
## Tracks the engaged boss from `boss` events: phase, enrage deadline, reset (phase 0).

const TICK_RATE := 20.0

var active := false
var id := -1  ## boss entity id
var phase := 0  ## 1..3 while engaged
var enrage_tick := 0
var reset_flag := false  ## true after a phase-0 reset until the next pull


func apply(ev: Dictionary) -> void:
	var p := int(ev.get("phase", 0))
	if p <= 0:
		if active and id == int(ev.get("id", -1)):
			reset_flag = true
		active = false
		phase = 0
		return
	active = true
	reset_flag = false
	id = int(ev.id)
	phase = p
	enrage_tick = int(ev.get("enrage_tick", 0))


## Boss died or left view.
func clear(entity_id: int) -> void:
	if active and entity_id == id:
		active = false
		phase = 0


func reset() -> void:
	active = false
	phase = 0
	reset_flag = false
	id = -1


## Seconds until enrage, 0 once enraged; -1 when no deadline is known.
func enrage_left(now_tick: float) -> float:
	if not active or enrage_tick <= 0:
		return -1.0
	return maxf((float(enrage_tick) - now_tick) / TICK_RATE, 0.0)


func enraged(now_tick: float) -> bool:
	return active and enrage_tick > 0 and now_tick >= float(enrage_tick)


static func clock_text(seconds: float) -> String:
	var s := int(ceil(seconds))
	return "%d:%02d" % [s / 60, s % 60]


## HP fractions (0..1) where phases start, from bosses.json phases (excluding the first at 100%).
static func phase_marks(proto: String) -> Array:
	var out := []
	for ph in GameData.bosses().get(proto, {}).get("phases", []):
		var pct := float(ph.get("hp_pct", 100))
		if pct < 100.0:
			out.append(pct / 100.0)
	return out
