"""Combat director: the rules that connect player, companions and enemies.

It owns the shared feel timers (hitstop, shake), resolves attacks and spells,
and runs companion auto-combat. Actors only know how to move and be hurt.
"""

from __future__ import annotations

import math

import pygame

from ...core import log
from ...core.assets import SpriteSheet
from ...core.palette import rgb
from ...sdk.enemies import load_enemies
from ...sdk.loader import World
from ...sdk.schema import EnemyDef, SpellDef
from ..actors.companion import Companion
from ..actors.enemy import Enemy
from ..grid import DIRECTIONS, TILE
from ..instincts import object_tags, resolve_object
from ..map_loader import GameMap
from ..map_render import MapRenderer

PLAYER_ATTACK_DAMAGE = 3
PLAYER_ATTACK_TIME = 0.30

STANCE_DAMAGE = {
    "vanguard": 3,
    "interceptor": 2,
    "flanker": 2,
    "support": 1,
}
STANCE_COOLDOWN = {
    "vanguard": 0.85,
    "interceptor": 0.75,
    "flanker": 0.9,
    "support": 1.1,
}
STANCE_RANGE = {
    "vanguard": 1,
    "interceptor": 1,
    "flanker": 1,
    "support": 2,
}

HITSTOP_TIME = 0.06
SHAKE_TIME = 0.18
SHAKE_STRENGTH = 3
FLOATER_TIME = 0.55


class _Floater:
    __slots__ = ("x", "y", "text", "timer", "colour")

    def __init__(self, x: int, y: int, text: str, colour: str) -> None:
        self.x = x
        self.y = y
        self.text = text
        self.timer = FLOATER_TIME
        self.colour = colour


class _Bolt:
    __slots__ = ("x1", "y1", "x2", "y2", "timer", "total", "colour")

    def __init__(self, x1: int, y1: int, x2: int, y2: int, colour: str) -> None:
        self.x1 = x1
        self.y1 = y1
        self.x2 = x2
        self.y2 = y2
        self.timer = 0.20
        self.total = 0.20
        self.colour = colour


class _Burst:
    __slots__ = ("x", "y", "timer", "total", "colour")

    def __init__(self, x: int, y: int, colour: str) -> None:
        self.x = x
        self.y = y
        self.timer = 0.30
        self.total = 0.30
        self.colour = colour


