class_name GridPlayer
extends Node2D

## Tile-stepped player. Logic always uses integer tiles; the node position is
## interpolated for rendering only, exactly like the Python runtime.

signal stepped(tile: Vector2i)
signal door_entered(door: Dictionary)

const TILE := 32
const MOVE_SECONDS := 0.115

var game_map: OmnyxMap
var tx := 0
var ty := 0
var facing := "down"
var locked := false
var moving := false

var _target := Vector2.ZERO
var _target_tile := Vector2i.ZERO
var _sprite: Sprite2D
var _directions: Array = ["down", "left", "right", "up"]
var _frame_time := 0.0
var _walk_frame := 0
var _trail: Array[Vector2i] = []


func setup(sheet_path: String, meta: Dictionary) -> void:
	_sprite = Sprite2D.new()
	_sprite.name = "Sprite"
	_sprite.centered = false
	if sheet_path != "":
		_sprite.texture = load(sheet_path)
	_sprite.hframes = maxi(1, int(meta.get("columns", 3)))
	_sprite.vframes = maxi(1, int(meta.get("rows", 4)))
	var raw_directions: Array = meta.get("directions", [])
	if not raw_directions.is_empty():
		_directions = raw_directions
	add_child(_sprite)
	_set_idle_frame()


func set_map(map: OmnyxMap) -> void:
	game_map = map
	_trail.clear()


func place_at(x: int, y: int, direction: String = "down") -> void:
	tx = x
	ty = y
	facing = direction
	position = Vector2(tx * TILE, ty * TILE)
	_target = position
	_target_tile = Vector2i(tx, ty)
	moving = false
	_set_idle_frame()


func front_tile() -> Vector2i:
	return Vector2i(tx + _delta(facing).x, ty + _delta(facing).y)


func trail() -> Array[Vector2i]:
	return _trail


func _process(delta: float) -> void:
	if moving:
		_advance(delta)
	elif not locked:
		_try_start_step()


func _advance(delta: float) -> void:
	var speed := float(TILE) / MOVE_SECONDS
	position = position.move_toward(_target, speed * delta)
	_animate_walk(delta)
	if position.distance_to(_target) > 0.5:
		return

	position = _target
	tx = _target_tile.x
	ty = _target_tile.y
	moving = false
	_set_idle_frame()
	stepped.emit(Vector2i(tx, ty))

	if game_map != null:
		var door = game_map.door_at(tx, ty)
		if door != null:
			door_entered.emit(door)


func _try_start_step() -> void:
	var direction := _pressed_direction()
	if direction == "":
		return

	facing = direction
	_show_row()
	var step := _delta(direction)
	var next_x := tx + step.x
	var next_y := ty + step.y
	if game_map == null or game_map.blocked(next_x, next_y):
		return

	_trail.push_front(Vector2i(tx, ty))
	if _trail.size() > 12:
		_trail.resize(12)

	_target_tile = Vector2i(next_x, next_y)
	_target = Vector2(_target_tile) * TILE
	moving = true
	_frame_time = 0.0
	_walk_frame = 0


func _pressed_direction() -> String:
	if Input.is_action_pressed("move_up"):
		return "up"
	if Input.is_action_pressed("move_down"):
		return "down"
	if Input.is_action_pressed("move_left"):
		return "left"
	if Input.is_action_pressed("move_right"):
		return "right"
	return ""


func _delta(direction: String) -> Vector2i:
	match direction:
		"up":
			return Vector2i(0, -1)
		"down":
			return Vector2i(0, 1)
		"left":
			return Vector2i(-1, 0)
		"right":
			return Vector2i(1, 0)
	return Vector2i.ZERO


func _animate_walk(delta: float) -> void:
	_frame_time += delta
	if _frame_time >= 0.075:
		_frame_time = 0.0
		_walk_frame = (_walk_frame + 1) % 3
		if _sprite != null:
			_sprite.frame = _row() * _sprite.hframes + _walk_frame


func _set_idle_frame() -> void:
	if _sprite == null:
		return
	_sprite.frame = _row() * _sprite.hframes + 1


func _show_row() -> void:
	if _sprite != null:
		_sprite.frame = _row() * _sprite.hframes + 1


func _row() -> int:
	var index := _directions.find(facing)
	if index < 0:
		return 0
	return index
