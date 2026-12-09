"""Create a clean, minimal Omnyx world package."""
from __future__ import annotations
import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def write_json(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Create an Omnyx world scaffold.")
    parser.add_argument("title", help="display title for the new world")
    parser.add_argument("--id", dest="world_id", help="lowercase folder/world id")
    parser.add_argument("--output", type=Path, default=ROOT / "worlds")
    args = parser.parse_args()

    world_id = args.world_id or re.sub(r"[^a-z0-9]+", "-", args.title.lower()).strip("-")
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", world_id):
        parser.error("--id must use lowercase letters, digits, dashes or underscores")
    destination = args.output.resolve() / world_id
    if destination.exists():
        print(f"Refusing to overwrite existing world: {destination}", file=sys.stderr)
        return 2

    width = height = 8
    ground = [0] * (width * height)
    collision = [0] * (width * height)
    for x in range(width):
        collision[x] = collision[(height - 1) * width + x] = 1
    for y in range(height):
        collision[y * width] = collision[y * width + width - 1] = 1

    write_json(destination / "world.json", {
        "id": world_id, "title": args.title, "version": "0.1.0",
        "runtime": "grid2d", "author": "", "engine": ">=0.1.0",
        "blurb": "A new story world.", "cover": "", "start_map": "start",
        "start_x": 3, "start_y": 3, "start_facing": "down",
        "characters": [], "playable": "traveler", "party_start": [],
        "spells_start": [], "asset_pack": "default", "player_sprite": "ren.png"
    })
    write_json(destination / "maps" / "start.json", {
        "id": "start", "name": "Starting Place", "type": "map",
        "width": width, "height": height, "tile": 32,
        "palette": ["grass", "path"],
        "layers": {
            "ground": ground, "decor": [-1] * (width * height),
            "collision": collision
        },
        "objects": []
    })
    write_json(destination / "dialogue" / "welcome.json", {
        "id": "welcome", "lines": [
            {"speaker": "narrator", "text": "Welcome to {player}'s new world."}
        ]
    })
    write_json(destination / "quests" / "first_steps.json", {
        "id": "first_steps", "title": "First Steps", "type": "main",
        "steps": [{"id": "arrive", "text": "Explore the starting place."}],
        "reward": {"xp": 10, "flags": {"arrived": True}}
    })
    write_json(destination / "banter" / "welcome.json", {
        "id": "welcome", "text": "A new journey begins.", "cooldown": 120
    })
    print(f"Created world scaffold: {destination}")
    print(f"Validate it with: python tools/validate.py {destination}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
