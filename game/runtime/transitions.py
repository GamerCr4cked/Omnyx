"""Screen fades for map transitions.

The fade owns its own time. The scene asks it to begin, and gets told once when
the screen has gone fully black — that is the moment to swap maps, while nobody
can see the pop.
"""

from __future__ import annotations

import pygame

OUT_TIME = 0.18
IN_TIME = 0.22


class Fade:
    __slots__ = ("phase", "timer", "out_time", "in_time", "colour")

    def __init__(self, out_time: float = OUT_TIME, in_time: float = IN_TIME) -> None:
        self.phase = "idle"  # idle | out | in
        self.timer = 0.0
        self.out_time = out_time
        self.in_time = in_time
        self.colour = (0, 0, 0)

    @property
    def busy(self) -> bool:
        return self.phase != "idle"

    def begin(self) -> None:
        if self.phase == "idle":
            self.phase = "out"
            self.timer = 0.0

    def advance(self, dt: float) -> bool:
        """Tick the fade. Returns True exactly once, on reaching full black."""
        self.timer += dt
        if self.phase == "out" and self.timer >= self.out_time:
            self.phase = "in"
            self.timer = 0.0
            return True
        if self.phase == "in" and self.timer >= self.in_time:
            self.phase = "idle"
            self.timer = 0.0
        return False

    def alpha(self) -> int:
        if self.phase == "out":
            t = min(1.0, self.timer / self.out_time)
            return int(255 * t)
        if self.phase == "in":
            t = min(1.0, self.timer / self.in_time)
            return int(255 * (1.0 - t))
        return 0

    def draw(self, canvas: pygame.Surface) -> None:
        alpha = self.alpha()
        if alpha <= 0:
            return
        shade = pygame.Surface(canvas.get_size(), pygame.SRCALPHA)
        shade.fill((*self.colour, alpha))
        canvas.blit(shade, (0, 0))
