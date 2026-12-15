class_name OmnyxPackage
extends RefCounted

## Runtime interface to an installed game package under user://games/<id>/.
##
## All loaded assets come from the user directory, not res://. This allows
## games to be downloaded and updated without rebuilding the Omnyx executable.

var root_dir: String = ""
var manifest: Dictionary = {}

var _texture_cache: Dictionary = {}
var _json_cache: Dictionary = {}


static func open(game_id: String, base_dir: String = "user://games") -> OmnyxPackage:
	var pkg := OmnyxPackage.new()
	pkg.root_dir = base_dir.path_join(game_id)
	var manifest_path := pkg.root_dir.path_join("game.json")
	var file := FileAccess.open(manifest_path, FileAccess.READ)
	if file == null:
		push_error("OmnyxPackage: game.json not found at " + manifest_path)
		return pkg
	var parsed: Variant = JSON.parse_string(file.get_as_text())
	if typeof(parsed) != TYPE_DICTIONARY:
		push_error("OmnyxPackage: game.json is not an object")
		return pkg
	pkg.manifest = parsed
	return pkg


func is_valid() -> bool:
	return not manifest.is_empty() and DirAccess.dir_exists_absolute(root_dir)


func get_id() -> String:
	return str(manifest.get("id", ""))


func get_version() -> String:
	return str(manifest.get("version", ""))


func get_entry_world() -> String:
	return str(manifest.get("entry_world", ""))


func get_min_omnyx_version() -> String:
	return str(manifest.get("min_omnyx_version", "0.1.0"))


func get_save_schema_version() -> int:
	return int(manifest.get("save_schema_version", 1))


func world_path(world_id: String) -> String:
	return root_dir.path_join("worlds").path_join(world_id)


func asset_path(relative: String) -> String:
	return root_dir.path_join("assets").path_join(relative)


func load_json(relative_path: String) -> Dictionary:
	var full := root_dir.path_join(relative_path)
	if _json_cache.has(full):
		return _json_cache[full]
	var file := FileAccess.open(full, FileAccess.READ)
	if file == null:
		return {}
	var parsed: Variant = JSON.parse_string(file.get_as_text())
	if typeof(parsed) != TYPE_DICTIONARY:
		return {}
	_json_cache[full] = parsed
	return parsed


func load_texture(relative_path: String) -> Texture2D:
	var full := root_dir.path_join(relative_path)
	if _texture_cache.has(full):
		return _texture_cache[full]
	var img := Image.load_from_file(full)
	if img == null:
		return null
	var tex := ImageTexture.create_from_image(img)
	_texture_cache[full] = tex
	return tex


func clear_cache() -> void:
	_texture_cache.clear()
	_json_cache.clear()