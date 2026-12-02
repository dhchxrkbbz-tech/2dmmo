class_name EntityView
extends Node3D
## Visual for a player or mob: rigged GLB + class weapons on sockets, animation from server
## state, HP bar, hit flash. Mobs use the mobs.json `model` GLB and `scale` (fallback: tinted humanoid_base).

const MODEL := "res://assets/generated/characters/humanoid_base.glb"
const MOB_MODEL := "res://assets/generated/mobs/%s.glb"
const NPC_MODEL := "res://assets/generated/npcs/%s.glb"
const NPC_TINTS := {
	"npc_merchant": Color(0.95, 0.8, 0.45), "npc_blacksmith": Color(0.75, 0.6, 0.55), "npc_mage": Color(0.6, 0.65, 1.0),
	"npc_guard": Color(0.65, 0.75, 0.85), "npc_elder": Color(0.85, 0.85, 0.85),
}
const NAME_Y := 2.3
const NPC_NAME_COLOR := Color(0.55, 0.9, 1.0)
const WEAPON_MODEL := "res://assets/generated/weapons/weapon_%s.glb"
const WEAPONS := {  ## classes.json "weapon" -> socket bone -> weapon model
	"sword_shield": {"Socket_WeaponR": "sword_iron", "Socket_ShieldL": "shield_wood"},
	"bow": {"Socket_ShieldL": "bow_wood"},
	"mace": {"Socket_WeaponR": "mace_iron"},
}
const ANIM_FOR_STATE := {
	"idle": "idle", "move": "run", "attack": "attack", "cast": "cast", "dodge": "roll", "dead": "death",
}
const LOOPED := ["idle", "run"]
const MOB_TINT := Color(0.62, 0.78, 0.55)
const BAR_W := 1.0
const BAR_H := 0.12
const BAR_Y := 2.25

var proto := ""
var hp := 0
var hp_max := 0
var state := "idle"
var show_bar := true

var _anim: AnimationPlayer
var _current := ""
var _meshes: Array = []
var _flash_mat: StandardMaterial3D
var _flash_tween: Tween
var _bar: Node3D
var _fill: MeshInstance3D


func setup(kind: String, proto_id: String = "") -> void:
	proto = proto_id
	var scene: PackedScene = null
	var tint := false
	var tint_color := MOB_TINT
	var scale_factor := 1.0
	if kind == "npc":
		var model_id := str(GameData.npcs().get(proto_id, {}).get("model", ""))
		var npc_path := NPC_MODEL % model_id
		scene = load(npc_path) as PackedScene if ResourceLoader.exists(npc_path) else null
		if scene == null:
			scene = load(MODEL) as PackedScene
			tint_color = NPC_TINTS.get(model_id, Color.WHITE)
			tint = true
	elif kind == "mob":
		var spec: Dictionary = GameData.mobs().get(proto_id, {})
		var path := MOB_MODEL % str(spec.get("model", "mob_%s" % proto_id))
		scale_factor = float(spec.get("scale", 1.0))
		scene = load(path) as PackedScene if ResourceLoader.exists(path) else null
		if scene == null:
			scene = load(MODEL) as PackedScene
			tint = true
	else:
		scene = load(MODEL) as PackedScene
	if scene == null:
		return
	var model := scene.instantiate() as Node3D
	add_child(model)
	_anim = _find_player(model)
	if _anim != null:
		for n in _anim.get_animation_list():
			if _short(n) in LOOPED:
				_anim.get_animation(n).loop_mode = Animation.LOOP_LINEAR
	if tint:
		model.scale = Vector3.ONE * (1.0 if kind == "npc" else 0.9) * scale_factor
		_tint(model, tint_color)
	else:
		model.scale = Vector3.ONE * scale_factor
	if kind == "player":
		_equip(model, str(GameData.classes().get(proto_id, {}).get("weapon", "")))
	_collect_meshes(model)
	if kind == "npc":
		_build_name(NpcDialog.display_name(proto_id))
	else:
		_build_bar()
	set_state("idle")


func set_state(s: String) -> void:
	state = s
	if _bar != null:
		_bar.visible = show_bar and s != "dead" and hp_max > 0
	var want: String = ANIM_FOR_STATE.get(s, "idle")
	if want == _current or _anim == null:
		return
	for n in _anim.get_animation_list():
		if _short(n) == want:
			_current = want
			_anim.play(n, 0.12)
			return


