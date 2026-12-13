class_name OmnyxGameRuntime
extends Node2D

## Shared game runtime. Loads one world from an installed package and runs it.
##
## Nothing in this class knows which game it is running. Maps, characters,
## stages, anchors and story are read from the world folder.

const TILE := 32
const VIEW_W := 640.0
const VIEW_H := 360.0
const DEFAULT_TETHER := 100.0
const DEFAULT_DREAM := 3.0

var world: OmnyxWorld
var package: OmnyxPackage
var save_directory := "user://saves"
var save_slot := 1

var map: OmnyxMap
var map_view: OmnyxMapView
var player: GridPlayer
var companion: TrailCompanion
var combat: OmnyxCombat
var camera: Camera2D
var hud: GameHUD
var stage: StagePlayer
var dialogue_box: OmnyxDialogueBox
var menu: OmnyxGameMenu
var story: OmnyxStoryDirector
var dream_overlay: ColorRect
var fade: ColorRect
var save_store: OmnyxSaveStore
var sfx: OmnyxSfx

var world_id := ""
var save_namespace := ""
var map_id := ""
var flags: Dictionary = {}
var resolved: Dictionary = {}
var opened: Dictionary = {}
var defeated: Dictionary = {}
var safe_point: Dictionary = {}
var tether := DEFAULT_TETHER
var dream_stat := DEFAULT_DREAM
var playtime := 0.0

var dream_active := false
var dream_return: Dictionary = {}
var queued_actions: Array = []
var stage_active := false

var camera_pos := Vector2.ZERO
var transitioning := false
var arc_transitioning := false
var companion_ready := false
var companion_id := ""
var respawn_pending := false

var visited: Array = []
var text_speed_index := 1
var dialogue_context: Dictionary = {}
var story_ready := false


func setup(pkg: OmnyxPackage, world_data: OmnyxWorld, directory: String = "user://saves", slot: int = 1) -> void:
	package = pkg
	world = world_data
	save_directory = directory
	save_slot = slot
	world_id = str(world.manifest.get("id", "world"))
	save_namespace = pkg.get_id() if pkg != null else ""
	if save_namespace == "":
		save_namespace = world_id


func start() -> void:
	_build_scene()
	save_store = OmnyxSaveStore.new(save_directory)
	if not _load_game():
		_new_game()


func _build_scene() -> void:
	var atlas_path := package.asset_path("atlas.png")
	var atlas_texture := world.load_texture(atlas_path) if FileAccess.file_exists(atlas_path) else null
	if atlas_texture == null:
		atlas_texture = load("res://assets/default_atlas/atlas.png") as Texture2D
	var atlas_data := package.load_json("assets/atlas.json")
	if atlas_data.is_empty():
		atlas_data = world.read_json("res://assets/default_atlas/atlas.json")

	map_view = OmnyxMapView.new()
	map_view.name = "Map"
	map_view.setup(atlas_texture, atlas_data)
	add_child(map_view)

	var entities := Node2D.new()
	entities.name = "Entities"
	add_child(entities)

	combat = OmnyxCombat.new()
	combat.name = "Combat"
	combat.z_index = 1
	combat.setup(world)
	entities.add_child(combat)
	combat.map_mutated.connect(_on_map_mutated)
	combat.enemy_killed.connect(_on_enemy_killed)

	player = GridPlayer.new()
	player.name = "Player"
	player.z_index = 2
	var player_sheet := world.resolve_asset(str(world.manifest.get("player_sprite", "")))
	player.setup(player_sheet, world.sheet_meta(player_sheet), world.load_texture(player_sheet))
	entities.add_child(player)
	player.stepped.connect(_on_player_stepped)
	player.door_entered.connect(_on_door_entered)

	companion = TrailCompanion.new()
	companion.name = "Companion"
	companion.z_index = 2
	entities.add_child(companion)

	camera = Camera2D.new()
	camera.name = "Camera"
	add_child(camera)

	dream_overlay = ColorRect.new()
	dream_overlay.name = "DreamOverlay"
	dream_overlay.color = Color(0.13, 0.10, 0.30, 0.0)
	dream_overlay.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var dream_layer := CanvasLayer.new()
	dream_layer.layer = 6
	add_child(dream_layer)
	dream_layer.add_child(dream_overlay)
	dream_overlay.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)

	hud = GameHUD.new()
	hud.name = "HUD"
	var hud_layer := CanvasLayer.new()
	hud_layer.layer = 10
	add_child(hud_layer)
	hud_layer.add_child(hud)
	hud.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)

	stage = StagePlayer.new()
	stage.name = "Stage"
	var stage_layer := CanvasLayer.new()
	stage_layer.layer = 20
	add_child(stage_layer)
	stage_layer.add_child(stage)
	stage.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	stage.finished.connect(_on_stage_finished)

	dialogue_box = OmnyxDialogueBox.new()
	dialogue_box.name = "Dialogue"
	var dialogue_layer := CanvasLayer.new()
	dialogue_layer.layer = 24
	add_child(dialogue_layer)
	dialogue_layer.add_child(dialogue_box)
	dialogue_box.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	dialogue_box.finished.connect(_on_dialogue_finished)

	menu = OmnyxGameMenu.new()
	menu.name = "Menu"
	var menu_layer := CanvasLayer.new()
	menu_layer.layer = 25
	add_child(menu_layer)
	menu_layer.add_child(menu)
	menu.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	menu.closed.connect(_on_menu_closed)
	menu.save_requested.connect(_on_menu_save)
	menu.text_speed_changed.connect(_on_text_speed_changed)

	fade = ColorRect.new()
	fade.name = "Fade"
	fade.color = Color(0.01, 0.01, 0.02, 0.0)
	fade.mouse_filter = Control.MOUSE_FILTER_IGNORE
	fade.visible = false
	var fade_layer := CanvasLayer.new()
	fade_layer.layer = 30
	add_child(fade_layer)
	fade_layer.add_child(fade)
	fade.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)

	sfx = OmnyxSfx.new()
	sfx.name = "Sfx"
	add_child(sfx)
	sfx.start_ambience(-22.0)


