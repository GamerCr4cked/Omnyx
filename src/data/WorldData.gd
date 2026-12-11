class_name OmnyxWorld
extends RefCounted

## World-agnostic access to a world folder: manifest, maps and art.
##
## A world is any directory containing world.json. Nothing in this class knows
## about any particular game, character or story id; callers supply either a
## manifest path or an OmnyxPackage for downloaded games.

var root_dir: String = ""
var manifest: Dictionary = {}
var _package: OmnyxPackage = null

var _maps: Dictionary = {}


static func open(manifest_path: String) -> OmnyxWorld:
	var world := OmnyxWorld.new()
	world.root_dir = manifest_path.get_base_dir()
	world.manifest = world.read_json(manifest_path)
	return world


static func open_from_package(pkg: OmnyxPackage, world_id: String) -> OmnyxWorld:
	var world := OmnyxWorld.new()
	world._package = pkg
	world.root_dir = pkg.world_path(world_id)
	var manifest_path := world.root_dir.path_join("world.json")
	world.manifest = world.read_json(manifest_path)
	return world


func read_json(path: String) -> Dictionary:
	if _package != null and path.begins_with(_package.root_dir):
		var relative := path.substr(_package.root_dir.length() + 1)
		return _package.load_json(relative)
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
## Returns a path that can be passed to load_texture() for runtime loading.
func resolve_asset(name: String) -> String:
	if name == "":
		return ""
	var file_name := name.get_file()
	var candidates := [
		root_dir.path_join(name),
		root_dir.path_join("assets").path_join(name),
	]
	if _package != null:
		candidates.append(_package.asset_path(file_name))
	candidates.append_array([
		"res://assets/%s_atlas/%s" % [str(manifest.get("asset_pack", "default")), file_name],
		"res://assets/%s/%s" % [str(manifest.get("asset_pack", "default")), file_name],
		"res://assets/default_atlas/%s" % file_name,
	])
	for candidate in candidates:
		if _exists(candidate):
			return candidate
	return ""


## Load a texture via the shared asset loader; works for user:// packages too.
func load_texture(asset_path: String) -> Texture2D:
	if asset_path == "":
		return null
	return OmnyxAssets.texture(asset_path)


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
