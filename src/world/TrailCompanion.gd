class_name TrailCompanion
extends Node2D

## A light follower that walks the player's own trail two tiles back. The
## production party system will replace this, but it proves the second actor
## and the mood panel without a pathfinder dependency.

const TILE := 32
const MOVE_SECONDS := 0.12

var game_map: OmnyxMap
var tx := 0
var ty := 0
var facing := "down"

var _target := Vector2.ZERO
var _target_tile := Vector2i.ZERO
var _moving := false
var _sprite: Sprite2D
var _directions: Array = ["down", "left", "right", "up"]


func setup(sheet_path: String, meta: Dictionary, _display_name: String, _character_data: Dictionary) -> void:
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


func snap_to(tile: Vector2i, direction: String = "down") -> void:
	tx = tile.x
	ty = tile.y
	facing = direction
	position = Vector2(tx * TILE, ty * TILE)
	_target = position
	_target_tile = tile
	_moving = false
	_set_idle_frame()


func follow(player_trail: Array[Vector2i]) -> void:
	if _moving or player_trail.is_empty():
		return
	var goal: Vector2i = player_trail[mini(2, player_trail.size() - 1)]
	if goal == Vector2i(tx, ty):
		return
	if game_map != null and game_map.blocked(goal.x, goal.y):
		return

	var step := goal - Vector2i(tx, ty)
	facing = _direction_for(step)
	_show_row()
	_target_tile = goal
	_target = Vector2(goal) * TILE
	_moving = true


func _process(delta: float) -> void:
	if not _moving:
		return
	var speed := float(TILE) / MOVE_SECONDS
	position = position.move_toward(_target, speed * delta)
	if position.distance_to(_target) > 0.5:
		return
	position = _target
	tx = _target_tile.x
	ty = _target_tile.y
	_moving = false
	_set_idle_frame()


func _direction_for(step: Vector2i) -> String:
	if step.x < 0:
		return "left"
	if step.x > 0:
		return "right"
	if step.y < 0:
		return "up"
	if step.y > 0:
		return "down"
	return facing


func _set_idle_frame() -> void:
	if _sprite != null:
		_sprite.frame = _row() * _sprite.hframes + 1


func _show_row() -> void:
	if _sprite != null:
		_sprite.frame = _row() * _sprite.hframes + 1


func _row() -> int:
	var index := _directions.find(facing)
	return index if index >= 0 else 0
