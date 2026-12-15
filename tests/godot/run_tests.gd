extends SceneTree

## Headless spec tests for the Godot migration slice.
##
## Run with:
##   godot --headless --path . --script res://tests/godot/run_tests.gd
##
## These are parity tests, not engine tests: they assert the same world data and
## Dream/Tether rules the Python suite already covers.

const WorldScript := preload("res://src/data/WorldData.gd")
const MapScript := preload("res://src/data/GameMap.gd")
const SaveScript := preload("res://src/data/SaveStore.gd")
const HealthScript := preload("res://src/combat/Health.gd")
const PathScript := preload("res://src/data/Pathfind.gd")
const CombatScript := preload("res://src/combat/Combat.gd")
const EnemyScript := preload("res://src/combat/Enemy.gd")
const PlayerScript := preload("res://src/world/GridPlayer.gd")
const CompanionScript := preload("res://src/world/TrailCompanion.gd")
const StoryScript := preload("res://src/story/StoryDirector.gd")
const DialogueScript := preload("res://src/story/DialogueSession.gd")

const WORLDS_ROOT := "res://Games/exile/worlds"
const WORLD_MANIFEST := "res://Games/exile/worlds/exile/world.json"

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
	_test_health_rules()
	_test_enemy_and_spell_data()
	_test_village_north_gate()
	_test_road_wolf_events()
	_test_pathfinding()
	_test_spell_opens_bramble()
	_test_saved_opened_replay()
	_test_combat_spawn_and_cast()
	_test_enemy_attack_cycle()
	_test_player_and_companion_combat()
	_test_enemy_defeat_is_idempotent()
	_test_story_director()
	_test_dialogue_session()
	_test_arc1_content_wiring()
	_test_arc2_story_chain()
	_test_arc2_content_wiring()
	_test_presentation_assets()
	_test_distribution_rules()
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
		"hp": 14,
		"mana": 7,
		"flags": {"intro_seen": true},
		"resolved": {"ren_house": ["anchor_sealed_door"]},
		"opened": {"road": ["road_bramble"]},
		"defeated": {"road": ["tutorial_wolf"]},
		"safe_point": {"map": "hollowbrook", "x": 9, "y": 13, "facing": "down"},
		"known_spells": ["emberlight"],
	}
	_expect(store.save("exile", 1, state), "save writes a slot")
	var loaded := store.load_slot("exile", 1)
	_expect(int(loaded.get("x", -1)) == 14, "save reads x")
	_expect(str(loaded.get("map", "")) == "ren_house", "save reads map")
	_expect(is_equal_approx(float(loaded.get("tether", 0.0)), 99.0), "save reads tether")
	_expect(int(loaded.get("hp", -1)) == 14, "save reads hp")
	_expect(int(loaded.get("mana", -1)) == 7, "save reads mana")
	_expect(loaded.get("flags", {}).get("intro_seen", false) == true, "save reads flags")
	_expect(loaded.get("resolved", {}).get("ren_house", []).has("anchor_sealed_door"), "save reads anchors")
	_expect(loaded.get("opened", {}).get("road", []).has("road_bramble"), "save reads opened objects")
	_expect(loaded.get("defeated", {}).get("road", []).has("tutorial_wolf"), "save reads defeated enemies")
	_expect(str(loaded.get("safe_point", {}).get("map", "")) == "hollowbrook", "save reads safe point")
	_expect(loaded.get("known_spells", []).has("emberlight"), "save reads known spells")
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

	var dir := DirAccess.open(world.root_dir.path_join("maps"))
	if dir == null:
		_expect(false, "maps directory opens")
		return
	dir.list_dir_begin()
	var entry := dir.get_next()
	while entry != "":
		if entry.ends_with(".json"):
			var loaded: OmnyxMap = world.load_map(entry.get_basename())
			if loaded != null:
				for name in loaded.palette:
					_expect(tiles.has(str(name)), "atlas has palette tile: " + str(name))
		entry = dir.get_next()
	dir.list_dir_end()


func _test_health_rules() -> void:
	var health: OmnyxHealth = HealthScript.new(20)
	_expect(health.hp == 20 and health.alive(), "health starts full")
	_expect(health.hurt(3), "first hit lands")
	_expect(health.hp == 17, "damage subtracts")
	_expect(not health.hurt(3), "invulnerability blocks a second hit")
	health.tick(0.30)
	_expect(health.hurt(17), "lethal hit lands after invulnerability")
	_expect(health.hp == 0 and health.downed, "zero hp downs the fighter")
	health.tick(8.1)
	_expect(not health.downed and health.hp == 10, "downed fighter revives at half health")
	health.reset(true)
	_expect(health.hp == health.maximum and health.alive(), "reset restores full health")


