"""The cast on the current map: who is here, who has joined, who is nearby.

Companions are ordinary actors. They are placed by map data, wander around
their home spot, and only travel with the player after being asked.
"""

from __future__ import annotations

import pygame

from ..core import log
from ..core.assets import IconSet, SpriteSheet, default_icons
from ..sdk.characters import DEFAULT_MOODS, load_characters
from ..sdk.loader import World
from ..sdk.schema import CharacterDef, WorldError
from .actors.companion import MOOD_JOIN_TRUST, Companion
from .grid import TILE
from .instincts import resolve_object
from .map_loader import GameMap
from .map_render import MapRenderer

INTERACT_RANGE = 1
TALK_TRUST_GAIN = 1
TALK_COOLDOWN = 1.0


class Party:
    __slots__ = (
        "world", "characters", "icons", "sheets",
        "companions", "joined", "hold", "near", "moods",
        "player", "game_map", "renderer",
        "warps", "last_resolved", "pending_notice",
    )

    def __init__(self, world: World) -> None:
        self.world = world
        self.characters = load_characters(
            world.path, world.manifest.characters
        )
        missing = set(world.manifest.party_start) - set(self.characters)
        if missing:
            raise WorldError(
                "world.json party_start references unknown characters: "
                + ", ".join(sorted(missing))
            )
        self.icons: IconSet = default_icons()
        self.sheets: dict[str, SpriteSheet] = {}
        self.companions: list[Companion] = []
        self.joined: set[str] = set(world.manifest.party_start)
        self.hold = False
        self.near: Companion | None = None
        # Moods outlive individual map instances, so a conversation is not lost
        # by walking through a door. Saving will serialise this dict later.
        self.moods: dict[str, dict[str, int]] = {
            character_id: {
                name: definition.moods.get(name, (5, 0, 10))[0]
                for name in DEFAULT_MOODS
            }
            for character_id, definition in self.characters.items()
        }
        self.player = None
        self.game_map: GameMap | None = None
        self.renderer: MapRenderer | None = None
        self.warps = 0
        self.last_resolved = ""
        self.pending_notice = ""

    # -- placement ------------------------------------------------------------
    def on_map_enter(
        self,
        player,
        game_map: GameMap,
        renderer: MapRenderer,
    ) -> None:
        self.player = player
        self.game_map = game_map
        self.renderer = renderer
        self.companions = []
        self.warps = 0
        self.pending_notice = ""

        here: set[str] = set()
        for obj in game_map.data.objects_of("companion"):
            character_id = str(obj.get("char", ""))
            if character_id not in self.characters:
                log.warn("map '%s' places unknown companion '%s'", game_map.data.id, character_id)
                continue
            if character_id in self.joined or character_id in here:
                continue
            facing = str(obj.get("facing", "down"))
            self.companions.append(
                self._spawn(character_id, obj.x, obj.y, facing, joined=False)
            )
            here.add(character_id)

        for character_id in sorted(self.joined - here):
            companion = self._spawn(
                character_id, player.tx, player.ty, player.facing, joined=True
            )
            tx, ty = self.free_tile_near(player.tx, player.ty)
            companion.warp_to(tx, ty, player.facing)
            self.companions.append(companion)

        self.near = self._find_near(player)

    def _spawn(
        self,
        character_id: str,
        tx: int,
        ty: int,
        facing: str,
        joined: bool,
    ) -> Companion:
        definition = self.characters[character_id]
        sheet = self._sheet(definition)
        companion = Companion(definition, sheet, self.icons, tx, ty, facing)
        companion.moods = self.moods[character_id]
        if joined:
            companion.set_joined(True)
        return companion

    def _sheet(self, definition: CharacterDef) -> SpriteSheet:
        sheet = self.sheets.get(definition.id)
        if sheet is None:
            sheet = SpriteSheet(
                self.world.resolve_asset(definition.sprite), TILE, TILE
            )
            self.sheets[definition.id] = sheet
        return sheet

    # -- frame ----------------------------------------------------------------
    def update(
        self,
        dt: float,
        player,
        game_map: GameMap,
        instincts_enabled: bool = True,
    ) -> None:
        self.player = player
        self.game_map = game_map
        # A companion already working an object keeps its claim while others
        # look for a target, otherwise two instincts could pick the same one.
        claimed: set[str] = {
            companion.instinct_target.id
            for companion in self.companions
            if companion.instinct_target is not None
            and companion.state in ("instinct", "acting")
        }
        for companion in self.companions:
            companion.update(
                dt,
                game_map,
                player,
                self.hold,
                instincts_enabled and game_map.data.instincts,
                game_map.data.wander,
                claimed,
                self._warp,
                self._resolve,
            )
        self.near = self._find_near(player)

    def _warp(self, companion: Companion) -> None:
        assert self.player is not None
        tx, ty = self.free_tile_near(self.player.tx, self.player.ty)
        companion.warp_to(tx, ty, self.player.facing)
        self.warps += 1
        log.info("warped %s to (%d,%d)", companion.definition.id, tx, ty)

    def _resolve(self, companion: Companion, obj) -> None:
        if self.game_map is None:
            return
        changed = resolve_object(self.game_map, obj)
        self.last_resolved = obj.id
        if self.renderer is not None:
            for tx, ty in changed:
                self.renderer.redraw_tile(tx, ty)
        companion.adjust_mood("trust", 1)
        companion.adjust_mood("tension", -1)
        self.pending_notice = (
            f"{companion.definition.name} seems a little more sure of you."
        )
        log.info("resolved '%s' with instinct", obj.id)

    def take_notice(self) -> str:
        notice = self.pending_notice
        self.pending_notice = ""
        return notice

    # -- asking ---------------------------------------------------------------
    def interact(self, player) -> tuple[Companion, str, str] | None:
        """One E press with whoever is adjacent: join, stay, or talk.

        Talking is how an unready companion's trust is earned. The runtime
        only moves the meter; dialogue will supply the real words later.
        """
        companion = self._find_near(player)
        if companion is None:
            return None

        name = companion.definition.name
        if companion.joined:
            companion.set_joined(False)
            self.joined.discard(companion.definition.id)
            companion.home_x = companion.tx
            companion.home_y = companion.ty
            return companion, "stay", f"{name} stays here."

        if companion.can_join():
            companion.set_joined(True)
            self.joined.add(companion.definition.id)
            return companion, "join", f"{name} joins you."

        if companion.talk_timer <= 0.0:
            before = companion.mood("trust")
            companion.adjust_mood("trust", TALK_TRUST_GAIN)
            companion.talk_timer = TALK_COOLDOWN
            if companion.mood("trust") > before and companion.can_join():
                return companion, "talk", f"{name} seems ready to follow."
        return companion, "talk", f"{name} listens, but keeps their guard up."

    def _find_near(self, player) -> Companion | None:
        best: Companion | None = None
        best_distance = 999
        for companion in self.companions:
            distance = abs(companion.tx - player.tx) + abs(companion.ty - player.ty)
            if distance <= INTERACT_RANGE and distance < best_distance:
                best = companion
                best_distance = distance
        return best

    def interaction_label(self, player) -> str:
        companion = self.near or self._find_near(player)
        if companion is None:
            return ""
        name = companion.definition.name
        if companion.joined:
            return f"E  Ask {name} to stay"
        if companion.can_join():
            return f"E  Ask {name} to join"
        return (
            f"E  Talk to {name} "
            f"(trust {companion.mood('trust')}/{MOOD_JOIN_TRUST})"
        )

    def toggle_hold(self) -> bool:
        self.hold = not self.hold
        return self.hold

    def free_tile_near(self, tx: int, ty: int) -> tuple[int, int]:
        """An open tile next to a point, avoiding the player and the party."""
        if self.game_map is None:
            return tx, ty
        occupied = {(c.tx, c.ty) for c in self.companions}
        occupied.add((tx, ty))
        for radius in range(1, 5):
            candidates = []
            for dy in range(-radius, radius + 1):
                for dx in range(-radius, radius + 1):
                    if abs(dx) + abs(dy) != radius:
                        continue
                    nx, ny = tx + dx, ty + dy
                    if not self.game_map.in_bounds(nx, ny):
                        continue
                    if self.game_map.blocked(nx, ny) or (nx, ny) in occupied:
                        continue
                    candidates.append((ny, nx, nx, ny))
            if candidates:
                candidates.sort()
                return candidates[0][2], candidates[0][3]
        return tx, ty

    # -- drawing --------------------------------------------------------------
    def actors(self) -> list[Companion]:
        return self.companions

    def draw(self, canvas: pygame.Surface, cam_x: int, cam_y: int) -> None:
        for companion in sorted(self.companions, key=lambda c: c.sort_y):
            companion.draw(canvas, cam_x, cam_y)

    def debug_lines(self) -> tuple[str, ...]:
        states = ",".join(
            f"{c.definition.id[:3]}:{c.state[0]}" for c in self.companions
        )
        return (
            f"PARTY {len(self.joined)}/{len(self.characters)} JOINED",
            f"HOLD {'ON' if self.hold else 'OFF'} WARPS {self.warps}",
            f"AI {states or '-'}",
        )
