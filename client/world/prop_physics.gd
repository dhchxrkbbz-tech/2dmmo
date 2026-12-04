class_name PropPhysics
extends RefCounted
## Client-only cosmetic physics for small props (D-44, V-008): crates, barrels, pots and bushes get nudged,
## wobble, topple and fall asleep. Never touches gameplay or server state. At most `budget` bodies near the
## focus are simulated (Quality preset "props"); displaced bodies that end up far away are reset to their home.

const META := "phys_kind"
const KINDS := {
	"crate": {"topple": true, "mass": 1.4, "radius": 0.5},
	"barrel": {"topple": true, "mass": 1.0, "radius": 0.45},
	"pot": {"topple": true, "mass": 0.6, "radius": 0.3},
	"bush": {"topple": false, "mass": 0.0, "radius": 0.7},
}
const ACTIVE_RADIUS := 16.0
const RESET_DIST := 28.0
const SELECT_S := 0.5
const PUSHER_R := 0.6
const PUSH_MIN_SPEED := 0.6
const CONTACT_PUSH := 1.6
const FRICTION := 5.0
const MAX_DRIFT := 1.5
const SPRING := 70.0
const DAMP := 6.0
const TILT_GAIN := 6.0
const TOPPLE_ANGLE := 0.55
const LYING_TILT := 1.45
const SLEEP_S := 0.5

var bodies: Array = []
var active: PackedInt32Array = PackedInt32Array()
var budget := 0
var _acc := SELECT_S
var _last := {}


static func kind_of(prop_id: String) -> String:
	if prop_id.begins_with("bush"):
		return "bush"
	return prop_id if KINDS.has(prop_id) else ""


## Indices of the nearest positions within `radius` of `focus`, at most `max_count`.
static func select(positions: PackedVector2Array, focus: Vector2, max_count: int, radius: float = ACTIVE_RADIUS) -> PackedInt32Array:
	var found := []
	var r2 := radius * radius
	for i in positions.size():
		var d2 := positions[i].distance_squared_to(focus)
		if d2 <= r2:
			found.append([d2, i])
	found.sort_custom(func(a: Array, b: Array) -> bool: return a[0] < b[0])
	var out := PackedInt32Array()
	for k in mini(max_count, found.size()):
		out.append(found[k][1])
	return out


static func new_body(node: Node3D, kind: String) -> Dictionary:
	var home := node.transform
	return {
		"node": node, "home": home, "home2": Vector2(home.origin.x, home.origin.z), "kind": kind,
		"off": Vector2.ZERO, "vel": Vector2.ZERO, "ax": Vector2.RIGHT, "tilt": 0.0, "tilt_v": 0.0,
		"toppled": false, "awake": false, "still": 0.0,
	}


static func impulse(b: Dictionary, dir: Vector2, strength: float) -> void:
	var k: Dictionary = KINDS[b.kind]
	if k.topple:
		var m: float = k.mass
		b.vel += dir * strength / m
		if b.tilt < 0.1:
			b.ax = dir
		b.tilt_v += strength * TILT_GAIN / m
	else:
		b.tilt_v += strength * 1.5
		if b.tilt < 0.1:
			b.ax = dir
	b.awake = true
	b.still = 0.0


## Advances one body; returns whether it is still awake.
static func step(b: Dictionary, dt: float) -> bool:
	var k: Dictionary = KINDS[b.kind]
	var target := LYING_TILT if b.toppled else 0.0
	b.tilt_v += (-SPRING * (b.tilt - target) - DAMP * b.tilt_v) * dt
	b.tilt = clampf(b.tilt + b.tilt_v * dt, -0.2, 1.6)
	if k.topple:
		b.off += b.vel * dt
		var drift: float = b.off.length()
		if drift > MAX_DRIFT:
			b.off = b.off * (MAX_DRIFT / drift)
			b.vel = Vector2.ZERO
		b.vel *= exp(-FRICTION * dt)
		if not b.toppled and b.tilt > TOPPLE_ANGLE:
			b.toppled = true
	var calm: bool = b.vel.length() < 0.05 and absf(b.tilt - target) < 0.01 and absf(b.tilt_v) < 0.05
	b.still = b.still + dt if calm else 0.0
	if b.still >= SLEEP_S:
		b.tilt = target
		b.tilt_v = 0.0
		b.vel = Vector2.ZERO
		return false
	return true


