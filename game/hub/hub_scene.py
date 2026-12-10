"""Offline world library and save-slot picker."""
from __future__ import annotations

import pygame

from ..core.palette import rgb
from ..core.scene import Scene
from ..core.paths import WORLDS_DIR
from ..sdk.loader import World
from ..sdk.schema import WorldError
from ..runtime.save import SaveError, SaveStore, format_playtime


class HubScene(Scene):
    __slots__ = ("saves", "worlds", "selected", "slot", "message", "message_timer", "covers")

    def __init__(self, app, saves: SaveStore | None = None) -> None:
        super().__init__(app)
        self.saves = saves or SaveStore()
        self.worlds: list[World] = []
        self.selected = 0
        self.slot = 1
        self.message = ""
        self.message_timer = 0.0
        self.covers: dict[str, pygame.Surface] = {}

    def on_enter(self) -> None:
        self.worlds = []
        self.covers = {}
        if WORLDS_DIR.is_dir():
            for folder in sorted(p for p in WORLDS_DIR.iterdir() if p.is_dir() and not p.name.startswith("_")):
                try:
                    self.worlds.append(World.open(folder))
                except WorldError:
                    continue
        self.selected = min(self.selected, max(0, len(self.worlds) - 1))
        for world in self.worlds:
            if not world.manifest.cover:
                continue
            try:
                image = pygame.image.load(str(world.resolve_asset(world.manifest.cover))).convert_alpha()
                self.covers[world.manifest.id] = pygame.transform.scale(image, (44, 24))
            except (OSError, pygame.error, WorldError):
                continue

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
            self.slot = min(4, self.slot + 1)
        if keys.hit(pygame.K_RETURN, pygame.K_KP_ENTER) and self.current:
            self._launch()

    def _launch(self) -> None:
        world = self.current
        if world is None:
            return
        storage_slot = 0 if self.slot == 4 else self.slot
        try:
            data = self.saves.load(world.manifest.id, storage_slot)
        except SaveError as exc:
            if "is empty" not in str(exc):
                self.message = str(exc)
                self.message_timer = 3.0
                return
            data = None
        from ..runtime.world_scene import WorldScene
        self.app.set_scene(WorldScene(
            self.app, world, save_data=data,
            save_store=self.saves, save_slot=storage_slot,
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

        self.app.font_big.draw(canvas, "YOUR WORLDS", 30, 92)
        if not self.worlds:
            self.app.font.draw(canvas, "No valid worlds found in worlds/.", 32, 130)
        first = max(0, min(self.selected - 3, len(self.worlds) - 4))
        for row, world in enumerate(self.worlds[first:first + 4]):
            index = first + row
            y = 114 + row * 31
            selected = index == self.selected
            rect = pygame.Rect(26, y, 588, 28)
            pygame.draw.rect(canvas, rgb("slate" if selected else "night"), rect)
            pygame.draw.rect(canvas, rgb("gold" if selected else "stone"), rect, 2 if selected else 1)
            cover = self.covers.get(world.manifest.id)
            if cover is not None:
                canvas.blit(cover, (34, y + 2))
            else:
                pygame.draw.rect(canvas, rgb("sea"), (34, y + 2, 44, 24))
                pygame.draw.line(canvas, rgb("ice"), (37, y + 20), (74, y + 5), 1)
            self.app.font.draw(canvas, world.manifest.title[:26], 88, y + 5)
            self.app.font_dim.draw(canvas, world.manifest.blurb[:48], 270, y + 6)

        if self.current:
            world_id = self.current.manifest.id
            self.app.font_big.draw(canvas, "SAVE SLOTS", 30, 244)
            slots = self.saves.list_slots(world_id)
            try:
                auto = self.saves.load(world_id, 0)
                slots.append({
                    "slot": 0, "map": auto.get("map", ""),
                    "playtime": auto.get("playtime", 0),
                })
            except SaveError as exc:
                slots.append({"slot": 0, "corrupt": "empty" not in str(exc)})
            for index, info in enumerate(slots):
                x = 26 + index * 149
                active = self.slot == index + 1
                rect = pygame.Rect(x, 265, 139, 62)
                pygame.draw.rect(canvas, rgb("slate" if active else "night"), rect)
                pygame.draw.rect(canvas, rgb("gold" if active else "stone"), rect, 2 if active else 1)
                label = "AUTOSAVE" if index == 3 else f"SLOT {index + 1}"
                self.app.font.draw(canvas, label, x + 8, 273)
                if info is None or info.get("corrupt") == False:
                    self.app.font_dim.draw(canvas, "EMPTY", x + 8, 297)
                elif info.get("corrupt"):
                    self.app.font_dim.draw(canvas, "UNREADABLE", x + 8, 297)
                else:
                    self.app.font_dim.draw(canvas, str(info.get("map", "Unknown"))[:18], x + 8, 294)
                    self.app.font_dim.draw(canvas, format_playtime(info.get("playtime", 0)), x + 8, 310)

        self.app.font_dim.draw(canvas, "W/S WORLD   A/D SLOT (4 = AUTO)   ENTER PLAY   ESC QUIT", 30, 338)
        if self.message_timer > 0:
            self.app.font.draw(canvas, self.message[:90], 30, 356)
