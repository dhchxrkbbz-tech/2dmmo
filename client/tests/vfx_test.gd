extends SceneTree
## Headless test: godot --headless --path client -s res://tests/vfx_test.gd

var _fails := 0


func _init() -> void:
	_run.call_deferred()


func _check(ok: bool, what: String) -> void:
	print(("PASS " if ok else "FAIL ") + what)
	if not ok:
		_fails += 1


func _run() -> void:
	var world := Node3D.new()
	root.add_child(world)
	_check(VfxAssets.arrow_scene() != null, "arrow glb loads")
	var arrow := VfxAssets.arrow_instance()
	_check(arrow != null, "shaft instance")
	if arrow != null:
		arrow.free()
	for n in ["orb", "ground", "telegraph"]:
		_check(VfxAssets.shader(n) != null, "shader " + n)
	var target := Node3D.new()
	var mi := MeshInstance3D.new()
	mi.mesh = BoxMesh.new()
	target.add_child(mi)
	world.add_child(target)
	target.position = Vector3(10, 0, 0)
	var before := world.get_child_count()
	Vfx.cast(world, Vector3.ZERO, Vector3(10, 0, 0), {"shape": "projectile", "speed": 22.0}, "attack", "ranger", target)
	_check(world.get_child_count() == before, "cast event no longer spawns projectiles")
	_check(Vfx.projectile_kind(true, "x") == ProjectileFx.Kind.DARK and Vfx.projectile_kind(false, "ranger") == ProjectileFx.Kind.ARROW and Vfx.projectile_kind(false, "cleric") == ProjectileFx.Kind.HOLY, "projectile kind by caster")
	var shaft := Vfx.projectile(world, Vector3.ZERO, Vector2(1, 0), 22.0, 30.0, ProjectileFx.Kind.ARROW, false)
	var holy := Vfx.projectile(world, Vector3.ZERO, Vector2(0, 1), 25.0, 14.0, ProjectileFx.Kind.HOLY, true)
	var dark := Vfx.projectile(world, Vector3.ZERO, Vector2(-1, 0), 18.0, 14.0, ProjectileFx.Kind.DARK, false)
	await create_timer(0.5).timeout
	_check(shaft.position.x > 8.0 and shaft.position.x < 14.0 and absf(shaft.position.y - 1.1) < 0.001, "shaft flies straight along dir at chest height (x=%.1f)" % shaft.position.x)
	_check(holy.position.z > 10.0 and absf(holy.position.x) < 0.001, "holy bolt flies along its own dir, not to the cast target")
	await create_timer(0.7).timeout
	_check(shaft.position.x > 20.0 and shaft.position.x <= 30.001, "projectile passes the old target point")
	Vfx.projectile_end(shaft, Vector3(10, 0, 0), "hit", target)
	Vfx.projectile_end(holy, Vector3(0, 0, 8), "blocked", null)
	Vfx.projectile_end(dark, Vector3(-5, 0, 0), "range", null)
	await create_timer(0.8).timeout
	_check(is_instance_valid(target) and target.get_child_count() >= 2, "shaft stuck in the hit target")
	_check(not is_instance_valid(dark), "range end fades the projectile out")
	Vfx.cast(world, Vector3.ZERO, Vector3(5, 0, 0), {"shape": "circle", "radius": 4.0}, "arrow_rain", "ranger", null)
	Vfx.cast(world, Vector3.ZERO, Vector3(5, 0, 0), {"shape": "circle", "radius": 5.0, "heal_pct": 0.25}, "heal_circle", "cleric", null)
	Vfx.hit_flash(target, true)
	_check(mi.material_overlay != null, "hit flash sets overlay")
	await create_timer(0.3).timeout
	_check(mi.material_overlay == null, "hit flash restores overlay")
	Vfx.hit_flash(null)
	Vfx.swing_trail(null, 0.2, true)
	var freed := Node3D.new()
	world.add_child(freed)
	freed.free()
	Vfx.swing_trail(freed if is_instance_valid(freed) else null, 0.2, false)
	var weapon := Node3D.new()
	var wm := MeshInstance3D.new()
	var bm := BoxMesh.new()
	bm.size = Vector3(0.1, 0.1, 1.0)
	wm.mesh = bm
	wm.position = Vector3(0, 0, 0.5)
	weapon.add_child(wm)
	world.add_child(weapon)
	Vfx.swing_trail(weapon, 0.2, true)
	await create_timer(0.1).timeout
	weapon.free()
	await create_timer(0.6).timeout
	var trails := 0
	for c in world.get_children():
		if c is SwingTrail:
			trails += 1
	_check(trails == 0, "swing trail freed after weapon freed")
	var ev := {"shape": "circle", "src": 1, "pos": [0, 0], "yaw": 0.0, "resolve_tick": 20.0, "radius": 3.0}
	for shape in ["circle", "cone", "line"]:
		ev.shape = shape
		ev.angle = 90.0
		ev.length = 5.0
		ev.width = 2.0
		var sp := Telegraph.parse(ev, 10.0)
		var t := TelegraphFx.new()
		world.add_child(t)
		t.setup(sp, Color.RED)
		_check(t.update(15.0), "telegraph_fx " + shape)
		_check(not t.update(40.0), "telegraph_fx expires " + shape)
	await create_timer(3.5).timeout
	_check(VfxAssets.active_emitters == 0, "emitters released (%d)" % VfxAssets.active_emitters)
	print("FAILS: %d" % _fails)
	quit(1 if _fails > 0 else 0)
