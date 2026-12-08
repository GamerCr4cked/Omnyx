"""Fixed-timestep accumulator.

Updates always run at exactly `1/fps` seconds, whatever the monitor does. If the
machine falls behind, at most `max_steps` catch-up ticks run and the remaining
backlog is dropped — better to lose time than to spiral.
"""

from __future__ import annotations

from typing import Callable

MAX_FRAME_TIME = 0.25  # never accept a delta larger than this (debugger pauses)


class FixedStep:
    __slots__ = ("step", "max_steps", "_acc", "ticks", "steps_last_frame", "dropped")

    def __init__(self, fps: int = 60, max_steps: int = 5) -> None:
        self.step = 1.0 / fps
        self.max_steps = max_steps
        self._acc = 0.0
        self.ticks = 0
        self.steps_last_frame = 0
        self.dropped = 0

    def advance(self, dt: float, update: Callable[[float], None]) -> int:
        """Consume `dt` seconds, calling update(step) as many times as needed."""
        if dt > MAX_FRAME_TIME:
            dt = MAX_FRAME_TIME

        self._acc += dt
        steps = 0
        while self._acc >= self.step and steps < self.max_steps:
            update(self.step)
            self._acc -= self.step
            steps += 1
            self.ticks += 1

        if self._acc >= self.step:
            # Behind by more than we are willing to catch up on.
            self.dropped += int(self._acc / self.step)
            self._acc = 0.0

        self.steps_last_frame = steps
        return steps
