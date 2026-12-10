"""Omnyx - a platform for playing worlds.

Entry point. Boots the application shell and opens a world.

    python main.py                          open the world hub
    python main.py --world exile            play another folder in worlds/
    python main.py --world _template --map cottage --at 9,8   jump to a map for development
    python main.py --selftest 120           headless, exits on its own
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path


def _parse_at(text: str) -> tuple[int, int]:
    try:
        x_text, y_text = text.split(",", 1)
        return int(x_text), int(y_text)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("use X,Y (for example 9,8)") from exc


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="omnyx", description="Omnyx platform")
    parser.add_argument(
        "--world",
        default="",
        metavar="FOLDER",
        help="launch a world directly (default: open the world hub)",
    )
    parser.add_argument(
        "--slot",
        type=int,
        choices=(1, 2, 3),
        default=1,
        help="save slot for direct world launch (1-3)",
    )
    parser.add_argument(
        "--map",
        default="",
        metavar="MAP",
        help="start on this map instead of the world's start map",
    )
    parser.add_argument(
        "--at",
        default=None,
        type=_parse_at,
        metavar="X,Y",
        help="start tile, used with --map",
    )
    parser.add_argument(
        "--selftest",
        type=int,
        default=0,
        metavar="FRAMES",
        help="run headless for N frames and exit (0 = normal play)",
    )
    parser.add_argument(
        "--screenshot",
        default="",
        metavar="PATH",
        help="with --selftest, save the final canvas to PATH",
    )
    parser.add_argument(
        "--debug",
        action="store_true",
        help="start with the F3 debug overlay visible",
    )
    args = parser.parse_args(argv)

    if args.selftest:
        # Must be set before pygame initialises its subsystems.
        os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
        os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

    from game.core.app import App
    from game.core.paths import WORLDS_DIR
    from game.runtime.world_scene import WorldScene
    from game.hub.hub_scene import HubScene
    from game.runtime.save import SaveStore, SaveError
    from game.sdk.loader import World
    from game.sdk.schema import WorldError

    saves = SaveStore()

    if not args.world:
        app = App(selftest_frames=args.selftest, screenshot_path=args.screenshot)
        app.debug = bool(args.debug)
        app.set_scene(HubScene(app, saves))
    else:
        world_argument = Path(args.world)
        world_path = world_argument if world_argument.exists() else WORLDS_DIR / args.world
        try:
            world = World.open(world_path)
            try:
                save_data = saves.load(world.manifest.id, args.slot)
            except SaveError as exc:
                if "is empty" not in str(exc):
                    raise
                save_data = None
        except (WorldError, SaveError) as exc:
            print(f"OMNYX: {exc}", file=sys.stderr)
            return 2

        start_x = start_y = None
        if args.at is not None:
            start_x, start_y = args.at
        app = App(selftest_frames=args.selftest, screenshot_path=args.screenshot)
        app.debug = bool(args.debug)
        app.set_scene(
            WorldScene(
                app, world,
                start_map=args.map or None,
                start_x=start_x, start_y=start_y,
                save_data=save_data, save_store=saves, save_slot=args.slot,
            )
        )
    app.run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
