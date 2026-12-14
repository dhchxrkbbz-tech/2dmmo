class_name Vfx
extends RefCounted
## Combat effects facade: floating numbers, projectiles, ground areas, hit flash, swing trails (see projectile_fx.gd, ground_fx.gd, swing_trail.gd).

const COLOR_CRIT := Color(1.0, 0.82, 0.2)
const COLOR_HURT := Color(1.0, 0.35, 0.3)
const AREA_COLORS := {"frost_nova": GroundFx.BLUE, "arcane_blast": Color(0.75, 0.5, 1.0), "caltrop_burst": Color(0.75, 0.65, 0.4),
	"whirlwind": Color(0.9, 0.9, 0.95), "earthshatter": Color(0.7, 0.5, 0.3)}


## Combat numbers: own damage dealt, own crits, damage taken, others' damage, heals, misses and dodges look clearly different.
enum Num {DEALT, CRIT, TAKEN, TAKEN_CRIT, OTHER, HEAL, MISS, DODGE}

const NUM_STYLE := {
	Num.DEALT: {"color": Color(1, 1, 1), "pixel": 0.0052, "rise": 0.9, "life": 0.85},
	Num.CRIT: {"color": Color(1.0, 0.82, 0.2), "pixel": 0.0088, "rise": 1.1, "life": 1.0, "pop": 1.7},
	Num.TAKEN: {"color": Color(1.0, 0.3, 0.26), "pixel": 0.0062, "rise": 0.7, "life": 0.95},
	Num.TAKEN_CRIT: {"color": Color(1.0, 0.2, 0.2), "pixel": 0.0086, "rise": 0.8, "life": 1.05, "pop": 1.6},
	Num.OTHER: {"color": Color(0.78, 0.8, 0.85), "pixel": 0.0040, "rise": 0.7, "life": 0.7},
	Num.HEAL: {"color": Color(0.4, 1.0, 0.5), "pixel": 0.0056, "rise": 1.2, "life": 1.1},
	Num.MISS: {"color": Color(0.7, 0.8, 0.95), "pixel": 0.0040, "rise": 0.5, "life": 0.7},
	Num.DODGE: {"color": Color(0.55, 0.95, 1.0), "pixel": 0.0050, "rise": 0.6, "life": 0.85},
}
const NUM_SPREAD := 0.45  ## m, random sideways offset
const NUM_STACK := 0.3  ## m, extra height per number shown at the same spot within NUM_STACK_S
const NUM_STACK_S := 0.7
const NUM_STACK_NEAR := 1.6

static var _recent: Array = []  ## [msec, Vector3] of the latest numbers


static func number(parent: Node3D, at: Vector3, text: String, kind: Num) -> void:
	var st: Dictionary = NUM_STYLE[kind]
	var now := Time.get_ticks_msec()
	_recent = _recent.filter(func(r: Array) -> bool: return now - int(r[0]) < int(NUM_STACK_S * 1000.0))
	var stacked := 0
	for r in _recent:
		if Vector2(r[1].x - at.x, r[1].z - at.z).length() < NUM_STACK_NEAR:
			stacked += 1
	var cam := parent.get_viewport().get_camera_3d() if parent.is_inside_tree() else null
	var right := cam.global_basis.x if cam != null else Vector3.RIGHT
	var spot := at + right * randf_range(-NUM_SPREAD, NUM_SPREAD) + Vector3(0, stacked * NUM_STACK, 0)
	_recent.append([now, at])
	var l := Label3D.new()
	l.text = text
	l.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	l.no_depth_test = true
	l.pixel_size = float(st.pixel)
	l.font_size = 64
	l.outline_size = 12
	l.modulate = st.color
	l.position = spot
	parent.add_child(l)
	var life := float(st.life)
	var t := l.create_tween().set_parallel(true)
	if st.has("pop"):
		l.scale = Vector3.ONE * float(st.pop)
		t.tween_property(l, "scale", Vector3.ONE, 0.18).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	t.tween_property(l, "position:y", spot.y + float(st.rise), life).set_ease(Tween.EASE_OUT)
	if kind == Num.DEALT or kind == Num.OTHER:
		t.tween_property(l, "position", spot + right * randf_range(-0.2, 0.2) + Vector3(0, float(st.rise), 0), life)
	t.tween_property(l, "modulate:a", 0.0, life * 0.5).set_delay(life * 0.5)
	t.chain().tween_callback(l.queue_free)


## Generic floating label (level-up banner, enhance result).
static func floating_text(parent: Node3D, at: Vector3, text: String, color: Color, big: bool) -> void:
	var l := Label3D.new()
	l.text = text
	l.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	l.no_depth_test = true
	l.pixel_size = 0.012 if big else 0.008
	l.font_size = 64
	l.outline_size = 14
	l.modulate = color
	l.position = at
	parent.add_child(l)
	var t := l.create_tween().set_parallel(true)
	t.tween_property(l, "position:y", at.y + 1.4, 0.9)
	t.tween_property(l, "modulate:a", 0.0, 0.5).set_delay(0.4)
	t.chain().tween_callback(l.queue_free)


