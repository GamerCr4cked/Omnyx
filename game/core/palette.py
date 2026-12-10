"""The one palette. Every colour in the game comes from here.

Exterior tones are cold and desaturated; interior tones are warm. That split is
the visual identity of Exile and should survive any art that replaces the
generated placeholders.

    from game.core.palette import rgb, rgba, PALETTE

    screen.fill(rgb("void"))
"""

from __future__ import annotations

# name -> 0xRRGGBB
PALETTE: dict[str, int] = {
    # --- structure / darkness -------------------------------------------------
    "ink": 0x0B0A10,
    "void": 0x141220,
    "night": 0x1E1B2E,
    "slate": 0x2C2940,
    "stone": 0x46425E,
    "mist": 0x6E6A8A,
    "silver": 0x9A96B8,
    "bone": 0xD8D4E8,
    "white": 0xF4F2FA,
    # --- warmth ---------------------------------------------------------------
    "ember": 0xE0602C,
    "flame": 0xF2923A,
    "gold": 0xF2C14E,
    "honey": 0xFFD98A,
    # --- wood and earth -------------------------------------------------------
    "bark": 0x6B4A2F,
    "soil": 0x8A6544,
    "sand": 0xC2A875,
    "wood": 0x9C7A4E,
    "plank": 0xB99A66,
    # --- skin -----------------------------------------------------------------
    "skin": 0xD9A578,
    "skin_shade": 0xB27D52,
    # --- outside --------------------------------------------------------------
    "moss": 0x2F4034,
    "fern": 0x4E6B3E,
    "leaf": 0x7FA34A,
    "sea": 0x2E5F7A,
    "ice": 0x6FB2C9,
    # --- damage / emotion -----------------------------------------------------
    "blood": 0x9E2B34,
    "rose": 0xD45C6E,
    # --- interface ------------------------------------------------------------
    "ok": 0x6FBF73,
    "warn": 0xE0B84A,
    "bad": 0xD85050,
    # --- Omnyx platform UI ----------------------------------------------------
    "cyan": 0x55D6E8,
    "aqua": 0xA4F0E6,
    "teal": 0x1C4655,
    "panel": 0x172435,
    "panel_hi": 0x22364A,
    "line": 0x38566B,
    "muted": 0x8DA9B8,
    # --- dream palette overrides ----------------------------------------------
    "dream_ink": 0x1A0A2E,
    "dream_void": 0x2D1B4E,
    "dream_mist": 0x7A5CC8,
    "dream_silver": 0xB8A0E8,
    "dream_bone": 0xE8D8F8,
    "dream_ember": 0xF2604C,
    "dream_flame": 0xFF925A,
    "dream_gold": 0xFFD16E,
    "dream_rose": 0xF47C9E,
    "dream_fern": 0x5E8B5E,
    "dream_leaf": 0x9FAF7A,
}

# Kept for readability in art code: ordered families.
FAMILIES: dict[str, tuple[str, ...]] = {
    "dark": ("ink", "void", "night", "slate", "stone", "mist", "silver", "bone", "white"),
    "warm": ("ember", "flame", "gold", "honey"),
    "earth": ("bark", "soil", "sand", "wood", "plank"),
    "skin": ("skin", "skin_shade"),
    "green": ("moss", "fern", "leaf"),
    "water": ("sea", "ice"),
    "signal": ("ok", "warn", "bad"),
    "dream_cold": ("dream_ink", "dream_void", "dream_mist", "dream_silver", "dream_bone", "dream_rose"),
    "dream_warm": ("dream_ember", "dream_flame", "dream_gold", "honey"),
    "dream_green": ("dream_fern", "dream_leaf", "moss"),
}


def rgb(name: str) -> tuple[int, int, int]:
    """Look up a palette colour as an RGB tuple."""
    value = PALETTE[name]
    return ((value >> 16) & 0xFF, (value >> 8) & 0xFF, value & 0xFF)


def rgba(name: str, alpha: int = 255) -> tuple[int, int, int, int]:
    """Look up a palette colour as an RGBA tuple."""
    r, g, b = rgb(name)
    return (r, g, b, alpha)


def mix(a: str, b: str, t: float) -> tuple[int, int, int]:
    """Linear blend between two palette colours. t=0 -> a, t=1 -> b."""
    t = max(0.0, min(1.0, t))
    ar, ag, ab = rgb(a)
    br, bg, bb = rgb(b)
    return (
        int(ar + (br - ar) * t),
        int(ag + (bg - ag) * t),
        int(ab + (bb - ab) * t),
    )