func _load_game() -> bool:
	var data := save_store.load_slot(save_namespace, save_slot)
	if data.is_empty():
		return false

	flags = data.get("flags", {})
	resolved = data.get("resolved", {})
	opened = data.get("opened", {})
	defeated = data.get("defeated", {})
	safe_point = data.get("safe_point", {})
	tether = float(data.get("tether", DEFAULT_TETHER))
	dream_stat = float(data.get("dream", DEFAULT_DREAM))
	playtime = float(data.get("playtime", 0.0))

	var raw_visited: Variant = data.get("visited", [])
	visited = raw_visited if raw_visited is Array else []
	text_speed_index = clampi(int(data.get("text_speed", 1)), 0, 2)
	_setup_story({
		"flags": flags,
		"opened": opened,
		"story_index": int(data.get("story_index", 0)),
		"story": str(data.get("story", "")),
	})

	player.health.hp = clampi(int(data.get("hp", player.health.maximum)), 1, player.health.maximum)
	player.mana = clampi(int(data.get("mana", player.max_mana)), 0, player.max_mana)
	var known_spells: Array = data.get("known_spells", [])
	combat.reset_spells()
	combat.setup(world)
	if known_spells is Array:
		combat.add_spells_from_ids(known_spells)

	var target_map := str(data.get("map", world.manifest.get("start_map", "")))
	var x := int(data.get("x", world.manifest.get("start_x", 0)))
	var y := int(data.get("y", world.manifest.get("start_y", 0)))
	var facing := str(data.get("facing", world.manifest.get("start_facing", "down")))
	_change_map(target_map, x, y, facing)
	_setup_companion()
	# A save made in the gap before a handoff, or from before story chaining
	# existed, can hold a completed story. Roll it forward on load.
	var hops := 0
	while story_ready and story != null and story.done and story.has_next() and hops < 8:
		hops += 1
		_enter_next_story(story.next_step())
	return true


func _new_game() -> void:
	flags = {}
	resolved = {}
	opened = {}
	defeated = {}
	safe_point = {}
	tether = DEFAULT_TETHER
	dream_stat = DEFAULT_DREAM
	playtime = 0.0
	visited = []
	text_speed_index = 1
	player.health.reset(true)
	player.mana = player.max_mana
	combat.reset_spells()
	combat.setup(world)
	_setup_story({"flags": flags, "opened": opened, "story_index": 0, "story": ""})

	var start_map := str(world.manifest.get("start_map", ""))
	var start_x := int(world.manifest.get("start_x", 0))
	var start_y := int(world.manifest.get("start_y", 0))
	var start_facing := str(world.manifest.get("start_facing", "down"))
	_change_map(start_map, start_x, start_y, start_facing)
	_setup_companion()

	var entry_stage := str(world.manifest.get("entry_stage", ""))
	if entry_stage != "":
		_start_stage(entry_stage)
	else:
		_save_game()


func _setup_story(state: Dictionary) -> void:
	if story != null and is_instance_valid(story):
		story.queue_free()
		story = null
	story_ready = false
	story = OmnyxStoryDirector.new()
	story.name = "Story"
	add_child(story)
	story.beat_changed.connect(_on_beat_changed)
	story.story_completed.connect(_on_story_completed)
	story_ready = story.setup(world, state, str(state.get("story", "")))


