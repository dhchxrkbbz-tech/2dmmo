class_name Predictor
extends RefCounted
## Client-side prediction of the own player with server reconciliation:
## authoritative pos (at `ack`) + replay of the still unacked inputs.
## Coordinates are 64-bit floats like the server's (see MoveStep).

var x: float
var z: float
var ack := 0
var pending: Array = []  ## [seq, mx, mz, speed_mult]; a blink is [seq, dir_x, dir_z, -distance]
var pos: Vector2:
	get:
		return Vector2(x, z)
var _col: Dictionary
var _speed: float
var _sx: float
var _sz: float
var _next_seq := 1

const BLINK_STEP := 0.25


func _init(collision: Dictionary, speed: float, start_x: float, start_z: float) -> void:
	_col = collision
	_speed = speed
	x = start_x
	z = start_z
	_sx = start_x
	_sz = start_z


## Region change: new collision and authoritative position; the input sequence keeps running.
func reset(collision: Dictionary, start_x: float, start_z: float) -> void:
	_col = collision
	x = start_x
	z = start_z
	_sx = start_x
	_sz = start_z
	pending.clear()


## Rounds the move (so wire value == simulated value), advances the prediction, returns {seq, mx, mz}.
## `mult` scales the speed (swim). `simulate` false (dead): the server drops the movement, so it is not predicted either.
func input(mx: float, mz: float, simulate: bool = true, mult: float = 1.0) -> Dictionary:
	mx = snappedf(mx, 0.0001)
	mz = snappedf(mz, 0.0001)
	var seq := _next_seq
	_next_seq += 1
	if simulate:
		pending.append([seq, mx, mz, mult])
		var p := MoveStep.step(_col, x, z, mx, mz, _speed * mult)
		x = p[0]
		z = p[1]
	return {"seq": seq, "mx": mx, "mz": mz}


## Instant jump of `dist` m along (dx, dz) in 0.25 m steps, stopping at the last free point (server blink path).
func blink(dx: float, dz: float, dist: float) -> void:
	pending.append([_next_seq - 1, dx, dz, -dist])
	var r := _blink_path(x, z, dx, dz, dist)
	x = r[0]
	z = r[1]


func _blink_path(px: float, pz: float, dx: float, dz: float, dist: float) -> Array:
	var l := sqrt(dx * dx + dz * dz)
	if l <= 0.0:
		return [px, pz]
	dx /= l
	dz /= l
	var walked := 0.0
	while walked < dist - 0.0001:
		var s := minf(BLINK_STEP, dist - walked)
		var r := MoveStep.move(_col, px, pz, px + dx * s, pz + dz * s, MoveStep.PLAYER_RADIUS)
		if absf(r[0] - px) + absf(r[1] - pz) < 1e-6:
			break
		px = r[0]
		pz = r[1]
		walked += s
	return [px, pz]


## `server_pos` is the last known authoritative [x, z] (null: unchanged).
func reconcile(new_ack: int, server_pos: Variant) -> void:
	if server_pos != null:
		_sx = server_pos[0]
		_sz = server_pos[1]
	ack = maxi(ack, new_ack)
	while not pending.is_empty() and pending[0][0] <= ack:
		pending.pop_front()
	x = _sx
	z = _sz
	for p in pending:
		var r: Array = _blink_path(x, z, p[1], p[2], -p[3]) if p[3] < 0.0 else MoveStep.step(_col, x, z, p[1], p[2], _speed * p[3])
		x = r[0]
		z = r[1]
