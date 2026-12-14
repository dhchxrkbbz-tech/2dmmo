class_name Predictor
extends RefCounted
## Client-side prediction of the own player with server reconciliation:
## authoritative pos (at `ack`) + replay of the still unacked inputs.
## Coordinates are 64-bit floats like the server's (see MoveStep).

var x: float
var z: float
var ack := 0
var pending: Array = []  ## [seq, mx, mz, speed_mult, jy, vy after the tick]
var pos: Vector2:
	get:
		return Vector2(x, z)
## Floor state on a map with decks (MoveStep.new_body): `deck` id ("" = terrain), `fy` while on a deck or falling,
## `fall` [y, vy, top] while falling. Untouched on maps without decks.
var deck := ""
var fy := 0.0
var fall: Array = []
var landed := false  ## the last predicted tick touched down
var _sdeck := ""
var _sfy := 0.0
var _sfall: Array = []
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
	deck = ""
	fy = 0.0
	fall = []
	_sdeck = ""
	_sfy = 0.0
	_sfall = []
	pending.clear()


## True while the own body is airborne off a deck edge (no jump, no abilities).
func falling() -> bool:
	return not fall.is_empty()


## Floor y under the own body: the deck or fall height, or NAN on the terrain.
func floor_y() -> float:
	return fy if (deck != "" or not fall.is_empty()) else NAN


## Rounds the move (so wire value == simulated value), advances the prediction, returns {seq, mx, mz}.
## `mult` scales the speed (swim). `simulate` false (dead): the server drops the movement, so it is not predicted either.
## `jy` is the own jump height, which a fall off an edge inherits.
func input(mx: float, mz: float, simulate: bool = true, mult: float = 1.0, jy: float = 0.0) -> Dictionary:
	mx = snappedf(mx, 0.0001)
	mz = snappedf(mz, 0.0001)
	var seq := _next_seq
	_next_seq += 1
	if MoveStep.has_decks(_col):
		var b := _body(x, z, deck, fy, fall)
		landed = MoveStep.step3(_col, b, mx, mz, _speed * mult, jy, simulate)
		_take(b)
		if simulate:
			pending.append([seq, mx, mz, mult, jy, _vy(b)])
		elif not fall.is_empty() or landed:
			pending.append([seq, 0.0, 0.0, mult, jy, _vy(b)])
	elif simulate:
		pending.append([seq, mx, mz, mult, jy, 0.0])
		var p := MoveStep.step(_col, x, z, mx, mz, _speed * mult)
		x = p[0]
		z = p[1]
	return {"seq": seq, "mx": mx, "mz": mz}


static func _body(bx: float, bz: float, bdeck: String, bfy: float, bfall: Array) -> Dictionary:
	return {"x": bx, "z": bz, "deck": bdeck, "fy": bfy, "fall": bfall.duplicate()}


static func _vy(b: Dictionary) -> float:
	return float(b.fall[1]) if not b.fall.is_empty() else 0.0


func _take(b: Dictionary) -> void:
	x = b.x
	z = b.z
	deck = b.deck
	fy = b.fy
	fall = b.fall


## `server_pos` is the last known authoritative [x, z] (null: unchanged). `server_fy` is the authoritative floor y
## (null: on the terrain) and `server_falling` whether the server state is `fall`.
func reconcile(new_ack: int, server_pos: Variant, server_fy: Variant = null, server_falling: bool = false) -> void:
	if server_pos != null:
		_sx = server_pos[0]
		_sz = server_pos[1]
	ack = maxi(ack, new_ack)
	var vy := 0.0
	while not pending.is_empty() and pending[0][0] <= ack:
		vy = pending[0][5]
		pending.pop_front()
	if not MoveStep.has_decks(_col):
		x = _sx
		z = _sz
		for p in pending:
			var r := MoveStep.step(_col, x, z, p[1], p[2], _speed * p[3])
			x = r[0]
			z = r[1]
		return
	_server_floor(server_fy, server_falling, vy)
	var b := _body(_sx, _sz, _sdeck, _sfy, _sfall)
	for p in pending:
		MoveStep.step3(_col, b, p[1], p[2], _speed * p[3], p[4], true)
		p[5] = _vy(b)
	_take(b)


## Floor state from the server's EntState: `fy` null = terrain, a falling body continues from `vy`.
func _server_floor(server_fy: Variant, falling_now: bool, vy: float) -> void:
	_sdeck = ""
	_sfy = 0.0
	_sfall = []
	if server_fy == null:
		return
	_sfy = float(server_fy)
	if falling_now:
		_sfall = [_sfy, vy, _sfy]
		return
	var t: TerrainData = _col.terrain
	var f: Array = t.decks.floor_at(_sx, _sz, _sfy, t.height(_sx, _sz))
	if not f.is_empty():
		_sdeck = f[1]
