"""Build the offline test world: one village and one cottage.

This is scaffolding, not Exile. It exists so M1 can be walked, and it is
regenerated from code rather than hand-painted.

    python tools/make_test_world.py
"""

from __future__ import annotations

import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORLD_DIR = ROOT / "worlds" / "_template"
ATLAS_META = ROOT / "assets" / "default_atlas" / "atlas.json"

VILLAGE_W, VILLAGE_H = 36, 24
COTTAGE_W, COTTAGE_H = 18, 11


class Builder:
    def __init__(self, map_id: str, name: str, kind: str, width: int, height: int, fill: str) -> None:
        self.id = map_id
        self.name = name
        self.kind = kind
        self.width = width
        self.height = height
        self.ground = [[fill for _ in range(width)] for _ in range(height)]
        self.decor = [[None for _ in range(width)] for _ in range(height)]
        self.collision = [[0 for _ in range(width)] for _ in range(height)]
        self.objects: list[dict] = []

    # -- tiles ---------------------------------------------------------------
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

    # -- objects -------------------------------------------------------------
    def add(self, kind: str, object_id: str, x: int, y: int, **data) -> None:
        entry = {"type": kind, "id": object_id, "x": x, "y": y}
        entry.update(data)
        self.objects.append(entry)

    def free_near(self, x: int, y: int, radius: int = 5) -> tuple[int, int]:
        for distance in range(radius + 1):
            for dy in range(-distance, distance + 1):
                for dx in range(-distance, distance + 1):
                    if abs(dx) + abs(dy) != distance:
                        continue
                    tx, ty = x + dx, y + dy
                    if not (0 <= tx < self.width and 0 <= ty < self.height):
                        continue
                    if not self.collision[ty][tx]:
                        return tx, ty
        return x, y

    def door(self, object_id: str, x: int, y: int, **data) -> None:
        data.setdefault("facing", "down")
        data.setdefault("transition", "fade")
        self.add("door", object_id, x, y, **data)

    # -- output --------------------------------------------------------------
    def build(self, atlas: dict[str, int]) -> dict:
        used: set[str] = set()
        for row in self.ground:
            used.update(name for name in row if name)
        for row in self.decor:
            used.update(name for name in row if name)
        for obj in self.objects:
            becomes = obj.get("becomes")
            if isinstance(becomes, str) and becomes:
                used.add(becomes)
        unknown = used - set(atlas)
        if unknown:
            raise SystemExit(f"unknown tiles in {self.id}: {sorted(unknown)}")

        palette = sorted(used, key=lambda name: atlas[name])
        index = {name: i for i, name in enumerate(palette)}

        ground = [index[name] for row in self.ground for name in row]
        decor = [-1 if name is None else index[name] for row in self.decor for name in row]
        collision = [value for row in self.collision for value in row]

        return {
            "id": self.id,
            "name": self.name,
            "type": self.kind,
            "width": self.width,
            "height": self.height,
            "tile": 32,
            "palette": palette,
            "layers": {
                "ground": ground,
                "decor": decor,
                "collision": collision,
            },
            "objects": self.objects,
        }


# ------------------------------------------------------------------ village ----

