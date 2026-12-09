"""Pre-rendered map layers.

Ground, decor and static object tiles are flattened once when the map loads.
Every frame after that is a single blit into the 640x360 canvas.
"""

from __future__ import annotations

import pygame

from ..core import log
from ..core.assets import Atlas
from .grid import TILE
from .map_loader import GameMap


class MapRenderer:
    __slots__ = ("game_map", "atlas", "surface")

    def __init__(self, game_map: GameMap, atlas: Atlas) -> None:
        self.game_map = game_map
        self.atlas = atlas
        data = game_map.data

        self.surface = pygame.Surface(
            (game_map.width * TILE, game_map.height * TILE),
            pygame.SRCALPHA,
        )
        self.surface.fill((0, 0, 0, 0))

        palette = data.palette
        for index, value in enumerate(data.ground):
            if value < 0:
                continue
            tile = atlas.tile(palette[value])
            x = (index % game_map.width) * TILE
            y = (index // game_map.width) * TILE
            self.surface.blit(tile, (x, y))

        for index, value in enumerate(data.decor):
            if value < 0:
                continue
            tile = atlas.tile(palette[value])
            x = (index % game_map.width) * TILE
            y = (index // game_map.width) * TILE
            self.surface.blit(tile, (x, y))

        # Static object art. Doors are drawn over the wall tile beneath them.
        door_tile = atlas.tile("door")
        for door in data.objects_of("door"):
            self.surface.blit(door_tile, (door.x * TILE, door.y * TILE))

        log.debug(
            "map render '%s': %dx%d px", data.id, self.surface.get_width(), self.surface.get_height()
        )

    def redraw_tile(self, tx: int, ty: int) -> None:
        """Repaint one tile after an object mutates."""
        game_map = self.game_map
        if not game_map.in_bounds(tx, ty):
            return
        palette = game_map.data.palette
        index = ty * game_map.width + tx
        rect = pygame.Rect(tx * TILE, ty * TILE, TILE, TILE)
        self.surface.fill((0, 0, 0, 0), rect)

        ground = game_map.data.ground[index]
        if ground >= 0:
            self.surface.blit(self.atlas.tile(palette[ground]), rect.topleft)

        decor = game_map.decor_value(tx, ty)
        if decor >= 0:
            self.surface.blit(self.atlas.tile(palette[decor]), rect.topleft)

        door = game_map.door_at(tx, ty)
        if door is not None:
            self.surface.blit(self.atlas.tile("door"), rect.topleft)
        log.debug("map render '%s': patched (%d,%d)", game_map.data.id, tx, ty)

    def draw(self, canvas: pygame.Surface, cam_x: int, cam_y: int) -> None:
        canvas.blit(self.surface, (-cam_x, -cam_y))
