"""Grid-locked player movement.

The tile is updated at the start of a step; the sprite catches up over 130 ms.
That single rule is why collision, doors and triggers can trust `tx, ty`.
"""

from __future__ import annotations

from ...core.assets import SpriteSheet
from ..grid import facing_from_delta
from ..map_loader import GameMap
from .actor import (
    BUMP_TIME,
    DIRECTION_ROWS,
    STEP_TIME,
    GridActor,
)

REPEAT_DELAY = 0.22


class Player(GridActor):
    __slots__ = ("cooldown", "last_axis")

    def __init__(
        self,
        tx: int,
        ty: int,
        facing: str,
        sheet: SpriteSheet | None,
    ) -> None:
        super().__init__(tx, ty, facing, sheet)
        self.cooldown = 0.0
        self.last_axis = (0, 0)

    def place_at(self, tx: int, ty: int, facing: str) -> None:
        super().place_at(tx, ty, facing)
        self.cooldown = 0.0
        self.last_axis = (0, 0)

    def update(self, dt: float, axis: tuple[int, int], game_map: GameMap) -> None:
        if self.cooldown > 0.0:
            self.cooldown = max(0.0, self.cooldown - dt)
        if axis == (0, 0):
            self.last_axis = (0, 0)

        arrived = self.advance(dt)
        if arrived or self.stepping:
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
            self.bump(dx, dy)
            return

        self.last_axis = (dx, dy)
        self.start_step(dx, dy)
        self.cooldown = REPEAT_DELAY if first else STEP_TIME