def build_village(atlas: dict[str, int]) -> dict:
    b = Builder("village", "Test Ground", "town", VILLAGE_W, VILLAGE_H, "grass")

    # Border of trees. One tile deep keeps the playable area readable.
    for x in range(VILLAGE_W):
        for y in (0, VILLAGE_H - 1):
            b.set_decor(x, y, "tree")
            b.block(x, y)
    for y in range(1, VILLAGE_H - 1):
        for x in (0, VILLAGE_W - 1):
            b.set_decor(x, y, "tree")
            b.block(x, y)

    # Paths: a high street, a crossroad, and a lower lane to the third house.
    b.rect(3, 13, 30, 2, "path")
    b.rect(17, 7, 2, 15, "path")
    b.rect(16, 12, 4, 3, "path")
    b.rect(14, 11, 1, 2, "path")
    b.rect(25, 10, 1, 3, "path")
    b.rect(8, 19, 1, 3, "path")
    b.rect(8, 21, 10, 1, "path")
    b.rect(20, 15, 1, 2, "path")
    b.set_ground(21, 16, "path")

    # Houses. Only the first door opens.
    def house(hx: int, hy: int, door_id: str, open_door: bool) -> None:
        b.rect(hx, hy, 5, 2, "roof", blocked=True)
        b.rect(hx, hy + 2, 5, 1, "wall_ext", blocked=True)
        door_x = hx + 2
        door_y = hy + 2
        if open_door:
            b.block(door_x, door_y, 0)
            b.door(
                door_id,
                door_x,
                door_y,
                to_map="cottage",
                to_x=9,
                to_y=8,
                facing="up",
            )
        else:
            b.door(door_id, door_x, door_y)

    house(12, 8, "door_house_a", open_door=True)
    house(23, 7, "door_house_b", open_door=False)
    house(6, 16, "door_house_c", open_door=False)

    # Pond: a shallow ellipse with an organic sand shore.
    water: set[tuple[int, int]] = set()
    for y in range(15, 23):
        for x in range(27, 35):
            nx = (x - 31.0) / 3.4
            ny = (y - 18.5) / 2.8
            if nx * nx + ny * ny <= 1.0:
                water.add((x, y))
    water.add((27, 19))

    shore: set[tuple[int, int]] = set()
    for x, y in water:
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                nx, ny = x + dx, y + dy
                if 0 < nx < VILLAGE_W - 1 and 0 < ny < VILLAGE_H - 1:
                    shore.add((nx, ny))
    for x, y in shore - water:
        if b.ground[y][x] == "grass":
            b.set_ground(x, y, "sand")
    for x, y in water:
        b.set_ground(x, y, "water")
        b.block(x, y)

    # Reeds and a little cover around the water.
    rng_pond = random.Random("pond-edge")
    shore_grass = [
        (x, y) for x, y in shore
        if (x, y) not in water and b.ground[y][x] == "grass"
    ]
    for x, y in rng_pond.sample(shore_grass, min(8, len(shore_grass))):
        b.set_ground(x, y, "grass_tall")
    for x, y in ((26, 15), (26, 20)):
        b.set_decor(x, y, "tree")
        b.block(x, y)
    b.set_decor(24, 17, "bush")
    b.block(24, 17)

    # Well.
    b.set_decor(21, 17, "well")
    b.block(21, 17)

    # Bramble blocking the pond path — Emberlight or Bram can clear it.
    bramble_x, bramble_y = 25, 18
    b.set_decor(bramble_x, bramble_y, "bramble")
    b.block(bramble_x, bramble_y)
    b.add(
        "bramble", "bramble_pond", bramble_x, bramble_y,
        tag="bramble", becomes="grass_tall", removes_collision=True,
    )

    # Fence line north of the high street, with a gap to walk through.
    for x in list(range(3, 7)) + list(range(8, 12)):
        b.set_decor(x, 12, "fence_h")
        b.block(x, 12)

    # Interior trees, kept off paths and buildings.
    for x, y in (
        (3, 7), (4, 7), (3, 8),
        (6, 3), (7, 3), (8, 2),
        (26, 3), (27, 3), (28, 2), (29, 5),
        (31, 4), (32, 4), (32, 8),
        (33, 11), (33, 12),
        (2, 10), (3, 10),
        (3, 15), (4, 15),
        (12, 22), (14, 20), (15, 22),
        (28, 11), (30, 12),
        (26, 22), (27, 22),
        (30, 22), (33, 22),
        (20, 4), (21, 4), (20, 5),
    ):
        if b.ground[y][x] == "grass" and b.decor[y][x] is None:
            b.set_decor(x, y, "tree")
            b.block(x, y)

    # Scatter. Bushes and rocks keep clear of paths; grass and flowers soften edges.
    rng = random.Random("village-scatter")

    def open_grass(x: int, y: int) -> bool:
        return (
            b.ground[y][x] == "grass"
            and b.decor[y][x] is None
            and not b.collision[y][x]
        )

    def clear_grass(x: int, y: int) -> bool:
        if not open_grass(x, y):
            return False
        for ny in range(max(0, y - 1), min(b.height, y + 2)):
            for nx in range(max(0, x - 1), min(b.width, x + 2)):
                if b.ground[ny][nx] in ("path", "sand", "water"):
                    return False
        return True

    for _ in range(55):
        x, y = rng.randrange(1, VILLAGE_W - 1), rng.randrange(1, VILLAGE_H - 1)
        if open_grass(x, y):
            b.set_ground(x, y, "grass_tall")

    # Tufts right on the paving edge.
    placed = 0
    for _ in range(400):
        if placed >= 34:
            break
        x, y = rng.randrange(1, VILLAGE_W - 1), rng.randrange(1, VILLAGE_H - 1)
        if not open_grass(x, y):
            continue
        for ny in range(max(0, y - 1), min(b.height, y + 2)):
            for nx in range(max(0, x - 1), min(b.width, x + 2)):
                if b.ground[ny][nx] == "path":
                    b.set_ground(x, y, "grass_tall")
                    placed += 1
                    break
            else:
                continue
            break

    for _ in range(30):
        x, y = rng.randrange(1, VILLAGE_W - 1), rng.randrange(1, VILLAGE_H - 1)
        if open_grass(x, y):
            b.set_decor(x, y, "flower")

    for _ in range(12):
        x, y = rng.randrange(1, VILLAGE_W - 1), rng.randrange(1, VILLAGE_H - 1)
        if clear_grass(x, y):
            b.set_decor(x, y, "bush")
            b.block(x, y)

    for _ in range(8):
        x, y = rng.randrange(1, VILLAGE_W - 1), rng.randrange(1, VILLAGE_H - 1)
        if clear_grass(x, y):
            b.set_decor(x, y, "rock")
            b.block(x, y)

    b.add("spawn", "village_spawn", 18, 16)

    # Campfire near the village center for sleeping/resting
    b.add("campfire", "campfire_village", 18, 14)

    # Enemies. Positions are nudged to the nearest open tile so later map
    # changes cannot bury one inside a tree.
    for object_id, kind, x, y, facing in (
        ("wolf_lane", "wolf", 21, 20, "left"),
        ("wolf_west", "wolf", 5, 20, "right"),
        ("wolf_pond", "wolf", 30, 12, "down"),
        ("wisp_ruin", "wisp", 30, 9, "left"),
        ("brambleling_edge", "brambleling", 3, 17, "right"),
        ("warden_grove", "warden", 31, 6, "down"),
    ):
        ex, ey = b.free_near(x, y)
        b.add("enemy", object_id, ex, ey, enemy=kind, facing=facing)

    return b.build(atlas)


