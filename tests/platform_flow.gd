extends SceneTree

## End-to-end platform flow: build a zip package, install it through a local
## feed, launch it in the runtime, update it without losing saves, reset the
## saves, then uninstall. Run with:
##   godot --headless --path . --script res://tests/platform_flow.gd

const TEST_GAMES := "user://games_test"
const TEST_SAVES := "user://saves_test"
const TEST_CONFIG := "user://config_test"
const TEST_ZIP := "user://test_exile.zip"
const TEST_FEED := "user://test_exile_feed.json"
const SOURCE_DIR := "res://Games/exile"

var _checks := 0
var _failures := 0


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	OmnyxInput.ensure_default_actions()
	_clean_test_paths()

	var library := GameLibrary.new()
	library.games_dir = TEST_GAMES
	library.saves_dir = TEST_SAVES
	library.config_dir = TEST_CONFIG
	root.add_child(library)
	await process_frame

	if not _build_zip():
		_fail("could not build test package zip")
		_exit()
		return

	var sha := FileAccess.get_sha256(TEST_ZIP)
	_write_json(TEST_FEED, {
		"version": "9.9.9",
		"download_url": TEST_ZIP,
		"sha256": sha,
		"notes": "test feed",
	})
	library.catalogue = {"games": [{"id": "exile", "feed": TEST_FEED}]}

	var install := _watch(library.install_finished)
	library.install_game("exile")
	await _wait(install)
	var install_result: Array = install["result"]
	_check(bool(install_result[1]), "install succeeds")
	_check(str(install_result[2]) == "", "install reports no error: " + str(install_result[2]))

	library.refresh()
	var pkg := library.get_installed("exile")
	_check(pkg != null, "installed package is discoverable")
	if pkg == null:
		_exit()
		return
	_check(pkg.get_version() == "0.1.0", "installed version comes from game.json")
	_check(pkg.get_entry_world() == "exile", "package entry world is exile")

	var world := OmnyxWorld.open_from_package(pkg, pkg.get_entry_world())
	_check(not world.manifest.is_empty(), "world manifest loads from user://")
	var map := world.load_map("ren_house")
	_check(map != null, "map loads from installed package")
	var sheet := world.resolve_asset("ren.png")
	_check(sheet.begins_with(TEST_GAMES), "package art resolves inside the install dir")
	_check(world.load_texture(sheet) != null, "package PNG loads without the importer")

	var runtime := OmnyxGameRuntime.new()
	root.add_child(runtime)
	runtime.setup(pkg, world, TEST_SAVES, 1)
	runtime.start()
	await process_frame
	await process_frame
	_check(runtime.map != null, "runtime starts on an installed package")
	_check(runtime.map_id == "ren_house", "runtime opens the start map")
	_check(runtime.player != null, "runtime creates the player")
	runtime._save_game()
	var save_path := TEST_SAVES.path_join("exile").path_join("slot_1.json")
	_check(FileAccess.file_exists(save_path), "runtime writes a save outside the package")
	_check(runtime.story_ready, "runtime loads the entry story")
	_check(
		runtime.hud.objective_text == runtime.story.current_objective().to_upper(),
		"HUD objective comes from the story"
	)
	_check(not runtime.stage.backdrop.is_empty(), "stage paints the backdrop from its set")
	_check(runtime.stage.cast_portraits.has("ren"), "stage builds portraits for the cast")

	runtime.flags["intro_seen"] = true
	runtime._advance_story()
	_check(runtime.story.index == 1, "story advances when the intro flag is set")
	runtime.flags["examined_notes"] = true
	runtime.flags["examined_workbench"] = true
	runtime.flags["examined_window"] = true
	runtime._advance_story()
	_check(runtime.story.index == 2, "story advances through the house beat")
	runtime.flags["dream_action_completed"] = true
	runtime._advance_story()
	_check(runtime.story.index == 3, "story advances through the dream door beat")
	_check(
		runtime.hud.objective_text == runtime.story.current_objective().to_upper(),
		"HUD objective follows the new beat"
	)

	runtime.stage_active = false
	runtime.player.locked = false
	runtime._change_map("hollowbrook", 24, 23, "up")
	runtime._world_interact()
	_check(runtime.dialogue_box.active, "talking to an NPC opens the dialogue box")
	_check(runtime.player.locked, "dialogue locks player movement")
	var guard := 0
	while runtime.dialogue_box.active and guard < 40:
		runtime.dialogue_box._advance()
		guard += 1
	_check(not runtime.dialogue_box.active, "dialogue closes at the last line")
	_check(not runtime.player.locked, "dialogue returns control to the player")

	runtime._open_menu("QUEST")
	_check(runtime.menu.active, "quest screen opens from the keyboard")
	_check(runtime.menu.story == runtime.story, "quest screen reads the active story")
	Input.action_press("menu_back")
	runtime.menu._process(0.0)
	Input.action_release("menu_back")
	_check(runtime.menu.active, "Esc does not close the in-game menu")
	Input.action_press("menu_close")
	runtime.menu._process(0.0)
	Input.action_release("menu_close")
	_check(not runtime.menu.active and not runtime.player.locked, "Backspace closes the in-game menu")
	runtime.queue_free()
	await process_frame

	var overlay := OmnyxPlatformOverlay.new()
	overlay.settings_path = TEST_CONFIG.path_join("overlay_settings.cfg")
	overlay.set_game_info("Exile", "0.1.0")
	root.add_child(overlay)
	overlay.size = Vector2(640, 360)
	var logo := overlay._logo_rect()
	_check(
		logo.position.x > 0.0 and logo.end.x <= 640.0 and logo.position.y >= 24.0,
		"Omnyx mark sits inside the game screen"
	)
	Input.action_press("menu_back")
	overlay._process(0.0)
	Input.action_release("menu_back")
	_check(overlay.active, "Esc opens the Omnyx overlay")
	overlay.close()

	var click := InputEventMouseButton.new()
	click.button_index = MOUSE_BUTTON_LEFT
	click.pressed = true
	click.position = logo.get_center()
	overlay._gui_input(click)
	_check(overlay.active, "clicking the Omnyx mark opens the overlay")
	overlay.close()

	overlay.open()
	_check(overlay.active, "Omnyx overlay opens from the game")
	overlay._move_selection(2)
	_check(overlay.selected_index == 2, "overlay selection moves with the keyboard")
	overlay._activate()
	_check(overlay.confirm_action == "leave", "leaving the game asks for confirmation")
	overlay._back()
	_check(overlay.confirm_action == "", "Esc cancels the leave confirmation")
	overlay.open_settings()
	_check(overlay.page == "SETTINGS", "Omnyx settings page opens")
	overlay._move_selection(1)
	overlay._change_setting(1)
	_check(overlay.master_volume == 90, "master volume changes from the platform settings")
	overlay.close()
	_check(not overlay.active, "Omnyx overlay closes back to the game")

	var reloaded := OmnyxPlatformOverlay.new()
	reloaded.settings_path = overlay.settings_path
	root.add_child(reloaded)
	_check(reloaded.master_volume == 90, "platform settings persist between launches")
	reloaded.queue_free()
	overlay.queue_free()
	await process_frame

	var main: Node = load("res://src/main.tscn").instantiate()
	main.games_directory = TEST_GAMES
	main.save_directory = TEST_SAVES
	root.add_child(main)
	await process_frame
	main.library.refresh()
	var host_pkg: OmnyxPackage = main.library.get_installed("exile")
	_check(host_pkg != null, "host discovers the installed package")
	if host_pkg != null:
		main._launch_game(host_pkg)
		await process_frame
		await process_frame
		_check(
			main.runtime != null and main.platform_overlay != null,
			"host launches the game with the platform overlay"
		)
		main.platform_overlay.open()
		_check(paused, "platform overlay pauses the running game")
		main.platform_overlay.close()
		_check(not paused, "resuming unpauses the running game")
		main.platform_overlay.open()
		main.platform_overlay.selected_index = 2
		main.platform_overlay._activate()
		main.platform_overlay._activate()
		await process_frame
		_check(main.runtime == null, "leaving the game frees the runtime")
		_check(main.library_ui.active, "leaving the game opens the library")
		_check(not paused, "leaving the game unpauses the tree")
	main.queue_free()
	await process_frame

	var update := _watch(library.update_finished)
	library.update_game("exile")
	await _wait(update)
	var update_result: Array = update["result"]
	_check(bool(update_result[1]), "update succeeds: " + str(update_result[2]))
	_check(FileAccess.file_exists(save_path), "update keeps the save file")
	_check(library.is_installed("exile"), "game is still installed after update")

	_check(library.reset_game_data("exile"), "reset data succeeds")
	_check(not FileAccess.file_exists(save_path), "reset removes the save")
	_check(library.is_installed("exile"), "reset keeps the installed package")

	_check(library.uninstall_game("exile"), "uninstall succeeds")
	_check(not library.is_installed("exile"), "uninstall removes the package")

	_clean_test_paths()
	_exit()

