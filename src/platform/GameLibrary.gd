class_name GameLibrary
extends Node

## Installs, updates and removes game packages under user://games/<id>/.
##
## A package is a zip (or a folder in development) containing game.json and the
## world/asset folders. Saves never live inside a package, so swapping a package
## during an update keeps every save untouched.

const CATALOGUE_PATH := "res://catalogue.json"

## Overridable so tests (and future portable installs) can use isolated folders.
var games_dir := "user://games"
var saves_dir := "user://saves"
var config_dir := "user://config"

signal library_refreshed
signal install_started(game_id: String)
signal install_progress(game_id: String, progress: float)
signal install_finished(game_id: String, success: bool, error: String)
signal update_started(game_id: String)
signal update_available(game_id: String, latest_version: String)
signal update_finished(game_id: String, success: bool, error: String)

var installed: Array[OmnyxPackage] = []
var catalogue: Dictionary = {}


func _ready() -> void:
	DirAccess.make_dir_recursive_absolute(games_dir)


func refresh() -> void:
	installed.clear()
	var dir := DirAccess.open(games_dir)
	if dir == null:
		DirAccess.make_dir_recursive_absolute(games_dir)
		dir = DirAccess.open(games_dir)
	if dir == null:
		push_error("GameLibrary: cannot open " + games_dir)
		library_refreshed.emit()
		return

	dir.list_dir_begin()
	var entry := dir.get_next()
	while entry != "":
		if entry.begins_with(".") or entry.ends_with(".tmp") or entry.ends_with(".new") or entry.ends_with(".backup"):
			entry = dir.get_next()
			continue
		if dir.current_is_dir():
			var pkg := OmnyxPackage.open(entry, games_dir)
			if pkg.is_valid():
				installed.append(pkg)
		entry = dir.get_next()
	dir.list_dir_end()
	library_refreshed.emit()


func load_catalogue() -> bool:
	var text := _read_text(CATALOGUE_PATH)
	if text == "":
		push_error("GameLibrary: catalogue not found at " + CATALOGUE_PATH)
		return false
	var parsed: Variant = JSON.parse_string(text)
	if typeof(parsed) != TYPE_DICTIONARY:
		return false
	catalogue = parsed
	return true


func get_installed(game_id: String) -> OmnyxPackage:
	for pkg in installed:
		if pkg.get_id() == game_id:
			return pkg
	return null


func is_installed(game_id: String) -> bool:
	return get_installed(game_id) != null


func get_catalogue_entry(game_id: String) -> Dictionary:
	var games: Array = catalogue.get("games", [])
	for raw_entry in games:
		var entry: Dictionary = raw_entry
		if str(entry.get("id", "")) == game_id:
			return entry
	return {}


## A development catalogue may point at a local folder. Exported builds only
## ship the catalogue (Games/** is excluded), so this is inert in a release.
func get_local_source(game_id: String) -> String:
	var entry := get_catalogue_entry(game_id)
	var source := str(entry.get("source", ""))
	if source == "" or not DirAccess.dir_exists_absolute(source):
		return ""
	return source


func check_updates() -> void:
	for pkg in installed:
		var entry := get_catalogue_entry(pkg.get_id())
		if entry.is_empty():
			continue
		var feed_url := str(entry.get("feed", ""))
		if feed_url != "":
			_check_single_update(pkg.get_id(), pkg.get_version(), feed_url)


func _check_single_update(game_id: String, current_version: String, feed_url: String) -> void:
	var text: String = await _read_feed(feed_url)
	if text == "":
		return
	var parsed: Variant = JSON.parse_string(text)
	if typeof(parsed) != TYPE_DICTIONARY:
		return
	var feed: Dictionary = parsed
	var latest := str(feed.get("version", ""))
	if latest == "" or _version_compare(latest, current_version) <= 0:
		return
	update_available.emit(game_id, latest)


func install_game(game_id: String) -> void:
	_start_job(game_id, false)


func update_game(game_id: String) -> void:
	_start_job(game_id, true)