## Rising golden ring and banner at a character's feet.
static func level_up(parent: Node3D, at: Vector3) -> void:
	var ring := MeshInstance3D.new()
	var m := CylinderMesh.new()
	m.top_radius = 0.9
	m.bottom_radius = 0.9
	m.height = 0.06
	ring.mesh = m
	var mat := _glow(COLOR_CRIT, 0.8)
	ring.material_override = mat
	ring.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	ring.position = at + Vector3(0, 0.1, 0)
	parent.add_child(ring)
	var t := ring.create_tween().set_parallel(true)
	t.tween_property(ring, "position:y", at.y + 2.4, 1.0)
	t.tween_property(ring, "scale", Vector3(1.8, 1.0, 1.8), 1.0)
	t.tween_property(mat, "albedo_color:a", 0.0, 1.0)
	t.chain().tween_callback(ring.queue_free)
	floating_text(parent, at + Vector3(0, 2.6, 0), "LEVEL UP!", COLOR_CRIT, true)


## Windup end of a non-projectile action: ground areas and the melee flash (projectiles are drawn from `proj` events).
## `spec` is the ability dict; `from`/`to` are world points (caster, target or area centre); `ab` the ability key.
static func cast(parent: Node3D, from: Vector3, to: Vector3, spec: Dictionary, ab: String = "") -> void:
	match str(spec.get("shape", "target")):
		"projectile":
			return
		"circle":
			var r := float(spec.get("radius", 3.0))
			if spec.has("heal_pct"):
				GroundFx.heal_circle(parent, to, r)
			elif ab == "arrow_rain":
				GroundFx.arrow_rain(parent, to, r)
			else:
				GroundFx.pulse(parent, to, r, AREA_COLORS.get(ab, GroundFx.GOLD))
		_:
			SlashFx.play(parent, from, to)


## Kind of a projectile from its caster: mobs throw dark orbs, rangers shoot arrows, everyone else holy bolts.
static func projectile_kind(mob: bool, proto: String) -> ProjectileFx.Kind:
	return ProjectileFx.Kind.DARK if mob else (ProjectileFx.Kind.ARROW if proto == "ranger" else ProjectileFx.Kind.HOLY)


## `proj` event: a homing projectile from `from` (feet of the caster) toward `goal_fn()`.
static func projectile(parent: Node3D, from: Vector3, goal_fn: Callable, speed: float, kind: ProjectileFx.Kind, strong: bool) -> ProjectileFx:
	return ProjectileFx.launch(parent, kind, from + Vector3(0, 1.1, 0), goal_fn, maxf(speed, 1.0), strong)


## `proj_end` event: `at` is the end point (feet height), `target` the node hit.
static func projectile_end(fx: ProjectileFx, at: Vector3, why: String, target: Node3D) -> void:
	if fx != null and is_instance_valid(fx):
		fx.finish(at + Vector3(0, 1.1, 0), why, target)


## Brief tint overlay on every MeshInstance3D under `node`; materials are restored afterwards. Skips meshes that
## already carry an overlay.
static func hit_flash(node: Node3D, crit: bool = false, duration: float = 0.14) -> void:
	if node == null or not is_instance_valid(node) or node.has_meta("vfx_flash"):
		return
	var meshes: Array[MeshInstance3D] = []
	for n in node.find_children("*", "MeshInstance3D", true, false):
		var mi := n as MeshInstance3D
		if mi.material_overlay == null and mi.visible:
			meshes.append(mi)
	if meshes.is_empty():
		return
	var mat := StandardMaterial3D.new()
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	var c := Color(1.0, 0.8, 0.35, 0.65) if crit else Color(1, 1, 1, 0.6)
	mat.albedo_color = c
	for mi in meshes:
		mi.material_overlay = mat
	node.set_meta("vfx_flash", true)
	var t := node.create_tween()
	t.tween_property(mat, "albedo_color:a", 0.0, duration)
	t.tween_callback(func() -> void:
		node.remove_meta("vfx_flash")
		for mi in meshes:
			if is_instance_valid(mi) and mi.material_overlay == mat:
				mi.material_overlay = null)


## Ribbon behind `weapon`'s tip for `duration` seconds; `strong` for heavy hits. No-op for null/freed weapons.
static func swing_trail(weapon: Node3D, duration: float, strong: bool) -> void:
	if weapon == null or not is_instance_valid(weapon):
		return
	SwingTrail.start(weapon, duration, strong)


static func _glow(color: Color, alpha: float) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.albedo_color = Color(color.r, color.g, color.b, alpha)
	return m
