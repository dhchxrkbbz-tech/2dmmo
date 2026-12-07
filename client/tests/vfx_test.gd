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
	_check(arrow != null, "arrow instance")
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
	var bow := {"shape": "projectile", "speed": 22.0}
	Vfx.cast(world, Vector3.ZERO, Vector3(10, 0, 0), bow, "attack", "ranger", target)
	Vfx.cast(world, Vector3.ZERO, Vector3(10, 0, 0), {"shape": "projectile", "speed": 25.0}, "smite", "cleric", null)
	Vfx.cast(world, Vector3.ZERO, Vector3(10, 0, 0), {"shape": "projectile", "speed": 18.0, "owner": "mob"}, "acolyte_bolt", "cultist_acolyte", null)
	Vfx.cast(world, Vector3.ZERO, Vector3(5, 0, 0), {"shape": "circle", "radius": 4.0}, "arrow_rain", "ranger", null)
	Vfx.cast(world, Vector3.ZERO, Vector3(5, 0, 0), {"shape": "circle", "radius": 5.0, "heal_pct": 0.25}, "heal_circle", "cleric", null)
	var kids := world.get_child_count()
	_check(kids >= 6, "effects spawned (%d children)" % kids)
	await create_timer(0.8).timeout
	_check(is_instance_valid(target) and target.get_child_count() >= 2, "arrow stuck in target")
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
