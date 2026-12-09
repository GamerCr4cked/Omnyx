"""Enemies: a small, readable state machine on the same grid as everyone else.

    idle -> alert -> chase -> attack -> recover

An enemy only moves when its timer is ready, so a pack reads as individuals,
not a blob. All numbers come from the world's enemy definitions.
"""

from __future__ import annotations

import pygame

from ...core.assets import SpriteSheet
from ...core.palette import rgb
from ...sdk.schema import EnemyDef
from ..combat.health import Health
from ..grid import TILE
from ..map_loader import GameMap
from ..pathfind import path_to_tile
from .actor import DIRECTION_ROWS, GridActor

ALERT_TIME = 0.32
BAR_WIDTH = 20
BAR_HEIGHT = 3


class Enemy(GridActor):
    __slots__ = (
        "definition", "health", "state", "timer", "move_timer",
        "home_x", "home_y",
    )

    def __init__(
        self,
        definition: EnemyDef,
        sheet: SpriteSheet,
        tx: int,
        ty: int,
        facing: str = "down",
    ) -> None:
        super().__init__(tx, ty, facing, sheet)
        self.definition = definition
        self.health = Health(definition.health)
        self.state = "idle"
        self.timer = 0.0
        self.move_timer = 0.0
        self.home_x = tx
        self.home_y = ty

    # -- queries --------------------------------------------------------------
    @property
    def dead(self) -> bool:
        return self.health.hp <= 0

    def distance_to(self, tx: int, ty: int) -> int:
        return abs(self.tx - tx) + abs(self.ty - ty)

    def _nearest(self, targets):
        best = None
        best_distance = 999
        for target in targets:
            if not target.health.alive:
                continue
            distance = self.distance_to(target.tx, target.ty)
            if distance < best_distance:
                best = target
                best_distance = distance
        return best, best_distance

    # -- frame ----------------------------------------------------------------
    def update(self, dt: float, game_map: GameMap, targets, occupied, on_hit) -> None:
        self.health.tick(dt)
        self.advance(dt)
        if self.stepping:
            return

        if self.state == "attack":
            self.timer = max(0.0, self.timer - dt)
            if self.timer > 0.0:
                return
            target, distance = self._nearest(targets)
            if target is not None and distance <= self.definition.attack_range:
                on_hit(self, target)
            self.state = "recover"
            self.timer = self.definition.recover
            return

        if self.state == "recover":
            self.timer = max(0.0, self.timer - dt)
            if self.timer == 0.0:
                self.state = "chase"
            return

        target, distance = self._nearest(targets)
        if target is None or distance > self.definition.aggro * 2:
            self._return_home(game_map, dt)
            return

        home_distance = abs(self.tx - self.home_x) + abs(self.ty - self.home_y)
        if home_distance > self.definition.leash:
            self._return_home(game_map, dt)
            return

        if distance <= self.definition.attack_range:
            self.face_towards(target.tx, target.ty)
            self.state = "attack"
            self.timer = self.definition.windup
            return

        if self.state == "alert":
            self.face_towards(target.tx, target.ty)
            self.timer = max(0.0, self.timer - dt)
            if self.timer == 0.0:
                self.state = "chase"
            return

        if self.state == "idle":
            if distance > self.definition.aggro:
                return
            self.state = "alert"
            self.timer = ALERT_TIME
            self.face_towards(target.tx, target.ty)
            return

        self._chase(game_map, target, occupied, dt)

    # -- movement -------------------------------------------------------------
    def _chase(
        self,
        game_map: GameMap,
        target,
        occupied: set[tuple[int, int]],
        dt: float,
    ) -> None:
        self.move_timer = max(0.0, self.move_timer - dt)
        if self.move_timer > 0.0:
            return

        path = path_to_tile(
            game_map,
            (self.tx, self.ty),
            (target.tx, target.ty),
            max_depth=self.definition.leash + 2,
        )
        if not path:
            self.move_timer = 0.2
            return

        nx, ny = path[0]
        if (nx, ny) == (target.tx, target.ty) or (nx, ny) in occupied:
            self.move_timer = 0.12
            return
        if game_map.blocked(nx, ny):
            self.move_timer = 0.2
            return

        self.start_step(nx - self.tx, ny - self.ty)
        self.state = "chase"
        self.move_timer = self.definition.speed

    def _return_home(self, game_map: GameMap, dt: float) -> None:
        if (self.tx, self.ty) == (self.home_x, self.home_y):
            self.state = "idle"
            self.timer = 0.0
            return

        self.state = "return"
        self.move_timer = max(0.0, self.move_timer - dt)
        if self.move_timer > 0.0:
            return
        path = path_to_tile(
            game_map,
            (self.tx, self.ty),
            (self.home_x, self.home_y),
            max_depth=self.definition.leash + 4,
        )
        if not path:
            self.state = "idle"
            return
        nx, ny = path[0]
        self.start_step(nx - self.tx, ny - self.ty)
        self.move_timer = self.definition.speed

    # -- rendering ------------------------------------------------------------
    def draw(self, canvas: pygame.Surface, cam_x: int, cam_y: int) -> None:
        if self.sheet is None:
            return
        column = 0 if self.anim_grace <= 0.0 else 1 + self.walk_parity
        row = DIRECTION_ROWS[self.facing]
        frame = self.sheet.frame(column, row)
        x = self.pixel_x - cam_x
        y = self.pixel_y - cam_y

        if self.health.flash > 0.0 and int(self.health.flash * 40) % 2 == 0:
            frame = frame.copy()
            frame.fill((130, 60, 50, 0), special_flags=pygame.BLEND_RGB_ADD)
        canvas.blit(frame, (x, y))

        if self.state == "attack":
            progress = 1.0 - min(1.0, self.timer / max(0.001, self.definition.windup))
            radius = 9 + int(5 * progress)
            pygame.draw.circle(
                canvas, rgb("ember"), (x + TILE // 2, y + TILE // 2), radius, 1
            )

        if 0 < self.health.hp < self.health.maximum:
            self._draw_health(canvas, x, y)

    def _draw_health(self, canvas: pygame.Surface, x: int, y: int) -> None:
        bx = x + (32 - BAR_WIDTH) // 2
        by = y - 5
        pygame.draw.rect(canvas, rgb("ink"), (bx - 1, by - 1, BAR_WIDTH + 2, BAR_HEIGHT + 2))
        pygame.draw.rect(canvas, rgb("blood"), (bx, by, BAR_WIDTH, BAR_HEIGHT))
        fill = max(1, BAR_WIDTH * self.health.hp // self.health.maximum)
        pygame.draw.rect(canvas, rgb("rose"), (bx, by, fill, BAR_HEIGHT))