## Keep the HUD objective in step with the story, falling back to map text when a
## game ships maps without a story file.
func _refresh_objective() -> void:
	if hud == null:
		return
	if story_ready and not story.done:
		hud.objective_title = story.current_title().to_upper()
		hud.objective_text = story.current_objective().to_upper()
		hud.objective_done = mini(story.index, story.total_beats())
		hud.objective_total = story.total_beats()
		hud.objective_progress = story.progress_text()
	elif story_ready and story.done:
		hud.objective_title = "ARC COMPLETE"
		hud.objective_text = "THE ROAD CONTINUES IN THE NEXT ARC."
		hud.objective_done = story.total_beats()
		hud.objective_total = story.total_beats()
		hud.objective_progress = "COMPLETE"
	elif map != null:
		hud.objective_title = "OBJECTIVE"
		hud.objective_text = str(map.data.get("objective", "EXPLORE - INTERACT - REMEMBER")).to_upper()
		hud.objective_done = 0
		hud.objective_total = 0
		hud.objective_progress = ""
	else:
		hud.objective_title = "OBJECTIVE"
		hud.objective_text = "EXPLORE - INTERACT - REMEMBER"
		hud.objective_done = 0
		hud.objective_total = 0
		hud.objective_progress = ""


func _on_beat_changed(_index: int, beat: Dictionary) -> void:
	_refresh_objective()
	if sfx != null:
		sfx.play("beat")
	if hud != null:
		var title := str(beat.get("title", ""))
		if title != "":
			hud.show_message("NEW OBJECTIVE - " + title.to_upper(), 3.0)


func _on_story_completed() -> void:
	_refresh_objective()
	if sfx != null:
		sfx.play("unlock")
	if hud != null:
		hud.show_message("THE ARC IS COMPLETE.", 3.5)
	if story != null and story.has_next():
		call_deferred("_begin_next_story")


## A story document may hand off to another story and map. The handoff is a
## normal fade; the old director is replaced only once the screen is dark.
func _begin_next_story() -> void:
	if arc_transitioning or transitioning:
		return
	if story == null or not story.has_next():
		return
	arc_transitioning = true
	transitioning = true
	player.locked = true
	_fade_to(Callable(self, "_enter_next_story").bind(story.next_step()))


func _enter_next_story(step: Dictionary) -> void:
	var story_id := str(step.get("story", ""))
	if story_id == "":
		arc_transitioning = false
		transitioning = false
		player.locked = false
		return

	var set_values: Dictionary = step.get("set", {})
	for key in set_values.keys():
		flags[str(key)] = set_values[key]

	_setup_story({
		"flags": flags,
		"opened": opened,
		"story_index": int(step.get("index", 0)),
		"story": story_id,
	})

	var target_map := str(step.get("map", map_id))
	var x := int(step.get("x", player.tx))
	var y := int(step.get("y", player.ty))
	var facing := str(step.get("facing", player.facing))
	_change_map(target_map, x, y, facing)

	arc_transitioning = false
	transitioning = false
	player.locked = false
	_refresh_objective()

	var stage_id := str(step.get("stage", ""))
	if stage_id != "":
		_start_stage(stage_id)
	_save_game()


## Recompute opened/resolved state, advance any satisfied story beats, and save
## when the director moves. Content flags stay entirely data-driven.
func _advance_story() -> void:
	if not story_ready or story == null or map == null:
		return
	resolved[map_id] = map.resolved_anchor_ids()
	opened[map_id] = map.resolved_object_ids()
	story.flags = flags
	story.opened = opened
	if story.advance_if_complete():
		_refresh_objective()
		_save_game()


func _setup_companion() -> void:
	var character_ids: Array = world.manifest.get("characters", [])
	if character_ids.is_empty():
		companion.visible = false
		hud.companion_visible = false
		return

	var index := clampi(0, 0, character_ids.size() - 1)
	var character_id := str(character_ids[index])
	companion_id = character_id
	var character := world.load_character(character_id)
	if character.is_empty():
		companion.visible = false
		hud.companion_visible = false
		return

	var sheet := world.resolve_asset(str(character.get("sprite", "")))
	companion.setup(sheet, world.sheet_meta(sheet), str(character.get("name", character_id)), character, world.load_texture(sheet))
	companion.health.reset(true)
	companion.set_map(map)
	companion.visible = true

	var spot := Vector2i(player.tx - 1, player.ty)
	if map.blocked(spot.x, spot.y):
		spot = Vector2i(player.tx, player.ty + 1)
	if map.blocked(spot.x, spot.y):
		spot = Vector2i(player.tx, player.ty)
	companion.snap_to(spot, player.facing)

	hud.companion_visible = true
	hud.companion_name = str(character.get("name", character_id)).to_upper()
	companion_ready = true


