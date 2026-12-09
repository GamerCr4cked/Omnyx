"""Grid-locked player movement and the player's combat hands.

The tile is updated at the start of a step; the sprite catches up over 130 ms.
That single rule is why collision, doors and triggers can trust `tx, ty`.

Combat never locks movement: you can swing while walking, which keeps fights
readable at grid speed.
"""

from __future__ import annotations

import pygame

from ...core.assets import SpriteSheet
from ...core.palette import rgb
from ..combat.health import Dream, Health, Tether
from ..grid import DIRECTIONS, facing_from_delta
from ..map_loader import GameMap
from .actor import (
    BUMP_TIME,
    DIRECTION_ROWS,
    STEP_TIME,
    GridActor,
)

REPEAT_DELAY = 0.22

PLAYER_MAX_HP = 20
PLAYER_MAX_MANA = 10
PLAYER_MAX_DREAM = 3
PLAYER_MAX_TETHER = 100
ATTACK_ANIM = 0.18
CAST_ANIM = 0.22


class Player(GridActor):
    __slots__ = (
        "cooldown", "last_axis", "health", "mana", "max_mana",
        "dream", "tether", "attack_timer", "attack_dir", "cast_timer", "cast_dir",
    )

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
        self.health = Health(PLAYER_MAX_HP)
        self.max_mana = PLAYER_MAX_MANA
        self.mana = self.max_mana
        self.dream = Dream(PLAYER_MAX_DREAM)
        self.tether = Tether(PLAYER_MAX_TETHER)
        self.attack_timer = 0.0
        self.attack_dir = facing
        self.cast_timer = 0.0
        self.cast_dir = facing

    def place_at(self, tx: int, ty: int, facing: str) -> None:
        super().place_at(tx, ty, facing)
        self.cooldown = 0.0
        self.last_axis = (0, 0)
        self.attack_timer = 0.0
        self.cast_timer = 0.0

    # -- dream / tether ---------------------------------------------------------
    def sleep(self) -> None:
        """Called when the player sleeps at a bed, shrine, or campfire.
        Refills Dream, does not affect Tether or mana."""
        self.dream.refill()
        self.health.reset(full=True)

    def rest(self) -> None:
        """Called at camp with the party. Recovers Tether and mana."""
        self.tether.recover(15)
        self.mana = self.max_mana

    def spend_tether(self, amount: int) -> list[str]:
        """Spend Tether for a Dreamreach action. Returns crossed hook names."""
        old = self.tether.current
        self.tether.spend(amount)
        return self.tether.threshold_crossed(old, self.tether.current)

    def dream_can_act(self) -> bool:
        return self.dream.can_act()

    def dream_spend(self, amount: int = 1) -> bool:
        return self.dream.spend(amount)

    def dream_begin(self, dream_map_id: str) -> None:
        self.dream.begin_dream(dream_map_id)

    def dream_queue(self, anchor_id: str, action: str, cost: int = 1, permanent: bool = True, data: dict | None = None) -> bool:
        from ..combat.health import DreamAction
        return self.dream.queue_action(DreamAction(anchor_id, action, cost, permanent, data))

    def dream_wake(self) -> list:
        return self.dream.wake()

    # -- combat ---------------------------------------------------------------
    def start_attack(self) -> None:
        self.attack_timer = ATTACK_ANIM
        self.attack_dir = self.facing

    def start_cast(self) -> None:
        self.cast_timer = CAST_ANIM
        self.cast_dir = self.facing

    def spend_mana(self, amount: int) -> bool:
        if amount > self.mana:
            return False
        self.mana -= amount
        return True

    # -- frame ----------------------------------------------------------------
    def update(self, dt: float, axis: tuple[int, int], game_map: GameMap) -> None:
        self.health.tick(dt)
        if self.attack_timer > 0.0:
            self.attack_timer = max(0.0, self.attack_timer - dt)
        if self.cast_timer > 0.0:
            self.cast_timer = max(0.0, self.cast_timer - dt)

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

    # -- rendering ------------------------------------------------------------
    def draw(self, canvas: pygame.Surface, cam_x: int, cam_y: int) -> None:
        if self.sheet is None:
            return
        column = 0 if self.anim_grace <= 0.0 else 1 + self.walk_parity
        row = DIRECTION_ROWS[self.facing]
        frame = self.sheet.frame(column, row)

        x = self.pixel_x - cam_x
        y = self.pixel_y - cam_y
        if self.attack_timer > 0.0:
            progress = 1.0 - self.attack_timer / ATTACK_ANIM
            dx, dy = DIRECTIONS[self.attack_dir]
            push = int(3 * (1.0 - abs(progress * 2.0 - 1.0)))
            x += dx * push
            y += dy * push

        if self.health.flash > 0.0 and int(self.health.flash * 40) % 2 == 0:
            frame = frame.copy()
            frame.fill((110, 100, 120, 0), special_flags=pygame.BLEND_RGB_ADD)
        canvas.blit(frame, (x, y))

        if self.attack_timer > 0.0:
            self._draw_swing(canvas, x, y)
        elif self.cast_timer > 0.0:
            self._draw_cast(canvas, x, y)

    def _draw_swing(self, canvas: pygame.Surface, x: int, y: int) -> None:
        cx, cy = x + 16, y + 16
        reach = 10 + int(5 * (1.0 - self.attack_timer / ATTACK_ANIM))
        colour = rgb("honey")
        if self.attack_dir == "right":
            points = [(cx + reach, cy - 7), (cx + reach + 5, cy), (cx + reach, cy + 7)]
        elif self.attack_dir == "left":
            points = [(cx - reach, cy - 7), (cx - reach - 5, cy), (cx - reach, cy + 7)]
        elif self.attack_dir == "up":
            points = [(cx - 7, cy - reach), (cx, cy - reach - 5), (cx + 7, cy - reach)]
        else:
            points = [(cx - 7, cy + reach), (cx, cy + reach + 5), (cx + 7, cy + reach)]
        pygame.draw.lines(canvas, colour, False, points, 2)
        pygame.draw.circle(canvas, rgb("flame"), points[1], 2)

    def _draw_cast(self, canvas: pygame.Surface, x: int, y: int) -> None:
        cx, cy = x + 16, y + 16
        dx, dy = DIRECTIONS[self.cast_dir]
        px, py = cx + dx * 17, cy + dy * 17
        pygame.draw.circle(canvas, rgb("ember"), (px, py), 3)
        pygame.draw.circle(canvas, rgb("honey"), (px, py), 1)
