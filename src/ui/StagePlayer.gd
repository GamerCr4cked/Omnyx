class_name StagePlayer
extends Control

## Keyboard-only Stage scene. Draws a layered backdrop for the stage's `set`,
## places the cast as portrait silhouettes, and plays the shot list as a
## letterboxed dialogue band with a typewriter reveal and light camera motion.

signal finished(stage_id: String, on_complete: Dictionary)

const REVEAL_CHARS_PER_SECOND := 52.0
const PANEL_RECT := Rect2(28, 232, 584, 100)
const CAMERA_SECONDS := 2.4

const INK := Color("080b10")
const LINE := Color("38566b")
const CYAN := Color("55d6e8")
const GOLD := Color("f2c14e")
const BONE := Color("e8e4f2")
const MUTED := Color("8da9b8")

@export var font: FontFile

var active := false
var backdrop: Dictionary = {}
var cast_portraits: Dictionary = {}

var _stage_id := ""
var _title := ""
var _shots: Array = []
var _shot_index := 0
var _speaker := ""
var _full_text := ""
var _revealed := 0.0
var _on_complete: Dictionary = {}
var _camera := "hold"
var _focus := ""
var _camera_t := 0.0
var _enter_fade := 1.0
var _sfx: OmnyxSfx
var _cast_layout: Dictionary = {}


func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	hide()
	if font == null:
		font = load("res://assets/fonts/silkscreen.ttf") as FontFile
	_sfx = OmnyxSfx.new()
	add_child(_sfx)


## Called by the runtime before `play` so the stage can paint its world.
func set_stage_art(
	backdrop_data: Dictionary,
	cast_layout: Dictionary,
	portraits: Dictionary
) -> void:
	backdrop = backdrop_data
	cast_portraits = portraits
	_cast_layout = cast_layout


func play(stage_data: Dictionary) -> void:
	if stage_data.is_empty():
		return
	_stage_id = str(stage_data.get("id", ""))
	_title = str(stage_data.get("title", ""))
	_shots = stage_data.get("shots", [])
	_on_complete = stage_data.get("on_complete", {})
	_shot_index = 0
	_camera_t = 0.0
	_enter_fade = 1.0
	if _shots.is_empty():
		finished.emit(_stage_id, _on_complete)
		return
	active = true
	show()
	_start_shot()
	_cue("chime")
	queue_redraw()


func _process(delta: float) -> void:
	if not active:
		return

	_enter_fade = maxf(0.0, _enter_fade - delta / 0.45)
	if _revealed < float(_full_text.length()):
		_revealed = minf(float(_full_text.length()), _revealed + delta * REVEAL_CHARS_PER_SECOND)
		queue_redraw()

	if _camera_t < 1.0:
		_camera_t = minf(1.0, _camera_t + delta / CAMERA_SECONDS)
		queue_redraw()

	if Input.is_action_just_pressed("stage_advance"):
		_advance()


func _advance() -> void:
	if _revealed < float(_full_text.length()):
		_revealed = float(_full_text.length())
		_cue("blip")
		queue_redraw()
		return
	_shot_index += 1
	if _shot_index >= _shots.size():
		_finish()
		return
	_start_shot()
	_cue("blip")


func _start_shot() -> void:
	var shot: Dictionary = _shots[_shot_index]
	_speaker = str(shot.get("speaker", "narrator")).to_lower()
	_focus = str(shot.get("focus", ""))
	_full_text = str(shot.get("text", ""))
	_camera = str(shot.get("camera", "hold"))
	_camera_t = 0.0
	_revealed = 0.0
	queue_redraw()


## Prefer the character's display name over the raw id in the speaker tag.
func _speaker_label() -> String:
	if _speaker == "" or _speaker == "narrator":
		return "NARRATOR"
	var entry: Variant = cast_portraits.get(_speaker, null)
	if entry is Dictionary and str(entry.get("name", "")) != "":
		return str(entry.get("name", "")).to_upper()
	return _speaker.to_upper()


func _finish() -> void:
	active = false
	hide()
	finished.emit(_stage_id, _on_complete)


func _cue(id: String) -> void:
	if _sfx != null:
		_sfx.play(id)