func _test_enemy_and_spell_data() -> void:
	var world: OmnyxWorld = WorldScript.open(WORLD_MANIFEST)
	var wolf := world.load_enemy("wolf")
	_expect(not wolf.is_empty(), "wolf definition loads")
	_expect(str(wolf.get("name", "")) == "Road Wolf", "wolf name")
	_expect(int(wolf.get("health", 0)) == 12, "wolf health")
	_expect(int(wolf.get("damage", 0)) == 2, "wolf damage")
	_expect(int(wolf.get("range", 0)) == 1, "wolf range")

	var sheet := world.resolve_asset(str(wolf.get("sprite", "")))
	_expect(sheet != "" and FileAccess.file_exists(sheet), "wolf sprite exists")
	var meta := world.sheet_meta(sheet)
	_expect(int(meta.get("columns", 0)) == 3, "wolf sprite columns")
	_expect(int(meta.get("rows", 0)) == 4, "wolf sprite rows")

	var spell := world.load_spell("emberlight")
	_expect(not spell.is_empty(), "emberlight loads")
	_expect(int(spell.get("mana", 0)) == 2, "emberlight mana")
	_expect(int(spell.get("damage", 0)) == 4, "emberlight damage")
	_expect(spell.get("opens", []).has("bramble"), "emberlight opens bramble")


func _test_village_north_gate() -> void:
	var world: OmnyxWorld = WorldScript.open(WORLD_MANIFEST)
	var village: OmnyxMap = world.load_map("hollowbrook")
	var north = village.door_at(57, 20)
	_expect(north != null, "village north gate exists")
	if north != null:
		_expect(str(north.get("to_map", "")) == "road", "village gate leads to the road")
		_expect(int(north.get("to_x", -1)) == 2, "village gate road x")
		_expect(int(north.get("to_y", -1)) == 10, "village gate road y")

	var road: OmnyxMap = world.load_map("road")
	var back = road.door_at(1, 10)
	_expect(back != null, "road back door exists")
	if back != null:
		_expect(str(back.get("to_map", "")) == "hollowbrook", "road back door leads to the village")
		_expect(int(back.get("to_x", -1)) == 56, "road back door village x")


func _test_road_wolf_events() -> void:
	var world: OmnyxWorld = WorldScript.open(WORLD_MANIFEST)
	var road: OmnyxMap = world.load_map("road")
	var wolf: Dictionary = road.object_by_id("tutorial_wolf")
	_expect(not wolf.is_empty(), "road places the tutorial wolf")
	_expect(not road.blocked(13, 10), "wolf spawn tile is open")
	var events: Dictionary = wolf.get("on_defeat", {})
	_expect(events.get("set", {}).get("wolf_fight_complete", false) == true, "wolf defeat flag is data")
	_expect(events.get("grant_spells", []).has("emberlight"), "wolf grants the spell through data")
	_expect(str(events.get("message", "")).contains("wolf falls"), "wolf defeat message is data")

	var trigger: Dictionary = road.object_at(39, 9, "trigger")
	_expect(not trigger.is_empty(), "camp approach trigger exists")
	_expect(str(trigger.get("stage", "")) == "camp_arrival", "camp trigger stage")
	_expect(str(trigger.get("once_flag", "")) == "camp_approach_seen", "camp trigger once flag")
	var stage := world.load_stage("camp_arrival")
	_expect(not stage.is_empty(), "camp arrival stage loads")