func set_hp(new_hp: int, new_max: int) -> void:
	hp = new_hp
	hp_max = new_max
	if _fill == null:
		return
	var f := clampf(float(hp) / float(maxi(hp_max, 1)), 0.0, 1.0)
	var q := _fill.mesh as QuadMesh
	q.size = Vector2(maxf(BAR_W * f, 0.001), BAR_H)
	q.center_offset = Vector3(-BAR_W * (1.0 - f) / 2.0, 0, 0.01)
	_bar.visible = show_bar and state != "dead" and hp_max > 0


func current_animation() -> String:
	return _current


func flash() -> void:
	if _meshes.is_empty():
		return
	if _flash_tween != null:
		_flash_tween.kill()
	if _flash_mat == null:
		_flash_mat = StandardMaterial3D.new()
		_flash_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		_flash_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_flash_mat.albedo_color = Color(1, 1, 1, 0.7)
	for m: MeshInstance3D in _meshes:
		m.material_overlay = _flash_mat
	_flash_tween = create_tween()
	_flash_tween.tween_property(_flash_mat, "albedo_color:a", 0.0, 0.18)
	_flash_tween.tween_callback(_clear_flash)


func _clear_flash() -> void:
	for m: MeshInstance3D in _meshes:
		m.material_overlay = null


func _equip(model: Node, weapon: String) -> void:
	var sk := _find_skeleton(model)
	if sk == null or not WEAPONS.has(weapon):
		return
	var sockets: Dictionary = WEAPONS[weapon]
	for socket: String in sockets:
		var path := WEAPON_MODEL % sockets[socket]
		if sk.find_bone(socket) < 0 or not ResourceLoader.exists(path):
			continue
		var att := BoneAttachment3D.new()
		sk.add_child(att)
		att.bone_name = socket
		att.add_child((load(path) as PackedScene).instantiate())


func _build_bar() -> void:
	_bar = Node3D.new()
	_bar.position.y = BAR_Y
	_bar.visible = false
	add_child(_bar)
	var bg := _bar_quad(Color(0.08, 0.08, 0.08), 0)
	(bg.mesh as QuadMesh).size = Vector2(BAR_W + 0.06, BAR_H + 0.05)
	_bar.add_child(bg)
	_fill = _bar_quad(Color(0.8, 0.15, 0.12), 1)
	_bar.add_child(_fill)


func _build_name(text: String) -> void:
	var l := Label3D.new()
	l.text = text
	l.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	l.no_depth_test = true
	l.pixel_size = 0.006
	l.font_size = 48
	l.outline_size = 10
	l.modulate = NPC_NAME_COLOR
	l.position.y = NAME_Y
	add_child(l)


func _bar_quad(c: Color, prio: int) -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	var q := QuadMesh.new()
	q.size = Vector2(BAR_W, BAR_H)
	mi.mesh = q
	var m := StandardMaterial3D.new()
	m.albedo_color = c
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.billboard_mode = BaseMaterial3D.BILLBOARD_ENABLED
	m.no_depth_test = true
	m.render_priority = prio
	mi.material_override = m
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	return mi


func _short(n: String) -> String:
	return n.get_slice("/", n.get_slice_count("/") - 1).get_slice("|", n.get_slice_count("|") - 1).to_lower()


func _find_player(n: Node) -> AnimationPlayer:
	if n is AnimationPlayer:
		return n
	for c in n.get_children():
		var r := _find_player(c)
		if r != null:
			return r
	return null


func _find_skeleton(n: Node) -> Skeleton3D:
	if n is Skeleton3D:
		return n
	for c in n.get_children():
		var r := _find_skeleton(c)
		if r != null:
			return r
	return null


func _collect_meshes(n: Node) -> void:
	if n is MeshInstance3D:
		_meshes.append(n)
	for c in n.get_children():
		_collect_meshes(c)


func _tint(n: Node, color: Color) -> void:
	if n is MeshInstance3D:
		var mi := n as MeshInstance3D
		for i in mi.mesh.get_surface_count():
			var m := mi.get_active_material(i)
			if m is BaseMaterial3D:
				var c := (m as BaseMaterial3D).duplicate() as BaseMaterial3D
				c.albedo_color = c.albedo_color * color
				mi.set_surface_override_material(i, c)
	for c in n.get_children():
		_tint(c, color)