func _draw() -> void:
	var width := size.x
	var f := font if font != null else OmnyxType.body()

	if not backdrop.is_empty():
		_draw_backdrop()

	draw_rect(Rect2(0, 0, width, size.y), Color(0.005, 0.005, 0.015, 0.42))
	_draw_cast()
	_draw_vignette(width)

	draw_string(f, Vector2(28, 32), _title.to_upper(), HORIZONTAL_ALIGNMENT_LEFT, 560, 11, CYAN)

	draw_rect(PANEL_RECT, Color(0.02, 0.025, 0.04, 0.96))
	draw_rect(PANEL_RECT, LINE, false, 1.0)
	draw_line(Vector2(44, 250), Vector2(596, 250), CYAN, 1.0)

	draw_string(f, Vector2(44, 268), _speaker_label(), HORIZONTAL_ALIGNMENT_LEFT, 520, 10, GOLD)

	var shown := _full_text.substr(0, int(_revealed))
	draw_multiline_string(
		f,
		Vector2(44, 288),
		shown,
		HORIZONTAL_ALIGNMENT_LEFT,
		548,
		11,
		4,
		BONE
	)

	draw_string(
		f,
		Vector2(508, 326),
		"%d / %d   ENTER" % [_shot_index + 1, _shots.size()],
		HORIZONTAL_ALIGNMENT_RIGHT,
		84,
		8,
		MUTED
	)

	var fade := _enter_fade
	if _camera == "fade":
		fade = maxf(fade, smoothstep(0.45, 1.0, _camera_t) * 0.55)
	if fade > 0.001:
		draw_rect(Rect2(0, 0, width, size.y), Color(0.01, 0.01, 0.02, fade))


## Fit the set into a gentle camera move. push_in/pull_out scale, pan_* slide,
## drift floats, hold sits still and fade dims near the end of the shot.
func _camera_values() -> Array:
	var scale := 1.0
	var offset := Vector2.ZERO
	var t := _camera_t
	match _camera:
		"push_in":
			scale = 1.0 + 0.055 * ease(t, 0.4)
		"pull_out":
			scale = 1.06 - 0.06 * ease(t, 0.4)
		"pan_left":
			offset.x = 18.0 - 36.0 * ease(t, 0.5)
		"pan_right":
			offset.x = -18.0 + 36.0 * ease(t, 0.5)
		"drift":
			offset.y = sin(t * PI) * 7.0
			offset.x = sin(t * PI * 0.5) * 5.0
		_:
			scale = 1.0
	return [scale, offset]


func _draw_backdrop() -> void:
	var centre := Vector2(size.x * 0.5, size.y * 0.56)
	var values := _camera_values()
	var scale: float = values[0]
	var offset: Vector2 = values[1]
	draw_set_transform(centre * (1.0 - scale) + offset, 0.0, Vector2(scale, scale))

	var sky := _colour("sky", Color("2a2438"))
	var far := _colour("far", Color("3b3245"))
	var mid := _colour("mid", Color("2b3040"))
	var ground := _colour("ground", Color("1b2028"))
	var foreground := _colour("foreground", Color("11151b"))

	var horizon := size.y * 0.46
	draw_rect(Rect2(0, 0, size.x, horizon), sky)

	# Distant ridge silhouettes.
	var ridge := PackedVector2Array([
		Vector2(0, horizon),
		Vector2(size.x * 0.12, horizon - 22.0),
		Vector2(size.x * 0.24, horizon - 4.0),
		Vector2(size.x * 0.38, horizon - 30.0),
		Vector2(size.x * 0.55, horizon - 8.0),
		Vector2(size.x * 0.70, horizon - 26.0),
		Vector2(size.x * 0.86, horizon - 6.0),
		Vector2(size.x, horizon - 18.0),
		Vector2(size.x, horizon),
	])
	draw_colored_polygon(ridge, far)

	draw_rect(Rect2(0, horizon, size.x, size.y * 0.24), mid)
	draw_rect(Rect2(0, horizon + size.y * 0.24, size.x, size.y), ground)

	_draw_particles(horizon)

	var fire_x := float(backdrop.get("fire_x", -1))
	if fire_x >= 0.0:
		var fire_y := horizon + size.y * 0.16
		draw_circle(Vector2(fire_x, fire_y), 20.0, Color(1.0, 0.55, 0.25, 0.18))
		draw_circle(Vector2(fire_x, fire_y), 9.0, Color(1.0, 0.72, 0.35, 0.55))
		draw_circle(Vector2(fire_x, fire_y - 3.0), 4.0, Color(1.0, 0.9, 0.62, 0.9))

	draw_rect(Rect2(0, size.y * 0.86, size.x, size.y * 0.14), foreground)
	draw_set_transform(Vector2.ZERO, 0.0, Vector2.ONE)


