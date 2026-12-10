"""Application shell: window, aspect-correct canvas, fixed loop and scenes.

Scenes draw to a 640x360 logical canvas. The canvas is fitted to the available
window area without cropping or stretching, including non-integer fullscreen
scales, so the game uses the entire display while retaining its 16:9 layout.
"""
from __future__ import annotations

import pygame

from . import log
from .font import Font
from .input import Input
from .loop import FixedStep
from .palette import rgb
from .scene import Scene
from .ui_font import UiFont

CANVAS_W, CANVAS_H = 640, 360
WINDOW_W, WINDOW_H = 1280, 720
FPS = 60
TITLE = "Omnyx"
MIN_WINDOW = (960, 540)


def fit_viewport(window_size: tuple[int, int]) -> tuple[tuple[int, int], tuple[int, int], float]:
    """Return fitted render size, centred offset and uniform scale."""
    win_w, win_h = max(1, int(window_size[0])), max(1, int(window_size[1]))
    scale = min(win_w / CANVAS_W, win_h / CANVAS_H)
    draw_w = max(1, min(win_w, round(CANVAS_W * scale)))
    draw_h = max(1, min(win_h, round(CANVAS_H * scale)))
    return (draw_w, draw_h), ((win_w - draw_w) // 2, (win_h - draw_h) // 2), scale


class App:
    def __init__(self, selftest_frames: int = 0, screenshot_path: str = "") -> None:
        pygame.init()
        pygame.display.set_caption(TITLE)
        self.windowed_size = (WINDOW_W, WINDOW_H)
        self.fullscreen = False
        self.window = pygame.display.set_mode(self.windowed_size, pygame.RESIZABLE)
        self.canvas = pygame.Surface((CANVAS_W, CANVAS_H)).convert()

        self.render_scale = 2.0
        self.viewport_size = (WINDOW_W, WINDOW_H)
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

        self.font = Font(rgb("bone"), 1)
        self.font_big = Font(rgb("white"), 2)
        self.font_huge = Font(rgb("gold"), 4)
        self.font_dim = Font(rgb("muted"), 1)
        self.ui_font = UiFont(rgb("bone"), 12)
        self.ui_font_big = UiFont(rgb("white"), 16, bold=True)
        self.ui_font_dim = UiFont(rgb("muted"), 10)
        self.ui_font_brand = UiFont(rgb("aqua"), 22, bold=True)
        self._compute_scale()

        log.info(
            "omnyx core up | canvas %dx%d | window %dx%d",
            CANVAS_W, CANVAS_H, *self.window.get_size(),
        )

    def set_scene(self, scene: Scene) -> None:
        if self.scene is not None:
            self.scene.on_exit()
        self.scene = scene
        scene.on_enter()
        log.info("scene -> %s", type(scene).__name__)

    def toggle_fullscreen(self) -> None:
        """Switch display mode while preserving the last windowed dimensions."""
        self.fullscreen = not self.fullscreen
        if self.fullscreen:
            self.windowed_size = self.window.get_size()
            self.window = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
        else:
            width = max(MIN_WINDOW[0], self.windowed_size[0])
            height = max(MIN_WINDOW[1], self.windowed_size[1])
            self.window = pygame.display.set_mode((width, height), pygame.RESIZABLE)
        self._compute_scale()
        log.info("display mode -> %s (%dx%d)", "fullscreen" if self.fullscreen else "windowed", *self.window.get_size())

    def run(self) -> None:
        try:
            while self.running:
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
            self._fps = instant if self._fps == 0.0 else self._fps * 0.9 + instant * 0.1

    def _pump_events(self) -> None:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False
                continue

            if event.type == pygame.VIDEORESIZE and not self.fullscreen:
                self.windowed_size = (
                    max(MIN_WINDOW[0], event.w),
                    max(MIN_WINDOW[1], event.h),
                )
                self.window = pygame.display.set_mode(self.windowed_size, pygame.RESIZABLE)
                self._compute_scale()
                continue

            if event.type == pygame.WINDOWFOCUSLOST:
                self.input.clear()
                continue

            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_F11 or (
                    event.key in (pygame.K_RETURN, pygame.K_KP_ENTER)
                    and event.mod & pygame.KMOD_ALT
                ):
                    self.toggle_fullscreen()
                    continue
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

        if self.screenshot_path and self.selftest_frames and self.frames == self.selftest_frames - 1:
            pygame.image.save(self.canvas, self.screenshot_path)

        self.window.fill(rgb("ink"))
        scaled = pygame.transform.scale(self.canvas, self.viewport_size)
        self.window.blit(scaled, self.offset)
        pygame.display.flip()

    def _compute_scale(self) -> None:
        self.viewport_size, self.offset, self.render_scale = fit_viewport(self.window.get_size())

    def window_to_canvas(self, position: tuple[int, int]) -> tuple[int, int]:
        """Map window-space pointer coordinates into the logical canvas."""
        x, y = position
        view_w, view_h = self.viewport_size
        return (
            int((x - self.offset[0]) * CANVAS_W / max(1, view_w)),
            int((y - self.offset[1]) * CANVAS_H / max(1, view_h)),
        )

    def _draw_debug(self) -> None:
        lines = [
            f"FPS {self._fps:4.0f}",
            f"FRAME {self._frame_ms:5.2f} MS",
            f"CANVAS {CANVAS_W}X{CANVAS_H}",
            f"WINDOW {self.window.get_width()}X{self.window.get_height()}",
            f"SCALE {self.render_scale:.2f}X",
            f"VIEW {self.viewport_size[0]}X{self.viewport_size[1]}",
            f"STEPS {self.stepper.steps_last_frame}",
            f"SCENE {type(self.scene).__name__.upper() if self.scene else 'NONE'}",
        ]
        if self.scene is not None:
            lines.extend(self.scene.debug_lines())
        pad = 4
        width = max(self.font.measure(line)[0] for line in lines) + pad * 2
        height = len(lines) * self.font.line_height + pad * 2
        panel = pygame.Surface((width, height), pygame.SRCALPHA)
        panel.fill((5, 9, 16, 205))
        self.canvas.blit(panel, (6, 6))
        for index, line in enumerate(lines):
            self.font.draw(self.canvas, line, 6 + pad, 6 + pad + index * self.font.line_height)
