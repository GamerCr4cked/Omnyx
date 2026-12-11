extends SceneTree

## Dev-only visual smoke test. Boots the real host, captures the library,
## installs Exile from the in-repo package source, then launches it and captures
## a frame of the running game.
##
##   godot --path . --rendering-driver opengl3 --script res://tests/screenshot_runner.gd
##
## Output (ignored): _shot_library.png, _shot_library_installed.png, _shot_game.png

const GAMES := "user://omnyx_screens/games"
const SAVES := "user://omnyx_screens/saves"


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	_remove_tree("user://omnyx_screens")

	var packed: PackedScene = load("res://src/main.tscn")
	var main: Node = packed.instantiate()
	main.games_directory = GAMES
	main.save_directory = SAVES
	root.add_child(main)
	await _frames(10)
	await _capture("res://_shot_library.png")

	var installed := {"done": false}
	main.library.install_finished.connect(func(_id: String, _ok: bool, _err: String) -> void:
		installed["done"] = true
	)
	main.library.install_game("exile")
	var waited := 0
	while not bool(installed["done"]) and waited < 600:
		await process_frame
		waited += 1
	_expect(bool(installed["done"]), "exile installs from the package source")
	main.library.refresh()
	await _frames(5)
	await _capture("res://_shot_library_installed.png")

	var pkg: OmnyxPackage = main.library.get_installed("exile")
	_expect(pkg != null, "installed exile is discoverable")
	if pkg != null:
		main._launch_game(pkg)
		await _frames(30)
		_expect(main.runtime != null, "host launches the shared runtime")
		await _capture("res://_shot_game.png")

	print("SCREENS OK")
	quit(0)


func _expect(condition: bool, label: String) -> void:
	if condition:
		print("  ok  ", label)
	else:
		push_error("  FAIL  " + label)
		quit(1)


func _frames(count: int) -> void:
	for _index in range(count):
		await process_frame


func _capture(path: String) -> void:
	await RenderingServer.frame_post_draw
	var image := root.get_texture().get_image()
	image.save_png(path)
	print("wrote ", path)


func _remove_tree(path: String) -> void:
	if not DirAccess.dir_exists_absolute(path):
		return
	var dir := DirAccess.open(path)
	if dir == null:
		return
	var names: Array[String] = []
	dir.list_dir_begin()
	var entry := dir.get_next()
	while entry != "":
		names.append(entry)
		entry = dir.get_next()
	dir.list_dir_end()
	for name in names:
		var full := path.path_join(name)
		if DirAccess.dir_exists_absolute(full):
			_remove_tree(full)
		else:
			DirAccess.remove_absolute(full)
	var parent := DirAccess.open(path.get_base_dir())
	if parent != null:
		parent.remove(path.get_file())