# ------------------------------------------------------------------ cottage ----

def build_cottage(atlas: dict[str, int]) -> dict:
    b = Builder("cottage", "Cottage", "interior", COTTAGE_W, COTTAGE_H, "wood_floor")

    for x in range(COTTAGE_W):
        b.set_ground(x, 0, "wall_int")
        b.block(x, 0)
        b.set_ground(x, COTTAGE_H - 1, "wall_bottom")
        b.block(x, COTTAGE_H - 1)
    for y in range(COTTAGE_H):
        b.set_ground(0, y, "wall_side")
        b.block(0, y)
        b.set_ground(COTTAGE_W - 1, y, "wall_side")
        b.block(COTTAGE_W - 1, y)

    for x in (5, 13):
        b.set_ground(x, 0, "window")

    b.set_decor(2, 2, "bed")
    b.block(2, 2)
    b.add("bed", "bed_cottage", 2, 2)

    b.set_decor(8, 3, "table")
    b.block(8, 3)

    b.set_decor(15, 1, "shelf")
    b.block(15, 1)

    b.deco_rect(6, 5, 3, 2, "rug")

    # One obstacle each for the force and climb instincts.
    b.set_decor(3, 8, "rock")
    b.block(3, 8)
    b.add(
        "breakable", "rock_cottage", 3, 8,
        tag="breakable", becomes="", removes_collision=True,
    )

    b.set_decor(14, 8, "fence_h")
    b.block(14, 8)
    b.add(
        "climbable", "ledge_cottage", 14, 8,
        tag="climbable", becomes="fence_broken", removes_collision=True,
    )

    # The four companions start here, each with their own spot.
    b.add("companion", "npc_fen", 6, 8, char="fen", facing="right")
    b.add("companion", "npc_ysolde", 7, 9, char="ysolde", facing="up")
    b.add("companion", "npc_bram", 4, 9, char="bram", facing="right")
    b.add("companion", "npc_mira", 12, 8, char="mira", facing="left")

    door_x = COTTAGE_W // 2
    b.block(door_x, COTTAGE_H - 1, 0)
    b.door("door_cottage_out", door_x, COTTAGE_H - 1)

    b.add("spawn", "cottage_spawn", door_x, COTTAGE_H - 3)
    return b.build(atlas)