func _start_job(game_id: String, is_update: bool) -> void:
	if get_catalogue_entry(game_id).is_empty():
		_finish(game_id, is_update, false, "Not in catalogue")
		return

	var local_source := get_local_source(game_id)
	if local_source != "":
		_finish_start(game_id, is_update)
		_install_from_folder(game_id, local_source, is_update)
		return

	var feed_url := str(get_catalogue_entry(game_id).get("feed", ""))
	if feed_url == "":
		_finish(game_id, is_update, false, "No feed URL")
		return

	_finish_start(game_id, is_update)
	var text: String = await _read_feed(feed_url)
	if text == "":
		_finish(game_id, is_update, false, "Feed request failed")
		return
	var parsed: Variant = JSON.parse_string(text)
	if typeof(parsed) != TYPE_DICTIONARY:
		_finish(game_id, is_update, false, "Invalid feed JSON")
		return
	var feed: Dictionary = parsed
	var version := str(feed.get("version", ""))
	var download_url := str(feed.get("download_url", ""))
	var expected_sha := str(feed.get("sha256", ""))
	if version == "" or download_url == "":
		_finish(game_id, is_update, false, "Feed missing url/version")
		return

	var bytes: PackedByteArray = await _read_feed_bytes(download_url)
	if bytes.is_empty():
		_finish(game_id, is_update, false, "Download failed")
		return
	if expected_sha != "":
		var actual := _sha256_hex(bytes)
		if actual.to_lower() != expected_sha.to_lower():
			_finish(game_id, is_update, false, "SHA256 mismatch")
			return

	_install_from_zip(game_id, bytes, is_update)


func _install_from_folder(game_id: String, source: String, is_update: bool) -> void:
	DirAccess.make_dir_recursive_absolute(games_dir)
	var staging := games_dir.path_join(game_id + ".new")
	DirAccess.remove_absolute(staging)
	DirAccess.make_dir_recursive_absolute(staging)
	if not _copy_tree(source, staging):
		DirAccess.remove_absolute(staging)
		_finish(game_id, is_update, false, "Copy failed")
		return
	_finalize(game_id, staging, is_update)


func _install_from_zip(game_id: String, bytes: PackedByteArray, is_update: bool) -> void:
	DirAccess.make_dir_recursive_absolute(games_dir)
	var zip_path := games_dir.path_join(game_id + ".tmp.zip")
	var file := FileAccess.open(zip_path, FileAccess.WRITE)
	if file == null:
		_finish(game_id, is_update, false, "Cannot create temp file")
		return
	file.store_buffer(bytes)
	file.close()

	var staging := games_dir.path_join(game_id + ".new")
	DirAccess.remove_absolute(staging)
	DirAccess.make_dir_recursive_absolute(staging)
	if not _extract_zip(zip_path, staging):
		DirAccess.remove_absolute(zip_path)
		DirAccess.remove_absolute(staging)
		_finish(game_id, is_update, false, "Unzip failed")
		return
	DirAccess.remove_absolute(zip_path)
	_finalize(game_id, staging, is_update)


func _finalize(game_id: String, staging: String, is_update: bool) -> void:
	var package_root := _find_package_root(staging)
	if package_root == "":
		DirAccess.remove_absolute(staging)
		_finish(game_id, is_update, false, "Missing game.json in package")
		return

	var manifest_text := _read_text(package_root.path_join("game.json"))
	var parsed: Variant = JSON.parse_string(manifest_text)
	if typeof(parsed) != TYPE_DICTIONARY or str((parsed as Dictionary).get("id", "")) != game_id:
		DirAccess.remove_absolute(staging)
		_finish(game_id, is_update, false, "Package id mismatch")
		return

	var target := games_dir.path_join(game_id)
	var backup := games_dir.path_join(game_id + ".backup")
	_remove_tree(backup)
	var replace_error := OK
	if DirAccess.dir_exists_absolute(target):
		replace_error = DirAccess.rename_absolute(target, backup)
	if replace_error != OK:
		DirAccess.remove_absolute(staging)
		_finish(game_id, is_update, false, "Cannot replace existing install (%s)" % error_string(replace_error))
		return
	var move_error := DirAccess.rename_absolute(package_root, target)
	if move_error != OK:
		if DirAccess.dir_exists_absolute(backup):
			DirAccess.rename_absolute(backup, target)
		DirAccess.remove_absolute(staging)
		_finish(game_id, is_update, false, "Cannot move package into place (%s)" % error_string(move_error))
		return

	_remove_tree(staging)
	_remove_tree(backup)
	refresh()
	_finish(game_id, is_update, true, "")


