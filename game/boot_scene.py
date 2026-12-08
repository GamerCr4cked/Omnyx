"""Boot scene — the M0 proof that the shell runs.

Not a menu yet. It exists to demonstrate four things at once: the palette, the
bitmap font at three scales, integer canvas scaling, and that the fixed-step
clock is actually driving animation.
"""

from __future__ import annotations

import math

import pygame

from .core.palette import rgb
from .core.scene import Scene

SWATCHES = ("ember", "flame", "gold", "honey", "leaf", "fern", "ice", "sea", "rose")
HORIZON_Y = 124


class BootScene(Scene):
    __slots__ = ("time",)

    def __init__(self, app) -> None:
        super().__init__(app)
        self.time = 0.0

    def update(self, dt: float) -> None:
        self.time += dt

    def draw(self, canvas: pygame.Surface) -> None:
        app = self.app

        # Sky: three bands, darkest at the top.
        canvas.fill(rgb("night"))
        pygame.draw.rect(canvas, rgb("void"), pygame.Rect(0, 0, 640, 62))
        pygame.draw.rect(canvas, rgb("ink"), pygame.Rect(0, 0, 640, 30))

        # Ground.
        pygame.draw.rect(canvas, rgb("slate"), pygame.Rect(0, HORIZON_Y, 640, 360 - HORIZON_Y))
        for y in range(HORIZON_Y + 12, 360, 12):
            pygame.draw.line(canvas, rgb("stone"), (0, y), (640, y))

        # Title.
        app.font_huge.draw_centred(canvas, "OMNYX", 320, 52)
        pygame.draw.rect(canvas, rgb("ember"), pygame.Rect(196, 88, 248, 1))
        app.font.draw_centred(canvas, "ONE PROGRAM, EVERY KIND OF WORLD", 320, 96)

        # Palette strip.
        cell, gap = 20, 4
        total = len(SWATCHES) * (cell + gap) - gap
        x = 320 - total // 2
        for name in SWATCHES:
            pygame.draw.rect(canvas, rgb(name), pygame.Rect(x, 140, cell, 8))
            x += cell + gap

        # A spark walking the horizon — proves the clock and the fixed step.
        travel = (self.time % 4.0) / 4.0
        spark_x = int(-4 + travel * 648)
        bob = int(math.sin(self.time * 3.0) * 2)
        pygame.draw.circle(canvas, rgb("ember"), (spark_x, HORIZON_Y + bob), 3)
        pygame.draw.circle(canvas, rgb("gold"), (spark_x, HORIZON_Y + bob), 1)

        # Footer.
        app.font_dim.draw_centred(canvas, "M0 - SCAFFOLD", 320, 320)
        app.font_dim.draw_centred(canvas, "F3 DEBUG", 320, 332)
