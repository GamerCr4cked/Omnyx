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
        "resolved", "decor_overrides", "anchors",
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
        self.anchors: dict[str, MapObject] = {}
        for obj in data.objects_of("dream_anchor"):
            self.anchors[obj.id] = obj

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

    def apply_dream_actions(self, actions: list, renderer: "MapRenderer" | None = None) -> list[tuple[int, int]]:
        """Apply queued dream actions to this map.
        
        Returns the list of tiles that changed for rendering updates.
        """
        from .instincts import resolve_object
        changed_tiles: list[tuple[int, int]] = []
        
        for action in actions:
            anchor = self.anchors.get(action.anchor_id)
            if anchor is None:
                continue
            
            # Find the real object this anchor points to
            real_obj = self.data.objects_of("door")
            for obj in self.data.objects:
                if obj.id == anchor.get("real_object"):
                    real_obj = obj
                    break
            else:
                continue
            
            # Apply the action
            if action.action == "open":
                # Open a door/seal - clear collision and update decor
                real_obj.data["removes_collision"] = True
                real_obj.data["becomes"] = real_obj.data.get("becomes", "")
                changed = resolve_object(self, real_obj)
                changed_tiles.extend(changed)
                
            elif action.action == "reveal":
                # Reveal hidden information - could add a flag or reveal a false wall
                if real_obj.type == "false_wall":
                    real_obj.data["removes_collision"] = True
                    real_obj.data["becomes"] = real_obj.data.get("becomes", "grass_tall")
                    changed = resolve_object(self, real_obj)
                    changed_tiles.extend(changed)
                    
            elif action.action == "repair":
                # Repair a bridge - add stepping stones or clear water
                real_obj.data["removes_collision"] = False
                real_obj.data["becomes"] = real_obj.data.get("becomes", "path")
                changed = resolve_object(self, real_obj)
                changed_tiles.extend(changed)
                
            elif action.action == "read":
                # Read is informational - could set a flag or trigger dialogue
                # The "data" field on the action can carry narrative content
                pass
            
            # If permanent, mark the anchor as resolved so it can't be used again
            if action.permanent:
                self.resolved.add(action.anchor_id)
        
        # Update renderer if provided
        if renderer:
            for tx, ty in changed_tiles:
                renderer.redraw_tile(tx, ty)
                
        return changed_tiles
