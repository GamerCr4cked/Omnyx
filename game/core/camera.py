"""Camera: smooth follow, pixel snap, hard clamp to the map.

Small maps are centred in the viewport instead of clamped, which is what makes
a house interior sit still in the middle of the screen.
"""

from __future__ import annotations

CAMERA_LERP = 0.15


class Camera:
    __slots__ = ("view_w", "view_h", "map_w", "map_h", "x", "y")

    def __init__(self, view_w: int, view_h: int) -> None:
        self.view_w = view_w
        self.view_h = view_h
        self.map_w = view_w
        self.map_h = view_h
        self.x = 0.0
        self.y = 0.0

    def set_bounds(self, map_w: int, map_h: int) -> None:
        self.map_w = map_w
        self.map_h = map_h

    # -- target ---------------------------------------------------------------
    def _target_for(self, centre_x: float, centre_y: float) -> tuple[float, float]:
        x = centre_x - self.view_w / 2
        y = centre_y - self.view_h / 2

        if self.map_w <= self.view_w:
            x = (self.map_w - self.view_w) / 2
        else:
            x = min(max(x, 0.0), float(self.map_w - self.view_w))

        if self.map_h <= self.view_h:
            y = (self.map_h - self.view_h) / 2
        else:
            y = min(max(y, 0.0), float(self.map_h - self.view_h))

        return x, y

    def follow(self, centre_x: float, centre_y: float, dt: float) -> None:
        """Ease toward the target. dt-stable at any frame rate."""
        target_x, target_y = self._target_for(centre_x, centre_y)
        # Turn the per-frame factor into a per-second one.
        t = 1.0 - (1.0 - CAMERA_LERP) ** (dt * 60.0)
        self.x += (target_x - self.x) * t
        self.y += (target_y - self.y) * t

    def snap(self, centre_x: float, centre_y: float) -> None:
        self.x, self.y = self._target_for(centre_x, centre_y)

    def clamp(self) -> None:
        self.x, self.y = self._target_for(
            self.x + self.view_w / 2,
            self.y + self.view_h / 2,
        )

    # -- rendering ------------------------------------------------------------
    @property
    def pixel_x(self) -> int:
        return int(round(self.x))

    @property
    def pixel_y(self) -> int:
        return int(round(self.y))
