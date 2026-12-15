# Omnyx Platform Architecture

Omnyx is a **desktop game platform** (like Roblox/Steam client). It is a single Windows executable that installs, updates, and launches games. Games are **separate packages** downloaded from GitHub and run inside Omnyx's shared runtime.

## Repository Layout

```
Omnyx/
├─ src/                    # Omnyx host + shared runtime (GDScript)
├─ assets/                 # Platform UI art, fonts, shaders
├─ catalogue.json          # List of installable games (bundled in the PCK)
├─ Games/
│  └─ exile/               # Exile game package (source of truth)
│     ├─ game.json         # Game manifest (id, version, min Omnyx, entry_world, save_schema)
│     ├─ latest.json       # Published update record (version, url, sha256, notes)
│     ├─ CHANGELOG.md
│     ├─ assets/           # Exile-only art (sprites, atlases, audio)
│     └─ worlds/           # Exile content
│        └─ exile/         # World id = "exile"
│           ├─ world.json
│           ├─ maps/
│           ├─ dialogue/
│           ├─ stages/
│           ├─ characters/
│           ├─ enemies/
│           ├─ items/
│           ├─ spells/
│           ├─ quests/
│           └─ story/
└─ .github/workflows/
   ├─ godot-ci.yml         # Host tests + Windows export
   └─ package-exile.yml    # Builds exile-<version>.zip, publishes release, updates latest.json
```

**Key rule:** `Omnyx.exe` export **excludes `Games/**`**. The binary ships with zero Exile content. `catalogue.json` lives at the repo root so it *is* bundled with the host.

## Package Contract

### `Games/exile/game.json`
```json
{
  "id": "exile",
  "title": "Exile",
  "version": "0.1.0",
  "description": "...",
  "author": "GamerCr4cked",
  "min_omnyx_version": "0.1.0",
  "engine": ">=0.1.0",
  "cover": "cover.png",
  "entry_world": "exile",
  "save_schema_version": 1,
  "tags": ["story", "rpg", "singleplayer"],
  "release_notes": "..."
}
```

### `Games/exile/latest.json` (published by CI)
```json
{
  "version": "0.1.0",
  "download_url": "https://github.com/GamerCr4cked/Omnyx/releases/download/exile-v0.1.0/exile-0.1.0.zip",
  "sha256": "abcd...",
  "size": 2048576,
  "notes": "Initial release.",
  "published_at": "2026-12-10T00:00:00Z"
}
```

### `catalogue.json` (repo root, bundled in the PCK)
```json
{
  "games": [
    {
      "id": "exile",
      "feed": "https://raw.githubusercontent.com/GamerCr4cked/Omnyx/main/Games/exile/latest.json",
      "source": "res://Games/exile"
    }
  ]
}
```

`feed` is a stable URL because GitHub's "latest release" is global; each game has its own `latest.json`. `source` is a development-only shortcut: when the folder exists (running from the project, not an export), it installs straight from `Games/exile/` without touching the network.

## Installed Layout (on user machine)

```
user://
├─ games/
│  └─ exile/               # Installed package (read-only at runtime)
│     ├─ game.json
│     ├─ assets/
│     └─ worlds/
├─ saves/
│  └─ exile/
│     ├─ slot_1.json
│     ├─ slot_2.json
│     └─ slot_3.json
└─ config/
   └─ exile.json           # Per-game settings (text speed, fullscreen, etc.)
```

**Saves are never inside the package.** Updates replace `user://games/exile/`; saves persist.

## Update Flow

1. Developer edits `Games/exile/`, bumps `game.json` version, adds `CHANGELOG.md` entry.
2. Push to `main` (or tag). CI workflow `package-exile.yml`:
   - zips `Games/exile/` → `exile-<version>.zip`
   - publishes GitHub Release with tag `exile-v<version>`
   - writes `Games/exile/latest.json` with new version, URL, hash
   - commits `latest.json` back to repo (or updates via Release API)