func _change_map(target_map_id: String, x: int, y: int, facing: String) -> bool:
	var loaded := world.load_map(target_map_id)
	if loaded == null:
		hud.show_message("Map not found: " + target_map_id, 2.5)
		return false

	map = loaded
	map_id = target_map_id
	var saved_opened: Array = opened.get(map_id, [])
	if saved_opened is Array:
		map.apply_saved_opened(saved_opened)
	var saved_ids: Array = resolved.get(map_id, [])
	if saved_ids is Array:
		map.apply_saved_resolved(saved_ids)

	if not dream_active:
		safe_point = {"map": map_id, "x": x, "y": y, "facing": facing}

	map_view.set_map(map)
	map_view.set_dream_intensity(1.0 if dream_active else 0.0)
	map_view.show_anchors = dream_active

	player.set_map(map)
	player.place_at(x, y, facing)

	if companion_ready and companion.visible:
		companion.set_map(map)
		var spot := Vector2i(x - 1, y)
		if map.blocked(spot.x, spot.y):
			spot = Vector2i(x + 1, y)
		if map.blocked(spot.x, spot.y):
			spot = Vector2i(x, y)
		companion.snap_to(spot, facing)

	var defeated_ids: Array = defeated.get(map_id, [])
	if defeated_ids is Array:
		combat.on_map_enter(map, player, companion, defeated_ids)

	camera_pos = _camera_target()
	_apply_camera()
	_record_visit()
	hud.location_text = str(map.data.get("name", map_id)).to_upper()
	_refresh_objective()
	hud.tether = tether
	hud.dream = dream_stat
	hud.health = player.health.hp
	hud.health_max = player.health.maximum
	hud.mana = player.mana
	hud.mana_max = player.max_mana
	hud.spell_name = combat.spell_name()
	hud.slot_text = "SLOT %d" % save_slot
	hud.clear_message()
	return true


func _record_visit() -> void:
	if map == null:
		return
	var label := str(map.data.get("name", map_id))
	for raw_entry in visited:
		if raw_entry is Dictionary and str(raw_entry.get("id", "")) == map_id:
			raw_entry["name"] = label
			return
	visited.append({"id": map_id, "name": label})


func _process(delta: float) -> void:
	if world == null or map == null:
		return

	if stage_active:
		return
	if dialogue_box != null and dialogue_box.active:
		return
	if menu != null and menu.active:
		return

	playtime += delta
	hud.tether = tether
	hud.dream = dream_stat
	hud.health = player.health.hp
	hud.health_max = player.health.maximum
	hud.mana = player.mana
	hud.mana_max = player.max_mana
	if combat != null:
		hud.spell_name = combat.spell_name()

	if not transitioning:
		_handle_input()
	if not transitioning and combat != null:
		combat.update(delta, player, companion)
		var notice := combat.take_notice()
		if notice != "":
			hud.show_message(notice, 2.6)

	if combat != null and combat.player_defeated and not respawn_pending:
		_begin_respawn()

	_update_camera(delta)
	_refresh_prompt()


func _handle_input() -> void:
	if Input.is_action_just_pressed("interact"):
		if dream_active:
			_dream_interact()
		else:
			_world_interact()
		return
	if dream_active and Input.is_action_just_pressed("wake"):
		_wake()
		return
	if not dream_active:
		if Input.is_action_just_pressed("quest"):
			_open_menu("QUEST")
			return
		if Input.is_action_just_pressed("map_screen"):
			_open_menu("MAP")
			return
		if Input.is_action_just_pressed("settings_screen"):
			_open_menu("SETTINGS")
			return
	if Input.is_action_just_pressed("attack"):
		combat.player_attack()
	if Input.is_action_just_pressed("cast"):
		combat.player_cast()


