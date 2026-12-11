class_name OmnyxMapView
extends Node2D

## Draws one Omnyx map from its data. Tiles come from the asset pack atlas;
## object markers are drawn on top. Dream anchors only exist on dream maps, so
## the real room never shows a ring on a sealed door.

const TILE := 32

var game_map: OmnyxMap
var show_anchors := false

var _atlas_texture: Texture2D
var _atlas_data: Dictionary = {}
var _columns := 8
var _tile := 32
var _regions: Dictionary = {}
var _material: ShaderMaterial


func setup(atlas_texture: Texture2D, atlas_data: Dictionary) -> void:
	_atlas_texture = atlas_texture
	_atlas_data = atlas_data
	_columns = maxi(1, int(atlas_data.get("columns", 8)))
	_tile = maxi(1, int(atlas_data.get("tile", TILE)))
	_regions.clear()
	_material = ShaderMaterial.new()
	_material.shader = load("res://assets/shaders/dream.gdshader")
	material = _material
	queue_redraw()


func set_map(map: OmnyxMap) -> void:
	game_map = map
	queue_redraw()


func set_dream_intensity(value: float) -> void:
	if _material != null:
		_material.set_shader_parameter("intensity", clampf(value, 0.0, 1.0))


func redraw() -> void:
	queue_redraw()


func _process(_delta: float) -> void:
	if show_anchors:
		queue_redraw()


func _draw() -> void:
	if game_map == null:
		return

	for ty in range(game_map.height):
		for tx in range(game_map.width):
			var index := ty * game_map.width + tx
			if index < game_map.ground.size():
				var ground_value := int(game_map.ground[index])
				if ground_value >= 0:
					_draw_tile(tx, ty, _palette_name(ground_value))
			var decor_value := game_map.decor_value(tx, ty)
			if decor_value >= 0:
				_draw_tile(tx, ty, _palette_name(decor_value))

	for raw_door in game_map.doors.values():
		_draw_tile(int(raw_door.get("x", 0)), int(raw_door.get("y", 0)), "door")

	for raw_object in game_map.objects:
		_draw_object(raw_object)


func _palette_name(value: int) -> String:
	if value < 0 or value >= game_map.palette.size():
		return ""
	return str(game_map.palette[value])


func _source_rect(tile_name: String) -> Rect2:
	var tiles: Dictionary = _atlas_data.get("tiles", {})
	if not tiles.has(tile_name):
		return Rect2()
	var index := int(tiles[tile_name])
	var columns := _columns
	var row := int(floor(float(index) / float(columns)))
	return Rect2(
		float(index % columns) * _tile,
		float(row) * _tile,
		float(_tile),
		float(_tile)
	)


func _draw_tile(tx: int, ty: int, tile_name: String) -> void:
	if _atlas_texture == null or tile_name == "":
		return
	var source := _source_rect(tile_name)
	if source.size.x <= 0.0:
		return
	draw_texture_rect_region(
		_atlas_texture,
		Rect2(tx * TILE, ty * TILE, TILE, TILE),
		source
	)


func _draw_object(raw_object: Dictionary) -> void:
	var kind := str(raw_object.get("type", ""))
	var x := int(raw_object.get("x", 0))
	var y := int(raw_object.get("y", 0))
	var centre := Vector2(x * TILE + TILE * 0.5, y * TILE + TILE * 0.5)

	match kind:
		"dream_anchor":
			# Anchors are a dream-only affordance. Show the ring only while
			# dreaming and only while this anchor has not already been resolved.
			if show_anchors and not game_map.resolved_anchors.has(str(raw_object.get("id", ""))):
				var pulse := 0.5 + 0.5 * sin(Time.get_ticks_msec() / 420.0)
				draw_arc(centre, 10.0 + pulse, 0.0, TAU, 28, Color(0.82, 1.0, 1.0, 1.0), 2.0, true)
				draw_circle(centre, 3.0, Color(0.92, 1.0, 1.0, 1.0))
		"bramble":
			if not _real_object_resolved(raw_object) and not game_map.is_object_resolved(str(raw_object.get("id", ""))):
				_draw_tile(x, y, "bramble")
		"bed":
			_draw_tile(x, y, "bed")
		"sign":
			draw_rect(Rect2(x * TILE + 12, y * TILE + 8, 8, 14), Color("70502f"))
			draw_rect(Rect2(x * TILE + 13, y * TILE + 9, 6, 4), Color("e0be80"))
		"item":
			draw_colored_polygon(
				PackedVector2Array([
					centre + Vector2(0, -7),
					centre + Vector2(6, 0),
					centre + Vector2(0, 7),
					centre + Vector2(-6, 0),
				]),
				Color("f4c358")
			)
		"campfire":
			_draw_ellipse(centre + Vector2(0, 6), Vector2(12, 3), Color("472c1d"))
			draw_colored_polygon(
				PackedVector2Array([
					centre + Vector2(0, -11),
					centre + Vector2(-7, 6),
					centre + Vector2(7, 6),
				]),
				Color("da6b30")
			)
		"npc":
			draw_circle(centre, 7.0, Color("ebc684"))
			draw_arc(centre, 7.0, 0.0, TAU, 20, Color("251f23"), 2.0, true)
		_:
			pass


func _real_object_resolved(raw_object: Dictionary) -> bool:
	var object_id := str(raw_object.get("id", ""))
	for raw_anchor in game_map.anchors.values():
		if str(raw_anchor.get("real_object", "")) != object_id:
			continue
		if game_map.resolved_anchors.has(str(raw_anchor.get("id", ""))):
			return true
	return false


## Godot has no ellipse helper; a short polygon is enough for a campfire ring.
func _draw_ellipse(centre: Vector2, radii: Vector2, colour: Color) -> void:
	var points := PackedVector2Array()
	for step in range(12):
		var angle := TAU * float(step) / 12.0
		points.append(centre + Vector2(cos(angle) * radii.x, sin(angle) * radii.y))
	draw_colored_polygon(points, colour)
