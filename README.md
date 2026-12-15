# OMNYX

**Omnyx is a desktop game platform. Exile is a separate game that runs inside it.**

Omnyx owns the application shell, library, package installation and updates, display/input handling, shared runtime services, and save boundaries. Each game owns its own identity, content, rules, and progression.

## Implementation status

The repository currently contains two implementations during the engine transition:

| Area | Godot platform | Python/pygame build |
| --- | --- | --- |
| Role | Primary platform architecture and package-based runtime | Compatibility/reference implementation |
| Source | project.godot, src/, Games/ | main.py, game/, worlds/ |
| Game distribution | Versioned packages under Games/<game-id>/, installed under user://games/ | Bundled worlds in the executable |
| Tests | tests/godot/ | tests/test_*.py |
| CI | Import, GDScript tests, platform-flow tests, headless boot, Windows export artifact | Unit tests and Windows continuous executable release |
| Status | Platform library, package lifecycle, overlay, and Exile Arcs I–II are implemented | Still used by the current continuous Windows release workflow |

**Important:** the Godot implementation is the intended platform direction, but the current rolling Windows release workflow still packages the Python build. The Python tree must not be removed until the Godot release pipeline replaces it and its release build is verified.

## Repository structure

    .
    ├── .github/workflows/  # Godot CI, Python tests/release, game package publishing
    ├── Games/              # Independently versioned game source packages
    │   └── exile/          # Exile manifest, assets, worlds, and release feed
    ├── assets/             # Shared/platform assets used by the engine implementations
    ├── bin/                # Superseded documentation and non-production material
    │   ├── legacy-docs/    # Historical platform notes
    │   └── legacy/         # Superseded Python roadmap
    ├── docs/               # Current platform, Godot, Python, content, and design docs
    ├── game/               # Python compatibility runtime
    ├── src/                # Godot Omnyx host and shared runtime
    ├── tests/
    │   ├── godot/          # Godot headless and platform-flow tests
    │   ├── support.py      # Shared Python test fixtures
    │   └── test_*.py       # Python unittest suite
    ├── tools/              # Python content generation and world validation tools
    ├── worlds/             # Python runtime world data; not Godot package source
    ├── catalogue.json      # Godot host game catalogue
    ├── main.py             # Python compatibility-build entry point
    ├── project.godot       # Godot project entry point
    ├── VERSION             # Python release version; major/minor aligned with Godot
    └── requirements.txt    # Python compatibility-build dependencies

## Architecture boundaries

- Omnyx host: src/platform/, src/ui/, and src/Main.gd own the platform library, package lifecycle, input setup, and platform overlay.
- Shared Godot runtime: src/runtime/, src/world/, src/combat/, src/story/, src/audio/, and src/data/ provide reusable services. They must not hard-code Exile story identifiers or character-specific behaviour.
- Game packages: Games/<game-id>/ is the source of truth for downloadable game content. Package releases are independent from Omnyx application releases.
- Python compatibility runtime: game/ and worlds/ are kept separate from the Godot package model while the Python executable remains a published build.
- Shared assets: assets/ contains engine/platform resources; game-specific content belongs in each package's own assets/.

Do not merge Games/ and worlds/: they belong to different runtime implementations and use different content contracts.

## Development

### Godot

Requires Godot 4.7.2.

    godot --path . --editor
    godot --path .
    godot --headless --path . --script res://tests/godot/run_tests.gd
    godot --headless --path . --script res://tests/godot/platform_flow.gd

### Python compatibility build

Requires Python 3.12.

    python -m venv .venv
    .venv\Scripts\activate
    pip install -r requirements.txt
    python tools\make_art.py
    python tools\make_test_world.py
    python main.py
    python -m unittest discover -s tests -v

## Distribution

- Godot game packages are versioned independently. Exile uses Games/exile/game.json; its package workflow creates exile-v<version> releases and updates Games/exile/latest.json.
- The Python Windows continuous workflow currently tests, increments VERSION, builds a standalone executable, and updates the rolling continuous release.
- The Godot CI workflow currently validates the Godot project and uploads a Windows export artifact. It is not yet the replacement for the Python rolling-release workflow.

## Documentation

| Document | Purpose |
| --- | --- |
| Platform architecture (docs/PLATFORM.md) | Host/game separation, package contract, install/update lifecycle |
| Godot implementation (docs/GODOT.md) | Godot project structure, run/test/export commands |
| Python runtime (docs/PYTHON_RUNTIME.md) | Compatibility build and its release pipeline |
| Content contract (docs/CONTENT.md) | World and game data formats |
| Systems (docs/SYSTEMS.md) | Runtime and gameplay systems |
| Design (docs/DESIGN.md) | Exile premise, cast, story arcs |
| Historical Python roadmap (bin/legacy/ROADMAP-PYTHON.md) | Superseded planning record |

## Licence

Private project. All rights reserved until stated otherwise.
