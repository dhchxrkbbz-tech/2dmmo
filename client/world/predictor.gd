class_name Predictor
extends RefCounted
## Client-side prediction of the own player with server reconciliation:
## authoritative pos (at `ack`) + replay of the still unacked inputs.
## Coordinates are 64-bit floats like the server's (see MoveStep).

var x: float
var z: float
var ack := 0
var pending: Array = []  ## [seq, mx, mz, speed_mult]
var pos: Vector2:
	get:
		return Vector2(x, z)
var _col: Dictionary
var _speed: float
var _sx: float
var _sz: float
var _next_seq := 1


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
		var r := MoveStep.step(_col, x, z, p[1], p[2], _speed * p[3])
		x = r[0]
		z = r[1]
