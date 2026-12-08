"""Grid math. Tiles are the truth; pixels are scenery.

Every actor stands on an integer tile. Rendering interpolates between tiles but
never feeds that floating position back into logic.
"""

from __future__ import annotations

TILE = 32

DIRECTIONS: dict[str, tuple[int, int]] = {
    "up": (0, -1),
    "down": (0, 1),
    "left": (-1, 0),
    "right": (1, 0),
}

OPPOSITE: dict[str, str] = {
    "up": "down",
    "down": "up",
    "left": "right",
    "right": "left",
}


def tile_to_world(tx: int, ty: int, tile: int = TILE) -> tuple[int, int]:
    """Top-left pixel of a tile."""
    return tx * tile, ty * tile


def world_to_tile(px: int | float, py: int | float, tile: int = TILE) -> tuple[int, int]:
    """Tile containing a pixel. Python floor division keeps this correct for
    negative coordinates, which cameras use."""
    return int(px // tile), int(py // tile)


def step_from(tx: int, ty: int, direction: str) -> tuple[int, int]:
    dx, dy = DIRECTIONS[direction]
    return tx + dx, ty + dy


def facing_from_delta(dx: int, dy: int, fallback: str = "down") -> str:
    if dx < 0:
        return "left"
    if dx > 0:
        return "right"
    if dy < 0:
        return "up"
    if dy > 0:
        return "down"
    return fallback