3. Omnyx (on user machine) checks `Games/catalogue.json` → reads each game's `latest.json`.
4. Compares installed `game.json.version` vs `latest.json.version` (semver).
5. If newer: shows **Update Available** on Exile game page with release notes.
6. User clicks **Update**:
   - Downloads zip to temp, verifies SHA256
   - Unzips to staging folder `user://games/exile.new/`
   - Validates `game.json` (id matches, version newer, min_omnyx ok)
   - Atomic swap: `exile/` → `exile.backup/`, `exile.new/` → `exile/`
   - On failure: rollback to `exile.backup/`
   - Saves in `user://saves/exile/` untouched
7. Next launch uses new package; old version remains for rollback until next successful update.

## Reset / Uninstall

| Action | What happens |
|--------|--------------|
| **Reset Exile data** | Deletes `user://saves/exile/` and `user://config/exile.json`. Keeps installed package. |
| **Uninstall Exile** | Deletes `user://games/exile/`. Keeps saves (user may reinstall). |
| **Update Exile** | Replaces package only. Saves and config untouched. |

## Runtime Loading (Downloaded Assets)

Godot's `load()` only works for imported resources baked into the PCK. Downloaded PNGs under `user://` **must** be loaded at runtime:

```gdscript
# JSON
var file = FileAccess.open(path, FileAccess.READ)
var data = JSON.parse_string(file.get_as_text())

# PNG → Texture2D
var img = Image.load_from_file(image_path)
var tex = ImageTexture.create_from_image(img)
```

The shared runtime provides `OmnyxPackage` with helpers:
- `load_json(relative_path)`
- `load_texture(relative_path)`
- `load_audio(relative_path)` (future)

`OmnyxAssets.texture(path)` is the single entry point for sprites: it uses `load()` for `res://` and `Image.load_from_file` + `ImageTexture` for `user://`. `GridPlayer`, `TrailCompanion`, `OmnyxEnemy` and `OmnyxWorld` all go through it, so downloaded art behaves exactly like bundled art.

## Host Shell (Omnyx.exe)

Screens (all keyboard-only, no mouse):
1. **Library** — installed games, play/update/uninstall/reset
2. **Store / Catalogue** — browse `catalogue.json`, install new games
3. **Game Page** — cover, description, version, update button, reset data, uninstall

Global display and audio settings live in the **Omnyx platform menu** that overlays every running game (see below).

No Exile strings, no Exile art in host code. Host only knows `game.json` fields.

## Platform Overlay

Every launched game hosts the same Omnyx layer above it:

- A small **OMNYX mark** sits in the top-right corner of the game.
- Clicking the mark, or pressing `Esc`, opens the platform menu.
- The menu offers **Resume**, **Settings** (fullscreen + master volume), **Leave Game** (save and return to the library) and **Quit Omnyx**. Leave and quit ask for a second press.
- Opening the menu pauses the scene tree, so dialogue, cutscenes, combat and timers all freeze together.
- Global settings are stored in `user://omnyx_settings.cfg` and shared by every game.

`Esc` belongs to the platform layer only. In-game menus close with `Backspace`, so a game never steals the platform key.

## Shared Runtime

World-agnostic systems used by every game:
- Map rendering (2D now, 2.5D/HD-2D target)
- Grid / free movement
- Dialogue engine (`DialogueSession`, `DialogueBox`) with a shared pixel font
- Story director (ordered beats, flag/opened conditions, objectives)
- Stage player (layered backdrops, cast portraits, camera moves, letterbox)
- Combat (turn-based, spell system)
- Synthesized UI cues and a quiet ambience loop (no game audio assets needed)
- Quest/Map/Settings screens (`Q`, `M`, `O`; `Backspace` closes)
- Platform menu (Omnyx mark or `Esc`; pause, settings, leave, quit)
- Save/load (slot-based, per-game)
- Dream/Tether mechanics (Exile-specific but generic API)

