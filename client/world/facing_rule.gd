class_name FacingRule
extends RefCounted
## Client mirror of the server's facing / action-root / swim rules (W-004, W-003); pure logic.

const TICK_RATE := 20.0
const SWIM_BLOCKED := ["attack", "ab1", "ab2", "ab3", "ab4", "ab5", "dodge"]

var action_root_ticks := 4
var swim_mult := 0.7
var body_yaw := 0.0
var root_left := 0  ## following inputs the server drops after an action started


static func from_balance(balance: Dictionary) -> FacingRule:
	var r := FacingRule.new()
	r.action_root_ticks = roundi(float(balance.get("combat", {}).get("action_root_ms", 200)) / 1000.0 * TICK_RATE)
	r.swim_mult = float(balance.get("terrain", {}).get("swim_mult", 0.7))
	return r


## True when the server would drop this action in the given state (swim: no attack/ability/dodge).
static func blocked_in(state: String, act: String) -> bool:
	return state == "swim" and act in SWIM_BLOCKED


func speed_mult(state: String) -> float:
	return swim_mult if state == "swim" else 1.0


## True while the server drops the move of the next input (action root).
func rooted() -> bool:
	return root_left > 0


## One input. Returns true when the move is simulated. `aim_yaw`: cursor direction; `act_yaw`: direction of the target
## (an action started this input). Order as the server: move/facing first, then the action snaps yaw and roots.
func step(move: Vector2, strafe: bool, act: bool, aim_yaw: float, act_yaw: float) -> bool:
	if root_left > 0:
		root_left -= 1
		return false
	if strafe:
		body_yaw = aim_yaw
	elif move != Vector2.ZERO:
		body_yaw = atan2(move.x, move.y)
	if act:
		body_yaw = act_yaw
		root_left = action_root_ticks
	return true
