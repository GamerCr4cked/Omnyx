"""The Omnyx desktop library: a visual game launcher, not a debug console."""
from __future__ import annotations

import pygame

from ..core.palette import rgb
from ..core.scene import Scene
from ..core.paths import WORLDS_DIR
from ..core.ui_art import make_library_backdrop, make_world_cover
from ..sdk.loader import World
from ..sdk.schema import WorldError
from ..runtime.save import SaveError, SaveStore, format_playtime


class HubScene(Scene):
    """Omnyx desktop home/library. Games run as scenes in this same window."""

    __slots__ = (
        "saves", "worlds", "selected", "slot", "message", "message_timer",
        "covers", "slot_summaries", "mouse", "play_rect", "card_rects",
        "slot_rects", "backdrop", "fallback_cover",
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
        self.play_rect = pygame.Rect(500, 222, 112, 30)
        self.card_rects = [pygame.Rect(144, 112 + i * 49, 190, 43) for i in range(3)]
        self.slot_rects = [pygame.Rect(144 + i * 121, 293, 113, 44) for i in range(4)]
        self.backdrop = make_library_backdrop()
        self.fallback_cover = make_world_cover()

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
                self.covers[world.manifest.id] = pygame.transform.scale(image, (282, 156))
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
            first = max(0, min(self.selected - 1, max(0, len(self.worlds) - 3)))
            for row, rect in enumerate(self.card_rects):
                index = first + row
                if rect.collidepoint(point) and index < len(self.worlds):
                    self.selected = index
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
            data = self.saves.load(world_id, 0 if slot == 4 else slot)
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

    @staticmethod
    def _panel(surface: pygame.Surface, rect: pygame.Rect, fill: str = "panel",
               border: str = "line", width: int = 1, radius: int = 8) -> None:
        shadow = pygame.Rect(rect.x, rect.y + 3, rect.w, rect.h)
        pygame.draw.rect(surface, (5, 10, 17), shadow, border_radius=radius)
        pygame.draw.rect(surface, rgb(fill), rect, border_radius=radius)
        pygame.draw.rect(surface, rgb(border), rect, width, border_radius=radius)

    def _draw_logo(self, canvas: pygame.Surface) -> None:
        pygame.draw.polygon(canvas, rgb("cyan"), [(20, 12), (31, 22), (20, 32), (9, 22)])
        pygame.draw.polygon(canvas, rgb("aqua"), [(20, 16), (26, 22), (20, 28), (14, 22)])
        pygame.draw.line(canvas, rgb("white"), (20, 16), (20, 28), 1)
        self.app.ui_font_brand.draw(canvas, "OMNYX", 40, 13)
        self.app.ui_font_dim.draw(canvas, "WORLDS, WITHOUT LIMITS", 112, 22)

    def _draw_hero(self, canvas: pygame.Surface) -> None:
        rect = pygame.Rect(344, 112, 282, 156)
        world = self.current
        if world is None:
            self._panel(canvas, rect, "panel", "line", 1, 10)
            return
        cover = self.covers.get(world.manifest.id, self.fallback_cover)
        canvas.blit(cover, rect.topleft)
        pygame.draw.rect(canvas, (7, 14, 23), rect, 1, border_radius=9)

        # Dark title-safe scrim and small editorial labels.
        scrim = pygame.Surface((282, 156), pygame.SRCALPHA)
        pygame.draw.rect(scrim, (7, 14, 23, 108), (0, 0, 148, 156))
        pygame.draw.rect(scrim, (7, 14, 23, 36), (0, 0, 282, 156))
        canvas.blit(scrim, rect.topleft)

        self.app.ui_font_dim.draw(canvas, "FEATURED WORLD", 359, 124)
        title = world.manifest.title.upper()[:19]
        self.app.ui_font_big.draw(canvas, title, 359, 143)
        pygame.draw.line(canvas, rgb("cyan"), (359, 164), (422, 164), 2)
        self.app.ui_font_dim.draw(canvas, f"VERSION {world.manifest.version}"[:23], 359, 174)
        blurb = world.manifest.blurb or "A new world is ready to explore."
        words = blurb.split()
        lines: list[str] = []
        current = ""
        for word in words:
            candidate = (current + " " + word).strip()
            if self.app.ui_font_dim.measure(candidate)[0] > 170 and current:
                lines.append(current)
                current = word
            else:
                current = candidate
        if current:
            lines.append(current)
        for index, line in enumerate(lines[:2]):
            self.app.ui_font_dim.draw(canvas, line, 359, 190 + index * 11)

        self._panel(canvas, self.play_rect, "teal" if self.play_rect.collidepoint(self.mouse) else "panel_hi",
                    "cyan" if self.play_rect.collidepoint(self.mouse) else "aqua", 2, 7)
        self.app.ui_font.draw_centred(canvas, "PLAY WORLD  >", self.play_rect.centerx, self.play_rect.y + 11)

    def draw(self, canvas: pygame.Surface) -> None:
        canvas.blit(self.backdrop, (0, 0))

        # Top navigation bar.
        pygame.draw.rect(canvas, (8, 16, 27), (0, 0, 640, 52))
        pygame.draw.line(canvas, rgb("line"), (0, 51), (640, 51), 1)
        self._draw_logo(canvas)
        self._panel(canvas, pygame.Rect(526, 14, 98, 24), "panel", "line", 1, 12)
        pygame.draw.circle(canvas, rgb("ok"), (540, 26), 3)
        self.app.ui_font_dim.draw(canvas, "OFFLINE READY", 549, 22)

        # Navigation rail.
        pygame.draw.rect(canvas, (9, 18, 29), (0, 52, 126, 308))
        pygame.draw.line(canvas, rgb("line"), (125, 52), (125, 360), 1)
        self.app.ui_font_dim.draw(canvas, "YOUR SPACE", 15, 72)
        nav = (("O", "HOME", 96, True), ("L", "LIBRARY", 132, False))
        for icon, label, y, active in nav:
            rect = pygame.Rect(9, y - 7, 108, 30)
            if active:
                self._panel(canvas, rect, "panel_hi", "teal", 1, 6)
                pygame.draw.rect(canvas, rgb("cyan"), (9, y - 1, 3, 16), border_radius=2)
            self.app.ui_font.draw(canvas, icon, 20, y)
            self.app.ui_font.draw(canvas, label, 39, y)
        self.app.ui_font_dim.draw(canvas, "INSTALLED", 15, 190)
        self.app.ui_font_big.draw(canvas, f"{len(self.worlds):02d}", 15, 207)
        self.app.ui_font_dim.draw(canvas, "WORLDS", 42, 211)
        pygame.draw.line(canvas, rgb("line"), (15, 238), (110, 238), 1)
        self.app.ui_font_dim.draw(canvas, "OMNYX ENGINE", 15, 255)
        self.app.ui_font_dim.draw(canvas, "BUILD 0.1", 15, 270)
        self.app.ui_font_dim.draw(canvas, "F11  FULLSCREEN", 15, 329)

        # Main library header.
        self.app.ui_font_big.draw(canvas, "YOUR LIBRARY", 144, 67)
        self.app.ui_font_dim.draw(canvas, "Choose a world and continue your journey.", 146, 88)
        self._panel(canvas, pygame.Rect(536, 66, 88, 23), "panel", "line", 1, 11)
        self.app.ui_font_dim.draw_centred(canvas, f"{len(self.worlds)} INSTALLED", 580, 74)

        if not self.worlds:
            self._panel(canvas, pygame.Rect(144, 112, 482, 156), "panel", "line", 1, 10)
            self.app.ui_font_big.draw(canvas, "NOTHING INSTALLED YET", 165, 150)
            self.app.ui_font_dim.draw(canvas, "Your installed worlds will appear here.", 165, 177)
        else:
            first = max(0, min(self.selected - 1, max(0, len(self.worlds) - 3)))
            for row, world in enumerate(self.worlds[first:first + 3]):
                index = first + row
                rect = self.card_rects[row]
                active = index == self.selected
                hovered = rect.collidepoint(self.mouse)
                fill = "panel_hi" if active else ("panel" if hovered else "night")
                border = "cyan" if active else ("teal" if hovered else "line")
                self._panel(canvas, rect, fill, border, 2 if active else 1, 7)
                pygame.draw.rect(canvas, rgb("cyan" if active else "stone"),
                                 (rect.x + 8, rect.y + 9, 3, 25), border_radius=2)
                pygame.draw.rect(canvas, rgb("teal"), (rect.x + 19, rect.y + 10, 24, 24), border_radius=5)
                pygame.draw.circle(canvas, rgb("aqua" if active else "mist"), (rect.x + 31, rect.y + 22), 7, 1)
                pygame.draw.circle(canvas, rgb("gold"), (rect.x + 31, rect.y + 22), 2)
                self.app.ui_font.draw(canvas, world.manifest.title[:19], rect.x + 51, rect.y + 9)
                self.app.ui_font_dim.draw(canvas, f"INSTALLED  •  V{world.manifest.version}"[:23], rect.x + 51, rect.y + 25)

            self._draw_hero(canvas)

            # Save slots as compact, readable cards.
            self.app.ui_font_big.draw(canvas, "SAVE DATA", 144, 275)
            self.app.ui_font_dim.draw(canvas, "SELECT A SLOT", 234, 280)
            for index, rect in enumerate(self.slot_rects):
                slot = index + 1
                active = self.slot == slot
                hovered = rect.collidepoint(self.mouse)
                self._panel(canvas, rect, "panel_hi" if active else "panel",
                            "cyan" if active else ("teal" if hovered else "line"),
                            2 if active else 1, 6)
                label = "AUTOSAVE" if slot == 4 else f"SLOT {slot}"
                self.app.ui_font.draw(canvas, label, rect.x + 8, rect.y + 6)
                info = self.slot_summaries.get(self.current.manifest.id, [None] * 4)[index]
                if info is None:
                    self.app.ui_font_dim.draw(canvas, "NEW JOURNEY", rect.x + 8, rect.y + 23)
                elif info.get("corrupt"):
                    self.app.ui_font_dim.draw(canvas, "SAVE ISSUE", rect.x + 8, rect.y + 23)
                else:
                    self.app.ui_font_dim.draw(canvas, str(info.get("map", "UNKNOWN"))[:13], rect.x + 8, rect.y + 22)
                    self.app.ui_font_dim.draw(canvas, format_playtime(info.get("playtime", 0)), rect.x + 8, rect.y + 33)

        # Footer / toast.
        pygame.draw.line(canvas, rgb("line"), (144, 345), (626, 345), 1)
        if self.message_timer > 0:
            self.app.ui_font_dim.draw(canvas, self.message[:74], 146, 349)
        else:
            self.app.ui_font_dim.draw(canvas, "F11 FULLSCREEN     ESC QUIT     CLICK A WORLD TO SELECT", 146, 349)
