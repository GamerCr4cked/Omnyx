"""Build the Arc 2 Thornreach maps from code.

Maps are regenerated rather than hand-painted, matching the existing world
pipeline. Writes the same five maps into both world trees so the Godot runtime
and the Python build stay in step.

    python tools/make_thornreach.py
"""

from __future__ import annotations

import json
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ROOTS = [
    ROOT / "Games" / "exile" / "worlds" / "exile" / "maps",
    ROOT / "worlds" / "exile" / "maps",
]
ATLAS = json.loads(
    (ROOT / "Games" / "exile" / "assets" / "atlas.json").read_text(encoding="utf-8")
)["tiles"]


class Builder:
    def __init__(self, map_id: str, name: str, kind: str, width: int, height: int, fill: str) -> None:
        self.id = map_id
        self.name = name
        self.kind = kind
        self.width = width
        self.height = height
        self.ground = [[fill for _ in range(width)] for _ in range(height)]
        self.decor: list[list[str | None]] = [[None for _ in range(width)] for _ in range(height)]
        self.collision = [[0 for _ in range(width)] for _ in range(height)]
        self.objects: list[dict] = []

    def set_ground(self, x: int, y: int, name: str) -> None:
        if 0 <= x < self.width and 0 <= y < self.height:
            self.ground[y][x] = name

    def set_decor(self, x: int, y: int, name: str | None) -> None:
        if 0 <= x < self.width and 0 <= y < self.height:
            self.decor[y][x] = name

    def block(self, x: int, y: int, value: int = 1) -> None:
        if 0 <= x < self.width and 0 <= y < self.height:
            self.collision[y][x] = value

    def rect(self, x: int, y: int, w: int, h: int, name: str, blocked: bool = False) -> None:
        for ty in range(y, y + h):
            for tx in range(x, x + w):
                self.set_ground(tx, ty, name)
                if blocked:
                    self.block(tx, ty)

    def deco_rect(self, x: int, y: int, w: int, h: int, name: str, blocked: bool = False) -> None:
        for ty in range(y, y + h):
            for tx in range(x, x + w):
                self.set_decor(tx, ty, name)
                if blocked:
                    self.block(tx, ty)

    def add(self, kind: str, object_id: str, x: int, y: int, **data) -> None:
        entry = {"type": kind, "id": object_id, "x": x, "y": y}
        entry.update(data)
        self.objects.append(entry)

    def border_trees(self) -> None:
        for x in range(self.width):
            for y in (0, self.height - 1):
                self.set_decor(x, y, "tree")
                self.block(x, y)
        for y in range(1, self.height - 1):
            for x in (0, self.width - 1):
                self.set_decor(x, y, "tree")
                self.block(x, y)

    def open_tile(self, x: int, y: int) -> bool:
        return (
            0 <= x < self.width
            and 0 <= y < self.height
            and not self.collision[y][x]
            and self.decor[y][x] is None
            and self.ground[y][x] == "grass"
        )

    def scatter(self, seed: str, trees: int, bushes: int, flowers: int) -> None:
        rng = random.Random(seed)
        for _ in range(trees):
            x, y = rng.randrange(1, self.width - 1), rng.randrange(1, self.height - 1)
            if self.open_tile(x, y):
                self.set_decor(x, y, "tree")
                self.block(x, y)
        for _ in range(bushes):
            x, y = rng.randrange(1, self.width - 1), rng.randrange(1, self.height - 1)
            if self.open_tile(x, y):
                self.set_decor(x, y, "bush")
                self.block(x, y)
        for _ in range(flowers):
            x, y = rng.randrange(1, self.width - 1), rng.randrange(1, self.height - 1)
            if self.open_tile(x, y):
                self.set_decor(x, y, "flower")

    def build(self) -> dict:
        used: set[str] = set()
        for row in self.ground:
            used.update(name for name in row if name)
        for row in self.decor:
            used.update(name for name in row if name)
        for obj in self.objects:
            becomes = obj.get("becomes")
            if isinstance(becomes, str) and becomes:
                used.add(becomes)
        unknown = used - set(ATLAS)
        if unknown:
            raise SystemExit(f"unknown tiles in {self.id}: {sorted(unknown)}")

        palette = sorted(used, key=lambda name: ATLAS[name])
        index = {name: i for i, name in enumerate(palette)}
        return {
            "id": self.id,
            "name": self.name,
            "type": self.kind,
            "width": self.width,
            "height": self.height,
            "tile": 32,
            "palette": palette,
            "layers": {
                "ground": [index[name] for row in self.ground for name in row],
                "decor": [-1 if name is None else index[name] for row in self.decor for name in row],
                "collision": [value for row in self.collision for value in row],
            },
            "objects": self.objects,
        }


