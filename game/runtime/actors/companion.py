"""Companions: independent people who may be asked to travel with the player.

They are not a chain of followers. Left alone they keep their own spot and
wander a little; when asked, they join and navigate the map themselves, using
breadth-first search rather than walking in the player's footprints.

Mood meters (trust, warmth, tension) affect willingness to join, use instincts,
and how they react. Worlds modify moods through dialogue/quests; the runtime
just stores and exposes them.
"""

from __future__ import annotations

import math
import random

import pygame

from ...core.assets import IconSet, SpriteSheet
from ...core.palette import rgb
from ...sdk.characters import DEFAULT_MOODS, MOOD_MAX, MOOD_MIN
from ...sdk.schema import CharacterDef, MapObject
from ..combat.health import Health
from ..grid import DIRECTIONS, TILE
from ..instincts import find_target, object_distance
from ..map_loader import GameMap
from ..pathfind import path_to_object, path_to_tile
from .actor import DIRECTION_ROWS, GridActor

WARP_DISTANCE = 8
ACTION_TIME = 0.55
HOP_HEIGHT = 4
INSTINCT_RETRY = 1.2
WANDER_RADIUS = 2
WANDER_PAUSE = (2.2, 5.0)
STRIKE_TIME = 0.16

# Mood thresholds that affect behaviour
MOOD_JOIN_TRUST = 3       # minimum trust to accept joining
MOOD_INSTINCT_TRUST = 2   # minimum trust to act on instincts
MOOD_INSTINCT_TENSION = 7 # max tension before refusing instincts