func _world_interact() -> void:
	var front := player.front_tile()
	var target: Variant = map.object_at(front.x, front.y)
	if target == null:
		target = map.object_at(player.tx, player.ty)
	if target == null or map.is_object_resolved(str(target.get("id", ""))):
		return

	var stage_id := str(target.get("stage", ""))
	if stage_id != "":
		var once_flag := str(target.get("once_flag", ""))
		if once_flag != "" and bool(flags.get(once_flag, false)):
			hud.show_message("There is nothing more to see here.", 2.0)
			return
		if once_flag != "":
			flags[once_flag] = true
		_start_stage(stage_id)
		return

	match str(target.get("type", "")):
		"bed", "campfire":
			_enter_dream()
		"sign":
			var flag := str(target.get("set_flag", ""))
			if flag != "":
				flags[flag] = true
			_advance_story()
			_save_game()
			_open_text(str(target.get("text", "Nothing is written here.")), "note")
		"bramble":
			hud.show_message("Something is sealed here. It has no handle.", 3.0)
		"dream_anchor":
			if dream_active:
				_dream_interact()
		"npc", "companion":
			_talk_to(target as Dictionary)
		"item":
			map.resolve_object(target as Dictionary)
			var item_set: Dictionary = target.get("set", {})
			for key in item_set.keys():
				flags[str(key)] = item_set[key]
			_advance_story()
			_save_game()
			var text := str(target.get("text", "Picked up."))
			if text != "":
				hud.show_message(text, 3.0)
		_:
			var text := str(target.get("text", ""))
			if text != "":
				_open_text(text, "note")


func _talk_to(target: Dictionary) -> void:
	var dialogue_id := str(target.get("dialogue", ""))
	var data := world.load_dialogue(dialogue_id)
	if data.is_empty():
		var text := str(target.get("text", ""))
		if text != "":
			_open_text(text, "dialogue")
		return

	var session := _make_session(data)
	if session == null:
		hud.show_message("There is nothing to say.", 2.0)
		return

	_prepare_dialogue_cast()
	dialogue_context = {"target": target, "data": data}
	player.locked = true
	hud.prompt_text = ""
	dialogue_box.set_text_speed(_text_speed_value())
	dialogue_box.open(session, "dialogue")


func _open_text(text: String, style_name: String = "note") -> void:
	if text == "":
		return
	var data := {"lines": [{"speaker": "note" if style_name == "note" else "narrator", "text": text}]}
	var session := _make_session(data)
	if session == null:
		return
	_prepare_dialogue_cast()
	dialogue_context = {"data": data}
	player.locked = true
	hud.prompt_text = ""
	dialogue_box.set_text_speed(_text_speed_value())
	dialogue_box.open(session, style_name)


func _make_session(data: Dictionary) -> OmnyxDialogueSession:
	var session := OmnyxDialogueSession.new()
	var player_name := str(world.manifest.get("player_name", "Traveler"))
	if not session.setup(data, flags, player_name, []):
		return null
	return session


## Build the speaker name and portrait tables from the world package so dialogue
## never has to hard-code a cast.
func _prepare_dialogue_cast() -> void:
	if dialogue_box == null:
		return
	var names: Dictionary = {}
	var portraits: Dictionary = {}
	var character_ids: Array = world.manifest.get("characters", [])
	for raw_id in character_ids:
		var character_id := str(raw_id)
		var character := world.load_character(character_id)
		if character.is_empty():
			continue
		names[character_id] = str(character.get("name", character_id))
		var sheet := world.resolve_asset(str(character.get("sprite", "")))
		var portrait := _portrait_for(sheet)
		if not portrait.is_empty():
			portraits[character_id] = portrait

	var playable := str(world.manifest.get("playable", ""))
	if playable != "":
		var player_name := str(world.manifest.get("player_name", playable.capitalize()))
		names[playable] = player_name
		var player_sheet := world.resolve_asset(str(world.manifest.get("player_sprite", "")))
		var player_portrait := _portrait_for(player_sheet)
		if not player_portrait.is_empty():
			portraits[playable] = player_portrait

	dialogue_box.speaker_names = names
	dialogue_box.portraits = portraits
	dialogue_box.player_name = str(world.manifest.get("player_name", "Traveler"))


func _portrait_for(sheet_path: String) -> Dictionary:
	if sheet_path == "":
		return {}
	var texture := world.load_texture(sheet_path)
	if texture == null:
		return {}
	var meta := world.sheet_meta(sheet_path)
	return {
		"texture": texture,
		"columns": maxi(1, int(meta.get("columns", 1))),
		"rows": maxi(1, int(meta.get("rows", 1))),
		"frame": 0,
	}


## Portraits for the stage cast: every world character plus the playable lead.
func _stage_portraits() -> Dictionary:
	var result: Dictionary = {}
	var character_ids: Array = world.manifest.get("characters", [])
	for raw_id in character_ids:
		var character_id := str(raw_id)
		var character := world.load_character(character_id)
		if character.is_empty():
			continue
		var sheet := world.resolve_asset(str(character.get("sprite", "")))
		var portrait := _portrait_for(sheet)
		if not portrait.is_empty():
			portrait["name"] = str(character.get("name", character_id))
			result[character_id] = portrait

	var playable := str(world.manifest.get("playable", ""))
	if playable != "":
		var player_sheet := world.resolve_asset(str(world.manifest.get("player_sprite", "")))
		var player_portrait := _portrait_for(player_sheet)
		if not player_portrait.is_empty():
			player_portrait["name"] = str(world.manifest.get("player_name", playable.capitalize()))
			result[playable] = player_portrait
	return result