func _test_pathfinding() -> void:
	var world: OmnyxWorld = WorldScript.open(WORLD_MANIFEST)
	var road: OmnyxMap = world.load_map("road")
	var path := PathScript.find_path(road, Vector2i(2, 10), Vector2i(8, 10), 24)
	_expect(path.size() > 0, "path along the road is found")
	if path.size() > 0:
		_expect(path[path.size() - 1] == Vector2i(8, 10), "path ends at the goal")
		_expect(path[0] == Vector2i(3, 10) or path[0] == Vector2i(1, 10) or path[0] == Vector2i(2, 9) or path[0] == Vector2i(2, 11), "path starts on an adjacent tile")

	var blocked_tile := Vector2i(-1, -1)
	for ty in range(road.height):
		for tx in range(road.width):
			if road.blocked(tx, ty):
				blocked_tile = Vector2i(tx, ty)
				break
		if blocked_tile.x >= 0:
			break
	_expect(blocked_tile.x >= 0, "road has blocked tiles")
	if blocked_tile.x >= 0:
		var to_wall := PathScript.find_path(road, Vector2i(2, 10), blocked_tile, 24)
		_expect(to_wall.is_empty(), "pathfinding refuses a blocked goal")

	var detour := PathScript.find_path(
		road,
		Vector2i(2, 10),
		Vector2i(4, 10),
		12,
		{Vector2i(3, 10): true}
	)
	_expect(detour.size() > 0, "pathfinding detours around an occupied tile")
	if detour.size() > 0:
		_expect(detour[detour.size() - 1] == Vector2i(4, 10), "detour ends at the goal")
		_expect(not detour.has(Vector2i(3, 10)), "detour avoids the blocked tile")


func _test_spell_opens_bramble() -> void:
	var world: OmnyxWorld = WorldScript.open(WORLD_MANIFEST)
	var road: OmnyxMap = world.load_map("road")
	var bramble: Dictionary = road.object_by_id("road_bramble")
	_expect(not bramble.is_empty(), "road bramble exists")
	_expect(road.blocked(23, 10), "bramble blocks the road")
	_expect(not road.is_object_resolved("road_bramble"), "bramble starts unresolved")
	_expect(road.resolve_object(bramble), "spell resolution opens the bramble")
	_expect(not road.blocked(23, 10), "opened bramble clears collision")
	_expect(road.is_object_resolved("road_bramble"), "opened bramble is marked resolved")
	_expect(road.decor_value(23, 10) == road.palette_index("grass_tall"), "opened bramble becomes grass")
	_expect(not road.resolve_object(bramble), "opening a resolved object is a no-op")


func _test_saved_opened_replay() -> void:
	var first: OmnyxWorld = WorldScript.open(WORLD_MANIFEST)
	var second: OmnyxWorld = WorldScript.open(WORLD_MANIFEST)
	var replay: OmnyxMap = second.load_map("road")
	var fresh: OmnyxMap = first.load_map("road")
	_expect(replay.blocked(23, 10), "fresh road starts brambled")
	_expect(fresh != replay, "worlds own separate map state")
	replay.apply_saved_opened(["road_bramble"])
	_expect(not replay.blocked(23, 10), "saved opened object clears collision without a spell")
	_expect(replay.is_object_resolved("road_bramble"), "saved opened object is restored")
	_expect(replay.decor_value(23, 10) == replay.palette_index("grass_tall"), "saved opened object restores decor")
	replay.apply_saved_opened(["road_bramble"])
	_expect(replay.is_object_resolved("road_bramble"), "replaying the same opened object is idempotent")


func _test_combat_spawn_and_cast() -> void:
	var world: OmnyxWorld = WorldScript.open(WORLD_MANIFEST)
	var road: OmnyxMap = world.load_map("road")
	var player: GridPlayer = PlayerScript.new()
	var companion: TrailCompanion = CompanionScript.new()
	var combat: OmnyxCombat = CombatScript.new()
	combat.setup(world)

	combat.on_map_enter(road, player, companion, [])
	_expect(combat.enemies.size() == 1, "road spawns one enemy")
	if combat.enemies.size() == 1:
		_expect(combat.enemies[0].tx == 13 and combat.enemies[0].ty == 10, "enemy spawns at its map tile")

	combat.on_map_enter(road, player, companion, ["tutorial_wolf"])
	_expect(combat.enemies.is_empty(), "defeated enemies do not respawn")

	player.place_at(22, 10, "right")
	combat.add_spell(world.load_spell("emberlight"))
	_expect(combat.spell_name() == "EMBERLIGHT", "granted spell becomes the cast spell")
	_expect(combat.known_spell_ids().has("emberlight"), "granted spells are tracked for saves")
	_expect(combat.player_cast(), "casting at the bramble resolves it")
	_expect(not road.blocked(23, 10), "cast clears the bramble collision")
	_expect(combat.bolts.size() == 1, "cast draws a bolt")
	_expect(player.mana == player.max_mana - 2, "casting spends the spell's mana")

	combat.free()
	player.free()
	companion.free()

	var restored: OmnyxCombat = CombatScript.new()
	restored.setup(world)
	restored.add_spells_from_ids(["emberlight"])
	_expect(restored.spell_name() == "EMBERLIGHT", "known spells restore from save ids")
	restored.free()


