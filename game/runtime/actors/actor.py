"""Shared grid movement for every walking actor.

The tile updates at the start of a step; the sprite catches up over 130 ms.
Player and companions share that rule so collision, doors and instincts can
always trust integer tile coordinates.
"""

from __future__ import annotations

import math

import pygame

from ...core.assets import SpriteSheet
from ..grid import TILE, facing_from_delta
from ..map_loader import GameMap

STEP_TIME = 0.13
BUMP_TIME = 0.09
BUMP_DISTANCE = 3

# Rows in every generated sheet. Columns: idle, step A, step B.
DIRECTION_ROWS = {"down": 0, "left": 1, "right": 2, "up": 3}


class GridActor:
    __slots__ = (
        "tx", "ty", "facing",
        "offset_x", "offset_y",
        "stepping", "step_elapsed", "step_dx", "step_dy",
        "bump_timer", "bump_dx", "bump_dy",
        "walk_parity", "anim_grace",
        "arrived", "sheet",
    )

    def __init__(
        self,
        tx: int,
        ty: int,
        facing: str,
        sheet: SpriteSheet | None,
    ) -> None:
        self.sheet = sheet
        self.tx = tx
        self.ty = ty
        self.facing = facing if facing in DIRECTION_ROWS else "down"
        self.offset_x = 0.0
        self.offset_y = 0.0
        self.stepping = False
        self.step_elapsed = 0.0
        self.step_dx = 0
        self.step_dy = 0
        self.bump_timer = 0.0
        self.bump_dx = 0
        self.bump_dy = 0
        self.walk_parity = 0
        self.anim_grace = 0.0
        self.arrived = False

    # -- placing --------------------------------------------------------------
    def place_at(self, tx: int, ty: int, facing: str) -> None:
        self.tx = tx
        self.ty = ty
        self.facing = facing if facing in DIRECTION_ROWS else "down"
        self.offset_x = 0.0
        self.offset_y = 0.0
        self.stepping = False
        self.step_elapsed = 0.0
        self.bump_timer = 0.0
        self.anim_grace = 0.0
        self.arrived = False

    # -- stepping -------------------------------------------------------------
    def start_step(self, dx: int, dy: int) -> None:
        """Commit the tile move immediately; the sprite animates afterwards."""
        self.tx += dx
        self.ty += dy
        self.facing = facing_from_delta(dx, dy, self.facing)
        self.step_dx = dx
        self.step_dy = dy
        self.step_elapsed = 0.0
        self.stepping = True
        self.offset_x = -dx * TILE
        self.offset_y = -dy * TILE
        self.walk_parity ^= 1
        self.anim_grace = STEP_TIME + 0.09
        self.arrived = False

    def bump(self, dx: int, dy: int) -> None:
        self.facing = facing_from_delta(dx, dy, self.facing)
        self.bump_timer = BUMP_TIME
        self.bump_dx = dx
        self.bump_dy = dy

    def advance(self, dt: float) -> bool:
        """Tick visuals. Returns True on the frame a step completes."""
        if self.anim_grace > 0.0:
            self.anim_grace = max(0.0, self.anim_grace - dt)

        if self.bump_timer > 0.0:
            self.bump_timer = max(0.0, self.bump_timer - dt)
            if self.bump_timer == 0.0:
                self.offset_x = 0.0
                self.offset_y = 0.0
            else:
                progress = 1.0 - self.bump_timer / BUMP_TIME
                push = math.sin(math.pi * progress) * BUMP_DISTANCE
                self.offset_x = self.bump_dx * push
                self.offset_y = self.bump_dy * push
            return False

        if not self.stepping:
            return False

        self.step_elapsed += dt
        if self.step_elapsed >= STEP_TIME:
            self.stepping = False
            self.offset_x = 0.0
            self.offset_y = 0.0
            self.arrived = True
            return True

        remaining = 1.0 - self.step_elapsed / STEP_TIME
        self.offset_x = -self.step_dx * TILE * remaining
        self.offset_y = -self.step_dy * TILE * remaining
        return False

    def consume_arrival(self) -> bool:
        if self.arrived:
            self.arrived = False
            return True
        return False

    def face_towards(self, tx: int, ty: int) -> None:
        dx = tx - self.tx
        dy = ty - self.ty
        if dx:
            self.facing = "right" if dx > 0 else "left"
        elif dy:
            self.facing = "down" if dy > 0 else "up"

    # -- rendering ------------------------------------------------------------
    @property
    def pixel_x(self) -> int:
        return self.tx * TILE + int(round(self.offset_x))

    @property
    def pixel_y(self) -> int:
        return self.ty * TILE + int(round(self.offset_y))

    @property
    def centre_x(self) -> float:
        return self.tx * TILE + TILE / 2 + self.offset_x

    @property
    def centre_y(self) -> float:
        return self.ty * TILE + TILE / 2 + self.offset_y

    @property
    def sort_y(self) -> int:
        return self.ty * TILE + TILE + int(round(self.offset_y))

    def draw(self, canvas: pygame.Surface, cam_x: int, cam_y: int) -> None:
        if self.sheet is None:
            return
        column = 0 if self.anim_grace <= 0.0 else 1 + self.walk_parity
        row = DIRECTION_ROWS[self.facing]
        canvas.blit(self.sheet.frame(column, row), (self.pixel_x - cam_x, self.pixel_y - cam_y))


def can_step(game_map: GameMap, tx: int, ty: int, dx: int, dy: int) -> bool:
    return not game_map.blocked(tx + dx, ty + dy)