func _text_speed_value() -> float:
	var speeds := [30.0, 58.0, 92.0]
	return float(speeds[clampi(text_speed_index, 0, speeds.size() - 1)])


func _enter_dream() -> void:
	if dream_active:
		return
	player.sleep()
	dream_stat = DEFAULT_DREAM
	var dream_map := world.dream_map_id(map_id)
	if dream_map == map_id:
		hud.show_message("You rest. Dream refilled.", 2.5)
		_save_game()
		return

	dream_return = {
		"map": map_id,
		"x": player.tx,
		"y": player.ty,
		"facing": player.facing,
	}
	queued_actions.clear()
	dream_active = true
	_change_map(dream_map, player.tx, player.ty, player.facing)
	_set_dream_overlay(true)
	hud.show_message("You sleep. The room remembers another shape.", 3.0)


func _dream_interact() -> void:
	var anchor: Variant = map.anchor_at(player.tx, player.ty)
	if anchor == null:
		var front := player.front_tile()
		anchor = map.anchor_at(front.x, front.y)

	if anchor != null:
		var anchor_id := str(anchor.get("id", ""))
		if _is_queued(anchor_id) or map.resolved_anchors.has(anchor_id):
			_wake()
			return

		var cost := float(anchor.get("cost", 0.0))
		if tether < cost:
			hud.show_message("Not enough Tether to hold that shape.", 2.5)
			return

		var action := {
			"anchor_id": anchor_id,
			"action": str(anchor.get("action", "open")),
			"permanent": bool(anchor.get("permanent", false)),
			"cost": cost,
			"set": anchor.get("set", {}),
		}
		queued_actions.append(action)
		map.apply_dream_action(action)
		map_view.redraw()
		hud.show_message("The shape holds here. Press E again to wake.", 3.0)
		return

	_wake()


func _wake() -> void:
	if not dream_active:
		return

	dream_active = false
	var return_map := str(dream_return.get("map", map_id))
	var return_x := int(dream_return.get("x", player.tx))
	var return_y := int(dream_return.get("y", player.ty))
	var return_facing := str(dream_return.get("facing", player.facing))

	var changed := _change_map(return_map, return_x, return_y, return_facing)
	_set_dream_overlay(false)
	if changed:
		_apply_queued_actions()
		_advance_story()
		_save_game()

	queued_actions.clear()
	dream_return = {}
	hud.show_message("You wake. The room has changed.", 2.5)


func _apply_queued_actions() -> void:
	for raw_action in queued_actions:
		var action: Dictionary = raw_action
		var anchor_id := str(action.get("anchor_id", ""))
		if map.resolved_anchors.has(anchor_id):
			continue

		var cost := float(action.get("cost", 0.0))
		if tether < cost:
			hud.show_message("The Tether slips. The door stays shut.", 3.0)
			continue

		if map.apply_dream_action(action):
			tether = maxf(0.0, tether - cost)
			var set_values: Dictionary = action.get("set", {})
			for key in set_values.keys():
				flags[str(key)] = set_values[key]
	map_view.redraw()


func _is_queued(anchor_id: String) -> bool:
	for raw_action in queued_actions:
		var action: Dictionary = raw_action
		if str(action.get("anchor_id", "")) == anchor_id:
			return true
	return false


func _refresh_prompt() -> void:
	var prompt := ""
	if dream_active:
		var anchor: Variant = map.anchor_at(player.tx, player.ty)
		if anchor == null:
			var front := player.front_tile()
			anchor = map.anchor_at(front.x, front.y)
		if anchor != null:
			var anchor_id := str(anchor.get("id", ""))
			prompt = "E  WAKE" if (_is_queued(anchor_id) or map.resolved_anchors.has(anchor_id)) else "E  TOUCH THE ANCHOR"
		else:
			prompt = "E / Q  WAKE"
	else:
		var front := player.front_tile()
		var target: Variant = map.object_at(front.x, front.y)
		if target == null:
			target = map.object_at(player.tx, player.ty)
		if target != null and map.is_object_resolved(str(target.get("id", ""))):
			target = null
		if target != null:
			match str(target.get("type", "")):
				"bed":
					prompt = "E  SLEEP"
				"campfire":
					prompt = "E  REST"
				"sign":
					prompt = "E  EXAMINE"
				"bramble":
					prompt = "E  EXAMINE THE SEAL"
				"npc", "companion":
					prompt = "E  TALK"
				"item":
					prompt = "E  PICK UP"
	hud.prompt_text = prompt