func _test_enemy_attack_cycle() -> void:
	var world: OmnyxWorld = WorldScript.open(WORLD_MANIFEST)
	var road: OmnyxMap = world.load_map("road")
	var definition := world.load_enemy("wolf")
	var source: Dictionary = road.object_by_id("tutorial_wolf")
	var sheet := world.resolve_asset(str(definition.get("sprite", "")))
	var enemy: OmnyxEnemy = EnemyScript.new()
	enemy.setup(definition, source, sheet, world.sheet_meta(sheet))

	var player: GridPlayer = PlayerScript.new()
	player.place_at(14, 10, "left")
	var hits: Array = []
	var on_hit := func(_enemy, target) -> void:
		hits.append(target)

	enemy.update(0.01, road, player, {}, on_hit)
	_expect(enemy.state == "attack", "adjacent enemy winds up an attack")
	enemy.update(0.40, road, player, {}, on_hit)
	_expect(hits.size() == 1, "enemy windup lands exactly one hit")
	_expect(enemy.state == "recover", "enemy enters recovery after a hit")

	enemy.free()
	player.free()


func _test_player_and_companion_combat() -> void:
	var world: OmnyxWorld = WorldScript.open(WORLD_MANIFEST)
	var road: OmnyxMap = world.load_map("road")
	var player: GridPlayer = PlayerScript.new()
	var companion: TrailCompanion = CompanionScript.new()
	var combat: OmnyxCombat = CombatScript.new()
	combat.setup(world)
	companion.visible = false

	combat.on_map_enter(road, player, companion, [])
	player.place_at(12, 10, "right")
	combat.update(0.01, player, companion)
	var wolf: OmnyxEnemy = combat.enemies[0]
	_expect(combat.player_attack(), "player strike hits an adjacent enemy")
	_expect(wolf.health.hp == 9, "player strike deals three damage")
	_expect(wolf.is_moving(), "a player hit knocks the enemy back one tile")
	combat.update(0.07, player, companion)
	combat.update(0.13, player, companion)
	_expect(wolf.tx == 14 and wolf.ty == 10, "knockback resolves to the next tile")

	combat.free()
	player.free()
	companion.free()

	var second_map: OmnyxMap = world.load_map("road")
	var second_player: GridPlayer = PlayerScript.new()
	var second_companion: TrailCompanion = CompanionScript.new()
	var second_combat: OmnyxCombat = CombatScript.new()
	second_combat.setup(world)
	second_combat.on_map_enter(second_map, second_player, second_companion, [])
	second_player.place_at(2, 10, "right")
	second_companion.snap_to(Vector2i(13, 11), "up")
	second_combat.update(0.01, second_player, second_companion)
	var support_wolf: OmnyxEnemy = second_combat.enemies[0]
	_expect(support_wolf.health.hp == 11, "support companion chips an enemy in reach")
	_expect(second_companion.state == "striking", "companion plays its strike animation")

	second_combat.free()
	second_player.free()
	second_companion.free()


func _test_enemy_defeat_is_idempotent() -> void:
	var world: OmnyxWorld = WorldScript.open(WORLD_MANIFEST)
	var road: OmnyxMap = world.load_map("road")
	var player: GridPlayer = PlayerScript.new()
	var companion: TrailCompanion = CompanionScript.new()
	companion.visible = false
	var combat: OmnyxCombat = CombatScript.new()
	combat.setup(world)
	combat.on_map_enter(road, player, companion, [])

	var killed: Array = []
	combat.enemy_killed.connect(func(enemy) -> void: killed.append(enemy))
	var wolf: OmnyxEnemy = combat.enemies[0]
	_expect(combat._apply_damage(wolf, 99, Vector2i(12, 10), "player"), "lethal damage lands")
	_expect(wolf.health.hp == 0, "lethal damage empties the enemy bar")
	_expect(combat.enemies.is_empty(), "a dead enemy leaves the roster")
	_expect(killed.size() == 1, "defeating an enemy emits one event")
	combat._defeat_enemy(wolf)
	_expect(killed.size() == 1, "defeat events are idempotent")

	combat.free()
	player.free()
	companion.free()


