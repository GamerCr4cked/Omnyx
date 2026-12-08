"""Keyboard state with edge detection.

`down()` is the held state, `hit()` is true only on the frame a key went down.
Scenes read this instead of touching pygame events directly, which keeps input
remappable later.
"""

from __future__ import annotations

import pygame


class Input:
    __slots__ = ("_held", "_pressed", "_released")

    def __init__(self) -> None:
        self._held: set[int] = set()
        self._pressed: set[int] = set()
        self._released: set[int] = set()

    # -- lifecycle -------------------------------------------------------------
    def handle(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN:
            if event.key not in self._held:
                self._pressed.add(event.key)
            self._held.add(event.key)
        elif event.type == pygame.KEYUP:
            self._held.discard(event.key)
            self._released.add(event.key)

    def end_frame(self) -> None:
        """Clear edge state. Call once per rendered frame, after updates."""
        self._pressed.clear()
        self._released.clear()

    def clear(self) -> None:
        """Drop everything — use when focus is lost so keys do not stick."""
        self._held.clear()
        self._pressed.clear()
        self._released.clear()

    # -- queries ---------------------------------------------------------------
    def down(self, *keys: int) -> bool:
        return any(k in self._held for k in keys)

    def hit(self, *keys: int) -> bool:
        return any(k in self._pressed for k in keys)

    def released(self, *keys: int) -> bool:
        return any(k in self._released for k in keys)

    def any_down(self) -> bool:
        return bool(self._held)

    # -- helpers for the common axes ------------------------------------------
    def axis(self) -> tuple[int, int]:
        """(-1..1, -1..1) from arrows and WASD. Later input has no priority yet."""
        dx = dy = 0
        if self.down(pygame.K_LEFT, pygame.K_a):
            dx -= 1
        if self.down(pygame.K_RIGHT, pygame.K_d):
            dx += 1
        if self.down(pygame.K_UP, pygame.K_w):
            dy -= 1
        if self.down(pygame.K_DOWN, pygame.K_s):
            dy += 1
        return dx, dy