class Companion(GridActor):
    __slots__ = (
        "definition", "icons", "joined",
        "home_x", "home_y", "wander_timer", "_rng",
        "state", "path", "path_target",
        "instinct_target", "action_timer", "hop", "retry_timer",
        "moods", "talk_timer", "health", "strike_timer", "strike_dir",
    )

    def __init__(
        self,
        definition: CharacterDef,
        sheet: SpriteSheet,
        icons: IconSet,
        tx: int,
        ty: int,
        facing: str = "down",
    ) -> None:
        super().__init__(tx, ty, facing, sheet)
        self.definition = definition
        self.icons = icons
        self.joined = False
        self.home_x = tx
        self.home_y = ty
        self._rng = random.Random(f"{definition.id}:{tx},{ty}")
        self.wander_timer = self._rng.uniform(*WANDER_PAUSE)
        self.state = "idle"
        self.path: list[tuple[int, int]] = []
        self.path_target: tuple[int, int] | None = None
        self.instinct_target: MapObject | None = None
        self.action_timer = 0.0
        self.hop = 0
        self.retry_timer = 0.0
        self.talk_timer = 0.0
        self.health = Health(definition.health)
        self.strike_timer = 0.0
        self.strike_dir = facing
        # Current mood values, initialised from definition defaults
        self.moods: dict[str, int] = {
            name: definition.moods.get(name, (5, MOOD_MIN, MOOD_MAX))[0]
            for name in DEFAULT_MOODS
        }

    # -- mood -----------------------------------------------------------------
    def mood(self, name: str) -> int:
        return self.moods.get(name, 5)

    def mood_range(self, name: str) -> tuple[int, int]:
        default, minimum, maximum = self.definition.moods.get(name, (5, MOOD_MIN, MOOD_MAX))
        return minimum, maximum

    def set_mood(self, name: str, value: int) -> None:
        if name not in self.moods:
            return
        minimum, maximum = self.mood_range(name)
        self.moods[name] = max(minimum, min(maximum, value))

    def adjust_mood(self, name: str, delta: int) -> int:
        if name not in self.moods:
            return self.moods.get(name, 5)
        minimum, maximum = self.mood_range(name)
        self.moods[name] = max(minimum, min(maximum, self.moods[name] + delta))
        return self.moods[name]

    def mood_summary(self) -> str:
        return ", ".join(f"{k}={v}" for k, v in self.moods.items())

    def can_join(self) -> bool:
        return self.mood("trust") >= MOOD_JOIN_TRUST

    def will_use_instinct(self) -> bool:
        return (
            self.mood("trust") >= MOOD_INSTINCT_TRUST
            and self.mood("tension") <= MOOD_INSTINCT_TENSION
        )

    # -- commands -------------------------------------------------------------
    def set_joined(self, joined: bool) -> None:
        self.joined = joined
        self.stop_instinct()
        self.path.clear()
        self.path_target = None
        self.state = "idle"
        self.wander_timer = self._rng.uniform(*WANDER_PAUSE)

    def stop_instinct(self) -> None:
        self.state = "follow" if self.joined else "idle"
        self.path.clear()
        self.path_target = None
        self.instinct_target = None
        self.action_timer = 0.0
        self.hop = 0

    def warp_to(self, tx: int, ty: int, facing: str = "down") -> None:
        self.place_at(tx, ty, facing)
        self.path.clear()
        self.path_target = None
        self.instinct_target = None
        self.action_timer = 0.0
        self.hop = 0
        self.state = "follow" if self.joined else "idle"

    # -- combat ---------------------------------------------------------------
    def start_strike(self, direction: str) -> None:
        self.facing = direction
        self.strike_timer = STRIKE_TIME
        self.strike_dir = direction

    # -- update ---------------------------------------------------------------
    def update(
        self,
        dt: float,
        game_map: GameMap,
        player,
        hold: bool,
        instincts_on: bool,
        wander: bool,
        claimed: set[str],
        warp,
        resolve,
    ) -> None:
        if self.retry_timer > 0.0:
            self.retry_timer = max(0.0, self.retry_timer - dt)
        if self.talk_timer > 0.0:
            self.talk_timer = max(0.0, self.talk_timer - dt)
        if self.strike_timer > 0.0:
            self.strike_timer = max(0.0, self.strike_timer - dt)

        self.health.tick(dt)
        if self.health.downed:
            self.state = "downed"
            self.path.clear()
            self.path_target = None
            self.instinct_target = None
            self.hop = 0
            return

        self.advance(dt)
        if self.stepping:
            return

        if self.state == "acting":
            self._act(dt, game_map, resolve)
            return

        if self.state == "instinct":
            self._continue_instinct(game_map, resolve)
            return

        if not self.joined:
            self._idle(dt, game_map, wander)
            return

        if hold:
            self.path.clear()
            self.path_target = None
            self.state = "follow"
            return

        if instincts_on and self.retry_timer <= 0.0 and self.will_use_instinct():
            target = find_target(
                game_map, self.definition, self.tx, self.ty, claimed
            )
            if target is not None:
                path = path_to_object(
                    game_map,
                    (self.tx, self.ty),
                    target,
                    max_depth=self.definition.instinct_range + 6,
                )
                if path is not None:
                    claimed.add(target.id)
                    self.instinct_target = target
                    self.path = path
                    self.path_target = None
                    self.state = "instinct"
                    if not path:
                        self._begin_action(target)
                    return
                self.retry_timer = INSTINCT_RETRY

        self._follow(game_map, player, warp)

    # -- idle and wander ------------------------------------------------------
    def _idle(self, dt: float, game_map: GameMap, wander: bool) -> None:
        if self._step_path(game_map):
            return

        if not wander:
            self.state = "idle"
            return

        self.wander_timer = max(0.0, self.wander_timer - dt)
        if self.wander_timer > 0.0:
            self.state = "idle"
            return

        self.wander_timer = self._rng.uniform(*WANDER_PAUSE)
        candidates = []
        for dy in range(-WANDER_RADIUS, WANDER_RADIUS + 1):
            for dx in range(-WANDER_RADIUS, WANDER_RADIUS + 1):
                if dx == 0 and dy == 0:
                    continue
                tx, ty = self.home_x + dx, self.home_y + dy
                if abs(dx) + abs(dy) > WANDER_RADIUS:
                    continue
                if not game_map.blocked(tx, ty):
                    candidates.append((tx, ty))
        if not candidates:
            return
        destination = candidates[self._rng.randrange(len(candidates))]
        path = path_to_tile(
            game_map, (self.tx, self.ty), destination, max_depth=WANDER_RADIUS + 2
        )
        if path:
            self.path = path
            self.path_target = destination
            self.state = "wander"
            self._step_path(game_map)

    # -- instinct -------------------------------------------------------------
    def _continue_instinct(self, game_map: GameMap, resolve) -> None:
        target = self.instinct_target
        if target is None or target.id in game_map.resolved:
            self.stop_instinct()
            return

        if self._step_path(game_map):
            return

        if object_distance(self.tx, self.ty, target) <= 1:
            self._begin_action(target)
            return

        path = path_to_object(
            game_map,
            (self.tx, self.ty),
            target,
            max_depth=self.definition.instinct_range + 6,
        )
        if path is None:
            self.stop_instinct()
            self.retry_timer = INSTINCT_RETRY
            return
        self.path = path
        if not path:
            self._begin_action(target)

    def _begin_action(self, target: MapObject) -> None:
        self.face_towards(target.x, target.y)
        self.path.clear()
        self.path_target = None
        self.state = "acting"
        self.action_timer = ACTION_TIME
        self.hop = 0

    def _act(self, dt: float, game_map: GameMap, resolve) -> None:
        target = self.instinct_target
        if target is None or target.id in game_map.resolved:
            self.stop_instinct()
            return

        self.action_timer = max(0.0, self.action_timer - dt)
        progress = 1.0 - self.action_timer / ACTION_TIME
        self.hop = int(math.sin(math.pi * min(1.0, progress)) * HOP_HEIGHT)

        if self.action_timer > 0.0:
            return

        self.hop = 0
        resolve(self, target)
        self.stop_instinct()

    # -- follow ---------------------------------------------------------------
    def _follow(self, game_map: GameMap, player, warp) -> None:
        gap = abs(player.tx - self.tx) + abs(player.ty - self.ty)
        if gap <= self.definition.follow_distance:
            self.path.clear()
            self.path_target = None
            self.state = "follow"
            return

        if gap > WARP_DISTANCE:
            warp(self)
            return

        if self._step_path(game_map):
            return

        target = (player.tx, player.ty)
        if self.path_target != target or not self.path:
            path = path_to_tile(
                game_map, (self.tx, self.ty), target, max_depth=12
            )
            if path is None:
                warp(self)
                return
            self.path = path
            self.path_target = target
            self._step_path(game_map)

    def _step_path(self, game_map: GameMap) -> bool:
        if not self.path:
            return False
        nx, ny = self.path[0]
        dx, dy = nx - self.tx, ny - self.ty
        if abs(dx) + abs(dy) != 1 or game_map.blocked(nx, ny):
            self.path.clear()
            self.path_target = None
            return False
        self.path.pop(0)
        self.start_step(dx, dy)
        return True

    # -- rendering ------------------------------------------------------------
    def draw(self, canvas: pygame.Surface, cam_x: int, cam_y: int) -> None:
        if self.sheet is None:
            return
        column = 0 if self.anim_grace <= 0.0 else 1 + self.walk_parity
        row = DIRECTION_ROWS[self.facing]
        frame = self.sheet.frame(column, row)
        x = self.pixel_x - cam_x
        y = self.pixel_y - cam_y - self.hop

        if self.strike_timer > 0.0:
            dx, dy = DIRECTIONS[self.strike_dir]
            push = int(2 * self.strike_timer / STRIKE_TIME)
            x += dx * push
            y += dy * push

        if self.health.downed:
            frame = frame.copy()
            frame.set_alpha(120)
            y += 8
        canvas.blit(frame, (x, y))

        if self.health.downed:
            cx, cy = x + TILE // 2, y - 4
            pygame.draw.line(canvas, rgb("rose"), (cx - 3, cy - 3), (cx + 3, cy + 3), 2)
            pygame.draw.line(canvas, rgb("rose"), (cx + 3, cy - 3), (cx - 3, cy + 3), 2)
            return

        if self.joined and self.state in ("instinct", "acting"):
            icon = self.icons.get(self.definition.instinct)
            bob = 2 if (self.action_timer * 8) % 2 < 1 else 1
            canvas.blit(
                icon,
                (
                    x + (TILE - icon.get_width()) // 2,
                    y - icon.get_height() - 2 - bob,
                ),
            )
