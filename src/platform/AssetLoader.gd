class_name OmnyxAssets
extends RefCounted

## Texture loading that works for both res:// (built-in art) and user:// (installed games).
##
## Godot's load() only understands imported res:// resources, so downloaded art has
## to go through Image.load_from_file and ImageTexture. Everything funnels through
## here so no runtime class has to care where a sprite came from.

static var _cache: Dictionary = {}


static func texture(path: String) -> Texture2D:
	if path == "":
		return null
	if _cache.has(path):
		return _cache[path] as Texture2D

	var tex: Texture2D = null
	if path.begins_with("user://") or path.begins_with("absolute://"):
		var img := Image.load_from_file(path)
		if img != null:
			tex = ImageTexture.create_from_image(img)
	elif ResourceLoader.exists(path):
		tex = load(path) as Texture2D

	_cache[path] = tex
	return tex


static func clear_cache() -> void:
	_cache.clear()