func _test_story_director() -> void:
	var world: OmnyxWorld = WorldScript.open(WORLD_MANIFEST)
	var flags: Dictionary = {}
	var opened: Dictionary = {}
	var story: OmnyxStoryDirector = StoryScript.new()
	_expect(story.setup(world, {"flags": flags, "opened": opened}), "arc1 story loads")
	_expect(story.total_beats() == 9, "arc1 has nine beats")
	_expect(str(story.current_beat().get("id", "")) == "dream", "arc1 starts at the dream")

	flags["intro_seen"] = true
	_expect(story.advance_if_complete(), "intro flag advances the story")
	_expect(story.index == 1, "story reaches the house beat")

	flags["examined_notes"] = true
	flags["examined_workbench"] = true
	flags["examined_window"] = true
	story.advance_if_complete()
	_expect(story.index == 2, "house flags advance the story")

	flags["dream_action_completed"] = true
	story.advance_if_complete()
	_expect(story.index == 3, "dream action advances the story")

	flags["accusation_resolved"] = true
	story.advance_if_complete()
	_expect(story.index == 4, "accusation flag advances the story")

	flags["exiled"] = true
	story.advance_if_complete()
	_expect(story.index == 5, "exile flag advances the story")

	flags["wolf_fight_complete"] = true
	story.advance_if_complete()
	_expect(story.index == 6, "wolf flag advances the story")

	opened["road"] = ["road_bramble"]
	story.advance_if_complete()
	_expect(story.index == 7, "opened bramble advances the story")

	flags["camp_arrival_seen"] = true
	story.advance_if_complete()
	_expect(story.index == 8, "camp arrival advances the story")

	flags["camp_scene_seen"] = true
	story.advance_if_complete()
	_expect(story.done, "arc1 completes at the first night")
	story.free()


func _test_dialogue_session() -> void:
	var world: OmnyxWorld = WorldScript.open(WORLD_MANIFEST)
	var data := world.load_dialogue("accusation")
	_expect(not data.is_empty(), "accusation dialogue loads")
	var flags: Dictionary = {}
	var session: OmnyxDialogueSession = DialogueScript.new()
	_expect(session.setup(data, flags, "Ren", []), "accusation dialogue starts")
	_expect(str(session.current.get("speaker", "")) == "narrator", "dialogue starts on narration")

	for _step in range(5):
		session.advance()
	_expect(str(session.current.get("speaker", "")) == "ren", "dialogue reaches the player line")
	var choices: Array = session.current.get("choices", [])
	_expect(choices.size() == 2, "accusation offers two answers")

	session.advance(0)
	_expect(flags.get("accusation_response", "") == "deny", "choice records its response flag")
	_expect(bool(flags.get("accusation_resolved", false)), "branch sets the resolution flag")
	_expect(str(session.current.get("speaker", "")) == "osric", "choice jumps to the matching branch")

	session.advance()
	_expect(not session.finished, "branch rejoins the closing line")
	session.advance()
	_expect(session.finished, "dialogue ends after the closing line")


func _test_arc1_content_wiring() -> void:
	var world: OmnyxWorld = WorldScript.open(WORLD_MANIFEST)
	var dream: OmnyxMap = world.load_map("ren_house_dream")
	_expect(dream != null, "dream map loads for anchor wiring")
	if dream != null:
		var anchor: Variant = dream.anchor_at(14, 6)
		_expect(anchor != null, "sealed-door anchor is placed")
		if anchor != null:
			var set_values: Dictionary = anchor.get("set", {})
			_expect(bool(set_values.get("dream_action_completed", false)), "anchor sets the dream action flag")

	var hall: OmnyxMap = world.load_map("town_hall")
	_expect(hall != null, "town hall loads")
	if hall != null:
		var fen: Variant = hall.object_by_id("fen_hall")
		_expect(fen != null, "Fen is present in the hall")
		if fen != null:
			_expect(str(fen.get("type", "")) == "npc", "hall Fen is a talkable NPC")
			_expect(str(fen.get("dialogue", "")) == "fen_hall", "hall Fen points at a dialogue file")

	var accusation := world.load_dialogue("accusation")
	var on_complete: Dictionary = accusation.get("on_complete", {})
	_expect(str(on_complete.get("stage", "")) == "exile_sequence", "accusation starts the exile sequence")


