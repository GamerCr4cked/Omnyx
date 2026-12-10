extends Node2D

## Godot vertical slice for Omnyx.
##
## World-agnostic rules:
## - the entry world is configuration, not a runtime constant;
## - maps, doors, stages, anchors and characters are read from the world folder;
## - the runtime never refers to Exile ids, Ren or story flags by name.

@export var world_manifest: String = "res://worlds/exile/world.json"
@export var save_slot: int = 1
@export var save_directory: String = "user://saves"
@export var companion_index: int = 0

const TILE := 32
const VIEW_W := 640.0
const VIEW_H := 360.0
const DEFAULT_TETHER := 100.0
const DEFAULT_DREAM := 3.0

var world: OmnyxWorld
var map: OmnyxMap
var map_view: OmnyxMapView
var player: GridPlayer
var companion: TrailCompanion
var combat: OmnyxCombat
var camera: Camera2D
var hud: GameHUD
var stage: StagePlayer
var dream_overlay: ColorRect
var fade: ColorRect
var save_store: OmnyxSaveStore

var world_id := ""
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
var _transitioning := false
var _companion_ready := false
var _companion_id := ""
var _respawn_pending := false


func _ready() -> void:
	_bind_input()
	world = OmnyxWorld.open(world_manifest)
	if world.manifest.is_empty():
		push_error("Omnyx: could not load world manifest: " + world_manifest)
		return

	world_id = str(world.manifest.get("id", "world"))
	save_store = OmnyxSaveStore.new(save_directory)
	_build_scene()

	if not _load_game():
		_new_game()


func _build_scene() -> void:
	var atlas_dir := _atlas_dir()
	var atlas_texture := load(atlas_dir.path_join("atlas.png")) as Texture2D
	map_view = OmnyxMapView.new()
	map_view.name = "Map"
	map_view.setup(atlas_texture, world.read_json(atlas_dir.path_join("atlas.json")))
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
	player.setup(player_sheet, world.sheet_meta(player_sheet))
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


func _atlas_dir() -> String:
	var pack := str(world.manifest.get("asset_pack", "default"))
	var candidates := [
		"res://assets/%s_atlas" % pack,
		"res://assets/%s" % pack,
		"res://assets/default_atlas",
	]
	for candidate in candidates:
		if ResourceLoader.exists(candidate.path_join("atlas.png")):
			return candidate
	return "res://assets/default_atlas"


func _load_game() -> bool:
	if save_store == null:
		return false
	var data := save_store.load_slot(world_id, save_slot)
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

	player.health.hp = clampi(int(data.get("hp", player.health.maximum)), 1, player.health.maximum)
	player.mana = clampi(int(data.get("mana", player.max_mana)), 0, player.max_mana)
	var known_spells: Array = data.get("known_spells", [])
	if combat != null:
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
	player.health.reset(true)
	player.mana = player.max_mana
	if combat != null:
		combat.reset_spells()
		combat.setup(world)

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


func _setup_companion() -> void:
	var character_ids: Array = world.manifest.get("characters", [])
	if character_ids.is_empty():
		companion.visible = false
		hud.companion_visible = false
		return

	var index := clampi(companion_index, 0, character_ids.size() - 1)
	var character_id := str(character_ids[index])
	_companion_id = character_id
	var character := world.load_character(character_id)
	if character.is_empty():
		companion.visible = false
		hud.companion_visible = false
		return

	var sheet := world.resolve_asset(str(character.get("sprite", "")))
	var meta := world.sheet_meta(sheet)
	companion.setup(sheet, meta, str(character.get("name", character_id)), character)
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
	hud.mood_values = character.get("moods", {})
	_companion_ready = true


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

	if _companion_ready and companion.visible:
		companion.set_map(map)
		var spot := Vector2i(x - 1, y)
		if map.blocked(spot.x, spot.y):
			spot = Vector2i(x + 1, y)
		if map.blocked(spot.x, spot.y):
			spot = Vector2i(x, y)
		companion.snap_to(spot, facing)

	if combat != null:
		var defeated_ids: Array = defeated.get(map_id, [])
		if defeated_ids is Array:
			combat.on_map_enter(map, player, companion, defeated_ids)

	camera_pos = _camera_target()
	_apply_camera()
	hud.location_text = str(map.data.get("name", map_id)).to_upper()
	hud.objective_text = str(map.data.get("objective", "EXPLORE - INTERACT - REMEMBER"))
	hud.tether = tether
	hud.dream = dream_stat
	hud.health = player.health.hp
	hud.health_max = player.health.maximum
	hud.mana = player.mana
	hud.mana_max = player.max_mana
	hud.spell_name = combat.spell_name() if combat != null else ""
	hud.slot_text = "SLOT %d" % save_slot
	hud.clear_message()
	return true