def build_gate() -> dict:
    b = Builder("thornreach_gate", "Thornreach Gate", "town", 40, 22, "grass")
    b.border_trees()

    b.rect(18, 1, 4, 20, "path")
    b.rect(15, 18, 10, 3, "path")

    # Toll wall with a single open arch.
    for x in range(10, 30):
        if 18 <= x <= 21:
            b.set_ground(x, 1, "path")
            b.set_ground(x, 2, "path")
            b.set_ground(x, 3, "path")
            continue
        b.set_ground(x, 1, "roof")
        b.block(x, 1)
        b.set_ground(x, 2, "wall_ext")
        b.block(x, 2)
        b.set_ground(x, 3, "wall_ext")
        b.block(x, 3)

    b.deco_rect(12, 8, 4, 1, "fence_h", blocked=True)
    b.deco_rect(24, 8, 4, 1, "fence_h", blocked=True)
    b.set_decor(16, 6, "flower")
    b.set_decor(23, 6, "flower")
    b.set_decor(14, 12, "bush")
    b.block(14, 12)
    b.set_decor(25, 12, "bush")
    b.block(25, 12)
    b.scatter("thornreach-gate", trees=16, bushes=8, flowers=14)

    b.add("spawn", "gate_spawn", 19, 18)
    b.add(
        "sign",
        "gate_sign",
        16,
        4,
        text="THORNREACH. Toll one copper. Trade, lodging, burial. The gate closes at dusk and opens when it is paid for.",
    )
    b.add(
        "trigger",
        "gate_arrival",
        17,
        14,
        w=6,
        h=2,
        once_flag="arc2_gate_scene",
        stage="thornreach_arrival",
    )
    b.add(
        "door",
        "gate_to_square",
        19,
        2,
        to_map="thornreach_square",
        to_x=29,
        to_y=36,
        facing="up",
        transition="fade",
    )
    return b.build()


