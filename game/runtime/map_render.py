"""Pre-rendered map layers.

Ground, decor and static object tiles are flattened once when the map loads.
Every frame after that is a single blit into the 640x360 canvas.
"""

from __future__ import annotations

import pygame
import random

from ..core import log
from ..core.assets import Atlas
from ..core.palette import PALETTE
from .grid import TILE
from .map_loader import GameMap


class MapRenderer:
    __slots__ = ("game_map", "atlas", "surface", "palette_override", "palette_map")

    def __init__(
        self,
        game_map: GameMap,
        atlas: Atlas,
        palette_override: str | None = None,
    ) -> None:
        self.game_map = game_map
        self.atlas = atlas
        data = game_map.data
        self.palette_override = palette_override

        self.surface = pygame.Surface(
            (game_map.width * TILE, game_map.height * TILE),
            pygame.SRCALPHA,
        )
        self.surface.fill((0, 0, 0, 0))

        # Build the palette map, applying dream override if needed
        palette = list(data.palette)
        if palette_override and palette_override in ("dream_cold", "dream_warm", "dream_green"):
            palette = self._apply_dream_palette(palette, palette_override)
        self.palette_map = palette

        for index, value in enumerate(data.ground):
            if value < 0:
                continue
            tile = atlas.tile(palette[value])
            x = (index % game_map.width) * TILE
            y = (index // game_map.width) * TILE
            self.surface.blit(tile, (x, y))
            self._decorate_ground(palette[value], x, y, index % game_map.width, index // game_map.width)

        for index, value in enumerate(data.decor):
            if value < 0:
                continue
            tile = atlas.tile(palette[value])
            x = (index % game_map.width) * TILE
            y = (index // game_map.width) * TILE
            self.surface.blit(tile, (x, y))

        # Static object art and readable interaction markers.
        door_tile = atlas.tile("door")
        for door in data.objects_of("door"):
            self.surface.blit(door_tile, (door.x * TILE, door.y * TILE))
        for obj in data.objects:
            cx = obj.x * TILE + TILE // 2
            cy = obj.y * TILE + TILE // 2
            if obj.type == "npc":
                pygame.draw.circle(self.surface, (235, 198, 132), (cx, cy), 7)
                pygame.draw.circle(self.surface, (37, 31, 35), (cx, cy), 7, 2)
            elif obj.type == "sign":
                pygame.draw.rect(self.surface, (112, 79, 50), (cx - 5, cy - 7, 10, 13))
                pygame.draw.line(self.surface, (224, 190, 128), (cx, cy + 5), (cx, cy + 12), 2)
            elif obj.type == "item":
                pygame.draw.polygon(self.surface, (244, 195, 88), [(cx, cy - 7), (cx + 6, cy), (cx, cy + 7), (cx - 6, cy)])
            elif obj.type == "campfire":
                pygame.draw.ellipse(self.surface, (71, 44, 29), (cx - 12, cy + 5, 24, 6))
                pygame.draw.polygon(self.surface, (218, 107, 48), [(cx, cy - 11), (cx - 7, cy + 6), (cx + 6, cy + 6)])
            elif obj.type == "dream_anchor":
                pygame.draw.circle(self.surface, (76, 201, 211), (cx, cy), 10, 2)
                pygame.draw.circle(self.surface, (178, 246, 245), (cx, cy), 3)
            elif obj.type == "bed":
                pygame.draw.rect(self.surface, (129, 91, 78), (cx - 12, cy - 7, 24, 14))
                pygame.draw.rect(self.surface, (215, 202, 177), (cx - 10, cy - 6, 8, 6))

        log.debug(
            "map render '%s': %dx%d px", data.id, self.surface.get_width(), self.surface.get_height()
        )

    def _decorate_ground(self, name: str, px: int, py: int, tx: int, ty: int) -> None:
        """Add deterministic micro-texture so large maps feel less tile-flat."""
        seed = (tx * 73856093) ^ (ty * 19349663) ^ sum(ord(char) for char in name)
        rng = random.Random(seed)
        surface = self.surface

        if name in ("grass", "grass_tall"):
            base = (105, 151, 79) if name == "grass" else (77, 116, 67)
            shade = (43, 76, 53)
            for _ in range(4 if name == "grass" else 3):
                x, y = px + rng.randrange(3, 29), py + rng.randrange(5, 29)
                surface.set_at((x, y), base if rng.random() > 0.35 else shade)
            if name == "grass" and rng.random() > 0.45:
                x, y = px + rng.randrange(5, 27), py + rng.randrange(8, 28)
                pygame.draw.line(surface, (130, 170, 91), (x, y), (x + 1, y - 3), 1)
        elif name in ("dirt", "path", "sand"):
            light = (184, 151, 105) if name != "sand" else (221, 194, 139)
            dark = (91, 69, 53)
            for _ in range(4 if name == "path" else 3):
                x, y = px + rng.randrange(2, 30), py + rng.randrange(2, 30)
                surface.set_at((x, y), light if rng.random() > 0.4 else dark)
            if name == "path" and rng.random() > 0.5:
                x, y = px + rng.randrange(4, 24), py + rng.randrange(4, 24)
                pygame.draw.line(surface, (211, 183, 135), (x, y), (x + 2, y), 1)
        elif name == "water":
            x, y = px + rng.randrange(4, 25), py + rng.choice((7, 15, 23, 29))
            pygame.draw.line(surface, (103, 174, 190), (x, y), (min(px + 29, x + rng.randrange(2, 6)), y), 1)
            surface.set_at((x, y + 1), (37, 82, 105))
        elif name == "stone_floor":
            if rng.random() > 0.55:
                x, y = px + rng.randrange(4, 27), py + rng.randrange(4, 27)
                pygame.draw.line(surface, (53, 53, 74), (x, y), (x + 2, y + 1), 1)
        elif name == "wood_floor":
            y = py + rng.randrange(3, 29)
            x = px + rng.randrange(3, 20)
            pygame.draw.line(surface, (119, 87, 58), (x, y), (min(px + 28, x + 5), y), 1)
        elif name in ("wall_ext", "wall_int", "wall_side", "wall_bottom"):
            pygame.draw.line(surface, (111, 94, 88), (px + 2, py + 2), (px + 29, py + 2), 1)

    def _apply_dream_palette(self, palette: list[str], override: str) -> list[str]:
        """Map standard palette names to dream palette variants."""
        from ..core.palette import FAMILIES
        
        dream_families = {
            "dream_cold": {"dark": "dream_cold", "warm": "dream_warm", "green": "dream_green"},
            "dream_warm": {"dark": "dream_cold", "warm": "dream_warm", "green": "dream_green"},
            "dream_green": {"dark": "dream_cold", "warm": "dream_warm", "green": "dream_green"},
        }
        
        # Create a mapping from standard colors to dream colors
        color_map = {}
        for standard_family, dream_family in dream_families.get(override, {}).items():
            standard_colors = FAMILIES.get(standard_family, ())
            dream_colors = FAMILIES.get(dream_family, ())
            for i, std_color in enumerate(standard_colors):
                if i < len(dream_colors):
                    color_map[std_color] = dream_colors[i]
        
        # Apply mapping
        return [color_map.get(name, name) for name in palette]

    def redraw_tile(self, tx: int, ty: int) -> None:
        """Repaint one tile after an object mutates."""
        game_map = self.game_map
        if not game_map.in_bounds(tx, ty):
            return
        palette = self.palette_map
        index = ty * game_map.width + tx
        rect = pygame.Rect(tx * TILE, ty * TILE, TILE, TILE)
        self.surface.fill((0, 0, 0, 0), rect)

        ground = game_map.data.ground[index]
        if ground >= 0:
            self.surface.blit(self.atlas.tile(palette[ground]), rect.topleft)
            self._decorate_ground(palette[ground], rect.x, rect.y, tx, ty)

        decor = game_map.decor_value(tx, ty)
        if decor >= 0:
            self.surface.blit(self.atlas.tile(palette[decor]), rect.topleft)

        door = game_map.door_at(tx, ty)
        if door is not None:
            self.surface.blit(self.atlas.tile("door"), rect.topleft)
        log.debug("map render '%s': patched (%d,%d)", game_map.data.id, tx, ty)

    def draw(self, canvas: pygame.Surface, cam_x: int, cam_y: int) -> None:
        canvas.blit(self.surface, (-cam_x, -cam_y))

    def apply_dream_overlay(self, canvas: pygame.Surface, cam_x: int, cam_y: int, intensity: float = 1.0) -> None:
        """Draw a dreamy overlay on top of the rendered map.
        
        Args:
            canvas: Target surface
            cam_x, cam_y: Camera offset
            intensity: 0.0 to 1.0, controls overlay strength
        """
        if intensity <= 0.0:
            return
        
        # Create a subtle color shift overlay
        overlay = pygame.Surface((640, 360), pygame.SRCALPHA)
        # Dream tint - slight purple/blue shift
        r, g, b = 100, 80, 140
        alpha = int(30 * intensity)
        overlay.fill((r, g, b, alpha))
        canvas.blit(overlay, (0, 0), special_flags=pygame.BLEND_RGB_ADD)
