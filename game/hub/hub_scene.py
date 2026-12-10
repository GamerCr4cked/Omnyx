"""Offline world library and save-slot picker."""
from __future__ import annotations

from pathlib import Path

import pygame

from ..core.palette import rgb
from ..core.scene import Scene
from ..core.paths import WORLDS_DIR
from ..sdk.loader import World
from ..sdk.schema import WorldError
from ..runtime.save import SaveError, SaveStore, format_playtime


class HubScene(Scene):
    __slots__ = ("saves", "worlds", "selected", "slot", "message", "message_timer")

    def __init__(self, app, saves: SaveStore | None = None) -> None:
        super().__init__(app)
        self.saves = saves or SaveStore()
        self.worlds: list[World] = []
        self.selected = 0
        self.slot = 1
        self.message = ""
        self.message_timer = 0.0

    def on_enter(self) -> None:
        self.worlds = []
        if WORLDS_DIR.is_dir():
            for folder in sorted(p for p in WORLDS_DIR.iterdir() if p.is_dir()):
                try:
                    self.worlds.append(World.open(folder))
                except WorldError:
                    continue
        self.selected = min(self.selected, max(0, len(self.worlds) - 1))

    @property
    def current(self) -> World | None:
        return self.worlds[self.selected] if self.worlds else None

    def update(self, dt: float) -> None:
        if self.message_timer > 0:
            self.message_timer = max(0.0, self.message_timer - dt)
        keys = self.app.input
        if keys.hit(pygame.K_UP, pygame.K_w) and self.worlds:
            self.selected = (self.selected - 1) % len(self.worlds)
        if keys.hit(pygame.K_DOWN, pygame.K_s) and self.worlds:
            self.selected = (self.selected + 1) % len(self.worlds)
        if keys.hit(pygame.K_LEFT, pygame.K_a):
            self.slot = max(1, self.slot - 1)
        if keys.hit(pygame.K_RIGHT, pygame.K_d):
            self.slot = min(3, self.slot + 1)
        if keys.hit(pygame.K_RETURN, pygame.K_KP_ENTER) and self.current:
            self._launch()

    def _launch(self) -> None:
        world = self.current
        if world is None:
            return
        try:
            data = self.saves.load(world.manifest.id, self.slot)
        except SaveError as exc:
            if "is empty" not in str(exc):
                self.message = str(exc)
                self.message_timer = 3.0
                return
            data = None
        from ..runtime.world_scene import WorldScene
        self.app.set_scene(WorldScene(
            self.app, world, save_data=data,
            save_store=self.saves, save_slot=self.slot,
        ))

    def handle(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self.app.running = False

    def draw(self, canvas: pygame.Surface) -> None:
        canvas.fill(rgb("ink"))
        pygame.draw.rect(canvas, rgb("night"), (0, 0, 640, 76))
        pygame.draw.line(canvas, rgb("gold"), (24, 74), (616, 74), 2)
        self.app.font_huge.draw(canvas, "OMNYX", 28, 20)
        self.app.font_dim.draw(canvas, "OFFLINE WORLD LIBRARY", 31, 55)
        self.app.font_dim.draw_right(canvas, "V 0.1", 610, 32)

        self.app.font_big.draw(canvas, "YOUR WORLDS", 30, 96)
        if not self.worlds:
            self.app.font.draw(canvas, "No valid worlds found in worlds/.", 32, 130)
        for index, world in enumerate(self.worlds[:5]):
            y = 124 + index * 43
            selected = index == self.selected
            rect = pygame.Rect(26, y, 588, 36)
            pygame.draw.rect(canvas, rgb("slate" if selected else "night"), rect)
            pygame.draw.rect(canvas, rgb("gold" if selected else "stone"), rect, 2 if selected else 1)
            self.app.font.draw(canvas, world.manifest.title[:34], 38, y + 7)
            self.app.font_dim.draw(canvas, world.manifest.blurb[:78], 300, y + 8)

        if self.current:
            world_id = self.current.manifest.id
            self.app.font_big.draw(canvas, "SAVE SLOTS", 30, 354 - 112)
            slots = self.saves.list_slots(world_id)
            for index, info in enumerate(slots):
                x = 30 + index * 198
                active = self.slot == index + 1
                rect = pygame.Rect(x, 260, 184, 70)
                pygame.draw.rect(canvas, rgb("slate" if active else "night"), rect)
                pygame.draw.rect(canvas, rgb("gold" if active else "stone"), rect, 2 if active else 1)
                self.app.font.draw(canvas, f"SLOT {index + 1}", x + 10, 270)
                if info is None:
                    self.app.font_dim.draw(canvas, "EMPTY - NEW GAME", x + 10, 291)
                elif info.get("corrupt"):
                    self.app.font_dim.draw(canvas, "UNREADABLE SAVE", x + 10, 291)
                else:
                    self.app.font_dim.draw(canvas, str(info.get("map", "Unknown"))[:22], x + 10, 291)
                    self.app.font_dim.draw(canvas, format_playtime(info.get("playtime", 0)), x + 10, 308)

        self.app.font_dim.draw(canvas, "W/S SELECT WORLD   A/D SELECT SLOT   ENTER PLAY   ESC QUIT", 30, 338)
        if self.message_timer > 0:
            self.app.font.draw(canvas, self.message[:90], 30, 356)
