class_name FacingRule
extends RefCounted
## Client mirror of the server's facing / attack-slow / swim rules (W-004, W-003, S-054); pure logic.

const TICK_RATE := 20.0
const SWIM_BLOCKED := ["attack", "ab1", "ab2", "ab3", "ab4", "ab5", "dodge"]

var action_root_ticks := 4
var swim_mult := 0.7
var body_yaw := 0.0
var attack_mult := 0.5  ## movement factor inside the slow window (balance.combat.attack_move_mult)
var slow_left := 0  ## following inputs inside the attack slow window
var slow_mult := 0.5


static func from_balance(balance: Dictionary) -> FacingRule:
	var r := FacingRule.new()
	r.action_root_ticks = roundi(float(balance.get("combat", {}).get("action_root_ms", 200)) / 1000.0 * TICK_RATE)
	r.attack_mult = float(balance.get("combat", {}).get("attack_move_mult", 0.5))
	r.slow_mult = r.attack_mult
	r.swim_mult = float(balance.get("terrain", {}).get("swim_mult", 0.7))
	return r


## True when the server would drop this action in the given state (swim: no attack/ability/dodge).
static func blocked_in(state: String, act: String) -> bool:
	return state == "swim" and act in SWIM_BLOCKED


func speed_mult(state: String) -> float:
	return swim_mult if state == "swim" else 1.0


## Movement factor of the next input: slowed (no sprint) inside the attack window, else 1.
func move_mult() -> float:
	return slow_mult if slow_left > 0 else 1.0


func slowed() -> bool:
	return slow_left > 0


## One input. `aim_yaw`: cursor direction; `act_yaw`: direction of the target; `act`: an action that really starts this
## input, `act_mult` its movement factor. Order as the server: move/facing first (slowed ticks keep the yaw unless
## strafing), then the action snaps yaw and opens the slow window for the next `action_root_ticks` inputs.
func step(move: Vector2, strafe: bool, act: bool, aim_yaw: float, act_yaw: float, act_mult: float = -1.0) -> void:
	var was_slowed := slow_left > 0
	if was_slowed:
		slow_left -= 1
	if strafe:
		body_yaw = aim_yaw
	elif move != Vector2.ZERO and not was_slowed:
		body_yaw = atan2(move.x, move.y)
	if act:
		body_yaw = act_yaw
		slow_left = action_root_ticks
		slow_mult = attack_mult if act_mult <= 0.0 else act_mult
