class_name DeckView
extends Node3D
## Plain visual of a map's deck surfaces (decks.json): one mesh per material (double-sided top, a 0.15 m slab) and the rail
## boxes. It is the stand-in until the art kit (C-071) brings real planks; the walkable rules never read it.

const SLAB := 0.15
const COLORS := {
	"wood": Color(0.52, 0.36, 0.2), "stone": Color(0.55, 0.55, 0.52), "rope": Color(0.6, 0.5, 0.3),
	"bark": Color(0.36, 0.26, 0.16), "moss": Color(0.3, 0.42, 0.2), "": Color(0.52, 0.36, 0.2),
}
const RAIL_COLOR := Color(0.32, 0.22, 0.13)


static func build(decks: DeckMap) -> DeckView:
	var v := DeckView.new()
	v.name = "Decks"
	var ids := decks.surfaces.keys()
	ids.sort()
	var by_mat := {}
	for sid in ids:
		var s: Dictionary = decks.surfaces[sid]
		if not s.draw:
			continue
		if not by_mat.has(s.mat):
			by_mat[s.mat] = SurfaceTool.new()
			(by_mat[s.mat] as SurfaceTool).begin(Mesh.PRIMITIVE_TRIANGLES)
		for piece in s.pieces:
			_slab(by_mat[s.mat], piece[0], piece[1])
	for mat in by_mat:
		var st: SurfaceTool = by_mat[mat]
		st.generate_normals()
		v._add_mesh(st.commit(), COLORS.get(mat, COLORS[""]), "Deck_" + str(mat))
	var rails := SurfaceTool.new()
	rails.begin(Mesh.PRIMITIVE_TRIANGLES)
	for seg in decks.rail_segments():
		for lift in [1.0, 0.5]:
			_bar(rails, seg[0] + Vector3(0, lift, 0), seg[1] + Vector3(0, lift, 0))
		_bar(rails, seg[0], seg[0] + Vector3(0, 1.0, 0))
	rails.generate_normals()
	v._add_mesh(rails.commit(), RAIL_COLOR, "Rails")
	return v


func _add_mesh(mesh: ArrayMesh, color: Color, node_name: String) -> void:
	var m := StandardMaterial3D.new()
	m.albedo_color = color
	m.roughness = 0.9
	m.cull_mode = BaseMaterial3D.CULL_DISABLED
	mesh.surface_set_material(0, m)
	var mi := MeshInstance3D.new()
	mi.name = node_name
	mi.mesh = mesh
	add_child(mi)


## Top face at the surface height and the same polygon `SLAB` lower (the underside seen from below).
static func _slab(st: SurfaceTool, xz: Array, spec: Array) -> void:
	var poly := PackedVector2Array()
	for p in xz:
		poly.append(Vector2(p[0], p[1]))
	var idx := Geometry2D.triangulate_polygon(poly)
	for drop in [0.0, SLAB]:
		for i in range(0, idx.size(), 3):
			for k in [0, 1, 2]:
				var p := poly[idx[i + k]]
				st.add_vertex(Vector3(p.x, DeckMap._height(spec, p.x, p.y) - drop, p.y))


## A thin square bar between two points.
static func _bar(st: SurfaceTool, a: Vector3, b: Vector3) -> void:
	var d := b - a
	if d.length() < 1e-4:
		return
	var box := BoxMesh.new()
	box.size = Vector3(0.08, 0.08, d.length())
	var up := Vector3.UP if absf(d.normalized().y) < 0.99 else Vector3.RIGHT
	st.append_from(box, 0, Transform3D(Basis.looking_at(d.normalized(), up), (a + b) / 2.0))