class Combat:
    __slots__ = (
        "world", "enemies_defs", "spells", "sheets",
        "game_map", "renderer", "player", "party",
        "enemies", "attack_timer", "cast_timer",
        "hitstop", "shake_timer", "shake_clock",
        "floaters", "bolts", "bursts", "notices",
        "companion_timers", "player_defeated", "cast_spell",
    )

    def __init__(
        self,
        world: World,
        spells: dict[str, SpellDef],
    ) -> None:
        self.world = world
        self.enemies_defs: dict[str, EnemyDef] = load_enemies(world.path)
        self.spells = spells
        self.sheets: dict[str, SpriteSheet] = {}
        self.game_map: GameMap | None = None
        self.renderer: MapRenderer | None = None
        self.player = None
        self.party = None
        self.enemies: list[Enemy] = []
        self.attack_timer = 0.0
        self.cast_timer = 0.0
        self.hitstop = 0.0
        self.shake_timer = 0.0
        self.shake_clock = 0.0
        self.floaters: list[_Floater] = []
        self.bolts: list[_Bolt] = []
        self.bursts: list[_Burst] = []
        self.notices: list[str] = []
        self.companion_timers: dict[str, float] = {}
        self.player_defeated = False
        self.cast_spell: SpellDef | None = next(iter(spells.values()), None)

    # -- queries --------------------------------------------------------------
    @property
    def in_combat(self) -> bool:
        """True while any enemy is awake. Instincts wait until the fight ends."""
        return any(
            enemy.state in ("alert", "chase", "attack", "recover")
            for enemy in self.enemies
        )

    # -- lifecycle ------------------------------------------------------------
    def on_map_enter(
        self,
        game_map: GameMap,
        renderer: MapRenderer,
        player,
        party,
    ) -> None:
        self.game_map = game_map
        self.renderer = renderer
        self.player = player
        self.party = party
        self.enemies = []
        self.floaters.clear()
        self.bolts.clear()
        self.bursts.clear()
        self.notices.clear()
        self.companion_timers.clear()
        self.attack_timer = 0.0
        self.cast_timer = 0.0
        self.hitstop = 0.0
        self.shake_timer = 0.0
        self.player_defeated = False

        for obj in game_map.data.objects_of("enemy"):
            enemy_id = str(obj.get("enemy", ""))
            definition = self.enemies_defs.get(enemy_id)
            if definition is None:
                log.warn("map '%s' places unknown enemy '%s'", game_map.data.id, enemy_id)
                continue

            tx, ty = obj.x, obj.y
            if game_map.blocked(tx, ty):
                found = self._free_near(game_map, tx, ty)
                if found is None:
                    log.warn("enemy '%s' at (%d,%d) has no free tile", enemy_id, tx, ty)
                    continue
                tx, ty = found
                log.warn(
                    "moved enemy '%s' from (%d,%d) to (%d,%d)",
                    enemy_id, obj.x, obj.y, tx, ty,
                )

            self.enemies.append(
                Enemy(definition, self._sheet(definition), tx, ty, str(obj.get("facing", "down")))
            )

        log.info(
            "combat on '%s': %d enem%s",
            game_map.data.id,
            len(self.enemies),
            "y" if len(self.enemies) == 1 else "ies",
        )

    def _sheet(self, definition: EnemyDef) -> SpriteSheet:
        sheet = self.sheets.get(definition.id)
        if sheet is None:
            path = self.world.resolve_asset(definition.sprite)
            sheet = SpriteSheet(path, TILE, TILE)
            self.sheets[definition.id] = sheet
        return sheet

    @staticmethod
    def _free_near(game_map: GameMap, tx: int, ty: int) -> tuple[int, int] | None:
        for radius in range(1, 5):
            for dy in range(-radius, radius + 1):
                for dx in range(-radius, radius + 1):
                    nx, ny = tx + dx, ty + dy
                    if game_map.in_bounds(nx, ny) and not game_map.blocked(nx, ny):
                        return nx, ny
        return None

    # -- frame ----------------------------------------------------------------
    def update(self, dt: float, player, party) -> None:
        if self.game_map is None or self.player is None:
            return

        self.attack_timer = max(0.0, self.attack_timer - dt)
        self.cast_timer = max(0.0, self.cast_timer - dt)
        self.shake_timer = max(0.0, self.shake_timer - dt)
        self.shake_clock += dt

        for timer in list(self.companion_timers):
            self.companion_timers[timer] = max(0.0, self.companion_timers[timer] - dt)

        self._tick_effects(dt)

        if self.hitstop > 0.0:
            self.hitstop = max(0.0, self.hitstop - dt)
            return

        if player.health.downed:
            self.player_defeated = True
            return

        self._update_enemies(dt, player, party)
        self._update_companions(dt, player, party)

        if not self.enemies:
            for companion in party.companions:
                if companion.health.revive_now():
                    companion.state = "idle"
                    self.notice(f"{companion.definition.name} gets back up.")

    def _update_enemies(self, dt: float, player, party) -> None:
        assert self.game_map is not None
        targets = [player]
        targets.extend(
            companion
            for companion in party.companions
            if companion.joined and companion.health.alive
        )
        occupied = {(enemy.tx, enemy.ty) for enemy in self.enemies}
        survivors: list[Enemy] = []

        for enemy in self.enemies:
            enemy.update(dt, self.game_map, targets, occupied, self._enemy_hit)
            if enemy.dead:
                self.bursts.append(_Burst(enemy.pixel_x, enemy.pixel_y, "blood"))
                occupied.discard((enemy.tx, enemy.ty))
            else:
                survivors.append(enemy)
        self.enemies = survivors

    def _update_companions(self, dt: float, player, party) -> None:
        if self.game_map is None:
            return

        for companion in party.companions:
            if not companion.joined or companion.health.downed:
                continue
            if companion.state in ("instinct", "acting"):
                continue
            if self.companion_timers.get(companion.definition.id, 0.0) > 0.0:
                continue

            stance = companion.definition.stance
            reach = STANCE_RANGE.get(stance, 1)
            target = self._nearest_enemy(companion.tx, companion.ty, reach)
            if target is None:
                continue

            direction = self._direction_between(
                companion.tx, companion.ty, target.tx, target.ty
            )
            companion.start_strike(direction)
            damage = STANCE_DAMAGE.get(stance, 2)
            damage = self._stance_bonus(stance, companion, target, player, damage)
            self._apply_damage(target, damage, companion.tx, companion.ty, "companion")
            self.companion_timers[companion.definition.id] = STANCE_COOLDOWN.get(stance, 0.9)

    def _stance_bonus(
        self,
        stance: str,
        companion: Companion,
        enemy: Enemy,
        player,
        damage: int,
    ) -> int:
        if stance == "vanguard":
            return damage + 1
        if stance == "interceptor":
            if abs(enemy.tx - player.tx) + abs(enemy.ty - player.ty) <= 1:
                return damage + 1
            return damage
        if stance == "flanker":
            toward = self._direction_between(enemy.tx, enemy.ty, companion.tx, companion.ty)
            return damage + (1 if enemy.facing != toward else 0)
        return damage

    def _nearest_enemy(self, tx: int, ty: int, reach: int) -> Enemy | None:
        best: Enemy | None = None
        best_distance = 999
        for enemy in self.enemies:
            if enemy.dead:
                continue
            distance = abs(enemy.tx - tx) + abs(enemy.ty - ty)
            if distance <= reach and distance < best_distance:
                best = enemy
                best_distance = distance
        return best

    @staticmethod
    def _direction_between(tx: int, ty: int, target_x: int, target_y: int) -> str:
        dx, dy = target_x - tx, target_y - ty
        if abs(dx) >= abs(dy) and dx:
            return "right" if dx > 0 else "left"
        return "down" if dy > 0 else "up"

    # -- player actions --------------------------------------------------------
    def player_attack(self, player, party) -> bool:
        if self.attack_timer > 0.0 or player.health.downed:
            return False
        self.attack_timer = PLAYER_ATTACK_TIME
        player.start_attack()

        dx, dy = DIRECTIONS[player.facing]
        target_x, target_y = player.tx + dx, player.ty + dy
        for enemy in self.enemies:
            if (enemy.tx, enemy.ty) == (target_x, target_y):
                self._apply_damage(enemy, PLAYER_ATTACK_DAMAGE, player.tx, player.ty, "player")
                return True
        return False

    def player_cast(self, player, party) -> bool:
        spell = self.cast_spell
        if spell is None:
            self.notice("You know no spells.")
            return False
        if self.cast_timer > 0.0 or player.health.downed:
            return False
        if self.game_map is None:
            return False
        if player.mana < spell.mana:
            self.notice("Not enough mana.")
            self.cast_timer = 0.25
            return False

        player.spend_mana(spell.mana)
        player.start_cast()
        self.cast_timer = spell.cooldown

        dx, dy = DIRECTIONS[player.facing]
        sx, sy = player.tx, player.ty
        end_x, end_y = sx, sy
        for step in range(1, spell.reach + 1):
            tx, ty = sx + dx * step, sy + dy * step
            if not self.game_map.in_bounds(tx, ty):
                break
            end_x, end_y = tx, ty

            for enemy in self.enemies:
                if (enemy.tx, enemy.ty) == (tx, ty):
                    self._apply_damage(enemy, spell.damage, sx, sy, "spell")
                    self._add_bolt(sx, sy, tx, ty, spell.element)
                    return True

            obj = self._openable_at(tx, ty, spell)
            if obj is not None:
                changed = resolve_object(self.game_map, obj)
                if self.renderer is not None:
                    for tile_x, tile_y in changed:
                        self.renderer.redraw_tile(tile_x, tile_y)
                self._add_bolt(sx, sy, tx, ty, spell.element)
                self.notice("The way opens.")
                return True

            if self.game_map.blocked(tx, ty):
                break

        self._add_bolt(sx, sy, end_x, end_y, spell.element)
        return False

    def autocast_nearest(self, player, party) -> bool:
        """Resolve the Tether autocast hook without spending player mana."""
        spell = self.cast_spell
        if spell is None or player.health.downed or self.game_map is None:
            self.notice("Nature stirs, but finds no spell to use.")
            return False

        candidates = [
            enemy for enemy in self.enemies
            if not enemy.dead
            and abs(enemy.tx - player.tx) + abs(enemy.ty - player.ty) <= spell.reach
        ]
        if not candidates:
            self.notice("Your hand moves, but nothing answers.")
            return False

        target = min(
            candidates,
            key=lambda enemy: (
                abs(enemy.tx - player.tx) + abs(enemy.ty - player.ty),
                enemy.ty,
                enemy.tx,
            ),
        )
        player.face_towards(target.tx, target.ty)
        player.start_cast()
        self.cast_timer = max(self.cast_timer, 0.2)
        self._apply_damage(target, spell.damage, player.tx, player.ty, "spell")
        self._add_bolt(player.tx, player.ty, target.tx, target.ty, spell.element)
        self.notice(f"{spell.name} answers without your choice.")
        return True

    def _openable_at(self, tx: int, ty: int, spell: SpellDef):
        assert self.game_map is not None
        for obj in self.game_map.data.objects:
            if obj.id in self.game_map.resolved:
                continue
            if not (obj.x <= tx < obj.x + obj.w and obj.y <= ty < obj.y + obj.h):
                continue
            if set(spell.opens).intersection(object_tags(obj)):
                return obj
        return None

    # -- damage ---------------------------------------------------------------
    def _enemy_hit(self, enemy: Enemy, target) -> None:
        self._apply_damage(target, enemy.definition.damage, enemy.tx, enemy.ty, "enemy")

    def _apply_damage(self, target, amount: int, source_tx: int, source_ty: int, kind: str) -> bool:
        if not target.health.hurt(amount):
            return False

        # Never interrupt an in-flight step: the tile has already moved, so a
        # second start_step would teleport the sprite.
        if not target.stepping:
            self._knockback(target, source_tx, source_ty)

        self.floaters.append(
            _Floater(
                target.pixel_x + 12,
                target.pixel_y - 4,
                str(amount),
                "rose" if kind == "enemy" else "bone",
            )
        )
        self.hitstop = HITSTOP_TIME
        self.shake_timer = SHAKE_TIME

        if isinstance(target, Companion):
            if target.health.downed:
                self.notice(f"{target.definition.name} is down!")
        elif target is self.player:
            if target.health.downed:
                self.player_defeated = True
        return True

    def _knockback(self, target, source_tx: int, source_ty: int) -> None:
        if self.game_map is None:
            return
        dx = target.tx - source_tx
        dy = target.ty - source_ty
        if abs(dx) >= abs(dy) and dx:
            step = (1 if dx > 0 else -1, 0)
        elif dy:
            step = (0, 1 if dy > 0 else -1)
        else:
            step = DIRECTIONS[target.facing]

        nx, ny = target.tx + step[0], target.ty + step[1]
        if self.game_map.blocked(nx, ny):
            return
        target.start_step(step[0], step[1])

    # -- effects --------------------------------------------------------------
    def _tick_effects(self, dt: float) -> None:
        for floater in self.floaters:
            floater.timer = max(0.0, floater.timer - dt)
            floater.y -= dt * 22
        self.floaters = [f for f in self.floaters if f.timer > 0.0]

        for bolt in self.bolts:
            bolt.timer = max(0.0, bolt.timer - dt)
        self.bolts = [b for b in self.bolts if b.timer > 0.0]

        for burst in self.bursts:
            burst.timer = max(0.0, burst.timer - dt)
        self.bursts = [b for b in self.bursts if b.timer > 0.0]

    def _add_bolt(self, sx: int, sy: int, ex: int, ey: int, element: str) -> None:
        colour = "flame" if element in ("fire", "ember") else "ice"
        self.bolts.append(_Bolt(sx, sy, ex, ey, colour))

    @property
    def shake_offset(self) -> tuple[int, int]:
        if self.shake_timer <= 0.0:
            return (0, 0)
        strength = SHAKE_STRENGTH * (self.shake_timer / SHAKE_TIME)
        x = int(math.sin(self.shake_clock * 92.0) * strength)
        y = int(math.cos(self.shake_clock * 71.0) * strength)
        return (x, y)

    def notice(self, message: str) -> None:
        self.notices.append(message)

    def take_notice(self) -> str:
        if not self.notices:
            return ""
        return self.notices.pop(0)

    # -- rendering ------------------------------------------------------------
    def draw_world(
        self,
        canvas: pygame.Surface,
        cam_x: int,
        cam_y: int,
        font,
    ) -> None:
        for bolt in self.bolts:
            progress = 1.0 - bolt.timer / bolt.total
            x1 = bolt.x1 * TILE + TILE // 2 - cam_x
            y1 = bolt.y1 * TILE + TILE // 2 - cam_y
            x2 = bolt.x2 * TILE + TILE // 2 - cam_x
            y2 = bolt.y2 * TILE + TILE // 2 - cam_y
            x = int(x1 + (x2 - x1) * progress)
            y = int(y1 + (y2 - y1) * progress)
            pygame.draw.circle(canvas, rgb(bolt.colour), (x, y), 3)
            pygame.draw.circle(canvas, rgb("honey"), (x, y), 1)

        for burst in self.bursts:
            progress = 1.0 - burst.timer / burst.total
            x = burst.x - cam_x + 16
            y = burst.y - cam_y + 16
            radius = 3 + int(9 * progress)
            for index in range(6):
                angle = index * math.pi / 3.0
                px = int(x + math.cos(angle) * radius)
                py = int(y + math.sin(angle) * radius)
                pygame.draw.circle(canvas, rgb(burst.colour), (px, py), 1)

        for floater in self.floaters:
            label = font.render(floater.text)
            alpha = 255 if floater.timer > 0.15 else int(255 * floater.timer / 0.15)
            label.set_alpha(alpha)
            canvas.blit(
                label,
                (floater.x - cam_x - label.get_width() // 2, int(floater.y) - cam_y),
            )

    def draw_hud(self, canvas: pygame.Surface, font) -> None:
        if self.player is None:
            return
        player = self.player
        panel = pygame.Surface((270, 28), pygame.SRCALPHA)
        panel.fill((7, 15, 24, 218))
        pygame.draw.rect(panel, rgb("line"), panel.get_rect(), 1, border_radius=6)
        pygame.draw.line(panel, rgb("cyan"), (7, 1), (72, 1), 1)

        font.draw(panel, "HP", 8, 5)
        hp_x, hp_y, hp_w = 30, 6, 88
        pygame.draw.rect(panel, rgb("ink"), (hp_x, hp_y, hp_w, 7), border_radius=3)
        hp_fill = int((hp_w - 2) * player.health.fraction)
        if hp_fill > 0:
            hp_colour = "rose" if player.health.fraction > 0.35 else "bad"
            pygame.draw.rect(panel, rgb(hp_colour), (hp_x + 1, hp_y + 1, hp_fill, 5), border_radius=2)
        font.draw(panel, f"{player.health.hp}/{player.health.maximum}", 30, 16)

        font.draw(panel, "MP", 128, 5)
        mp_x, mp_y, mp_w = 151, 6, 55
        pygame.draw.rect(panel, rgb("ink"), (mp_x, mp_y, mp_w, 7), border_radius=3)
        mana_fraction = player.mana / max(1, player.max_mana)
        mp_fill = int((mp_w - 2) * mana_fraction)
        if mp_fill > 0:
            pygame.draw.rect(panel, rgb("cyan"), (mp_x + 1, mp_y + 1, mp_fill, 5), border_radius=2)
        font.draw(panel, f"{player.mana}/{player.max_mana}", 151, 16)

        font.draw(panel, "J  STRIKE", 215, 5)
        if self.cast_spell is not None:
            font.draw(panel, f"K  {self.cast_spell.name[:8].upper()}", 215, 16)
        canvas.blit(panel, (8, 326))
