"""Test support. Headless pygame, one shared display surface."""

from __future__ import annotations

import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame  # noqa: E402


def boot_pygame() -> None:
    if not pygame.get_init():
        pygame.init()
    if pygame.display.get_surface() is None:
        pygame.display.set_mode((640, 360))


class FakeInput:
    def __init__(self) -> None:
        self.axis_value = (0, 0)
        self.hit_keys: set[int] = set()

    def axis(self) -> tuple[int, int]:
        return self.axis_value

    def hit(self, *keys: int) -> bool:
        return any(key in self.hit_keys for key in keys)


class FakeApp:
    """Enough of the app for scene updates. Drawing is not exercised."""

    def __init__(self) -> None:
        self.input = FakeInput()