def build_square() -> dict:
    b = Builder("thornreach_square", "Thornreach Square", "town", 60, 40, "grass")
    b.border_trees()

    b.rect(2, 18, 56, 4, "path")
    b.rect(28, 2, 4, 36, "path")
    b.rect(22, 14, 16, 12, "stone_floor")

    # South gate wall.
    for x in range(22, 38):
        if 28 <= x <= 31:
            b.set_ground(x, 37, "path")
            b.set_ground(x, 38, "path")
            continue
        b.set_ground(x, 37, "wall_ext")
        b.block(x, 37)
        b.set_ground(x, 38, "wall_ext")
        b.block(x, 38)

    # Inn: roof, wall, one open door.
    b.rect(8, 6, 10, 3, "roof", blocked=True)
    b.rect(8, 9, 10, 2, "wall_ext", blocked=True)
    b.set_ground(12, 10, "path")
    b.block(12, 10, 0)
    b.set_ground(12, 11, "path")
    b.set_decor(9, 11, "sign")
    b.add(
        "sign",
        "inn_sign",
        9,
        11,
        text="THE LAMPSIDE INN. Beds by the night. Questions cost extra.",
    )

    # Market hall.
    b.rect(42, 6, 11, 3, "roof", blocked=True)
    b.rect(42, 9, 11, 2, "wall_ext", blocked=True)
    b.set_ground(47, 10, "path")
    b.block(47, 10, 0)
    b.set_ground(47, 11, "path")
    b.set_decor(49, 11, "sign")
    b.add(
        "sign",
        "market_sign",
        49,
        11,
        text="THORNREACH MARKET. Dry goods, wet news, fair prices for neither.",
    )

    # Chapel stairwell, open only at the south face.
    b.rect(44, 28, 9, 1, "wall_ext", blocked=True)
    b.rect(45, 29, 7, 4, "stone_floor")
    for y in range(29, 34):
        b.set_ground(44, y, "wall_ext")
        b.block(44, y)
        b.set_ground(52, y, "wall_ext")
        b.block(52, y)
    b.rect(45, 33, 3, 1, "wall_ext", blocked=True)
    b.rect(49, 33, 3, 1, "wall_ext", blocked=True)
    b.set_ground(48, 33, "stone_floor")
    b.block(48, 33, 0)
    b.set_decor(43, 31, "sign")
    b.add(
        "sign",
        "chapel_sign",
        43,
        31,
        text="SUNKEN CHAPEL. Services suspended until the water is dealt with. Do not descend alone.",
    )

    b.set_decor(30, 20, "well")
    b.block(30, 20)
    b.set_decor(25, 17, "sign")
    b.add(
        "sign",
        "square_notice",
        25,
        17,
        text="NOTICE. Three names were read at the well this morning. None of them were from Thornreach.",
    )

    for x, y in ((20, 13), (40, 13), (20, 26), (40, 26)):
        b.set_decor(x, y, "bush")
        b.block(x, y)
    b.scatter("thornreach-square", trees=30, bushes=14, flowers=26)

    # Keep the chapel stairwell apron clear; scatter must not grow into it.
    for tx in range(47, 50):
        for ty in range(34, 36):
            b.set_ground(tx, ty, "path")
            b.set_decor(tx, ty, None)
            b.block(tx, ty, 0)

    b.add("spawn", "square_spawn", 29, 36)
    b.add(
        "trigger",
        "square_aftermath",
        38,
        29,
        w=14,
        h=8,
        once_flag="arc2_aftermath_scene",
        requires={"flags": {"arc2_agent_defeated": True}},
        stage="arc2_aftermath",
    )
    b.add(
        "trigger",
        "square_close",
        27,
        34,
        w=6,
        h=2,
        once_flag="arc2_close_scene",
        requires={"flags": {"arc2_aftermath_seen": True}},
        stage="arc2_close",
    )
    b.add(
        "door",
        "square_to_gate",
        29,
        38,
        to_map="thornreach_gate",
        to_x=19,
        to_y=4,
        facing="down",
        transition="fade",
    )
    b.add(
        "door",
        "square_to_inn",
        12,
        10,
        to_map="thornreach_inn",
        to_x=10,
        to_y=11,
        facing="up",
        transition="fade",
    )
    b.add(
        "door",
        "square_to_market",
        47,
        10,
        to_map="thornreach_market",
        to_x=11,
        to_y=11,
        facing="up",
        transition="fade",
    )
    b.add(
        "door",
        "square_to_chapel",
        48,
        33,
        to_map="sunken_chapel",
        to_x=22,
        to_y=25,
        facing="up",
        transition="fade",
    )
    return b.build()


