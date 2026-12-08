"""Scene base class.

A scene owns one screen of the game: the hub, a world, a menu, a cutscene.
The app runs exactly one at a time and swaps them through `App.set_scene`.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import pygame

if TYPE_CHECKING:  # pragma: no cover
    from .app import App


class Scene:
    __slots__ = ("app",)

    def __init__(self, app: "App") -> None:
        self.app = app

    # -- lifecycle -------------------------------------------------------------
    def on_enter(self) -> None:
        """Called when the scene becomes active."""

    def on_exit(self) -> None:
        """Called when another scene replaces this one."""

    # -- frame -----------------------------------------------------------------
    def handle(self, event: pygame.event.Event) -> None:
        """Raw pygame event. Prefer `self.app.input` for keyboard state."""

    def update(self, dt: float) -> None:
        """Fixed-timestep update. dt is always 1/60 here."""

    def draw(self, canvas: pygame.Surface) -> None:
        """Draw into the 640x360 canvas. Never touch the window."""

    def debug_lines(self) -> tuple[str, ...]:
        """Extra lines for the F3 overlay. Scene-specific, optional."""
        return ()
