"""Application shell: window, canvas, fixed loop, scene stack, debug overlay.

Owns nothing about any world. Everything the player sees is a Scene drawing into
the 640x360 canvas; the app scales that canvas to the window with nearest
neighbour so pixel art never blurs.
"""

from __future__ import annotations

import pygame

from . import log
from .font import Font
from .input import Input
from .loop import FixedStep
from .palette import rgb
from .scene import Scene

CANVAS_W, CANVAS_H = 640, 360
WINDOW_W, WINDOW_H = 1280, 720
FPS = 60
TITLE = "Omnyx"
MIN_WINDOW = (320, 180)


class App:
    def __init__(self, selftest_frames: int = 0, screenshot_path: str = "") -> None:
        pygame.init()
        pygame.display.set_caption(TITLE)

        self.window = pygame.display.set_mode((WINDOW_W, WINDOW_H), pygame.RESIZABLE)
        self.canvas = pygame.Surface((CANVAS_W, CANVAS_H)).convert()

        self.render_scale = 2
        self.offset = (0, 0)

        self.input = Input()
        self.stepper = FixedStep(60)
        self.clock = pygame.time.Clock()
        self.scene: Scene | None = None

        self.running = True
        self.debug = False
        self.selftest_frames = selftest_frames
        self.screenshot_path = screenshot_path
        self.frames = 0

        self._fps = 0.0
        self._frame_ms = 0.0

        # UI fonts. Scale is fixed per use; never fractional.
        self.font = Font(rgb("bone"), 1)
        self.font_big = Font(rgb("white"), 2)
        self.font_huge = Font(rgb("gold"), 4)
        self.font_dim = Font(rgb("mist"), 1)

        self._compute_scale()

        log.info("omnyx core up | canvas %dx%d | window %dx%d",
                 CANVAS_W, CANVAS_H, *self.window.get_size())

    # -- scenes ----------------------------------------------------------------
    def set_scene(self, scene: Scene) -> None:
        if self.scene is not None:
            self.scene.on_exit()
        self.scene = scene
        scene.on_enter()
        log.info("scene -> %s", type(scene).__name__)

    # -- main loop -------------------------------------------------------------
    def run(self) -> None:
        try:
            while self.running:
                # Caps the loop and gives an accurate delta in one call.
                dt = self.clock.tick(FPS) / 1000.0

                self._sample_frame(dt)
                self._pump_events()
                self.stepper.advance(dt, self._update)
                self._draw()
                self.input.end_frame()

                self.frames += 1
                if self.selftest_frames and self.frames >= self.selftest_frames:
                    self.running = False
        finally:
            try:
                if self.scene is not None:
                    self.scene.on_exit()
            finally:
                pygame.quit()
                log.info("omnyx stopped after %d frames", self.frames)

    def _sample_frame(self, dt: float) -> None:
        self._frame_ms = dt * 1000.0
        if dt > 0.0:
            instant = 1.0 / dt
            # Smooth so the debug readout is readable, not a strobe.
            self._fps = instant if self._fps == 0.0 else (self._fps * 0.9 + instant * 0.1)

    def _pump_events(self) -> None:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False
                continue

            if event.type == pygame.VIDEORESIZE:
                self.window = pygame.display.set_mode(
                    (max(MIN_WINDOW[0], event.w), max(MIN_WINDOW[1], event.h)),
                    pygame.RESIZABLE,
                )
                self._compute_scale()
                continue

            if event.type == pygame.WINDOWFOCUSLOST:
                self.input.clear()
                continue

            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_F3:
                    self.debug = not self.debug
                    continue
            self.input.handle(event)
            if self.scene is not None:
                self.scene.handle(event)

    def _update(self, dt: float) -> None:
        if self.scene is not None:
            self.scene.update(dt)

    def _draw(self) -> None:
        self.canvas.fill(rgb("void"))
        if self.scene is not None:
            self.scene.draw(self.canvas)
        if self.debug:
            self._draw_debug()

        if (
            self.screenshot_path
            and self.selftest_frames
            and self.frames == self.selftest_frames - 1
        ):
            pygame.image.save(self.canvas, self.screenshot_path)

        self.window.fill(rgb("ink"))
        scaled = pygame.transform.scale(
            self.canvas,
            (CANVAS_W * self.render_scale, CANVAS_H * self.render_scale),
        )
        self.window.blit(scaled, self.offset)
        pygame.display.flip()

    # -- scaling ---------------------------------------------------------------
    def _compute_scale(self) -> None:
        win_w, win_h = self.window.get_size()
        self.render_scale = max(1, min(win_w // CANVAS_W, win_h // CANVAS_H))
        draw_w = CANVAS_W * self.render_scale
        draw_h = CANVAS_H * self.render_scale
        self.offset = ((win_w - draw_w) // 2, (win_h - draw_h) // 2)

    def window_to_canvas(self, position: tuple[int, int]) -> tuple[int, int]:
        """Convert a window-space mouse position into the logical UI canvas."""
        x, y = position
        return (
            (x - self.offset[0]) // max(1, self.render_scale),
            (y - self.offset[1]) // max(1, self.render_scale),
        )

    # -- debug -----------------------------------------------------------------
    def _draw_debug(self) -> None:
        lines = [
            f"FPS {self._fps:4.0f}",
            f"FRAME {self._frame_ms:5.2f} MS",
            f"CANVAS {CANVAS_W}X{CANVAS_H}",
            f"WINDOW {self.window.get_width()}X{self.window.get_height()}",
            f"SCALE X{self.render_scale}",
            f"STEPS {self.stepper.steps_last_frame}",
            f"SCENE {type(self.scene).__name__.upper() if self.scene else 'NONE'}",
        ]
        if self.scene is not None:
            lines.extend(self.scene.debug_lines())
        pad = 4
        width = max(self.font.measure(line)[0] for line in lines) + pad * 2
        height = len(lines) * self.font.line_height + pad * 2

        panel = pygame.Surface((width, height), pygame.SRCALPHA)
        panel.fill((0, 0, 0, 160))
        self.canvas.blit(panel, (6, 6))

        for index, line in enumerate(lines):
            self.font.draw(self.canvas, line, 6 + pad, 6 + pad + index * self.font.line_height)
