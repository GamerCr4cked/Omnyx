extends SceneTree

## Headless spec tests for the Godot migration slice.
##
## Run with:
##   godot --headless --path . --script res://tests/run_tests.gd
##
## These are parity tests, not engine tests: they assert the same world data and
## Dream/Tether rules the Python suite already covers.

const WorldScript := preload("res://src/data/WorldData.gd")
const MapScript := preload("res://src/data/GameMap.gd")
const SaveScript := preload("res://src/data/SaveStore.gd")

const WORLDS_ROOT := "res://worlds"
const WORLD_MANIFEST := "res://worlds/exile/world.json"

var checks := 0
var failures := 0


func _init() -> void:
	print("Omnyx Godot tests")
	_test_script_parsing()
	_test_world_manifest()
	_test_maps_and_collision()
	_test_dream_anchor_is_idempotent()
	_test_persisted_anchor_replay()
	_test_save_roundtrip()
	_test_stage_data()
	_test_sprite_metadata()
	_test_asset_palette()
	print("")
	if failures == 0:
		print("OK  %d checks passed" % checks)
	else:
		print("FAIL  %d of %d checks failed" % [failures, checks])
	quit(1 if failures > 0 else 0)


func _expect(condition: bool, label: String) -> void:
	checks += 1
	if not condition:
		failures += 1
		print("  FAIL  " + label)


func _test_script_parsing() -> void:
	var scripts: Array = []
	_collect_scripts("res://src", scripts)
	_collect_scripts("res://tests", scripts)
	_expect(scripts.size() > 0, "found GDScript files")
	for path in scripts:
		var parsed = load(path)
		_expect(parsed != null, "parses: " + str(path))


func _collect_scripts(directory: String, result: Array) -> void:
	var dir := DirAccess.open(directory)
	if dir == null:
		return
	dir.list_dir_begin()
	var entry := dir.get_next()
	while entry != "":
		if entry.begins_with("."):
			entry = dir.get_next()
			continue
		var full := directory.path_join(entry)
		if dir.current_is_dir():
			_collect_scripts(full, result)
		elif entry.ends_with(".gd"):
			result.append(full)
		entry = dir.get_next()
	dir.list_dir_end()


func _test_world_manifest() -> void:
	var world: OmnyxWorld = WorldScript.open(WORLD_MANIFEST)
	_expect(not world.manifest.is_empty(), "world manifest loads")
	_expect(str(world.manifest.get("id", "")) == "exile", "manifest id")
	_expect(str(world.manifest.get("start_map", "")) == "ren_house", "manifest start map")
	_expect(int(world.manifest.get("start_x", -1)) == 5, "manifest start x")
	_expect(int(world.manifest.get("start_y", -1)) == 4, "manifest start y")
	_expect(str(world.manifest.get("entry_stage", "")) == "opening_dream", "manifest entry stage")


func _test_maps_and_collision() -> void:
	var world: OmnyxWorld = WorldScript.open(WORLD_MANIFEST)
	var house: OmnyxMap = world.load_map("ren_house")
	_expect(house != null, "ren_house loads")
	_expect(house.width == 18 and house.height == 12, "ren_house dimensions")
	_expect(house.pixel_width() == 576 and house.pixel_height() == 384, "ren_house pixels")
	_expect(house.blocked(0, 0), "wall blocks")
	_expect(not house.blocked(5, 4), "start tile is open")
	_expect(house.door_at(9, 11) != null, "house exit door")
	_expect(house.anchor_at(14, 6) != null, "sealed-door anchor")
	_expect(house.blocked(14, 6), "sealed door blocks before the dream")
	_expect(house.palette_index("wood_floor") >= 0, "palette lookup")

	var dream: OmnyxMap = world.load_map("ren_house_dream")
	_expect(dream != null, "ren_house_dream loads")
	_expect(dream.blocked(14, 6), "dream door starts sealed")
	_expect(world.dream_map_id("ren_house") == "ren_house_dream", "dream map convention")

	# Every map in the world must satisfy the SDK's basic layer contract.
	var dir := DirAccess.open(world.root_dir.path_join("maps"))
	if dir != null:
		dir.list_dir_begin()
		var entry := dir.get_next()
		while entry != "":
			if entry.ends_with(".json"):
				var map_id := entry.get_basename()
				var loaded: OmnyxMap = world.load_map(map_id)
				_expect(loaded != null, "map loads: " + map_id)
				if loaded != null:
					_expect(loaded.ground.size() == loaded.width * loaded.height, "ground size: " + map_id)
					_expect(loaded.collision.size() == loaded.width * loaded.height, "collision size: " + map_id)
			entry = dir.get_next()
		dir.list_dir_end()


