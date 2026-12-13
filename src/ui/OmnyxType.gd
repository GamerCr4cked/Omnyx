class_name OmnyxType
extends RefCounted

## One pixel font for every Omnyx surface. Loaded lazily so headless tools can
## parse the scripts without touching the asset importer.

const FONT_PATH := "res://assets/fonts/silkscreen.ttf"

static var _font: Font = null


static func body() -> Font:
	if _font == null:
		_font = load(FONT_PATH) as FontFile
	if _font == null:
		return ThemeDB.fallback_font
	return _font
