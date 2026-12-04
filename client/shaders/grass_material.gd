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
static func scatter(mm: MultiMesh, positions: PackedVector3Array, rng_seed: int = 1) -> void:
	var rng := RandomNumberGenerator.new()
	rng.seed = rng_seed
	mm.use_custom_data = true
	mm.instance_count = positions.size()
	for i in positions.size():
		var s := rng.randf_range(0.8, 1.25)
		var t := Transform3D(Basis(Vector3.UP, rng.randf() * TAU).scaled(Vector3(s, 1.0, s)), positions[i])
		mm.set_instance_transform(i, t)
		mm.set_instance_custom_data(i, Color(rng.randf(), rng.randf_range(0.7, 1.3), rng.randf(), 0.0))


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
static func positions_from_density(density: Image, size_m: Vector2, height_at: Callable, per_m2: float = 3.0, rng_seed: int = 1, origin_m: Vector2 = Vector2.ZERO) -> PackedVector3Array:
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
				out.append(Vector3(wx, height_at.call(wx, wz), wz))
			x += step
		z += step
	return out
