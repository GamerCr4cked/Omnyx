class_name OmnyxInput
extends RefCounted

## Registers the keyboard-only control scheme once, for the host and for tests.
## Physical keycodes (not labels) keep WASD in the same place on every layout.

const BINDINGS := {
	"move_up": [KEY_W, KEY_UP],
	"move_down": [KEY_S, KEY_DOWN],
	"move_left": [KEY_A, KEY_LEFT],
	"move_right": [KEY_D, KEY_RIGHT],
	"interact": [KEY_E],
	"wake": [KEY_Q],
	"attack": [KEY_J, KEY_Z],
	"cast": [KEY_K, KEY_X],
	"stage_advance": [KEY_ENTER, KEY_SPACE],
	"dialogue_advance": [KEY_ENTER, KEY_SPACE],
	"menu_confirm": [KEY_E, KEY_ENTER, KEY_SPACE],
	"menu_cancel": [KEY_Q, KEY_ESCAPE],
	"menu_back": [KEY_ESCAPE],
	"menu_close": [KEY_BACKSPACE],
	"quest": [KEY_Q],
	"map_screen": [KEY_M],
	"settings_screen": [KEY_O],
	"fullscreen": [KEY_F11],
}


static func ensure_default_actions() -> void:
	for action in BINDINGS.keys():
		var name := str(action)
		if not InputMap.has_action(name):
			InputMap.add_action(name)
		var keys: Array = BINDINGS[action]
		for key in keys:
			var event := InputEventKey.new()
			event.physical_keycode = int(key)
			InputMap.action_add_event(name, event)
