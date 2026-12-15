# OMNYX

**Omnyx is a desktop game platform:** one Windows application with a library of games that launch inside the same app.

**Featured game: Exile** — a pixel-art story RPG about a mage accused of a crime he slept through.

> One application. A library of games. A shared runtime.

Omnyx is the platform and application; Exile is one game distributed through it. The platform owns the desktop shell, library, display handling, shared runtime services and save infrastructure. Each game owns its own world, content, rules and gameplay.

> **Two builds in this repository.** The Godot build (`src/`, `Games/`) is the current
> platform: keyboard-driven library, downloadable game packages verified by SHA-256, and
> Exile Arcs I–II. The Python build (`main.py`, `worlds/`) is the legacy reference
> implementation described below; it is kept until feature parity is confirmed. The
> downloaded-game library described in *Distribution* applies to the Godot build.

---

## Project status

The current build is an **offline, single-player desktop platform prototype**. It includes a mouse-driven library, in-app game/scene transitions, save-slot selection, a shared 2D runtime and the first playable Exile story content. The game-package downloader and remote catalogue are future work; game content is currently shipped with the application.

| Property | Current implementation |
|---|---|
| Application | Omnyx desktop app |
| Engine | Python 3.12 + pygame-ce |
| Target | Windows 10/11 executable |
| Rendering | 640×360 logical canvas, aspect-preserving window/fullscreen viewport |
| Default window | 1280×720; minimum 960×540 |
| Input | Mouse-driven platform library; keyboard gameplay |
| Runtime | Shared grid-based 2D runtime |
| Network | Offline; no remote catalogue or in-app downloads yet |
| Featured game | Exile — story RPG |

### Platform features available now

- Mouse-driven desktop library with Omnyx branding, navigation, game cards and a featured-game panel.
- Game selection, detail view, Play action and save-slot selection.
- Game scenes transition inside the same Omnyx application window; launching a game does not open a separate game window.
- Procedural library backdrop and fallback game-cover artwork generated with pygame.
- Antialiased desktop UI typography, while pixel-style gameplay typography remains available in the game.
- F11 and Alt+Enter fullscreen toggles.
- Aspect-preserving fractional scaling from the 640×360 logical canvas; ultrawide and non-16:9 displays use letterboxing rather than stretching.
- Pointer-coordinate conversion that follows the fitted viewport, keeping mouse interaction aligned at different window sizes and in fullscreen.
- Windowed dimensions are remembered when leaving fullscreen.
- Versioned Windows continuous releases, with automated tests and patch-version increments on successful main-branch builds.

### Shared runtime and game features

- Grid movement, collision, camera follow, doors and map transitions.
- Companion AI, party join/stay commands, mood meters and companion instincts.
- Grid combat, enemy behaviours, spells, health/mana HUD and pause menu.
- Dialogue, branching choices, quests, banter, items and conditional map overlays through the world SDK.
- Save slots and autosave stored outside the application install directory.
- Exile Arc 1: Hollowbrook, interiors, Dreamreach, Stage scenes, tutorial combat and side stories.
- Procedural environmental micro-textures for terrain and surfaces.

---

## Platform architecture

Omnyx is not Exile with a menu attached.

| Layer | Responsibility |
|---|---|
| **Omnyx desktop app** | Window lifecycle, desktop library, navigation, display scaling, input routing and in-app scene transitions |
| **Shared runtime** | Reusable rendering, map, actor, combat, UI and save services |
| **Game SDK / content contract** | Validated manifests, maps, characters, dialogue, quests, items, assets and game metadata |
| **Individual games** | Their own identity, content, rules, progression, controls and presentation |

The architectural rule is that shared runtime code must not contain Exile-specific characters, story logic or identifiers. Game-specific behaviour belongs in the game's package and data, or in a reusable SDK capability.

### Current distribution model

Today, the library is local and offline. The current executable bundles the available game content so the app can run without a network connection. The repository's `worlds/` directory contains the current world packages, including Exile and the development template.

### Planned game-package model

The intended platform model is to keep game source packages in the Omnyx repository under `/Games/<game-id>/`, then publish versioned game archives and a catalogue. Omnyx will eventually be able to:

1. Browse available games in a catalogue.
2. Download a selected game package.
3. Verify its SHA-256 checksum before installation.
4. Install it into the user's Omnyx data directory, separate from the app executable.
5. Launch it inside the existing Omnyx window.
6. Check for updates, update, repair or uninstall it independently.

**This package manager and remote catalogue are planned, not implemented in the current build.** The current `worlds/` layout and bundled-content release process remain in use until that migration is delivered.

See [docs/PLATFORM.md](docs/PLATFORM.md) for the platform contract and package lifecycle design.

---

## Display and controls

### Platform

- **Mouse:** select library entries, game cards, actions and save slots.
- **F11:** toggle fullscreen.
- **Alt+Enter:** toggle fullscreen.
- **Esc:** open the in-game pause menu.

The game renders to a 640×360 logical canvas. Omnyx fits that canvas into the available window or display using a uniform scale. The image is not stretched; a display with a different aspect ratio may show letterboxing.

### Exile gameplay

- **Arrow keys / WASD:** move.
- **E:** talk, interact, or ask a companion to join/stay.
- **Q:** hold or release the party.
- **J / Z:** staff strike.
- **K / X:** cast Emberlight.

---

## Quick start (development)

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python tools\make_art.py
python tools\make_test_world.py
python main.py
```

Run the tests:

```powershell
python -m unittest discover -s tests
```

Headless check:

```powershell
python main.py --selftest 120 --screenshot _frame.png
```

Development flags:

| Flag | Effect |
|---|---|
| `--world FOLDER` | launch a world directly instead of opening the library |
| `--slot 1-3` | choose a manual save slot for direct launch |
| `--map MAP` | start on a specific map |
| `--at X,Y` | start on a specific tile (with `--map`) |
| `--debug` | show the F3 debug overlay |
| `F11` / `Alt+Enter` | toggle fullscreen |
| `--selftest FRAMES` | run headless for N frames and exit |
| `--screenshot PATH` | write the final frame (with `--selftest`) |

---

## Windows builds

Every successful update merged into `main` runs the Windows release workflow. It runs the unit tests, increments the patch version in `VERSION`, builds a standalone Windows executable and publishes it to the rolling [continuous release](https://github.com/GamerCr4cked/Omnyx/releases/tag/continuous).

Download the newest `Omnyx-X.Y.Z.exe` from that release. Older versioned builds remain available. Pull requests run tests but do not publish releases; updates on `main` produce releases.

---

## Documentation

| Document | Covers |
|---|---|
| [docs/PLATFORM.md](docs/PLATFORM.md) | Platform architecture, app/game separation and planned package lifecycle |
| [docs/TECH.md](docs/TECH.md) | Runtime architecture, rendering, display, packaging and testing |
| [docs/SYSTEMS.md](docs/SYSTEMS.md) | Gameplay systems, party, combat, magic, quests and saves |
| [docs/CONTENT.md](docs/CONTENT.md) | Game content packages, data formats and authoring |
| [docs/DESIGN.md](docs/DESIGN.md) | Exile premise, cast, story arcs and side stories |
| [docs/ROADMAP.md](docs/ROADMAP.md) | Milestones, implementation status and future work |

---

## Licence

Private project. All rights reserved until stated otherwise.
