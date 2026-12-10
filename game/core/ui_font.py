"""Crisp antialiased system typography for desktop-facing UI surfaces."""
from __future__ import annotations

import pygame


class UiFont:
    """Small pygame.font wrapper with the drawing API used by Omnyx scenes."""

    __slots__ = ("colour", "size", "bold", "line_height", "_font", "_cache")

    def __init__(
        self,
        colour: tuple[int, int, int],
        size: int = 12,
        bold: bool = False,
        family: str = "Segoe UI",
    ) -> None:
        self.colour = colour
        self.size = max(8, int(size))
        self.bold = bool(bold)
        self._font = pygame.font.SysFont(family, self.size, bold=self.bold)
        self.line_height = self._font.get_linesize()
        self._cache: dict[str, pygame.Surface] = {}

    def _surface(self, text: str) -> pygame.Surface:
        value = str(text)
        surface = self._cache.get(value)
        if surface is None:
            surface = self._font.render(value, True, self.colour)
            self._cache[value] = surface
        return surface

    def measure(self, text: str) -> tuple[int, int]:
        return self._font.size(str(text))

    def draw(self, surface: pygame.Surface, text: str, x: int, y: int) -> int:
        rendered = self._surface(text)
        surface.blit(rendered, (int(x), int(y)))
        return int(x) + rendered.get_width()

    def draw_centred(self, surface: pygame.Surface, text: str, cx: int, y: int) -> None:
        rendered = self._surface(text)
        surface.blit(rendered, (int(cx) - rendered.get_width() // 2, int(y)))

    def draw_right(self, surface: pygame.Surface, text: str, right: int, y: int) -> None:
        rendered = self._surface(text)
        surface.blit(rendered, (int(right) - rendered.get_width(), int(y)))

    def render(self, text: str) -> pygame.Surface:
        return self._surface(text).copy()