def build_inn() -> dict:
    b = Builder("thornreach_inn", "The Lampside Inn", "interior", 20, 14, "wood_floor")
    for x in range(20):
        b.set_ground(x, 0, "wall_int")
        b.block(x, 0)
        b.set_ground(x, 13, "wall_bottom")
        b.block(x, 13)
    for y in range(14):
        b.set_ground(0, y, "wall_side")
        b.block(0, y)
        b.set_ground(19, y, "wall_side")
        b.block(19, y)
    b.set_ground(5, 0, "window")
    b.set_ground(14, 0, "window")

    b.set_decor(3, 3, "bed")
    b.block(3, 3)
    b.add("bed", "inn_bed", 3, 3)
    b.set_decor(14, 4, "table")
    b.block(14, 4)
    b.set_decor(17, 2, "shelf")
    b.block(17, 2)
    b.deco_rect(9, 6, 4, 2, "rug")
    b.set_decor(6, 2, "sign")
    b.add(
        "sign",
        "inn_notice",
        6,
        2,
        text="ROOM RULES. Pay first. No spells after the second bell. No names after the third.",
    )

    b.add("npc", "perrin_inn", 10, 5, char="perrin", dialogue="perrin_inn", facing="down")
    b.set_ground(10, 13, "wood_floor")
    b.block(10, 13, 0)
    b.add(
        "door",
        "inn_to_square",
        10,
        13,
        to_map="thornreach_square",
        to_x=12,
        to_y=11,
        facing="down",
        transition="fade",
    )
    b.add("spawn", "inn_spawn", 10, 11)
    return b.build()


def build_market() -> dict:
    b = Builder("thornreach_market", "Thornreach Market", "interior", 22, 14, "wood_floor")
    for x in range(22):
        b.set_ground(x, 0, "wall_int")
        b.block(x, 0)
        b.set_ground(x, 13, "wall_bottom")
        b.block(x, 13)
    for y in range(14):
        b.set_ground(0, y, "wall_side")
        b.block(0, y)
        b.set_ground(21, y, "wall_side")
        b.block(21, y)
    b.set_ground(6, 0, "window")
    b.set_ground(15, 0, "window")

    for x in (4, 9, 16):
        b.set_decor(x, 4, "table")
        b.block(x, 4)
    b.deco_rect(10, 7, 3, 2, "rug")
    b.set_decor(16, 2, "sign")
    b.add(
        "sign",
        "market_stock",
        16,
        2,
        text="STOCK: rope, lamp oil, dry food, and a few things nobody asks about.",
    )
    b.add(
        "item",
        "market_rope",
        6,
        8,
        item="rope",
        text="A coil of rope, priced like it knows you need it.",
    )
    b.add("npc", "ilse_market", 11, 5, char="ilse", dialogue="ilse_market", facing="down")
    b.set_ground(11, 13, "wood_floor")
    b.block(11, 13, 0)
    b.add(
        "door",
        "market_to_square",
        11,
        13,
        to_map="thornreach_square",
        to_x=47,
        to_y=11,
        facing="down",
        transition="fade",
    )
    b.add("spawn", "market_spawn", 11, 11)
    return b.build()


