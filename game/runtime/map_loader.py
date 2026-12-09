"""Turning SDK map data into the runtime's collision-and-doors view."""

from __future__ import annotations

from ..sdk.schema import MapData, MapObject


class GameMap:
    """A loaded map, ready to query.

    Collision is a flat bytearray so the hot path is one index and one compare.
    Objects that instincts resolve mutate this instance; the source JSON is
    never touched, so leaving and re-entering restores the map.
    """

    __slots__ = (
        "data", "width", "height", "collision", "doors",
        "resolved", "decor_overrides",
    )

    def __init__(self, data: MapData) -> None:
        self.data = data
        self.width = data.width
        self.height = data.height
        self.collision = bytearray(data.collision)
        self.doors: dict[tuple[int, int], MapObject] = {}
        for obj in data.objects_of("door"):
            self.doors[(obj.x, obj.y)] = obj
        self.resolved: set[str] = set()
        self.decor_overrides: dict[tuple[int, int], int] = {}

    @property
    def pixel_width(self) -> int:
        return self.width * self.data.tile

    @property
    def pixel_height(self) -> int:
        return self.height * self.data.tile

    def in_bounds(self, tx: int, ty: int) -> bool:
        return 0 <= tx < self.width and 0 <= ty < self.height

    def blocked(self, tx: int, ty: int) -> bool:
        if not (0 <= tx < self.width and 0 <= ty < self.height):
            return True
        return self.collision[ty * self.width + tx] != 0

    def door_at(self, tx: int, ty: int) -> MapObject | None:
        return self.doors.get((tx, ty))

    def object_at(self, tx: int, ty: int, kind: str = "") -> MapObject | None:
        for obj in self.data.objects:
            if obj.x <= tx < obj.x + obj.w and obj.y <= ty < obj.y + obj.h:
                if not kind or obj.type == kind:
                    return obj
        return None

    # -- mutation --------------------------------------------------------------
    def mutate_object(self, obj: MapObject) -> list[tuple[int, int]]:
        """Apply an object's resolved state: clear collision, swap its decor.

        Returns the tiles that changed so the renderer can patch them.
        """
        self.resolved.add(obj.id)
        changed: list[tuple[int, int]] = []

        if obj.get("removes_collision", True):
            for ty in range(obj.y, obj.y + obj.h):
                for tx in range(obj.x, obj.x + obj.w):
                    if 0 <= tx < self.width and 0 <= ty < self.height:
                        self.collision[ty * self.width + tx] = 0

        if "becomes" in obj.data:
            name = str(obj.get("becomes", ""))
            value = -1 if not name else self._palette_index(name)
            for ty in range(obj.y, obj.y + obj.h):
                for tx in range(obj.x, obj.x + obj.w):
                    if 0 <= tx < self.width and 0 <= ty < self.height:
                        self.decor_overrides[(tx, ty)] = value

        for ty in range(obj.y, obj.y + obj.h):
            for tx in range(obj.x, obj.x + obj.w):
                if 0 <= tx < self.width and 0 <= ty < self.height:
                    changed.append((tx, ty))
        return changed

    def decor_value(self, tx: int, ty: int) -> int:
        override = self.decor_overrides.get((tx, ty))
        if override is not None:
            return override
        return self.data.decor[ty * self.width + tx]

    def _palette_index(self, name: str) -> int:
        try:
            return self.data.palette.index(name)
        except ValueError:
            raise KeyError(
                f"map '{self.data.id}' has no palette entry '{name}'"
            ) from None
