extends SceneTree

## Dev-only visual check. Runs the real scene twice and writes ignored PNGs:
##   godot --path . --script res://tests/screenshot_runner.gd
## Output: _shot_house.png and _shot_dream.png in the project root.

func _initialize() -> void:
	_run()


func _run() -> void:
	var store = load("res://src/data/SaveStore.gd").new("user://omnyx_screens")
	store.save("exile", 1, {
		"map": "ren_house",
		"x": 5,
		"y": 4,
		"facing": "down",
		"tether": 100.0,
		"dream": 5.0,
		"flags": {"intro_seen": true},
		"resolved": {},
	})

	var main = load("res://src/main.tscn").instantiate()
	main.save_directory = "user://omnyx_screens"
	root.add_child(main)
	await _frames(45)
	await _capture("res://_shot_house.png")

	main._enter_dream()
	await _frames(45)
	await _capture("res://_shot_dream.png")

	quit(0)


func _frames(count: int) -> void:
	for _index in range(count):
		await process_frame


func _capture(path: String) -> void:
	await RenderingServer.frame_post_draw
	var image := root.get_texture().get_image()
	image.save_png(path)
	print("wrote ", path)