def build_chapel() -> dict:
    b = Builder("sunken_chapel", "Sunken Chapel", "dungeon", 44, 28, "stone_floor")
    for x in range(44):
        b.set_ground(x, 0, "wall_ext")
        b.block(x, 0)
        b.set_ground(x, 27, "wall_ext")
        b.block(x, 27)
    for y in range(28):
        b.set_ground(0, y, "wall_ext")
        b.block(0, y)
        b.set_ground(43, y, "wall_ext")
        b.block(43, y)

    # Entry opening and door tile.
    b.rect(21, 27, 3, 1, "stone_floor")

    # Pillars.
    for x, y in ((10, 6), (10, 13), (10, 20), (33, 6), (33, 13), (33, 20)):
        b.set_decor(x, y, "rock")
        b.block(x, y)

    # A water channel splits the nave; both sides are passable.
    b.rect(16, 15, 12, 2, "water", blocked=True)

    # Altar furniture sits either side of the boss tile.
    for x in (20, 24):
        b.set_decor(x, 4, "table")
        b.block(x, 4)

    # Waterlogged aisle.
    b.deco_rect(21, 8, 3, 7, "rug")
    b.deco_rect(21, 18, 3, 5, "rug")

    # West and east alcoves, sealed by bramble.
    for x in range(1, 11):
        for y in (7, 15):
            b.set_ground(x, y, "wall_ext")
            b.block(x, y)
    for y in range(8, 15):
        b.set_ground(10, y, "wall_ext")
        b.block(10, y)
    b.set_ground(10, 11, "stone_floor")
    b.block(10, 11, 0)
    b.set_decor(10, 11, "bramble")
    b.block(10, 11)
    b.add(
        "bramble",
        "chapel_bramble_west",
        10,
        11,
        tag="bramble",
        becomes="stone_floor",
        removes_collision=True,
    )

    for x in range(33, 43):
        for y in (7, 15):
            b.set_ground(x, y, "wall_ext")
            b.block(x, y)
    for y in range(8, 15):
        b.set_ground(33, y, "wall_ext")
        b.block(33, y)
    b.set_ground(33, 11, "stone_floor")
    b.block(33, 11, 0)
    b.set_decor(33, 11, "bramble")
    b.block(33, 11)
    b.add(
        "bramble",
        "chapel_bramble_east",
        33,
        11,
        tag="bramble",
        becomes="stone_floor",
        removes_collision=True,
    )

    b.add(
        "item",
        "chapel_ledger",
        6,
        11,
        item="ledger",
        set={"arc2_ledger_found": True},
        text="A water-stained ledger. Three names have been cut out. Hollowbrook is written twice.",
    )
    b.add(
        "item",
        "chapel_seal",
        37,
        11,
        item="shrine_seal",
        set={"arc2_seal_found": True},
        text="A wax seal stamped with Hollowbrook's shrine mark. Someone carried it here on purpose.",
    )
    b.add(
        "enemy",
        "chapel_wisp_west",
        7,
        12,
        enemy="chapel_wisp",
        facing="right",
        on_defeat={"message": "The wisp comes apart like wet smoke."},
    )
    b.add(
        "enemy",
        "chapel_wisp_east",
        36,
        12,
        enemy="chapel_wisp",
        facing="left",
        on_defeat={"message": "The wisp comes apart like wet smoke."},
    )
    b.add(
        "enemy",
        "chapel_hand",
        22,
        4,
        enemy="wardens_hand",
        facing="down",
        on_defeat={
            "set": {"arc2_agent_defeated": True},
            "message": "The Hand falls. The water in the chapel goes still.",
        },
    )

    b.add(
        "trigger",
        "chapel_entry",
        20,
        22,
        w=6,
        h=2,
        once_flag="arc2_chapel_scene",
        stage="chapel_descent",
    )
    b.add(
        "trigger",
        "chapel_confrontation",
        11,
        8,
        w=22,
        h=2,
        once_flag="arc2_confrontation_scene",
        requires={
            "flags": {
                "arc2_ledger_found": True,
                "arc2_seal_found": True,
            }
        },
        stage="warden_confrontation",
    )

    b.set_ground(22, 27, "stone_floor")
    b.block(22, 27, 0)
    b.add(
        "door",
        "chapel_exit",
        22,
        27,
        to_map="thornreach_square",
        to_x=48,
        to_y=34,
        facing="down",
        transition="fade",
    )
    b.add("spawn", "chapel_spawn", 22, 25)
    return b.build()


def write_map(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, separators=(",", ":")) + "\n", encoding="utf-8")


def main() -> int:
    maps = {
        "thornreach_gate": build_gate(),
        "thornreach_square": build_square(),
        "thornreach_inn": build_inn(),
        "thornreach_market": build_market(),
        "sunken_chapel": build_chapel(),
    }
    for root in ROOTS:
        for map_id, data in maps.items():
            write_map(root / f"{map_id}.json", data)
            print(f"  {root.name}: {map_id} {data['width']}x{data['height']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