func _find_package_root(staging: String) -> String:
	if FileAccess.file_exists(staging.path_join("game.json")):
		return staging
	var dir := DirAccess.open(staging)
	if dir == null:
		return ""
	var dirs: Array[String] = []
	dir.list_dir_begin()
	var entry := dir.get_next()
	while entry != "":
		if not entry.begins_with(".") and dir.current_is_dir():
			dirs.append(entry)
		entry = dir.get_next()
	dir.list_dir_end()
	if dirs.size() == 1:
		var inner := staging.path_join(dirs[0])
		if FileAccess.file_exists(inner.path_join("game.json")):
			return inner
	return ""


func _extract_zip(zip_path: String, destination: String) -> bool:
	var zip := ZIPReader.new()
	if zip.open(zip_path) != OK:
		return false
	var names := zip.get_files()
	for name in names:
		var out_path := destination.path_join(name)
		if name.ends_with("/"):
			DirAccess.make_dir_recursive_absolute(out_path)
			continue
		DirAccess.make_dir_recursive_absolute(out_path.get_base_dir())
		var data := zip.read_file(name)
		var file := FileAccess.open(out_path, FileAccess.WRITE)
		if file == null:
			zip.close()
			return false
		file.store_buffer(data)
		file.close()
	zip.close()
	return true


func _copy_tree(source: String, destination: String) -> bool:
	var dir := DirAccess.open(source)
	if dir == null:
		return false
	dir.list_dir_begin()
	var entry := dir.get_next()
	while entry != "":
		if entry == ".git" or entry == ".gitkeep":
			entry = dir.get_next()
			continue
		var from := source.path_join(entry)
		var to := destination.path_join(entry)
		if dir.current_is_dir():
			DirAccess.make_dir_recursive_absolute(to)
			if not _copy_tree(from, to):
				dir.list_dir_end()
				return false
		elif not entry.ends_with(".import") and not entry.ends_with(".uid"):
			var data := FileAccess.get_file_as_bytes(from)
			var file := FileAccess.open(to, FileAccess.WRITE)
			if file == null:
				dir.list_dir_end()
				return false
			file.store_buffer(data)
			file.close()
		entry = dir.get_next()
	dir.list_dir_end()
	return true


func reset_game_data(game_id: String) -> bool:
	var ok := true
	var saves := saves_dir.path_join(game_id)
	if DirAccess.dir_exists_absolute(saves):
		ok = _remove_tree(saves) and ok
	var config := config_dir.path_join(game_id + ".json")
	if FileAccess.file_exists(config):
		ok = DirAccess.remove_absolute(config) and ok
	return ok


func uninstall_game(game_id: String) -> bool:
	var target := games_dir.path_join(game_id)
	if not DirAccess.dir_exists_absolute(target):
		return false
	var removed := _remove_tree(target)
	refresh()
	return removed


func _remove_tree(path: String) -> bool:
	if not DirAccess.dir_exists_absolute(path):
		return true
	var dir := DirAccess.open(path)
	if dir == null:
		return false
	var names: Array[String] = []
	dir.list_dir_begin()
	var entry := dir.get_next()
	while entry != "":
		names.append(entry)
		entry = dir.get_next()
	dir.list_dir_end()
	dir = null

	var ok := true
	for name in names:
		var full := path.path_join(name)
		if DirAccess.dir_exists_absolute(full):
			if not _remove_tree(full):
				ok = false
		elif DirAccess.remove_absolute(full) != OK:
			ok = false
	if ok:
		ok = _remove_empty_dir(path)
	return ok


