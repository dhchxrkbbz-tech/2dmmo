class_name Vfx
extends RefCounted
## Short-lived combat effects built from primitives: floating numbers, cast bursts, projectiles.

const COLOR_DAMAGE := Color(1, 1, 1)
const COLOR_CRIT := Color(1.0, 0.82, 0.2)
const COLOR_HURT := Color(1.0, 0.35, 0.3)
const COLOR_HEAL := Color(0.4, 1.0, 0.5)
const COLOR_CAST := Color(1.0, 0.7, 0.25)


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


## `spec` is the ability or basic_attack dict; `from`/`to` are world points.
static func cast(parent: Node3D, from: Vector3, to: Vector3, spec: Dictionary) -> void:
	var color := COLOR_HEAL if spec.has("heal_pct") else COLOR_CAST
	match str(spec.get("shape", "melee_arc")):
		"projectile":
			var o := _orb(parent, color, 0.16)
			o.position = from + Vector3(0, 1.1, 0)
			var dur := maxf(from.distance_to(to) / maxf(float(spec.get("speed", 20.0)), 1.0), 0.08)
			var t := o.create_tween()
			t.tween_property(o, "position", to + Vector3(0, 1.1, 0), dur)
			t.tween_callback(o.queue_free)
		"circle":
			var r := float(spec.get("radius", 3.0))
			var d := MeshInstance3D.new()
			var c := CylinderMesh.new()
			c.top_radius = r
			c.bottom_radius = r
			c.height = 0.05
			d.mesh = c
			d.material_override = _glow(color, 0.45)
			d.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			d.position = Vector3(to.x, 0.05, to.z)
			parent.add_child(d)
			var t := d.create_tween()
			t.tween_property(d.material_override, "albedo_color:a", 0.0, 0.5)
			t.tween_callback(d.queue_free)
		_:
			var o := _orb(parent, color, 0.5)
			o.position = from.lerp(to, 0.6) + Vector3(0, 1.0, 0)
			var t := o.create_tween().set_parallel(true)
			t.tween_property(o, "scale", Vector3.ONE * 1.8, 0.18)
			t.tween_property(o.material_override, "albedo_color:a", 0.0, 0.18)
			t.chain().tween_callback(o.queue_free)


static func _orb(parent: Node3D, color: Color, radius: float) -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	var s := SphereMesh.new()
	s.radius = radius
	s.height = radius * 2.0
	mi.mesh = s
	mi.material_override = _glow(color, 0.9)
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	parent.add_child(mi)
	return mi


static func _glow(color: Color, alpha: float) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.albedo_color = Color(color.r, color.g, color.b, alpha)
	return m
