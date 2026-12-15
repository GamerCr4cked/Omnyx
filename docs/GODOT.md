# Godot implementation

Godot 4.7.2 is the primary platform architecture. The project is rooted at project.godot; src/ contains the host and shared runtime, while each independently installable game is authored under Games/<game-id>/.

## Run and validate

    godot --path . --editor
    godot --path .
    godot --headless --path . --import
    godot --headless --path . --script res://tests/godot/run_tests.gd
    godot --headless --path . --script res://tests/godot/platform_flow.gd

The CI workflow uses Godot 4.7.2, imports the project, runs both test suites, boots the main scene headlessly, and exports a Windows artifact.

## Source layout

| Path | Responsibility |
| --- | --- |
| project.godot | Project settings, main scene, logical display and renderer |
| src/Main.gd | Host bootstrap, game launch/return, platform overlay lifecycle |
| src/platform/ | Package loading, library/catalogue, install/update/compatibility |
| src/ui/ | Library UI, dialogue, HUD, game menu, platform overlay, stage presentation |
| src/runtime/ | Game runtime orchestration and reusable gameplay systems |
| src/world/ | World and map loading/rendering |
| src/combat/ | Shared combat services |
| src/story/ | Story progression and stage logic |
| src/data/ | Data schemas and validation |
| src/audio/ | Shared audio cues and playback |
| assets/ | Platform fonts, shaders, shared art |
| catalogue.json | Bundled catalogue of available games |
| Games/<game-id>/ | Independently versioned game package source |
| tests/godot/ | Godot spec and platform-flow tests |

## Package boundary

The host does not own Exile's story or character data. It reads the generic package manifest and launches the declared entry world through the shared runtime.

A game package contains its own game.json, worlds/, and game-specific assets/. Packages are published as versioned archives; the host verifies feed metadata and SHA-256 before installation. Installed packages and saves live separately under user://games/<game-id>/ and user://saves/<game-id>/.

Games/ is source content for packages. It is excluded from the Omnyx host export. The root worlds/ directory belongs to the Python compatibility build and is also excluded from the Godot export.

## Release status

The Godot workflow currently validates and exports a Windows artifact. The Python compatibility build still owns the rolling continuous Windows release. Do not describe the Godot artifact workflow as the production continuous release until that workflow has been deliberately migrated.
