extends SceneTree
## Headless unit test: godot --headless --path client -s res://tests/version_test.gd

var _fails := 0


func _init() -> void:
	_run.call_deferred()


func _check(ok: bool, what: String) -> void:
	print(("PASS " if ok else "FAIL ") + what)
	if not ok:
		_fails += 1


func _run() -> void:
	var v := str(ProjectSettings.get_setting("application/config/version"))
	var parts := v.split(".")
	_check(parts.size() == 3 and parts[0].is_valid_int() and parts[1].is_valid_int() and parts[2].is_valid_int(), "project version is semver: " + v)
	_check(load("res://ui/login_screen.gd").version_text() == "Haelion " + v, "login screen shows project version")
	var src := FileAccess.get_file_as_string("res://main.gd")
	_check(src.find("application/config/version") >= 0 and src.find("const VERSION") < 0, "main reads the project version")
	_check(str(ProjectSettings.get_setting("application/config/name")) == "Haelion", "window title source is Haelion")
	quit(1 if _fails > 0 else 0)
