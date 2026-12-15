extends SceneTree

## Dev-only visual smoke test. Boots the real host, captures the library,
## installs Exile from the in-repo package source, then launches it and captures
## a frame of the running game.
##
##   godot --path . --rendering-driver opengl3 --script res://tests/screenshot_runner.gd
##
## Output (ignored): _shot_library.png, _shot_library_installed.png,
## _shot_library_update.png, _shot_library_actions.png, _shot_library_busy.png,
## _shot_game.png, _shot_hud.png, _shot_stage.png, _shot_stage_road.png,
## _shot_dialogue.png, _shot_quest.png, _shot_map.png, _shot_settings.png,
## _shot_platform.png, _shot_platform_settings.png, _shot_thornreach_gate.png,
## _shot_thornreach.png, _shot_inn.png, _shot_chapel.png, _shot_chapel_stage.png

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

	# Distribution chrome: pending-update badge, release notes and job progress.
	if pkg != null:
		main.library.pending_updates["exile"] = {
			"version": "0.2.0",
			"notes": "Arc II: The Seeded Rumor. Thornreach opens its south gate: the Lampside Inn, the market, the Sunken Chapel, and the agent who carried the accusation into Hollowbrook.",
		}
		main.library_ui.queue_redraw()
		await _frames(3)
		await _capture("res://_shot_library_update.png")

		main.library_ui._action_pkg = pkg
		main.library_ui._action_index = 1
		main.library_ui._actions_open = true
		await _frames(3)
		await _capture("res://_shot_library_actions.png")
		main.library_ui._actions_open = false

		main.library_ui._busy = true
		main.library_ui._busy_text = "UPDATING EXILE"
		main.library_ui._busy_phase = "DOWNLOADING (1.2 MB)"
		main.library_ui._busy_progress = 0.42
		await _frames(2)
		await _capture("res://_shot_library_busy.png")
		main.library_ui._busy = false
		main.library.pending_updates.erase("exile")

	if pkg != null:
		main._launch_game(pkg)
		await _frames(30)
		_expect(main.runtime != null, "host launches the shared runtime")
		await _capture("res://_shot_game.png")

		var runtime: OmnyxGameRuntime = main.runtime
		runtime.stage_active = false
		runtime.stage.active = false
		runtime.stage.hide()
		runtime.hud.visible = true
		runtime.player.locked = false
		runtime._refresh_objective()
		await _frames(3)
		await _capture("res://_shot_hud.png")
		runtime._start_stage("camp_arc1")
		await _frames(8)
		await _capture("res://_shot_stage.png")
		runtime._start_stage("exile_sequence")
		await _frames(8)
		await _capture("res://_shot_stage_road.png")
		runtime.stage.active = false
		runtime.stage.hide()
		runtime.stage_active = false
		runtime.hud.visible = true
		runtime.player.locked = false
		runtime._change_map("hollowbrook", 24, 23, "up")
		runtime._world_interact()
		_expect(runtime.dialogue_box.active, "NPC dialogue opens in the live runtime")
		await _frames(4)
		await _capture("res://_shot_dialogue.png")
		runtime.dialogue_box.reveal_all()
		await _frames(2)
		await _capture("res://_shot_dialogue_revealed.png")
		runtime.dialogue_box.close()
		runtime._open_menu("QUEST")
		_expect(runtime.menu.active, "quest screen opens in the live runtime")
		await _frames(3)
		await _capture("res://_shot_quest.png")
		runtime.menu.close()
		runtime._open_menu("MAP")
		await _frames(3)
		await _capture("res://_shot_map.png")
		runtime.menu.close()
		runtime._open_menu("SETTINGS")
		await _frames(3)
		await _capture("res://_shot_settings.png")
		runtime.menu.close()

		_expect(main.platform_overlay != null, "host adds the Omnyx platform overlay")
		main.platform_overlay.open()
		_expect(main.platform_overlay.active, "Omnyx overlay opens from the game")
		await _frames(3)
		await _capture("res://_shot_platform.png")
		main.platform_overlay.open_settings()
		await _frames(3)
		await _capture("res://_shot_platform_settings.png")
		main.platform_overlay.close()

		# Arc 2 content: the Thornreach gate, square, and a chapel stage.
		runtime._enter_next_story({
			"story": "arc2",
			"map": "thornreach_gate",
			"x": 19,
			"y": 18,
			"facing": "up",
		})
		await _frames(8)
		await _capture("res://_shot_thornreach_gate.png")
		runtime._change_map("thornreach_square", 30, 22, "up")
		await _frames(8)
		await _capture("res://_shot_thornreach.png")
		runtime._change_map("thornreach_inn", 10, 11, "up")
		await _frames(8)
		await _capture("res://_shot_inn.png")
		runtime._change_map("sunken_chapel", 22, 25, "up")
		await _frames(8)
		await _capture("res://_shot_chapel.png")
		runtime._start_stage("warden_confrontation")
		await _frames(8)
		await _capture("res://_shot_chapel_stage.png")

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
