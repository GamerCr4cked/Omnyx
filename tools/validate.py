"""Validate a complete Omnyx world package."""
from __future__ import annotations
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from game.sdk.validation import validate_world  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate an Omnyx world package.")
    parser.add_argument("world", nargs="?", type=Path, default=ROOT / "worlds" / "_template")
    parser.add_argument("--assets", action="store_true", help="also resolve referenced art assets")
    args = parser.parse_args()
    report = validate_world(args.world, check_assets=args.assets)
    if report.world_id:
        print(f"World: {report.world_id}")
        print(
            "Content: "
            f"{report.map_count} maps, {report.character_count} characters, "
            f"{report.enemy_count} enemies, {report.spell_count} spells, "
            f"{report.item_count} items, {report.dialogue_count} dialogues, "
            f"{report.quest_count} quests, {report.banter_count} banter lines, "
            f"{report.overlay_count} overlays, {report.stage_count} Stage scenes"
        )
    for warning in report.warnings:
        print(f"WARNING: {warning}")
    for error in report.errors:
        print(f"ERROR: {error}")
    if report.ok:
        print("VALID")
        return 0
    print(f"INVALID: {len(report.errors)} error(s)")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