# ------------------------------------------------------------------ writing ----

def write_map(path: Path, data: dict) -> None:
    """Readable JSON: one row of tiles per line."""
    height = data["height"]
    width = data["width"]
    layers = data["layers"]
    lines = ["{"]
    keys = list(data.keys())
    for index, key in enumerate(keys):
        value = data[key]
        comma = "," if index < len(keys) - 1 else ""
        if key == "layers":
            lines.append('  "layers": {')
            layer_names = list(layers)
            for layer_index, layer_name in enumerate(layer_names):
                layer_comma = "," if layer_index < len(layer_names) - 1 else ""
                lines.append(f'    "{layer_name}": [')
                values = layers[layer_name]
                for y in range(height):
                    row = ",".join(str(v) for v in values[y * width:(y + 1) * width])
                    row_comma = "," if y < height - 1 else ""
                    lines.append(f"      {row}{row_comma}")
                lines.append(f"    ]{layer_comma}")
            lines.append(f"  }}{comma}")
        elif key == "objects":
            text = json.dumps(value, indent=2)
            text = text.replace("\n", "\n  ")
            lines.append(f'  "objects": {text}{comma}')
        else:
            lines.append(f'  {json.dumps(key)}: {json.dumps(value)}{comma}')
    lines.append("}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


CHARACTERS = {
    "fen": {
        "id": "fen",
        "name": "Fen",
        "sprite": "fen.png",
        "health": 12,
        "ai": {"follow_distance": 2, "stance": "interceptor"},
        "instinct": {"type": "scent", "range": 5, "tags": ["hidden", "scent_trail"]},
        "moods": {"trust": 6, "warmth": 5, "tension": 2},
    },
    "mira": {
        "id": "mira",
        "name": "Mira",
        "sprite": "mira.png",
        "health": 10,
        "ai": {"follow_distance": 5, "stance": "flanker"},
        "instinct": {"type": "climb", "range": 3, "tags": ["climbable"]},
        "moods": {"trust": 7, "warmth": 6, "tension": 1},
    },
    "ysolde": {
        "id": "ysolde",
        "name": "Ysolde",
        "sprite": "ysolde.png",
        "health": 9,
        "ai": {"follow_distance": 1, "stance": "support"},
        "instinct": {"type": "illusion", "range": 4, "tags": ["false_wall", "concealed"]},
        "moods": {"trust": 4, "warmth": 4, "tension": 4},
    },
    "bram": {
        "id": "bram",
        "name": "Bram",
        "sprite": "bram.png",
        "health": 14,
        "ai": {"follow_distance": 3, "stance": "vanguard"},
        "instinct": {"type": "force", "range": 2, "tags": ["breakable", "barrier"]},
        "moods": {"trust": 3, "warmth": 2, "tension": 5},
    },
}


ENEMIES = {
    "wolf": {
        "id": "wolf",
        "name": "Wolf",
        "sprite": "wolf.png",
        "health": 8,
        "damage": 2,
        "speed": 0.34,
        "aggro": 5,
        "range": 1,
        "windup": 0.22,
        "recover": 0.5,
        "leash": 10,
        "xp": 2,
    },
    "wisp": {
        "id": "wisp",
        "name": "Wisp",
        "sprite": "wisp.png",
        "health": 5,
        "damage": 2,
        "speed": 0.30,
        "aggro": 4,
        "range": 1,
        "windup": 0.18,
        "recover": 0.45,
        "leash": 8,
        "xp": 2,
    },
    "brambleling": {
        "id": "brambleling",
        "name": "Brambleling",
        "sprite": "brambleling.png",
        "health": 7,
        "damage": 3,
        "speed": 0.45,
        "aggro": 4,
        "range": 1,
        "windup": 0.28,
        "recover": 0.55,
        "leash": 8,
        "xp": 3,
    },
    "warden": {
        "id": "warden",
        "name": "Bramble Warden",
        "sprite": "warden.png",
        "health": 26,
        "damage": 4,
        "speed": 0.55,
        "aggro": 6,
        "range": 1,
        "windup": 0.35,
        "recover": 0.7,
        "leash": 12,
        "xp": 10,
        "tags": ["boss"],
    },
}


SPELLS = {
    "emberlight": {
        "id": "emberlight",
        "name": "Emberlight",
        "damage": 4,
        "range": 2,
        "element": "fire",
        "mana": 2,
        "cooldown": 0.75,
        "opens": ["bramble", "dark"],
        "projectile": True,
    },
}


def main() -> int:
    if not ATLAS_META.exists():
        raise SystemExit("run tools/make_art.py first")
    atlas = json.loads(ATLAS_META.read_text(encoding="utf-8"))["tiles"]

    maps_dir = WORLD_DIR / "maps"
    maps_dir.mkdir(parents=True, exist_ok=True)
    characters_dir = WORLD_DIR / "characters"
    characters_dir.mkdir(parents=True, exist_ok=True)
    enemies_dir = WORLD_DIR / "enemies"
    enemies_dir.mkdir(parents=True, exist_ok=True)
    spells_dir = WORLD_DIR / "spells"
    spells_dir.mkdir(parents=True, exist_ok=True)

    write_map(maps_dir / "village.json", build_village(atlas))
    write_map(maps_dir / "cottage.json", build_cottage(atlas))
    for character_id, character in CHARACTERS.items():
        (characters_dir / f"{character_id}.json").write_text(
            json.dumps(character, indent=2) + "\n", encoding="utf-8"
        )
    for enemy_id, enemy in ENEMIES.items():
        (enemies_dir / f"{enemy_id}.json").write_text(
            json.dumps(enemy, indent=2) + "\n", encoding="utf-8"
        )
    for spell_id, spell in SPELLS.items():
        (spells_dir / f"{spell_id}.json").write_text(
            json.dumps(spell, indent=2) + "\n", encoding="utf-8"
        )

    manifest = {
        "id": "template",
        "title": "Test Ground",
        "version": "0.1.0",
        "runtime": "grid2d",
        "author": "Omnyx",
        "engine": ">=0.1.0",
        "blurb": "A small offline test world: one village, one cottage.",
        "cover": "",
        "start_map": "cottage",
        "start_x": 9,
        "start_y": 8,
        "start_facing": "down",
        "entry_story": "",
        "characters": list(CHARACTERS),
        "playable": "ren",
        "party_start": [],
        "spells_start": list(SPELLS),
        "asset_pack": "default",
        "player_sprite": "ren.png",
    }
    (WORLD_DIR / "world.json").write_text(
        json.dumps(manifest, indent=2) + "\n",
        encoding="utf-8",
    )

    print(f"world -> {WORLD_DIR}")
    print(f"  village {VILLAGE_W}x{VILLAGE_H}")
    print(f"  cottage {COTTAGE_W}x{COTTAGE_H}")
    print(f"  characters: {', '.join(CHARACTERS)}")
    print(f"  enemies: {', '.join(ENEMIES)}")
    print(f"  spells: {', '.join(SPELLS)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