func _remove_empty_dir(path: String) -> bool:
	var parent := DirAccess.open(path.get_base_dir())
	if parent != null and parent.remove(path.get_file()) == OK:
		return true
	return DirAccess.remove_absolute(path) == OK


func _finish_start(game_id: String, is_update: bool) -> void:
	if is_update:
		update_started.emit(game_id)
	else:
		install_started.emit(game_id)
		install_progress.emit(game_id, 0.0)


func _finish(game_id: String, is_update: bool, success: bool, error: String) -> void:
	if is_update:
		update_finished.emit(game_id, success, error)
	else:
		install_finished.emit(game_id, success, error)


func _read_text(path: String) -> String:
	if not FileAccess.file_exists(path):
		return ""
	var file := FileAccess.open(path, FileAccess.READ)
	if file == null:
		return ""
	return file.get_as_text()


## Local feeds (res://) are read immediately; remote feeds are waited on.
## Godot's HTTPRequest is asynchronous, so remote calls pump the main loop.
func _read_feed(feed_url: String) -> String:
	if _is_remote(feed_url):
		return await _read_feed_async(feed_url)
	return _read_text(_resolve_local(feed_url))


func _read_feed_async(url: String) -> String:
	var result: Dictionary = await _http_get(url)
	return str(result.get("text", "")) if bool(result.get("ok", false)) else ""


func _read_feed_bytes(url: String) -> PackedByteArray:
	if not _is_remote(url):
		var path := _resolve_local(url)
		if not FileAccess.file_exists(path):
			return PackedByteArray()
		return FileAccess.get_file_as_bytes(path)
	var result: Dictionary = await _http_get(url)
	if not bool(result.get("ok", false)):
		return PackedByteArray()
	return result.get("bytes", PackedByteArray())


func _http_get(url: String) -> Dictionary:
	if not _is_remote(url):
		return {"ok": false, "text": "", "bytes": PackedByteArray()}
	var http := HTTPRequest.new()
	http.timeout = 30.0
	add_child(http)
	var err := http.request(url)
	if err != OK:
		http.queue_free()
		return {"ok": false, "text": "", "bytes": PackedByteArray()}

	var response: Array = await http.request_completed
	http.queue_free()
	if response.size() < 4:
		return {"ok": false, "text": "", "bytes": PackedByteArray()}
	var result_code := int(response[0])
	var status := int(response[1])
	var body: PackedByteArray = response[3]
	if result_code != HTTPRequest.RESULT_SUCCESS or status != 200:
		return {"ok": false, "text": "", "bytes": PackedByteArray()}
	return {"ok": true, "text": body.get_string_from_utf8(), "bytes": body}


func _is_remote(url: String) -> bool:
	return url.begins_with("http://") or url.begins_with("https://")


func _resolve_local(path: String) -> String:
	if path.begins_with("res://") or path.begins_with("user://"):
		return path
	return "res://" + path.trim_prefix("/")


func _sha256_hex(bytes: PackedByteArray) -> String:
	var hashing := HashingContext.new()
	if hashing.start(HashingContext.HASH_SHA256) != OK:
		return ""
	hashing.update(bytes)
	return hashing.finish().hex_encode()


func _version_compare(a: String, b: String) -> int:
	var pa := _version_parts(a)
	var pb := _version_parts(b)
	var count := maxi(pa.size(), pb.size())
	for i in range(count):
		var va := pa[i] if i < pa.size() else 0
		var vb := pb[i] if i < pb.size() else 0
		if va > vb:
			return 1
		if va < vb:
			return -1
	return 0


func _version_parts(text: String) -> Array[int]:
	var parts: Array[int] = []
	for raw in text.split("."):
		var digits := ""
		for i in range(raw.length()):
			var ch := raw.substr(i, 1)
			if ch >= "0" and ch <= "9":
				digits += ch
			else:
				break
		parts.append(int(digits) if digits != "" else 0)
	return parts
