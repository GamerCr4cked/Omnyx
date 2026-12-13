class_name OmnyxSfx
extends Node

## Small player pool so UI nodes can ask for a cue by name without owning
## stream resources. Add one of these as a child and call `play`.

var _players: Dictionary = {}
var _ambience: AudioStreamPlayer = null


func play(id: String, volume_db: float = 0.0) -> void:
	if not is_inside_tree():
		return
	var player: AudioStreamPlayer
	if _players.has(id):
		player = _players[id]
	else:
		player = AudioStreamPlayer.new()
		player.stream = OmnyxAudio.stream(id)
		add_child(player)
		_players[id] = player
	player.volume_db = volume_db
	player.play()


func start_ambience(volume_db: float = -20.0) -> void:
	if _ambience == null:
		_ambience = AudioStreamPlayer.new()
		_ambience.stream = OmnyxAudio.stream("ambience")
		_ambience.volume_db = volume_db
		add_child(_ambience)
	if not _ambience.playing:
		_ambience.play()


func stop_ambience() -> void:
	if _ambience != null and _ambience.playing:
		_ambience.stop()