func _test_dream_anchor_is_idempotent() -> void:
	var world: OmnyxWorld = WorldScript.open(WORLD_MANIFEST)
	var house: OmnyxMap = world.load_map("ren_house")
	var action := {
		"anchor_id": "anchor_sealed_door",
		"action": "open",
		"permanent": true,
		"cost": 1.0,
	}
	_expect(house.apply_dream_action(action), "first dream action changes the map")
	_expect(not house.blocked(14, 6), "open clears door collision")
	_expect(house.resolved_anchors.has("anchor_sealed_door"), "permanent anchor is resolved")
	_expect(not house.apply_dream_action(action), "second dream action is a no-op")
	_expect(house.resolved_anchor_ids().size() == 1, "one persisted anchor")


func _test_persisted_anchor_replay() -> void:
	var world: OmnyxWorld = WorldScript.open(WORLD_MANIFEST)
	var fresh: OmnyxMap = world.load_map("ren_house")
	# load_map is cached per world instance; build a separate instance to prove
	# replay from a save does the same mutation without new Tether.
	var second_world: OmnyxWorld = WorldScript.open(WORLD_MANIFEST)
	var replay: OmnyxMap = second_world.load_map("ren_house")
	_expect(replay.blocked(14, 6), "fresh map starts sealed")
	replay.apply_saved_resolved(["anchor_sealed_door"])
	_expect(not replay.blocked(14, 6), "saved anchor clears collision on load")
	_expect(replay.resolved_anchors.has("anchor_sealed_door"), "saved anchor restored")
	_expect(fresh != replay, "world instances own separate map state")


func _test_save_roundtrip() -> void:
	var directory := "user://omnyx_tests"
	_remove_tree(directory)
	var store: OmnyxSaveStore = SaveScript.new(directory)
	var state := {
		"map": "ren_house",
		"x": 14,
		"y": 6,
		"facing": "left",
		"tether": 99.0,
		"dream": 2.0,
		"flags": {"intro_seen": true},
		"resolved": {"ren_house": ["anchor_sealed_door"]},
	}
	_expect(store.save("exile", 1, state), "save writes a slot")
	var loaded := store.load_slot("exile", 1)
	_expect(int(loaded.get("x", -1)) == 14, "save reads x")
	_expect(str(loaded.get("map", "")) == "ren_house", "save reads map")
	_expect(is_equal_approx(float(loaded.get("tether", 0.0)), 99.0), "save reads tether")
	_expect(loaded.get("flags", {}).get("intro_seen", false) == true, "save reads flags")
	_expect(loaded.get("resolved", {}).get("ren_house", []).has("anchor_sealed_door"), "save reads anchors")
	_expect(store.has_slot("exile", 1), "slot exists")
	_expect(store.list_slots("exile").size() == 3, "three slots listed")
	store.delete_slot("exile", 1)
	_expect(not store.has_slot("exile", 1), "slot deleted")
	_remove_tree(directory)


func _test_stage_data() -> void:
	var world: OmnyxWorld = WorldScript.open(WORLD_MANIFEST)
	var stage := world.load_stage("opening_dream")
	_expect(not stage.is_empty(), "opening stage loads")
	_expect(str(stage.get("id", "")) == "opening_dream", "stage id")
	var shots: Array = stage.get("shots", [])
	_expect(shots.size() == 4, "opening stage shot count")
	_expect(str(shots[0].get("text", "")).contains("dark circle"), "first shot text")
	var on_complete: Dictionary = stage.get("on_complete", {})
	_expect(on_complete.get("set", {}).get("intro_seen", false) == true, "stage completion flags")


func _test_sprite_metadata() -> void:
	var world: OmnyxWorld = WorldScript.open(WORLD_MANIFEST)
	var sheet := world.resolve_asset(str(world.manifest.get("player_sprite", "")))
	_expect(sheet != "", "player sprite resolves")
	_expect(FileAccess.file_exists(sheet), "player sprite file exists")
	var meta := world.sheet_meta(sheet)
	_expect(int(meta.get("columns", 0)) == 3, "sprite columns")
	_expect(int(meta.get("rows", 0)) == 4, "sprite rows")
	_expect(meta.get("directions", []).size() == 4, "sprite directions")


func _test_asset_palette() -> void:
	var world: OmnyxWorld = WorldScript.open(WORLD_MANIFEST)
	var atlas := world.read_json("res://assets/default_atlas/atlas.json")
	var tiles: Dictionary = atlas.get("tiles", {})
	_expect(int(atlas.get("tile", 0)) == 32, "atlas tile size")
	_expect(int(atlas.get("columns", 0)) == 8, "atlas columns")
	var house: OmnyxMap = world.load_map("ren_house")
	for name in house.palette:
		_expect(tiles.has(str(name)), "atlas has palette tile: " + str(name))


func _remove_tree(path: String) -> void:
	var dir := DirAccess.open(path)
	if dir == null:
		return
	dir.list_dir_begin()
	var entry := dir.get_next()
	while entry != "":
		var full := path.path_join(entry)
		if dir.current_is_dir():
			_remove_tree(full)
		else:
			DirAccess.remove_absolute(full)
		entry = dir.get_next()
	dir.list_dir_end()
	DirAccess.remove_absolute(path)