func _on_player_stepped(tile: Vector2i) -> void:
	if companion.visible:
		companion.follow(player.trail())
	_check_triggers(tile)


func _check_triggers(tile: Vector2i) -> void:
	if dream_active or stage_active or transitioning:
		return
	var trigger: Variant = map.object_at(tile.x, tile.y, "trigger")
	if trigger == null:
		return

	if story_ready and story != null:
		story.flags = flags
		story.opened = opened
		var requires: Variant = trigger.get("requires", {})
		if requires is Dictionary and not requires.is_empty() and not story.matches(requires):
			return

	var once_flag := str(trigger.get("once_flag", ""))
	if once_flag != "" and bool(flags.get(once_flag, false)):
		return

	var set_values: Dictionary = trigger.get("set", {})
	for key in set_values.keys():
		flags[str(key)] = set_values[key]
	if once_flag != "":
		flags[once_flag] = true

	_advance_story()
	var stage_id := str(trigger.get("stage", ""))
	if stage_id != "":
		_start_stage(stage_id)
	else:
		_save_game()


func _on_door_entered(door: Dictionary) -> void:
	if transitioning:
		return
	var target_map := str(door.get("to_map", ""))
	if target_map == "":
		return

	transitioning = true
	player.locked = true
	var action := Callable(self, "_enter_door").bind(
		target_map,
		int(door.get("to_x", 1)),
		int(door.get("to_y", 1)),
		str(door.get("facing", "down"))
	)
	_fade_to(action)


func _enter_door(target_map: String, x: int, y: int, facing: String) -> void:
	var entered := _change_map(target_map, x, y, facing)
	player.locked = false
	transitioning = false
	if entered:
		_save_game()


func _start_stage(stage_id: String) -> void:
	var stage_data := world.load_stage(stage_id)
	if stage_data.is_empty():
		return
	var set_id := str(stage_data.get("set", ""))
	var backdrop: Dictionary = world.load_stage(set_id) if set_id != "" else {}
	var cast_raw: Variant = stage_data.get("cast", {})
	var cast_layout: Dictionary = cast_raw if cast_raw is Dictionary else {}
	stage.set_stage_art(backdrop, cast_layout, _stage_portraits())
	stage_active = true
	hud.visible = false
	player.locked = true
	stage.play(stage_data)


func _on_stage_finished(_stage_id: String, on_complete: Dictionary) -> void:
	stage_active = false
	hud.visible = true
	player.locked = false

	var set_values: Dictionary = on_complete.get("set", {})
	for key in set_values.keys():
		flags[str(key)] = set_values[key]
	_advance_story()
	_save_game()


func _on_dialogue_finished() -> void:
	var context := dialogue_context
	dialogue_context = {}
	if player != null:
		player.locked = false

	var target: Variant = context.get("target", null)
	if target is Dictionary:
		var npc_set: Dictionary = target.get("set_flags", {})
		for key in npc_set.keys():
			flags[str(key)] = npc_set[key]

	var raw_data: Variant = context.get("data", {})
	var on_complete: Dictionary = {}
	if raw_data is Dictionary:
		var raw_complete: Variant = raw_data.get("on_complete", {})
		if raw_complete is Dictionary:
			on_complete = raw_complete
	var set_values: Dictionary = on_complete.get("set", {})
	for key in set_values.keys():
		flags[str(key)] = set_values[key]

	_advance_story()
	_save_game()

	var stage_id := str(on_complete.get("stage", ""))
	if stage_id != "":
		_start_stage(stage_id)


func _open_menu(page_id: String) -> void:
	if menu == null or map == null or stage_active:
		return
	if dream_active or transitioning or respawn_pending:
		return
	if dialogue_box != null and dialogue_box.active:
		return
	var location := str(map.data.get("name", map_id))
	menu.set_context(story if story_ready else null, map, location, visited, text_speed_index)
	menu.open_page(page_id)
	player.locked = true
	hud.prompt_text = ""


func _on_menu_closed() -> void:
	if player != null and not (dialogue_box != null and dialogue_box.active):
		player.locked = false


func _on_menu_save() -> void:
	_save_game()
	if menu != null:
		menu.notify("GAME SAVED")


func _on_text_speed_changed(index: int) -> void:
	text_speed_index = clampi(index, 0, 2)
	if dialogue_box != null:
		dialogue_box.set_text_speed(_text_speed_value())


func _on_map_mutated() -> void:
	if map_view != null:
		map_view.redraw()
	_advance_story()
	_save_game()


