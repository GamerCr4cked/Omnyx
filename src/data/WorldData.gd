class_name OmnyxWorld
extends RefCounted

## World-agnostic access to a world folder: manifest, maps and art.
##
## A world is any directory containing world.json. Nothing in this class knows
## about Exile, Ren or any story id; callers supply the manifest path.

var root_dir: String = ""
var manifest: Dictionary = {}

var _maps: Dictionary = {}


static func open(manifest_path: String) -> OmnyxWorld:
	var world := OmnyxWorld.new()
	world.root_dir = manifest_path.get_base_dir()
	world.manifest = world.read_json(manifest_path)
	return world


func read_json(path: String) -> Dictionary:
	if not FileAccess.file_exists(path):
		return {}
	var file := FileAccess.open(path, FileAccess.READ)
	if file == null:
		push_warning("Omnyx: cannot open %s" % path)
		return {}
	var parsed: Variant = JSON.parse_string(file.get_as_text())
	if typeof(parsed) != TYPE_DICTIONARY:
		push_warning("Omnyx: expected a JSON object in %s" % path)
		return {}
	return parsed


func map_path(map_id: String) -> String:
	return root_dir.path_join("maps").path_join(map_id + ".json")


func load_map(map_id: String) -> OmnyxMap:
	if _maps.has(map_id):
		return _maps[map_id] as OmnyxMap
	var raw := read_json(map_path(map_id))
	if raw.is_empty():
		return null
	var loaded := OmnyxMap.new(raw, map_id)
	_maps[map_id] = loaded
	return loaded


func dream_map_id(map_id: String) -> String:
	var source := load_map(map_id)
	if source != null:
		var explicit := str(source.data.get("dream_map", ""))
		if explicit != "":
			return explicit
	var candidate := map_id + "_dream"
	if FileAccess.file_exists(map_path(candidate)):
		return candidate
	return map_id


## Resolve an art file from the world first, then the shared packs.
func resolve_asset(name: String) -> String:
	if name == "":
		return ""
	var file_name := name.get_file()
	var candidates := [
		root_dir.path_join(name),
		root_dir.path_join("assets").path_join(name),
		"res://assets/%s_atlas/%s" % [str(manifest.get("asset_pack", "default")), file_name],
		"res://assets/%s/%s" % [str(manifest.get("asset_pack", "default")), file_name],
		"res://assets/default_atlas/%s" % file_name,
	]
	for candidate in candidates:
		if _exists(candidate):
			return candidate
	return ""


func _exists(path: String) -> bool:
	if FileAccess.file_exists(path):
		return true
	return ResourceLoader.exists(path)


## Sprite sheets ship with a sibling JSON frame table.
func sheet_meta(sheet_path: String) -> Dictionary:
	if sheet_path == "":
		return {}
	return read_json(sheet_path.get_basename() + ".json")


func load_stage(stage_id: String) -> Dictionary:
	if stage_id == "":
		return {}
	return read_json(root_dir.path_join("stages").path_join(stage_id + ".json"))


func load_story(story_id: String) -> Dictionary:
	if story_id == "":
		return {}
	return read_json(root_dir.path_join("story").path_join(story_id + ".json"))


func load_dialogue(dialogue_id: String) -> Dictionary:
	if dialogue_id == "":
		return {}
	return read_json(root_dir.path_join("dialogue").path_join(dialogue_id + ".json"))


func load_character(character_id: String) -> Dictionary:
	if character_id == "":
		return {}
	return read_json(root_dir.path_join("characters").path_join(character_id + ".json"))


func load_enemy(enemy_id: String) -> Dictionary:
	if enemy_id == "":
		return {}
	return read_json(root_dir.path_join("enemies").path_join(enemy_id + ".json"))


func load_spell(spell_id: String) -> Dictionary:
	if spell_id == "":
		return {}
	return read_json(root_dir.path_join("spells").path_join(spell_id + ".json"))
