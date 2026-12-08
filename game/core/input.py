"""Keyboard state with edge detection.

`down()` is the held state, `hit()` is true only on the frame a key went down.
Scenes read this instead of touching pygame events directly, which keeps input
remappable later.
"""

from __future__ import annotations

import pygame


class Input:
    __slots__ = ("_held", "_pressed", "_released", "_order", "_seq")

    def __init__(self) -> None:
        self._held: set[int] = set()
        self._pressed: set[int] = set()
        self._released: set[int] = set()
        self._order: dict[int, int] = {}
        self._seq = 0

    # -- lifecycle -------------------------------------------------------------
    def handle(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN:
            if event.key not in self._held:
                self._pressed.add(event.key)
            self._held.add(event.key)
            self._seq += 1
            self._order[event.key] = self._seq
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
        self._order.clear()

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
        """(-1..1, -1..1) from arrows and WASD.

        When keys on both axes are held, the axis pressed most recently wins.
        That gives clean 4-way movement without diagonal sliding.
        """
        left = self.down(pygame.K_LEFT, pygame.K_a)
        right = self.down(pygame.K_RIGHT, pygame.K_d)
        up = self.down(pygame.K_UP, pygame.K_w)
        down = self.down(pygame.K_DOWN, pygame.K_s)

        dx = int(right) - int(left)
        dy = int(down) - int(up)
        if dx == 0 or dy == 0:
            return dx, dy

        x_keys = []
        if left:
            x_keys.append(pygame.K_LEFT)
            x_keys.append(pygame.K_a)
        if right:
            x_keys.append(pygame.K_RIGHT)
            x_keys.append(pygame.K_d)
        y_keys = []
        if up:
            y_keys.append(pygame.K_UP)
            y_keys.append(pygame.K_w)
        if down:
            y_keys.append(pygame.K_DOWN)
            y_keys.append(pygame.K_s)

        newest_x = max(self._order.get(k, 0) for k in x_keys)
        newest_y = max(self._order.get(k, 0) for k in y_keys)
        return (dx, 0) if newest_x >= newest_y else (0, dy)