func _on_enemy_killed(enemy: OmnyxEnemy) -> void:
	if enemy == null or not is_instance_valid(enemy) or dream_active:
		return

	var source: Dictionary = enemy.source_object
	var object_id := str(source.get("id", ""))
	if object_id != "":
		var list: Array = defeated.get(map_id, [])
		if not list.has(object_id):
			list.append(object_id)
		defeated[map_id] = list

	var events: Dictionary = source.get("on_defeat", {})
	var set_values: Dictionary = events.get("set", {})
	for key in set_values.keys():
		flags[str(key)] = set_values[key]

	var granted: Array = events.get("grant_spells", [])
	for raw_id in granted:
		var spell := world.load_spell(str(raw_id))
		if not spell.is_empty() and combat != null:
			combat.add_spell(spell)

	var message := str(events.get("message", ""))
	if message != "":
		hud.show_message(message, 4.0)
	if sfx != null:
		sfx.play("unlock")
	if combat != null:
		hud.spell_name = combat.spell_name()
	_advance_story()
	_save_game()


func _begin_respawn() -> void:
	respawn_pending = true
	player.locked = true
	hud.show_message("You fall.", 2.4)
	_fade_to(Callable(self, "_finish_respawn"))


func _finish_respawn() -> void:
	player.health.reset(true)
	player.mana = player.max_mana
	var target_map := str(safe_point.get("map", map_id))
	var x := int(safe_point.get("x", player.tx))
	var y := int(safe_point.get("y", player.ty))
	var facing := str(safe_point.get("facing", player.facing))
	_change_map(target_map, x, y, facing)
	respawn_pending = false
	player.locked = false
	hud.show_message("You wake at the last safe place.", 3.0)
	_save_game()


func _save_game() -> void:
	if save_store == null or map == null or dream_active:
		return
	resolved[map_id] = map.resolved_anchor_ids()
	opened[map_id] = map.resolved_object_ids()
	var state := {
		"map": map_id,
		"x": player.tx,
		"y": player.ty,
		"facing": player.facing,
		"playtime": playtime,
		"flags": flags,
		"resolved": resolved,
		"opened": opened,
		"defeated": defeated,
		"safe_point": safe_point,
		"known_spells": combat.known_spell_ids() if combat != null else [],
		"hp": player.health.hp,
		"mana": player.mana,
		"tether": tether,
		"dream": dream_stat,
		"party": [] if not companion_ready else [companion_id],
		"story": story.id if story_ready and story != null else "",
		"story_index": story.index if story_ready and story != null else 0,
		"visited": visited,
		"text_speed": text_speed_index,
	}
	save_store.save(save_namespace, save_slot, state)


func _camera_target() -> Vector2:
	var map_w := float(map.width * TILE)
	var map_h := float(map.height * TILE)
	var centre := player.position + Vector2(TILE * 0.5, TILE * 0.5)
	var x := centre.x - VIEW_W * 0.5
	var y := centre.y - VIEW_H * 0.5

	if map_w <= VIEW_W:
		x = (map_w - VIEW_W) * 0.5
	else:
		x = clampf(x, 0.0, map_w - VIEW_W)

	if map_h <= VIEW_H:
		y = (map_h - VIEW_H) * 0.5
	else:
		y = clampf(y, 0.0, map_h - VIEW_H)

	return Vector2(x, y)


func _update_camera(delta: float) -> void:
	if map == null:
		return
	var target := _camera_target()
	var factor := 1.0 - pow(1.0 - 0.15, delta * 60.0)
	camera_pos = camera_pos.lerp(target, factor)
	_apply_camera()


func _apply_camera() -> void:
	if camera == null:
		return
	var shake := combat.shake_offset() if combat != null else Vector2.ZERO
	camera.position = (camera_pos + Vector2(VIEW_W * 0.5, VIEW_H * 0.5)).round() + shake


func _set_dream_overlay(enabled: bool) -> void:
	map_view.set_dream_intensity(1.0 if enabled else 0.0)
	map_view.show_anchors = enabled
	map_view.redraw()
	var tween := create_tween()
	tween.tween_property(dream_overlay, "color:a", 0.20 if enabled else 0.0, 0.35)


func _fade_to(action: Callable) -> void:
	fade.visible = true
	fade.color.a = 0.0
	var tween := create_tween()
	tween.tween_property(fade, "color:a", 1.0, 0.14)
	tween.tween_callback(action)
	tween.tween_property(fade, "color:a", 0.0, 0.16)
	tween.tween_callback(_end_fade)


func _end_fade() -> void:
	fade.visible = false


## Public save hook for the host when the window closes or the player leaves.
func save_now() -> void:
	_save_game()
