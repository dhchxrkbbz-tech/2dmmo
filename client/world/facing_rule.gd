class_name FacingRule
extends RefCounted
## Client mirror of the server's movement-facing rules (World._step, protocol 2): with a target selected the body
## follows the camera yaw (strafe, backpedal), else it faces the move direction; backpedal speed, instant-ability slow
## window, swim; pure logic.

const TICK_RATE := 20.0
const SWIM_BLOCKED := ["ab1", "ab2", "ab3", "ab4", "ab5", "ab6", "ab7", "ab8"]
const BACKPEDAL_DEG := 100.0  ## server World.BACKPEDAL_DEG

var action_root_ticks := 4
var swim_mult := 0.7
var body_yaw := 0.0
var attack_mult := 0.5  ## movement factor inside the slow window (balance.combat.attack_move_mult)
var backpedal_mult := 0.6  ## balance.combat.backpedal_mult
var front_rad := PI  ## balance.combat.front_deg as radians (the auto-attack / ability arc)
var slow_left := 0  ## following inputs inside the instant-ability slow window
var slow_mult := 0.5


static func from_balance(balance: Dictionary) -> FacingRule:
	var r := FacingRule.new()
	var c: Dictionary = balance.get("combat", {})
	r.action_root_ticks = roundi(float(c.get("action_root_ms", 200)) / 1000.0 * TICK_RATE)
	r.attack_mult = float(c.get("attack_move_mult", 0.5))
	r.backpedal_mult = float(c.get("backpedal_mult", 0.6))
	r.front_rad = deg_to_rad(float(c.get("front_deg", 180.0)))
	r.slow_mult = r.attack_mult
	r.swim_mult = float(balance.get("terrain", {}).get("swim_mult", 0.7))
	return r


## True when the server would drop this action in the given state (swim: no ability).
static func blocked_in(state: String, act: String) -> bool:
	return state == "swim" and act in SWIM_BLOCKED


func speed_mult(state: String) -> float:
	return swim_mult if state == "swim" else 1.0


func slowed() -> bool:
	return slow_left > 0


## Moving more than BACKPEDAL_DEG away from the camera yaw while a target is selected.
static func is_backpedal(move: Vector2, aim_yaw: float, locked_on: bool) -> bool:
	return locked_on and move.length_squared() > 0.0 and absf(wrapf(atan2(move.x, move.y) - aim_yaw, -PI, PI)) > deg_to_rad(BACKPEDAL_DEG)


## Speed factor of the next input (backpedal and slow window multiply, as on the server).
func move_mult(move: Vector2, aim_yaw: float, locked_on: bool) -> float:
	var k := 1.0
	if is_backpedal(move, aim_yaw, locked_on):
		k *= backpedal_mult
	if slow_left > 0:
		k *= slow_mult
	return k


## Sprint is only granted outside the slow window and not while backpedalling.
func sprint_allowed(move: Vector2, aim_yaw: float, locked_on: bool) -> bool:
	return slow_left == 0 and not is_backpedal(move, aim_yaw, locked_on)


## True when `to` lies inside the front arc of the body (2D), as CombatSystem.front.
func in_front(from: Vector2, to: Vector2, yaw: float = NAN) -> bool:
	var d := to - from
	if d.length() < 1e-6:
		return true
	return absf(wrapf(atan2(d.x, d.y) - (body_yaw if is_nan(yaw) else yaw), -PI, PI)) <= front_rad * 0.5 + 1e-9


## Body yaw after the next input (before an ability of that input is checked).
func next_yaw(move: Vector2, aim_yaw: float, locked_on: bool) -> float:
	if locked_on:
		return aim_yaw
	return atan2(move.x, move.y) if move != Vector2.ZERO and slow_left == 0 else body_yaw


## One input in server order: the facing (a selection takes the camera yaw, else the move direction unless slowed),
## then an instant ability opens the slow window for the following `action_root_ticks` inputs. Locked inputs
## (cast, stun, dead) change nothing but the window clock.
func step(move: Vector2, aim_yaw: float, locked_on: bool, locked: bool, instant_act: bool, act_mult: float = -1.0) -> void:
	var was_slowed := slow_left > 0
	if was_slowed:
		slow_left -= 1
	if locked:
		return
	if locked_on:
		body_yaw = aim_yaw
	elif move != Vector2.ZERO and not was_slowed:
		body_yaw = atan2(move.x, move.y)
	if instant_act:
		slow_left = action_root_ticks
		slow_mult = attack_mult if act_mult <= 0.0 else act_mult
