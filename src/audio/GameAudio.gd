class_name OmnyxAudio
extends RefCounted

## Tiny synthesized sound bank. Every UI cue is generated at runtime so the
## platform ships no audio assets and every game gets the same feedback.

const MIX_RATE := 22050

const WAVE_SQUARE := 0
const WAVE_SINE := 1
const WAVE_TRIANGLE := 2

static var _streams: Dictionary = {}


static func stream(id: String) -> AudioStreamWAV:
	if _streams.has(id):
		return _streams[id]
	var built: AudioStreamWAV
	match id:
		"blip":
			built = _tone(1180.0, 0.024, 0.16, WAVE_SQUARE)
		"move":
			built = _tone(700.0, 0.030, 0.20, WAVE_SQUARE)
		"confirm":
			built = _sequence([660.0, 990.0], 0.050, 0.26, WAVE_SQUARE)
		"cancel":
			built = _sequence([430.0, 320.0], 0.055, 0.22, WAVE_SQUARE)
		"chime":
			built = _sequence([523.25, 659.25, 783.99], 0.095, 0.22, WAVE_SINE)
		"unlock":
			built = _sequence([440.0, 587.33, 880.0], 0.105, 0.24, WAVE_SINE)
		"beat":
			built = _sequence([392.0, 523.25], 0.085, 0.18, WAVE_SINE)
		"ambience":
			built = _ambience()
		_:
			built = _tone(800.0, 0.030, 0.20, WAVE_SQUARE)
	_streams[id] = built
	return built


static func _sequence(freqs: Array, step: float, volume: float, wave: int) -> AudioStreamWAV:
	var samples := PackedFloat32Array()
	for frequency in freqs:
		var part := _render_tone(float(frequency), step, volume, wave)
		samples.append_array(part)
	return _wrap(samples, false)


static func _tone(frequency: float, duration: float, volume: float, wave: int) -> AudioStreamWAV:
	return _wrap(_render_tone(frequency, duration, volume, wave), false)


static func _render_tone(frequency: float, duration: float, volume: float, wave: int) -> PackedFloat32Array:
	var count := maxi(1, int(MIX_RATE * duration))
	var samples := PackedFloat32Array()
	samples.resize(count)
	var attack := maxf(1.0, MIX_RATE * 0.004)
	var release := maxf(1.0, MIX_RATE * minf(0.018, duration * 0.4))
	for index in range(count):
		var t := float(index) / float(MIX_RATE)
		var phase := fmod(t * frequency, 1.0)
		var value := 0.0
		match wave:
			WAVE_SQUARE:
				value = 1.0 if phase < 0.5 else -1.0
			WAVE_SINE:
				value = sin(TAU * phase)
			WAVE_TRIANGLE:
				value = 4.0 * absf(phase - 0.5) - 1.0
		var envelope := minf(1.0, float(index) / attack)
		envelope *= minf(1.0, float(count - index) / release)
		samples[index] = value * volume * envelope
	return samples


## A quiet two-second drone used while a game is running. Loops seamlessly.
static func _ambience() -> AudioStreamWAV:
	var seconds := 2.0
	var count := int(MIX_RATE * seconds)
	var samples := PackedFloat32Array()
	samples.resize(count)
	for index in range(count):
		var t := float(index) / float(MIX_RATE)
		var swell := 0.55 + 0.45 * sin(TAU * t / seconds)
		var value := 0.05 * swell * sin(TAU * 55.0 * t)
		value += 0.03 * swell * sin(TAU * 82.5 * t)
		value += 0.02 * sin(TAU * 110.0 * t)
		samples[index] = value
	return _wrap(samples, true)


static func _wrap(samples: PackedFloat32Array, looping: bool) -> AudioStreamWAV:
	var bytes := PackedByteArray()
	bytes.resize(samples.size() * 2)
	for index in range(samples.size()):
		bytes.encode_s16(index * 2, int(clampf(samples[index], -1.0, 1.0) * 32767.0))
	var stream := AudioStreamWAV.new()
	stream.format = AudioStreamWAV.FORMAT_16_BITS
	stream.mix_rate = MIX_RATE
	stream.stereo = false
	stream.data = bytes
	if looping:
		stream.loop_mode = AudioStreamWAV.LOOP_FORWARD
		stream.loop_begin = 0
		stream.loop_end = samples.size()
	return stream