func _test_arc2_story_chain() -> void:
	var world: OmnyxWorld = WorldScript.open(WORLD_MANIFEST)
	var backwards: OmnyxStoryDirector = StoryScript.new()
	_expect(backwards.setup(world, {"flags": {}, "opened": {}}), "arc1 story loads for the handoff")
	_expect(backwards.has_next(), "arc1 hands off to a later story")
	var step: Dictionary = backwards.next_step()
	_expect(str(step.get("story", "")) == "arc2", "the handoff names arc2")
	var target_map_id := str(step.get("map", ""))
	var target_map: OmnyxMap = world.load_map(target_map_id)
	_expect(target_map != null, "the handoff map exists")
	if target_map != null:
		_expect(
			not target_map.blocked(int(step.get("x", 0)), int(step.get("y", 0))),
			"the handoff position is walkable"
		)
	backwards.free()

	var flags: Dictionary = {}
	var opened: Dictionary = {}
	var first: OmnyxStoryDirector = StoryScript.new()
	first.setup(world, {"flags": flags, "opened": opened})
	for flag in [
		"intro_seen",
		"examined_notes",
		"examined_workbench",
		"examined_window",
		"dream_action_completed",
		"accusation_resolved",
		"exiled",
		"wolf_fight_complete",
		"camp_arrival_seen",
		"camp_scene_seen",
	]:
		flags[flag] = true
	opened["road"] = ["road_bramble"]
	first.flags = flags
	first.opened = opened
	first.advance_if_complete()
	_expect(first.done, "arc1 completes when its last flag is set")
	_expect(bool(flags.get("arc1_complete", false)), "arc1 completion sets its closing flag")
	first.free()

	var arc2: OmnyxStoryDirector = StoryScript.new()
	_expect(arc2.setup(world, {"flags": flags, "opened": opened}, "arc2"), "arc2 story loads")
	_expect(arc2.id == "arc2", "arc2 reports its own id")
	_expect(arc2.total_beats() == 8, "arc2 has eight beats")
	_expect(str(arc2.current_beat().get("id", "")) == "arrival", "arc2 starts at the gate")

	for flag in ["arc2_arrived", "arc2_room_secured", "arc2_job_taken", "arc2_chapel_entered"]:
		arc2.flags[flag] = true
		arc2.advance_if_complete()
	_expect(str(arc2.current_beat().get("id", "")) == "correspondence", "arc2 reaches the chapel search")

	arc2.flags["arc2_ledger_found"] = true
	arc2.advance_if_complete()
	_expect(str(arc2.current_beat().get("id", "")) == "correspondence", "one clue is not enough")
	arc2.flags["arc2_seal_found"] = true
	arc2.advance_if_complete()
	_expect(str(arc2.current_beat().get("id", "")) == "hand", "both clues advance the search")

	for flag in ["arc2_agent_defeated", "arc2_aftermath_seen"]:
		arc2.flags[flag] = true
		arc2.advance_if_complete()
	_expect(str(arc2.current_beat().get("id", "")) == "close", "arc2 reaches the south gate")
	arc2.flags["arc2_complete"] = true
	arc2.advance_if_complete()
	_expect(arc2.done, "arc2 completes after the closing stage")
	_expect(int(arc2.flags.get("arc", 0)) == 3, "arc2 completion advances the arc counter")
	_expect(not arc2.has_next(), "arc2 has no unbuilt handoff")
	arc2.free()