func _process(delta: float) -> void:
	if world == null or map == null:
		return

	if Input.is_action_just_pressed("fullscreen"):
		var window := get_window()
		window.mode = Window.MODE_WINDOWED if window.mode == Window.MODE_FULLSCREEN else Window.MODE_FULLSCREEN

	if stage_active:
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

	if not _transitioning:
		_handle_input()
	if not _transitioning and combat != null:
		combat.update(delta, player, companion)
		var notice := combat.take_notice()
		if notice != "":
			hud.show_message(notice, 2.6)

	if combat != null and combat.player_defeated and not _respawn_pending:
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
	if combat != null and Input.is_action_just_pressed("attack"):
		combat.player_attack()
	if combat != null and Input.is_action_just_pressed("cast"):
		combat.player_cast()


func _world_interact() -> void:
	var front := player.front_tile()
	var target = map.object_at(front.x, front.y)
	if target == null:
		target = map.object_at(player.tx, player.ty)
	if target == null or map.is_object_resolved(str(target.get("id", ""))):
		return

	match str(target.get("type", "")):
		"bed", "campfire":
			_enter_dream()
		"sign":
			hud.show_message(str(target.get("text", "Nothing is written here.")), 4.0)
			var flag := str(target.get("set_flag", ""))
			if flag != "":
				flags[flag] = true
			_save_game()
		"bramble":
			hud.show_message("Something is sealed here. It has no handle.", 3.0)
		"dream_anchor":
			if dream_active:
				_dream_interact()
		_:
			var text := str(target.get("text", ""))
			if text != "":
				hud.show_message(text, 4.0)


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
	var anchor = map.anchor_at(player.tx, player.ty)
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
		var anchor = map.anchor_at(player.tx, player.ty)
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
		var target = map.object_at(front.x, front.y)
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
				"npc":
					prompt = "E  TALK"
				"item":
					prompt = "E  PICK UP"
	hud.prompt_text = prompt


func _on_player_stepped(tile: Vector2i) -> void:
	if companion.visible:
		companion.follow(player.trail())
	_check_triggers(tile)


func _check_triggers(tile: Vector2i) -> void:
	if dream_active or stage_active or _transitioning:
		return
	var trigger = map.object_at(tile.x, tile.y, "trigger")
	if trigger == null:
		return

	var once_flag := str(trigger.get("once_flag", ""))
	if once_flag != "" and bool(flags.get(once_flag, false)):
		return

	var set_values: Dictionary = trigger.get("set", {})
	for key in set_values.keys():
		flags[str(key)] = set_values[key]
	if once_flag != "":
		flags[once_flag] = true

	var stage_id := str(trigger.get("stage", ""))
	if stage_id != "":
		_start_stage(stage_id)
	else:
		_save_game()


func _on_door_entered(door: Dictionary) -> void:
	if _transitioning:
		return
	var target_map := str(door.get("to_map", ""))
	if target_map == "":
		return

	_transitioning = true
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
	_transitioning = false
	if entered:
		_save_game()


func _start_stage(stage_id: String) -> void:
	var stage_data := world.load_stage(stage_id)
	if stage_data.is_empty():
		return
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
	_save_game()


func _on_map_mutated() -> void:
	if map_view != null:
		map_view.redraw()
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
	if combat != null:
		hud.spell_name = combat.spell_name()
	_save_game()


func _begin_respawn() -> void:
	_respawn_pending = true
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
	_respawn_pending = false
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
		"party": [] if not _companion_ready else [_companion_id],
	}
	save_store.save(world_id, save_slot, state)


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


func _bind_input() -> void:
	_bind_action("move_up", [KEY_W, KEY_UP])
	_bind_action("move_down", [KEY_S, KEY_DOWN])
	_bind_action("move_left", [KEY_A, KEY_LEFT])
	_bind_action("move_right", [KEY_D, KEY_RIGHT])
	_bind_action("interact", [KEY_E])
	_bind_action("wake", [KEY_Q])
	_bind_action("attack", [KEY_J, KEY_Z])
	_bind_action("cast", [KEY_K, KEY_X])
	_bind_action("stage_advance", [KEY_ENTER, KEY_SPACE])
	_bind_action("fullscreen", [KEY_F11])


func _bind_action(action: StringName, keys: Array) -> void:
	if not InputMap.has_action(action):
		InputMap.add_action(action)
	for key in keys:
		var event := InputEventKey.new()
		event.physical_keycode = int(key)
		InputMap.action_add_event(action, event)


func _notification(what: int) -> void:
	if what == NOTIFICATION_WM_CLOSE_REQUEST:
		_save_game()
