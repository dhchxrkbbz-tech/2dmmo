class_name LootView
extends Node3D
## Ground loot: prop model when one exists, else a primitive bag / coin pile, with a rarity-colored
## beam and a name label shown on hover or while Alt is held.

const PROP_MODEL := "res://assets/generated/props/%s.glb"
const GOLD := "gold"
const GOLD_COLOR := Color("#E0C060")
const BEAM_H := 2.2
const LABEL_Y := 0.9

var proto := ""
var rarity := "common"
var color := Color.WHITE

var _label: Label3D


func setup(proto_id: String, rarity_id: String) -> void:
	proto = proto_id
	rarity = rarity_id
	color = GOLD_COLOR if proto == GOLD else ItemInfo.rarity_color(rarity)
	_add_body()
	_add_beam()
	_label = Label3D.new()
	_label.text = title()
	_label.modulate = color
	_label.outline_size = 8
	_label.font_size = 40
	_label.pixel_size = 0.006
	_label.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	_label.no_depth_test = true
	_label.position.y = LABEL_Y
	_label.visible = false
	add_child(_label)


func title() -> String:
	return "Gold" if proto == GOLD else ItemInfo.display_name({"base": proto})


func set_label_visible(on: bool) -> void:
	_label.visible = on


func label_visible() -> bool:
	return _label != null and _label.visible


## Gold → coin pile; items with a ground prop → that prop; everything else (e.g. gear) → loot bag.
static func model_path(proto_id: String) -> String:
	if proto_id == GOLD:
		return PROP_MODEL % "prop_gold_pile"
	var model := str(GameData.items().get("bases", {}).get(proto_id, {}).get("model", ""))
	if model != "" and ResourceLoader.exists(PROP_MODEL % model):
		return PROP_MODEL % model
	return PROP_MODEL % "prop_loot_bag"


func _add_body() -> void:
	var path := model_path(proto)
	if path != "" and ResourceLoader.exists(path):
		add_child((load(path) as PackedScene).instantiate())
		return
	var mi := MeshInstance3D.new()
	var mat := StandardMaterial3D.new()
	if proto == GOLD:
		var m := CylinderMesh.new()
		m.top_radius = 0.22
		m.bottom_radius = 0.26
		m.height = 0.12
		mi.mesh = m
		mi.position.y = 0.06
		mat.albedo_color = GOLD_COLOR
		mat.metallic = 0.8
	else:
		var m := SphereMesh.new()
		m.radius = 0.25
		m.height = 0.4
		mi.mesh = m
		mi.position.y = 0.2
		mat.albedo_color = Color(0.45, 0.32, 0.2)
	mi.mesh.surface_set_material(0, mat)
	add_child(mi)


func _add_beam() -> void:
	var mi := MeshInstance3D.new()
	var m := CylinderMesh.new()
	m.top_radius = 0.05
	m.bottom_radius = 0.12
	m.height = BEAM_H
	mi.mesh = m
	mi.position.y = BEAM_H / 2.0
	var mat := StandardMaterial3D.new()
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	mat.albedo_color = Color(color, 0.35)
	mi.material_override = mat
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(mi)
	var light := OmniLight3D.new()
	light.light_color = color
	light.omni_range = 2.5
	light.light_energy = 0.8
	light.position.y = 0.6
	add_child(light)