func _test_arc2_content_wiring() -> void:
	var world: OmnyxWorld = WorldScript.open(WORLD_MANIFEST)
	var map_ids := ["thornreach_gate", "thornreach_square", "thornreach_inn", "thornreach_market", "sunken_chapel"]
	for map_id in map_ids:
		var loaded: OmnyxMap = world.load_map(map_id)
		_expect(loaded != null, "arc2 map loads: " + map_id)

	var gate: OmnyxMap = world.load_map("thornreach_gate")
	if gate != null:
		var trigger: Variant = gate.object_by_id("gate_arrival")
		_expect(trigger != null, "the gate arrival trigger is placed")
		if trigger != null:
			_expect(str(trigger.get("stage", "")) == "thornreach_arrival", "gate trigger names its stage")
		var arrival := world.load_stage("thornreach_arrival")
		var arrival_complete: Dictionary = arrival.get("on_complete", {})
		var arrival_set: Dictionary = arrival_complete.get("set", {})
		_expect(bool(arrival_set.get("arc2_arrived", false)), "arrival stage sets the first beat")

	var square: OmnyxMap = world.load_map("thornreach_square")
	if square != null:
		var aftermath: Variant = square.object_by_id("square_aftermath")
		_expect(aftermath != null, "the aftermath trigger is placed")
		if aftermath != null:
			var requires: Dictionary = aftermath.get("requires", {})
			var required_flags: Dictionary = requires.get("flags", {})
			_expect(
				bool(required_flags.get("arc2_agent_defeated", false)),
				"aftermath waits for the chapel fight"
			)
		var close: Variant = square.object_by_id("square_close")
		_expect(close != null, "the closing trigger is placed")
		if close != null:
			var close_requires: Dictionary = close.get("requires", {})
			var close_flags: Dictionary = close_requires.get("flags", {})
			_expect(
				bool(close_flags.get("arc2_aftermath_seen", false)),
				"the closing stage waits for the square"
			)

	var inn: OmnyxMap = world.load_map("thornreach_inn")
	if inn != null:
		var perrin: Variant = inn.object_by_id("perrin_inn")
		_expect(perrin != null, "Perrin is in the inn")
		if perrin != null:
			_expect(str(perrin.get("dialogue", "")) == "perrin_inn", "Perrin points at his dialogue")
			_expect(not world.load_dialogue("perrin_inn").is_empty(), "Perrin's dialogue loads")

	var market: OmnyxMap = world.load_map("thornreach_market")
	if market != null:
		var ilse: Variant = market.object_by_id("ilse_market")
		_expect(ilse != null, "Ilse is in the market")
		if ilse != null:
			_expect(str(ilse.get("dialogue", "")) == "ilse_market", "Ilse points at her dialogue")
			_expect(not world.load_dialogue("ilse_market").is_empty(), "Ilse's dialogue loads")

	var chapel: OmnyxMap = world.load_map("sunken_chapel")
	if chapel != null:
		var ledger: Variant = chapel.object_by_id("chapel_ledger")
		_expect(ledger != null, "the chapel ledger is placed")
		if ledger != null:
			_expect(str(ledger.get("item", "")) == "ledger", "ledger points at an item")
			var ledger_set: Dictionary = ledger.get("set", {})
			_expect(bool(ledger_set.get("arc2_ledger_found", false)), "ledger sets its clue flag")
		var seal: Variant = chapel.object_by_id("chapel_seal")
		_expect(seal != null, "the shrine seal is placed")
		if seal != null:
			_expect(str(seal.get("item", "")) == "shrine_seal", "seal points at an item")
		var west: Variant = chapel.object_by_id("chapel_bramble_west")
		_expect(west != null and str(west.get("tag", "")) == "bramble", "the west clue is sealed by bramble")
		var hand: Variant = chapel.object_by_id("chapel_hand")
		_expect(hand != null, "the Warden's Hand is placed at the altar")
		if hand != null:
			_expect(str(hand.get("enemy", "")) == "wardens_hand", "the boss points at its enemy file")
			var hand_events: Dictionary = hand.get("on_defeat", {})
			var events: Dictionary = hand_events.get("set", {})
			_expect(bool(events.get("arc2_agent_defeated", false)), "the boss sets the defeat flag")

	var arc2_quest := world.read_json(world.root_dir.path_join("quests").path_join("arc2_main.json"))
	_expect(str(arc2_quest.get("id", "")) == "arc2_main", "arc2 quest loads")
	var quest_steps: Array = arc2_quest.get("steps", [])
	_expect(quest_steps.size() == 8, "arc2 quest tracks all eight beats")


