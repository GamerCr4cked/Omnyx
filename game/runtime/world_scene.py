"""The grid2d world scene: one map, one player, doors between maps.

This is the only place that knows how a `grid2d` world is played. It learns map
ids from the world it was handed; it never mentions one.
"""

from __future__ import annotations

import pygame

from ..core import log
from ..core.assets import AssetError, SpriteSheet, default_atlas
from ..core.camera import Camera
from ..core.palette import rgb
from ..core.scene import Scene
from ..sdk.loader import World
from ..sdk.schema import MapObject
from .actors.player import DIRECTION_ROWS, Player
from .grid import OPPOSITE, TILE
from .map_loader import GameMap
from .map_render import MapRenderer
from .transitions import Fade

RETURN_STACK_LIMIT = 32
LOCATION_TIME = 3.0
LOCATION_FADE = 0.7
HINT_TIME = 4.5


class WorldScene(Scene):
    __slots__ = (
        "world", "atlas", "sheet", "camera", "fade",
        "game_map", "renderer", "player", "return_stack",
        "location_timer", "hint_timer", "pending_door", "map_id",
        "_renderers", "_start_map", "_start_x", "_start_y", "_start_facing",
    )

    def __init__(
        self,
        app,
        world: World,
        start_map: str | None = None,
        start_x: int | None = None,
        start_y: int | None = None,
        start_facing: str | None = None,
    ) -> None:
        super().__init__(app)
        self.world = world
        self.atlas = default_atlas()

        sprite_path = world.resolve_asset(world.manifest.player_sprite)
        self.sheet = SpriteSheet(sprite_path, TILE, TILE)
        if self.sheet.columns < 3 or self.sheet.rows < 4:
            raise AssetError(
                f"player sheet needs 3 columns and 4 rows: {sprite_path.name}"
            )

        self.camera = Camera(640, 360)
        self.fade = Fade()
        self.game_map: GameMap | None = None
        self.renderer: MapRenderer | None = None
        self.player: Player | None = None
        self.return_stack: list[tuple[str, int, int, str]] = []
        self.location_timer = 0.0
        self.hint_timer = HINT_TIME
        self.pending_door: MapObject | None = None
        self.map_id = ""
        self._renderers: dict[str, MapRenderer] = {}
        self._start_map = start_map
        self._start_x = start_x
        self._start_y = start_y
        self._start_facing = start_facing

    # -- lifecycle ------------------------------------------------------------
    def on_enter(self) -> None:
        manifest = self.world.manifest
        map_id = self._start_map or manifest.start_map

        if self._start_x is not None and self._start_y is not None:
            x, y = self._start_x, self._start_y
        elif map_id == manifest.start_map:
            x, y = manifest.start_x, manifest.start_y
        else:
            x, y = self._map_spawn(map_id)
        facing = self._start_facing or (
            manifest.start_facing if map_id == manifest.start_map else "down"
        )

        self._enter_map(map_id, x, y, facing)

    def _map_spawn(self, map_id: str) -> tuple[int, int]:
        """A sane fallback for a dev jump into a map with no coordinates."""
        data = self.world.load_map(map_id)
        for obj in data.objects_of("spawn"):
            return obj.x, obj.y
        for ty in range(data.height):
            for tx in range(data.width):
                if data.collision[ty * data.width + tx] == 0:
                    return tx, ty
        return 0, 0

    # -- map changes ----------------------------------------------------------
    def _enter_map(self, map_id: str, tx: int, ty: int, facing: str) -> None:
        data = self.world.load_map(map_id)
        game_map = GameMap(data)

        if game_map.blocked(tx, ty):
            log.warn("spawn (%d,%d) on '%s' is blocked; searching", tx, ty, map_id)
            tx, ty = self._first_open(game_map)
        tx = max(0, min(game_map.width - 1, tx))
        ty = max(0, min(game_map.height - 1, ty))
        if facing not in DIRECTION_ROWS:
            facing = "down"

        renderer = self._renderers.get(map_id)
        if renderer is None:
            renderer = MapRenderer(game_map, self.atlas)
            self._renderers[map_id] = renderer

        self.map_id = map_id
        self.game_map = game_map
        self.renderer = renderer
        if self.player is None:
            self.player = Player(tx, ty, facing, self.sheet)
        else:
            self.player.place_at(tx, ty, facing)

        self.camera.set_bounds(game_map.pixel_width, game_map.pixel_height)
        self.camera.snap(self.player.centre_x, self.player.centre_y)
        self.location_timer = LOCATION_TIME
        self.pending_door = None
        log.info("entered '%s' at (%d,%d) facing %s", map_id, tx, ty, facing)

    @staticmethod
    def _first_open(game_map: GameMap) -> tuple[int, int]:
        for ty in range(game_map.height):
            for tx in range(game_map.width):
                if not game_map.blocked(tx, ty):
                    return tx, ty
        return 0, 0

    def _travel(self) -> None:
        door = self.pending_door
        self.pending_door = None
        if door is None:
            return

        target = door.door_target
        if target:
            # Remember where we came from so a return door needs no data.
            self.return_stack.append(
                (self.map_id, door.x, door.y, OPPOSITE[self.player.facing])
            )
            if len(self.return_stack) > RETURN_STACK_LIMIT:
                self.return_stack.pop(0)
            self._enter_map(
                target,
                int(door.get("to_x", 0)),
                int(door.get("to_y", 0)),
                door.door_facing,
            )
            return

        if not self.return_stack:
            log.warn("door '%s' has no target and the return stack is empty", door.id)
            return

        map_id, tx, ty, facing = self.return_stack.pop()
        self._enter_map(map_id, tx, ty, facing)

    # -- frame ----------------------------------------------------------------
    def update(self, dt: float) -> None:
        if self.player is None or self.game_map is None:
            return

        if self.location_timer > 0.0:
            self.location_timer = max(0.0, self.location_timer - dt)
        if self.hint_timer > 0.0:
            self.hint_timer = max(0.0, self.hint_timer - dt)

        if self.fade.busy:
            if self.fade.advance(dt):
                self._travel()
            return

        self.player.update(dt, self.app.input.axis(), self.game_map)
        self.camera.follow(self.player.centre_x, self.player.centre_y, dt)

        if self.player.consume_arrival():
            door = self.game_map.door_at(self.player.tx, self.player.ty)
            if door is not None:
                self.pending_door = door
                self.fade.begin()

    def draw(self, canvas: pygame.Surface) -> None:
        canvas.fill(rgb("ink"))
        if self.renderer is not None:
            self.renderer.draw(canvas, self.camera.pixel_x, self.camera.pixel_y)
        if self.player is not None:
            self.player.draw(canvas, self.camera.pixel_x, self.camera.pixel_y)
        self._draw_location(canvas)
        self.fade.draw(canvas)

    def _draw_location(self, canvas: pygame.Surface) -> None:
        if self.location_timer > 0.0 and self.game_map is not None:
            label = self.app.font.render(self.game_map.data.name)
            width = label.get_width() + 20
            height = 21
            panel = pygame.Surface((width, height), pygame.SRCALPHA)
            panel.fill((11, 10, 16, 165))
            pygame.draw.line(panel, rgb("gold"), (0, height - 1), (width, height - 1))
            panel.blit(label, (10, 6))

            if self.location_timer < LOCATION_FADE:
                panel.set_alpha(int(255 * self.location_timer / LOCATION_FADE))
            canvas.blit(panel, (320 - width // 2, 8))

        if self.hint_timer > 0.0:
            alpha = 255 if self.hint_timer > 0.8 else int(255 * self.hint_timer / 0.8)
            hint = self.app.font_dim.render("WASD or arrows")
            pill = pygame.Surface((hint.get_width() + 12, 15), pygame.SRCALPHA)
            pill.fill((11, 10, 16, 145))
            pill.blit(hint, (6, 4))
            pill.set_alpha(alpha)
            canvas.blit(pill, (10, 337))

    # -- debug ----------------------------------------------------------------
    def debug_lines(self) -> tuple[str, ...]:
        if self.game_map is None or self.player is None:
            return ("MAP -",)
        return (
            f"MAP {self.map_id} {self.game_map.width}X{self.game_map.height}",
            f"TILE {self.player.tx},{self.player.ty} {self.player.facing.upper()}",
            f"CAM {self.camera.pixel_x},{self.camera.pixel_y}",
            f"RETURN {len(self.return_stack)}",
        )
