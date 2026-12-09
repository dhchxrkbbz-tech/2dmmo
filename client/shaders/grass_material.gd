class_name GrassMaterial
extends RefCounted
## grass.gdshader helpers: material factory, MultiMesh scatter, trample interactors.

const SHADER := preload("res://shaders/grass.gdshader")
const MAX_INTERACTORS := 8


static func make() -> ShaderMaterial:
	var m := ShaderMaterial.new()
	m.shader = SHADER
	return m


## Fills mm (use_custom_data = true, transform_format 3D) with one blade clump per position.
## `dry_fn(x, z) -> float` (optional) is the dry / dirt tint 0..1 written to the custom data alpha.
static func scatter(mm: MultiMesh, positions: PackedVector3Array, rng_seed: int = 1, dry_fn: Callable = Callable()) -> void:
	var rng := RandomNumberGenerator.new()
	rng.seed = rng_seed
	mm.use_custom_data = true
	mm.instance_count = positions.size()
	for i in positions.size():
		var s := rng.randf_range(0.8, 1.25)
		var t := Transform3D(Basis(Vector3.UP, rng.randf() * TAU).scaled(Vector3(s, 1.0, s)), positions[i])
		mm.set_instance_transform(i, t)
		var dry := float(dry_fn.call(positions[i].x, positions[i].z)) if dry_fn.is_valid() else 0.0
		mm.set_instance_custom_data(i, Color(rng.randf(), rng.randf_range(0.75, 1.3), rng.randf(), dry))


## Up to MAX_INTERACTORS world positions (player / mobs); unused slots get radius 0.
static func set_interactors(mat: ShaderMaterial, points: Array, radius: float = 1.2) -> void:
	var arr := PackedVector4Array()
	arr.resize(MAX_INTERACTORS)
	for i in MAX_INTERACTORS:
		if i < points.size():
			var p: Vector3 = points[i]
			arr[i] = Vector4(p.x, p.y, p.z, radius)
	mat.set_shader_parameter("interactors", arr)


## Instance positions from grass.png density (0..255): expected `per_m2` clumps at density 255. Jittered grid, origin_m = meta origin.
## height_at(x, z) -> float comes from the terrain (A); returns blade base positions.
static func positions_from_density(density: Image, size_m: Vector2, height_at: Callable, per_m2: float = 3.0, rng_seed: int = 1, origin_m: Vector2 = Vector2.ZERO, accept: Callable = Callable()) -> PackedVector3Array:
	var rng := RandomNumberGenerator.new()
	rng.seed = rng_seed
	var out := PackedVector3Array()
	var step := 1.0 / sqrt(per_m2)
	var z := 0.0
	while z < size_m.y:
		var x := 0.0
		while x < size_m.x:
			var px := clampi(int((x / size_m.x) * density.get_width()), 0, density.get_width() - 1)
			var pz := clampi(int((z / size_m.y) * density.get_height()), 0, density.get_height() - 1)
			if rng.randf() < density.get_pixel(px, pz).r:
				var wx := x + rng.randf() * step + origin_m.x
				var wz := z + rng.randf() * step + origin_m.y
				if accept.is_valid() and not bool(accept.call(wx, wz)):
					x += step
					continue
				out.append(Vector3(wx, height_at.call(wx, wz), wz))
			x += step
		z += step
	return out


## A grass tuft: `blades` tapered, bent blades in a small disc, each `segs` segments (a quad per segment below a tip
## triangle). Vertex colour R = sway weight (0 root .. 1 tip), G = per-blade tint variation.
static func tuft_mesh(blades: int, segs: int, width: float, h_min: float, h_max: float, radius: float, rng_seed: int = 3) -> ArrayMesh:
	var rng := RandomNumberGenerator.new()
	rng.seed = rng_seed
	var verts := PackedVector3Array()
	var norms := PackedVector3Array()
	var cols := PackedColorArray()
	var idx := PackedInt32Array()
	for b in blades:
		var a := rng.randf() * TAU
		var r := sqrt(rng.randf()) * radius
		var base := Vector3(cos(a) * r, 0.0, sin(a) * r)
		var yaw := rng.randf() * TAU
		var side := Vector3(cos(yaw), 0.0, -sin(yaw))
		var face := Vector3(sin(yaw), 0.0, cos(yaw))
		var h := rng.randf_range(h_min, h_max)
		var lean := rng.randf_range(0.05, 0.4) * h
		var lean_dir := Vector3(cos(yaw + rng.randf_range(-1.0, 1.0)), 0.0, sin(yaw + rng.randf_range(-1.0, 1.0)))
		var tint := rng.randf()
		var first := verts.size()
		for i in segs:
			var t := float(i) / float(segs)
			var w := width * (1.0 - t * 0.7)
			var c := base + Vector3(0, h * t, 0) + lean_dir * lean * t * t
			verts.append(c - side * w)
			verts.append(c + side * w)
			for k in 2:
				norms.append((face + Vector3(0, 0.6, 0)).normalized())
				cols.append(Color(t, tint, 0.0))
		verts.append(base + Vector3(0, h, 0) + lean_dir * lean)
		norms.append((face + Vector3(0, 0.6, 0)).normalized())
		cols.append(Color(1.0, tint, 0.0))
		for i in segs - 1:
			var q := first + i * 2
			idx.append_array([q, q + 1, q + 2, q + 1, q + 3, q + 2])
		var top := first + (segs - 1) * 2
		idx.append_array([top, top + 1, first + segs * 2])
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = verts
	arrays[Mesh.ARRAY_NORMAL] = norms
	arrays[Mesh.ARRAY_COLOR] = cols
	arrays[Mesh.ARRAY_INDEX] = idx
	var m := ArrayMesh.new()
	m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	return m