func _test_presentation_assets() -> void:
	var font := OmnyxType.body()
	_expect(font != null, "pixel font loads")

	var blip := OmnyxAudio.stream("blip")
	_expect(blip != null and blip.data.size() > 0, "blip cue renders samples")
	var chime := OmnyxAudio.stream("chime")
	_expect(chime != null and chime.data.size() > blip.data.size(), "chime cue plays a sequence")
	var ambience := OmnyxAudio.stream("ambience")
	_expect(ambience != null and ambience.loop_mode == AudioStreamWAV.LOOP_FORWARD, "ambience loops")

	var world: OmnyxWorld = WorldScript.open(WORLD_MANIFEST)
	var stage_data := world.load_stage("camp_arc1")
	var set_id := str(stage_data.get("set", ""))
	_expect(set_id == "camp_night", "camp stage names its backdrop set")
	var backdrop := world.load_stage(set_id)
	_expect(backdrop.get("sky", []).size() == 3, "backdrop carries a sky colour")
	_expect(int(backdrop.get("fire_x", -1)) >= 0, "backdrop places the fire")
	_expect(str(backdrop.get("particles", "")) != "", "backdrop names its particles")
	var cast: Dictionary = stage_data.get("cast", {})
	_expect(cast.get("fen", "") == "front", "stage cast records depth")

	var player := StagePlayer.new()
	player._camera = "push_in"
	player._camera_t = 1.0
	var pushed: Array = player._camera_values()
	_expect(float(pushed[0]) > 1.0, "push_in zooms the backdrop")
	player._camera = "pan_left"
	player._camera_t = 1.0
	var panned: Array = player._camera_values()
	var pan_offset: Vector2 = panned[1]
	_expect(pan_offset.x < 0.0, "pan_left slides the backdrop")
	player._camera = "hold"
	player._camera_t = 1.0
	var held: Array = player._camera_values()
	_expect(is_equal_approx(float(held[0]), 1.0), "hold keeps the camera still")
	player.cast_portraits = {"ren": {"name": "Ren"}}
	player._speaker = "ren"
	_expect(player._speaker_label() == "REN", "stage speaker tag uses the display name")
	player.free()


## Distribution rules that decide whether a package may be installed or run.
func _test_distribution_rules() -> void:
	var library := GameLibrary.new()

	var declared := str(ProjectSettings.get_setting("application/config/version", ""))
	var version_file := FileAccess.get_file_as_string("res://VERSION").strip_edges()
	_expect(version_file != "", "VERSION file is readable")
	# VERSION tracks the Python build and is patch-bumped by its release workflow;
	# project.godot versions the Godot platform. They must not drift by major/minor.
	_expect(declared != "", "project.godot declares a platform version")
	_expect(_major_minor(declared) == _major_minor(version_file), "platform and VERSION agree on major.minor")
	_expect(library.host_version() == declared, "library exposes the Godot host version")
	library.free()

	var newer := OmnyxPackage.new()
	newer.manifest = {"id": "x", "version": "1.0.0", "min_omnyx_version": "99.0.0"}
	var checker := GameLibrary.new()
	_expect(not checker.is_compatible(newer), "newer requirement blocks the package")
	_expect(checker.compatibility_note(newer).contains("99.0.0"), "block names the requirement")
	newer.manifest = {"id": "x", "version": "1.0.0", "min_omnyx_version": "0.0.1"}
	_expect(checker.is_compatible(newer), "older requirement is satisfied")
	newer.manifest = {"id": "x", "version": "1.0.0"}
	_expect(checker.is_compatible(newer), "missing requirement defaults to compatible")

	_expect(checker._is_safe_archive_entry("maps/road.json"), "relative package paths are safe")
	_expect(not checker._is_safe_archive_entry("../escape.txt"), "parent traversal is unsafe")
	_expect(not checker._is_safe_archive_entry("maps/../../escape.txt"), "nested traversal is unsafe")
	_expect(not checker._is_safe_archive_entry("/etc/passwd"), "absolute paths are unsafe")
	_expect(not checker._is_safe_archive_entry("C:/Windows/evil.dll"), "drive paths are unsafe")
	_expect(not checker._is_safe_archive_entry(""), "empty entries are unsafe")

	_expect(checker._version_compare("0.2.0", "0.1.0") > 0, "version compare orders releases")
	_expect(checker._version_compare("0.1.0", "0.1.0") == 0, "version compare matches equals")
	_expect(checker._version_compare("1.0", "1.0.1") < 0, "version compare pads short versions")
	checker.free()

	var catalogue_text := FileAccess.get_file_as_string("res://catalogue.json")
	var catalogue: Variant = JSON.parse_string(catalogue_text)
	_expect(typeof(catalogue) == TYPE_DICTIONARY, "catalogue.json parses")
	var games: Array = (catalogue as Dictionary).get("games", [])
	_expect(games.size() > 0, "catalogue lists at least one game")
	for raw in games:
		var entry: Dictionary = raw
		var feed := str(entry.get("feed", ""))
		_expect(feed.begins_with("https://"), "catalogue feed is https: " + str(entry.get("id", "")))


func _major_minor(version: String) -> String:
	var parts := version.split(".")
	if parts.size() < 2:
		return version.strip_edges()
	return parts[0] + "." + parts[1]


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