static func apply(b: Dictionary) -> void:
	var t: Transform3D = b.home
	t.origin += Vector3(b.off.x, 0, b.off.y)
	if b.tilt != 0.0:
		var ax: Vector2 = b.ax
		t.basis = Basis(Vector3(ax.y, 0, -ax.x), b.tilt) * t.basis
	b.node.transform = t


static func displaced(b: Dictionary) -> bool:
	return b.off != Vector2.ZERO or b.tilt != 0.0 or b.toppled


static func reset_body(b: Dictionary) -> void:
	b.off = Vector2.ZERO
	b.vel = Vector2.ZERO
	b.tilt = 0.0
	b.tilt_v = 0.0
	b.toppled = false
	b.awake = false
	b.still = 0.0
	if is_instance_valid(b.node):
		b.node.transform = b.home


## Collects tagged props below `root` (meta PropPhysics.META = kind), restoring the previous set first.
func bind(root: Node) -> void:
	for b in bodies:
		reset_body(b)
	bodies.clear()
	active = PackedInt32Array()
	_last.clear()
	_acc = SELECT_S
	if root != null:
		_collect(root)


func _collect(n: Node) -> void:
	if n.has_meta(META) and n is Node3D:
		bodies.append(new_body(n, str(n.get_meta(META))))
		return
	for c in n.get_children():
		_collect(c)


## World-space push: bodies within `radius` get shoved away from `pos` (dodge, spell hit, explosion).
func push(pos: Vector2, radius: float, strength: float) -> void:
	for i in active:
		var b: Dictionary = bodies[i]
		var d: Vector2 = (b.home2 + b.off) - pos
		var reach: float = radius + float(KINDS[b.kind].radius)
		var dist := d.length()
		if dist >= reach:
			continue
		var dir := d / dist if dist > 0.001 else Vector2.RIGHT
		impulse(b, dir, strength * (1.0 - dist / reach))


## `movers`: entity id -> Vector2 xz of players/mobs; their speed (from successive calls) drives contact pushes.
func tick(dt: float, focus: Vector2, movers: Dictionary) -> void:
	if budget <= 0 or bodies.is_empty():
		return
	_acc += dt
	if _acc >= SELECT_S:
		_acc = 0.0
		_refresh(focus)
	for id in movers:
		var p: Vector2 = movers[id]
		if _last.has(id) and dt > 0.0:
			var speed: float = (p - _last[id]).length() / dt
			if speed > PUSH_MIN_SPEED:
				_contact(p, speed)
		_last[id] = p
	for i in active:
		var b: Dictionary = bodies[i]
		if b.awake:
			b.awake = step(b, dt)
			apply(b)


func _contact(p: Vector2, speed: float) -> void:
	for i in active:
		var b: Dictionary = bodies[i]
		var d: Vector2 = (b.home2 + b.off) - p
		var reach := PUSHER_R + float(KINDS[b.kind].radius)
		if d.length() < reach:
			impulse(b, d.normalized() if d.length() > 0.001 else Vector2.RIGHT, CONTACT_PUSH * minf(speed / 4.0, 1.5))


func _refresh(focus: Vector2) -> void:
	var pts := PackedVector2Array()
	for b in bodies:
		pts.append(b.home2)
	active = select(pts, focus, budget)
	for b in bodies:
		if displaced(b) and b.home2.distance_to(focus) > RESET_DIST:
			reset_body(b)