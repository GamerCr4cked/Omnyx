"""Grid-locked player movement.

The tile is updated at the start of a step; the sprite catches up over 130 ms.
That single rule is why collision, doors and triggers can trust `tx, ty`.
"""

from __future__ import annotations

import math

import pygame

from ...core.assets import SpriteSheet
from ..grid import OPPOSITE, TILE, facing_from_delta  # noqa: F401  (OPPOSITE kept for callers)
from ..map_loader import GameMap

STEP_TIME = 0.13
REPEAT_DELAY = 0.22
BUMP_TIME = 0.09
BUMP_DISTANCE = 3

# Rows in the generated sheet. Columns: idle, step A, step B.
DIRECTION_ROWS = {"down": 0, "left": 1, "right": 2, "up": 3}


class Player:
    __slots__ = (
        "tx", "ty", "facing",
        "offset_x", "offset_y",
        "stepping", "step_elapsed", "step_dx", "step_dy",
        "cooldown", "last_axis",
        "bump_timer", "bump_dx", "bump_dy",
        "walk_parity", "anim_grace",
        "arrived", "sheet",
    )

    def __init__(
        self,
        tx: int,
        ty: int,
        facing: str,
        sheet: SpriteSheet,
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
        self.cooldown = 0.0
        self.last_axis = (0, 0)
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
        self.cooldown = 0.0
        self.last_axis = (0, 0)
        self.bump_timer = 0.0
        self.anim_grace = 0.0
        self.arrived = False

    # -- update ---------------------------------------------------------------
    def update(self, dt: float, axis: tuple[int, int], game_map: GameMap) -> None:
        if self.cooldown > 0.0:
            self.cooldown = max(0.0, self.cooldown - dt)
        if self.anim_grace > 0.0:
            self.anim_grace = max(0.0, self.anim_grace - dt)

        if axis == (0, 0):
            self.last_axis = (0, 0)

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

        if self.stepping:
            self.step_elapsed += dt
            if self.step_elapsed >= STEP_TIME:
                self.stepping = False
                self.offset_x = 0.0
                self.offset_y = 0.0
                self.arrived = True
            else:
                remaining = 1.0 - self.step_elapsed / STEP_TIME
                self.offset_x = -self.step_dx * TILE * remaining
                self.offset_y = -self.step_dy * TILE * remaining
            return

        if axis == (0, 0):
            self.offset_x = 0.0
            self.offset_y = 0.0
            return

        dx, dy = axis
        direction = facing_from_delta(dx, dy, self.facing)
        first = (dx, dy) != self.last_axis
        if not first and self.cooldown > 0.0:
            return

        self.facing = direction
        target_x = self.tx + dx
        target_y = self.ty + dy

        if game_map.blocked(target_x, target_y):
            # Turn, nudge, do not move. The world feels solid this way.
            self.last_axis = (dx, dy)
            self.cooldown = BUMP_TIME + 0.05
            self.bump_timer = BUMP_TIME
            self.bump_dx = dx
            self.bump_dy = dy
            return

        self.last_axis = (dx, dy)
        self.tx = target_x
        self.ty = target_y
        self.step_dx = dx
        self.step_dy = dy
        self.step_elapsed = 0.0
        self.stepping = True
        self.offset_x = -dx * TILE
        self.offset_y = -dy * TILE
        self.walk_parity ^= 1
        self.anim_grace = STEP_TIME + 0.09
        self.cooldown = REPEAT_DELAY if first else STEP_TIME

    def consume_arrival(self) -> bool:
        if self.arrived:
            self.arrived = False
            return True
        return False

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
        column = 0 if self.anim_grace <= 0.0 else 1 + self.walk_parity
        row = DIRECTION_ROWS[self.facing]
        frame = self.sheet.frame(column, row)
        canvas.blit(frame, (self.pixel_x - cam_x, self.pixel_y - cam_y))