### Presentation

Every surface draws with `OmnyxType.body()` — Silkscreen at `assets/fonts/silkscreen.ttf` (OFL, licence shipped beside it). Never reach for `ThemeDB.fallback_font` directly.

`OmnyxAudio.stream(id)` synthesizes every cue at runtime, so games ship no audio files: `blip`, `move`, `confirm`, `cancel`, `chime`, `unlock`, `beat` and a looping `ambience`. `OmnyxSfx` is the per-node player pool that respects the Master bus volume set by the platform overlay.

A stage document names the backdrop it plays over:

```json
"set": "camp_night"
```

and the `set` document paints the world:

```json
{
  "sky": [42, 36, 56], "far": [59, 50, 69], "mid": [43, 48, 64],
  "ground": [27, 32, 40], "foreground": [17, 21, 27],
  "fire_x": 320, "particles": "embers"
}
```

`cast` maps character ids to a depth band (`back`, `mid`, `front`); the stage player sizes and dims each portrait by band, lifts the focused speaker onto a soft floor glow, and plays `shots[].camera` (`push_in`, `pull_out`, `pan_left`, `pan_right`, `drift`, `fade`, `hold`) as the shot changes.

The HUD objective card reads `objective_title`, `objective_text`, `objective_progress`, and `objective_done` / `objective_total` pips, all fed by the story director through `GameRuntime._refresh_objective()`.

Nothing in runtime references "exile", "ren", "arc1", or any Exile flag.

## CI Workflows

| Workflow | Trigger | Purpose |
|----------|---------|---------|
| `godot-ci.yml` | push `main`, PR | Import, headless tests, boot, Windows export |
| `package-exile.yml` | push `main` (path `Games/exile/**`), tag `exile-v*`, workflow_dispatch | Build `exile-<version>.zip`, publish release, update `latest.json` |

## Versioning

- **Omnyx host**: semver in `VERSION` at repo root. CI bumps patch on green `main` build.
- **Exile**: semver in `Games/exile/game.json`. Developer bumps manually; CI reads it for zip name and release tag.

## Next Implementation Order

1. **Package contract + repo layout** — done (`Games/exile/`, `game.json`, root `catalogue.json`)
2. **Export preset excludes `Games/**`** — done
3. **Host library shell** — done (`src/ui/GameLibrary.gd`, keyboard-only, installed + catalogue tabs)
4. **Runtime package loader** — done (`OmnyxPackage`, `OmnyxAssets`)
5. **Install flow** — done (feed → zip/folder → staging → validate → swap)
6. **Update flow** — done (same staged swap; saves live outside the package)
7. **Reset / Uninstall** — done (library action menu, double-confirm)
8. **Catalogue screen** — done (bundled `catalogue.json`)
9. **Launch integration** — done (`Main` → `OmnyxGameRuntime`; runtime owns no game ids)
10. **Story wiring** — done (story director, NPC dialogue, sign/note dialogue, Quest/Map/Settings, Arc 1 flags and triggers)
11. **Platform overlay** — done (Omnyx mark, `Esc`, pause, global settings, leave/quit)
12. **Presentation pass** — done (pixel font, stage backdrops/camera/cast, HUD objective card, synthesized cues)
13. **Arc 2 content** — done in the package source (`story/arc2.json`, Thornreach maps, chapel, the Warden's Hand, story handoff, conditional triggers, item flags). Feed publishing follows the existing tag workflow.
14. **Next**: distribution polish (feed metadata, release notes, install/update UX) and Arc 3 content.

## Safety Rules

- Never put Exile strings in `src/` — runtime is generic.
- Never load downloaded assets via `res://` — always `user://` + runtime loaders.
- Saves live in `user://saves/<game_id>/`, never inside the package.
- Updates are atomic with rollback; partial install never replaces the active package.
- `latest.json` is the single source of truth for updates; GitHub Releases are the delivery mechanism.