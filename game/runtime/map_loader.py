"""Turning SDK map data into the runtime's collision-and-doors view."""

from __future__ import annotations

from ..sdk.schema import MapData, MapObject


class GameMap:
    """A loaded map, ready to query.

    Collision is a flat bytearray so the hot path is one index and one compare.
    """

    __slots__ = ("data", "width", "height", "collision", "doors")

    def __init__(self, data: MapData) -> None:
        self.data = data
        self.width = data.width
        self.height = data.height
        self.collision = bytearray(data.collision)
        self.doors: dict[tuple[int, int], MapObject] = {}
        for obj in data.objects_of("door"):
            self.doors[(obj.x, obj.y)] = obj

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