func _watch(signal_ref: Signal) -> Dictionary:
	var state := {"done": false, "result": [false, false, ""]}
	var handler := func(_id: String, success: bool, error: String) -> void:
		state["done"] = true
		state["result"] = [true, success, error]
	signal_ref.connect(handler)
	return state


func _wait(state: Dictionary, frames: int = 1200) -> void:
	var waited := 0
	while not bool(state.get("done", false)) and waited < frames:
		await process_frame
		waited += 1


func _build_zip() -> bool:
	DirAccess.remove_absolute(TEST_ZIP)
	var packer := ZIPPacker.new()
	if packer.open(TEST_ZIP) != OK:
		return false
	var ok := _add_zip_dir(packer, SOURCE_DIR, "")
	packer.close()
	return ok


func _add_zip_dir(packer: ZIPPacker, source: String, prefix: String) -> bool:
	var dir := DirAccess.open(source)
	if dir == null:
		return false
	dir.list_dir_begin()
	var entry := dir.get_next()
	while entry != "":
		if entry == ".gitkeep":
			entry = dir.get_next()
			continue
		var from := source.path_join(entry)
		var zip_name := prefix + entry
		if dir.current_is_dir():
			if not _add_zip_dir(packer, from, zip_name + "/"):
				dir.list_dir_end()
				return false
		elif not entry.ends_with(".import") and not entry.ends_with(".uid"):
			var bytes := FileAccess.get_file_as_bytes(from)
			packer.start_file(zip_name)
			packer.write_file(bytes)
			packer.close_file()
		entry = dir.get_next()
	dir.list_dir_end()
	return true


func _write_json(path: String, data: Dictionary) -> void:
	var file := FileAccess.open(path, FileAccess.WRITE)
	if file == null:
		return
	file.store_string(JSON.stringify(data, "  ", true))


func _clean_test_paths() -> void:
	DirAccess.remove_absolute(TEST_ZIP)
	DirAccess.remove_absolute(TEST_FEED)
	_remove_tree(TEST_GAMES)
	_remove_tree(TEST_SAVES)
	_remove_tree(TEST_CONFIG)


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


func _check(condition: bool, label: String) -> void:
	_checks += 1
	if condition:
		print("OK   ", label)
	else:
		_fail(label)


func _fail(label: String) -> void:
	_failures += 1
	print("FAIL ", label)


func _exit() -> void:
	print("\n%d checks, %d failures" % [_checks, _failures])
	quit(0 if _failures == 0 else 1)