func _draw_particles(horizon: float) -> void:
	var kind := str(backdrop.get("particles", ""))
	if kind == "":
		return
	var now := Time.get_ticks_msec() / 1000.0
	for index in range(48):
		var seed_x := float((index * 197 + 53) % 640)
		var seed_y := float((index * 131 + 29) % 100) / 100.0
		var wobble := sin(now * 0.7 + float(index) * 1.7)
		var point := Vector2.ZERO
		var colour := Color(0.72, 0.62, 0.52, 0.38)
		var radius := 1.0
		match kind:
			"stars":
				var twinkle := 0.45 + 0.55 * absf(sin(now * 1.6 + float(index)))
				point = Vector2(seed_x + wobble * 1.5, size.y * 0.06 + seed_y * size.y * 0.34)
				colour = Color(0.78, 0.86, 1.0, twinkle)
				radius = 1.6 if index % 3 == 0 else 1.0
			"embers":
				var rise := fmod(now * 26.0 + float(index) * 31.0, size.y * 0.30)
				point = Vector2(seed_x + wobble * 6.0, horizon + size.y * 0.14 - rise)
				colour = Color(1.0, 0.66, 0.32, 0.55 * (1.0 - rise / (size.y * 0.30)))
				radius = 1.2
			_:
				var fall := fmod(now * 12.0 + float(index) * 41.0, size.y * 0.55)
				point = Vector2(seed_x + wobble * 10.0, horizon - size.y * 0.10 + fall)
		draw_circle(point, radius, colour)


func _draw_cast() -> void:
	if cast_portraits.is_empty() or _cast_layout.is_empty():
		return
	var focus_active := _focus != "" and _cast_layout.has(_focus)
	var depth_rank := {"back": 0, "mid": 1, "front": 2}
	var members: Array = []
	for character_id in _cast_layout.keys():
		var depth := str(_cast_layout[character_id])
		if not cast_portraits.has(str(character_id)):
			continue
		members.append([int(depth_rank.get(depth, 1)), str(character_id), depth])
	members.sort_custom(func(a: Array, b: Array) -> bool: return int(a[0]) < int(b[0]))
	var count := members.size()
	if count == 0:
		return
	var values := _camera_values()
	var scale: float = values[0]
	var offset: Vector2 = values[1]
	var centre := Vector2(size.x * 0.5, size.y * 0.56)
	draw_set_transform(centre * (1.0 - scale) + offset, 0.0, Vector2(scale, scale))
	for index in range(count):
		var member: Array = members[index]
		var depth := str(member[2])
		var portrait: Variant = cast_portraits.get(str(member[1]), null)
		if not (portrait is Dictionary):
			continue
		var texture: Texture2D = portrait.get("texture", null)
		if texture == null:
			continue
		var height := 138.0
		var bottom := 232.0
		var depth_dim := 1.0
		match depth:
			"back":
				height = 96.0
				bottom = 214.0
				depth_dim = 0.58
			"mid":
				height = 116.0
				bottom = 224.0
				depth_dim = 0.76
		var width := height * 0.62
		var x := size.x * 0.5
		if count > 1:
			x = lerpf(140.0, size.x - 140.0, float(index) / float(count - 1))
		var speaking := focus_active and str(member[1]) == _focus
		if speaking:
			bottom -= 3.0
			_draw_focus_glow(Vector2(x, bottom + 2.0), width)
		var dim := depth_dim
		if speaking:
			dim = maxf(dim, 0.86)
		elif focus_active:
			dim *= 0.62
		var rect := Rect2(x - width * 0.5, bottom - height, width, height)
		_draw_sheet_frame(texture, portrait, rect, Color(dim, dim, dim, 1.0))
	draw_set_transform(Vector2.ZERO, 0.0, Vector2.ONE)


## Soft floor glow under whoever is speaking; reads better than a box overlay.
func _draw_focus_glow(centre: Vector2, width: float) -> void:
	for ring in range(4):
		var radius := width * (0.70 - 0.11 * float(ring))
		var points := PackedVector2Array()
		for step in range(24):
			var angle := TAU * float(step) / 24.0
			var direction := Vector2(cos(angle), sin(angle) * 0.32)
			points.append(centre + direction * radius)
		draw_colored_polygon(points, Color(0.45, 0.90, 1.0, 0.045))


func _draw_sheet_frame(
	texture: Texture2D,
	portrait: Dictionary,
	rect: Rect2,
	modulate_color: Color = Color.WHITE
) -> void:
	var columns := maxi(1, int(portrait.get("columns", 1)))
	var rows := maxi(1, int(portrait.get("rows", 1)))
	var frame_index := clampi(int(portrait.get("frame", 1)), 0, columns * rows - 1)
	var cell := Vector2(texture.get_width() / float(columns), texture.get_height() / float(rows))
	var source := Rect2(
		Vector2(frame_index % columns, int(frame_index / columns)) * cell,
		cell
	)
	draw_texture_rect_region(texture, rect, source, modulate_color)


func _draw_vignette(width: float) -> void:
	draw_rect(Rect2(0, 0, width, 20), Color(0.005, 0.005, 0.015, 0.5))
	draw_rect(Rect2(0, size.y - 18, width, 18), Color(0.005, 0.005, 0.015, 0.5))


func _colour(key: String, fallback: Color) -> Color:
	var raw: Variant = backdrop.get(key, null)
	if raw is Array and raw.size() >= 3:
		return Color(float(raw[0]) / 255.0, float(raw[1]) / 255.0, float(raw[2]) / 255.0)
	return fallback
