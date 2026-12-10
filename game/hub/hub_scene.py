"""Mouse-driven desktop library for launching installed games in-app."""
from __future__ import annotations

import pygame

from ..core.palette import rgb
from ..core.scene import Scene
from ..core.paths import WORLDS_DIR
from ..sdk.loader import World
from ..sdk.schema import WorldError
from ..runtime.save import SaveError, SaveStore, format_playtime


class HubScene(Scene):
    """Omnyx desktop home/library. Games run as scenes in this same window."""

    __slots__ = (
        "saves", "worlds", "selected", "slot", "message", "message_timer",
        "covers", "slot_summaries", "mouse", "play_rect", "card_rects", "slot_rects",
    )

    def __init__(self, app, saves: SaveStore | None = None) -> None:
        super().__init__(app)
        self.saves = saves or SaveStore()
        self.worlds: list[World] = []
        self.selected = 0
        self.slot = 1
        self.message = ""
        self.message_timer = 0.0
        self.covers: dict[str, pygame.Surface] = {}
        self.slot_summaries: dict[str, list[dict | None]] = {}
        self.mouse = (-1, -1)
        self.play_rect = pygame.Rect(500, 218, 112, 30)
        self.card_rects = [pygame.Rect(146, 108 + i * 52, 198, 44) for i in range(3)]
        self.slot_rects = [pygame.Rect(146 + i * 122, 278, 114, 54) for i in range(4)]

    def on_enter(self) -> None:
        self.worlds = []
        self.covers = {}
        self.slot_summaries = {}
        if WORLDS_DIR.is_dir():
            for folder in sorted(p for p in WORLDS_DIR.iterdir() if p.is_dir() and not p.name.startswith("_")):
                try:
                    self.worlds.append(World.open(folder))
                except WorldError:
                    continue
        self.selected = min(self.selected, max(0, len(self.worlds) - 1))
        for world in self.worlds:
            self.slot_summaries[world.manifest.id] = [
                self._slot_summary(world.manifest.id, slot) for slot in range(1, 5)
            ]
            if not world.manifest.cover:
                continue
            try:
                image = pygame.image.load(str(world.resolve_asset(world.manifest.cover))).convert_alpha()
                self.covers[world.manifest.id] = pygame.transform.smoothscale(image, (92, 92))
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

    def handle(self, event: pygame.event.Event) -> None:
        if event.type == pygame.MOUSEMOTION:
            self.mouse = self.app.window_to_canvas(event.pos)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            point = self.app.window_to_canvas(event.pos)
            self.mouse = point
            for index, rect in enumerate(self.card_rects):
                if rect.collidepoint(point) and index < len(self.worlds):
                    first = max(0, min(self.selected - 1, len(self.worlds) - 3))
                    self.selected = min(len(self.worlds) - 1, first + index)
                    return
            for index, rect in enumerate(self.slot_rects):
                if rect.collidepoint(point):
                    self.slot = index + 1
                    return
            if self.play_rect.collidepoint(point) and self.current:
                self._launch()
        elif event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self.app.running = False

    def _slot_summary(self, world_id: str, slot: int) -> dict | None:
        try:
            if slot == 4:
                data = self.saves.load(world_id, 0)
                return {"map": data.get("map", "Unknown"), "playtime": data.get("playtime", 0)}
            data = self.saves.load(world_id, slot)
            return {"map": data.get("map", "Unknown"), "playtime": data.get("playtime", 0)}
        except SaveError as exc:
            return {"corrupt": True} if "is empty" not in str(exc) else None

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

    def _panel(self, surface: pygame.Surface, rect: pygame.Rect, fill: str,
               border: str = "stone", width: int = 1) -> None:
        pygame.draw.rect(surface, rgb(fill), rect, border_radius=7)
        pygame.draw.rect(surface, rgb(border), rect, width, border_radius=7)

    def draw(self, canvas: pygame.Surface) -> None:
        canvas.fill(rgb("void"))
        # Header and persistent navigation rail.
        pygame.draw.rect(canvas, rgb("ink"), (0, 0, 640, 54))
        pygame.draw.line(canvas, rgb("sea"), (0, 53), (640, 53), 2)
        self.app.font_big.draw(canvas, "OMNYX", 20, 14)
        self.app.font_dim.draw(canvas, "GAME PLATFORM", 104, 21)
        self._panel(canvas, pygame.Rect(536, 14, 88, 25), "night", "sea")
        self.app.font_dim.draw_centred(canvas, "DESKTOP", 580, 23)

        pygame.draw.rect(canvas, rgb("ink"), (0, 54, 128, 306))
        pygame.draw.line(canvas, rgb("slate"), (127, 54), (127, 360), 1)
        self.app.font_dim.draw(canvas, "WORKSPACE", 15, 75)
        for label, y, active in (("HOME", 98, True), ("MY LIBRARY", 132, False)):
            rect = pygame.Rect(9, y - 5, 110, 28)
            if active:
                self._panel(canvas, rect, "slate", "sea")
            self.app.font.draw(canvas, label, 20, y + 3)
        self.app.font_dim.draw(canvas, "LOCAL GAMES", 15, 194)
        self.app.font_dim.draw(canvas, f"{len(self.worlds)} INSTALLED", 15, 211)
        self.app.font_dim.draw(canvas, "SETTINGS", 20, 322)

        self.app.font_big.draw(canvas, "YOUR LIBRARY", 146, 70)
        self.app.font_dim.draw(canvas, "SELECT A GAME TO VIEW DETAILS", 148, 89)

        if not self.worlds:
            self._panel(canvas, pygame.Rect(146, 108, 478, 154), "night", "stone")
            self.app.font_big.draw(canvas, "YOUR LIBRARY IS EMPTY", 170, 145)
            self.app.font_dim.draw(canvas, "Add a valid game package to the local library.", 170, 174)
        else:
            first = max(0, min(self.selected - 1, len(self.worlds) - 3))
            for row, world in enumerate(self.worlds[first:first + 3]):
                index = first + row
                rect = self.card_rects[row]
                active = index == self.selected
                hovered = rect.collidepoint(self.mouse)
                self._panel(canvas, rect, "slate" if active else ("night" if hovered else "ink"),
                            "ice" if active else ("sea" if hovered else "stone"), 2 if active else 1)
                self.app.font.draw(canvas, world.manifest.title[:23], rect.x + 11, rect.y + 9)
                self.app.font_dim.draw(canvas, f"VERSION {world.manifest.version}"[:27], rect.x + 11, rect.y + 25)

            # Selected game details.
            world = self.current
            if world:
                detail = pygame.Rect(358, 108, 266, 154)
                self._panel(canvas, detail, "night", "stone")
                cover = self.covers.get(world.manifest.id)
                if cover:
                    canvas.blit(cover, (372, 120))
                else:
                    self._panel(canvas, pygame.Rect(372, 120, 92, 92), "sea", "ice")
                    pygame.draw.circle(canvas, rgb("ice"), (418, 166), 22, 2)
                    pygame.draw.circle(canvas, rgb("gold"), (418, 166), 9, 2)
                self.app.font_big.draw(canvas, world.manifest.title[:21], 476, 126)
                self.app.font_dim.draw(canvas, f"V{world.manifest.version}"[:16], 478, 149)
                self.app.font_dim.draw(canvas, f"BY {world.manifest.author or 'UNKNOWN'}"[:22], 478, 166)
                self.app.font_dim.draw(canvas, world.manifest.runtime.upper()[:22], 478, 183)
                blurb = world.manifest.blurb or "Ready to launch in Omnyx."
                self.app.font_dim.draw(canvas, blurb[:23], 476, 202)
                self._panel(canvas, self.play_rect, "sea" if self.play_rect.collidepoint(self.mouse) else "slate",
                            "ice", 2)
                self.app.font.draw_centred(canvas, "PLAY  >", self.play_rect.centerx, self.play_rect.y + 11)

            self.app.font_big.draw(canvas, "SAVE DATA", 146, 266)
            for index, rect in enumerate(self.slot_rects):
                slot = index + 1
                active = self.slot == slot
                self._panel(canvas, rect, "slate" if active else "night",
                            "ice" if active else "stone", 2 if active else 1)
                label = "AUTOSAVE" if slot == 4 else f"SLOT {slot}"
                self.app.font.draw(canvas, label, rect.x + 8, rect.y + 7)
                info = self.slot_summaries.get(self.current.manifest.id, [None] * 4)[index]
                if info is None:
                    self.app.font_dim.draw(canvas, "EMPTY", rect.x + 8, rect.y + 27)
                elif info.get("corrupt"):
                    self.app.font_dim.draw(canvas, "UNREADABLE", rect.x + 8, rect.y + 27)
                else:
                    self.app.font_dim.draw(canvas, str(info.get("map", "UNKNOWN"))[:14], rect.x + 8, rect.y + 24)
                    self.app.font_dim.draw(canvas, format_playtime(info.get("playtime", 0)), rect.x + 8, rect.y + 39)

        if self.message_timer > 0:
            self._panel(canvas, pygame.Rect(146, 338, 478, 18), "night", "bad")
            self.app.font_dim.draw(canvas, self.message[:78], 154, 343)
        else:
            self.app.font_dim.draw(canvas, "CLICK A GAME  •  CHOOSE A SAVE  •  PLAY", 146, 343)
