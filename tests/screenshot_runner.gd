extends SceneTree

## Dev-only visual check. Runs the real scene through the slice and writes
## ignored PNGs:
##   godot --path . --script res://tests/screenshot_runner.gd
## Output: _shot_house.png, _shot_dream.png, _shot_road.png,
##         _shot_wolf.png and _shot_spell.png in the project root.
##
## It also asserts the data-driven wolf -> Emberlight -> bramble chain, so a
## green run means the mini-arc is actually playable.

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
		"dream": 3.0,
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

	main._wake()
	await _frames(10)

	main._change_map("road", 6, 10, "right")
	await _frames(30)
	await _capture("res://_shot_road.png")

	main._change_map("road", 12, 10, "right")
	await _frames(10)
	await _capture("res://_shot_wolf.png")
	_expect(main.combat.enemies.size() == 1, "wolf is present on the road")
	_expect(main.combat.enemies[0].state == "attack", "wolf telegraphs its attack")

	var wolf = main.combat.enemies[0]
	main.combat._apply_damage(wolf, 99, Vector2i(main.player.tx, main.player.ty), "player")
	await _frames(20)
	_expect(bool(main.flags.get("wolf_fight_complete", false)), "wolf victory flag was set from data")
	_expect(main.combat.spell_name() == "EMBERLIGHT", "wolf granted Emberlight from data")
	_expect(main.defeated.get("road", []).has("tutorial_wolf"), "defeated wolf is persisted")

	main._save_game()
	var stored = store.load_slot("exile", 1)
	_expect(stored.get("known_spells", []).has("emberlight"), "known spell is written to the save")
	main.combat.spells.clear()
	main.combat.cast_spell = {}
	main.combat.cast_spell_id = ""
	_expect(main._load_game(), "saved game reloads")
	_expect(main.combat.spell_name() == "EMBERLIGHT", "known spell survives a reload")
	await _frames(5)

	main._change_map("road", 22, 10, "right")
	await _frames(5)
	_expect(main.combat.player_cast(), "Emberlight casts at the bramble")
	await _frames(3)
	await _capture("res://_shot_spell.png")
	_expect(not main.map.blocked(23, 10), "bramble is open after the cast")

	print("SLICE OK")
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
