# OMNYX PLATFORM

This document defines the distinction between the Omnyx desktop platform and the individual games it hosts. It records the current implementation separately from the intended downloadable-game architecture.

---

## 1. Product model

**Omnyx is the application and platform. A game is content that Omnyx hosts and runs.**

- **Omnyx:** the Windows desktop application, game library, display/window management, input routing, shared runtime services and save infrastructure.
- **Game:** an independently identified experience with its own name, cover, description, version, content, progression and gameplay rules.
- **Exile:** the first game built for Omnyx. It is not the platform itself.

The desktop library is a platform surface, not a separate game. Selecting a game and pressing Play changes the active scene inside the existing Omnyx application. It should not spawn a second game window.

## 2. Current implementation

The Godot build provides:

- A keyboard-driven library with **Installed** and **Catalogue** tabs.
- Install, update, reset-save-data and uninstall actions per game.
- Remote package installs from a per-game JSON feed, with SHA-256 verification.
- Atomic package replacement that never touches save data.
- Pending-update detection with the release notes of the newer build.
- Compatibility gating on each package's `min_omnyx_version`.
- In-app game launch through the shared runtime, in the same window.
- A platform overlay above every game (Omnyx mark, `Esc`) with resume, display/audio settings, leave game and quit.
- Shared 640×360 logical rendering canvas with aspect-preserving scaling and F11 fullscreen.
- Procedural UI artwork, terrain micro-textures and runtime-synthesised audio.
- Automated Godot Windows export artifacts from the Godot CI workflow. The Python compatibility build still publishes the rolling continuous Windows executable.

Games are installed into `user://games/<game-id>/`. Saves live outside the package in
`user://saves/<game-id>/`, so installing, updating or uninstalling never destroys progress.
The executable bundles no game content; it ships the catalogue only.

## 3. Application responsibilities

The platform owns cross-game capabilities:

| System | Platform responsibility |
|---|---|
| Desktop shell | Window creation, app lifecycle, library and navigation |
| Display | Windowed/fullscreen modes, viewport fit, letterboxing and pointer mapping |
| Input | Route mouse and keyboard/controller events to the active platform or game context |
| Library | Present installed/available game metadata and launch actions |
| Runtime | Provide reusable rendering, scene, map, actor, audio and UI services |
| Saves | Keep user progress outside the executable and isolate saves by game |
| Distribution | Build and publish the Omnyx application |
| Package manager | Download, verify, install, update and remove game packages |

A game owns its identity, game-specific content, rules, progression, user-facing instructions and its control mapping. The platform must not assume every game is a grid RPG or uses Exile's controls.

## 4. Runtime and game isolation

The shared runtime must remain generic. It must not import game folders or contain hard-coded game IDs, character names, story branches or bespoke rules for Exile.

A game can use a supported runtime (the current implementation is grid2d) and a validated content contract. New reusable capabilities belong in the SDK/runtime; game-specific choices belong in that game's package.

Game content lives in `Games/<game-id>/`. The root `worlds/` tree is retained only as the
mirror used by the legacy Python build; the Godot runtime loads worlds from installed
packages under `user://games/<game-id>/worlds/`.

## 5. Game package format

Games are authored in the repository under `Games/<game-id>/` and published as a zip of
that folder:

```text
Games/
  <game-id>/
    game.json
    worlds/<world-id>/
      world.json
      maps/
      characters/
      dialogue/
      quests/
      story/
      stages/
    assets/
    latest.json        # published feed, not part of the package
```

A package manifest (`game.json`) declares:

| Field | Purpose |
|---|---|
| `id` | Stable game ID; must match the install directory and catalogue entry |
| `title`, `description`, `author` | Library presentation |
| `version` | Semantic version compared against the feed |
| `min_omnyx_version` | Oldest platform build allowed to run the package |
| `engine` | Runtime family expected by the content |
| `cover` | Cover image inside `assets/` |
| `entry_world` | World opened when the game launches |
| `save_schema_version` | Save format revision |
| `tags`, `release_notes` | Library metadata and the notes shown on update |

Each published game also has a feed (`Games/<game-id>/latest.json`) consumed by the library:

| Field | Purpose |
|---|---|
| `version` | Newest published version |
| `download_url` | Absolute URL of the package zip |
| `sha256` | Digest of that zip, verified before extraction |
| `size` | Archive size in bytes, shown while downloading |
| `notes` | Release notes shown before updating |
| `published_at` | ISO-8601 publish timestamp |
| `min_omnyx_version` | Optional platform floor for the release |

## 6. Install and update lifecycle

1. The library reads the bundled catalogue, which maps each game ID to its feed URL and
   display metadata.
2. The user selects a game and requests install (Catalogue tab, `E`).
3. The feed is fetched and validated; a release requiring a newer Omnyx is refused before
   anything is downloaded.
4. The archive is downloaded to a staging folder under `user://games/`.
5. The SHA-256 digest is verified before extraction. Feeds without a digest are accepted
   with a warning, and a mismatch is always fatal.
6. Archive entries are validated: absolute paths, drive letters and `..` segments reject
   the whole archive; oversized archives are refused.
7. The package is extracted to `<id>.new`, and `game.json` must exist with a matching `id`.
8. The current install is renamed to `<id>.backup`, the new tree is moved into place, and
   the backup is deleted. A crash between those steps is repaired on the next refresh.
9. The library re-reads the install directory and shows the new version; saves are untouched.

Opening the library re-checks installed games' feeds (throttled to one check every two
minutes). A newer version appears as `UPDATE TO vX` with its release notes; installing it
clears the pending update. Uninstall removes the package and leaves saves behind, so
`RESET SAVE DATA` is a separate, confirmed action.

## 7. Security and reliability requirements

- Treat catalogue metadata and game archives as untrusted input.
- Verify SHA-256 before installing.
- Reject archive entries that escape the installation directory.
- Validate manifest fields, file paths, package size and runtime compatibility.
- Never execute downloaded installers or arbitrary package scripts.
- Keep package installation separate from the application executable.
- Preserve saves when a game is updated.
- Stage updates and switch versions only after successful validation.
- Keep already-installed games playable when the catalogue is unavailable.
- Do not claim an update or install succeeded until the filesystem operation is verified.

## 8. Display and interaction contract

The app renders to a 640×360 logical canvas. The display layer computes a uniform scale that fits the available window/display, centres the viewport and preserves the 16:9 aspect ratio. Non-16:9 displays have letterboxing; the image is never stretched or cropped.

The Godot build is keyboard-only: `W`/`S` moves the library selection, `A`/`D` switches tabs, `E` confirms, `Q` opens game actions, `Esc` backs out or opens the platform overlay. `F11` toggles fullscreen. Gameplay controls are owned by each game and never leak into platform menus.

## 9. Release distinction

The Godot CI workflow validates the project and uploads a Windows export artifact. It currently does not replace the Python rolling continuous release.

Platform releases and game-package releases are independent:

- Omnyx release: the application/runtime version. The Godot platform reads
  `application/config/version` from `project.godot`; the root `VERSION` file tracks the
  Python build and is patch-bumped by its release workflow. The two must agree on
  major.minor, which a unit test enforces.
- Game release: a per-game tag (`exile-v<version>`) that publishes `<game-id>-<version>.zip`
  and rewrites `Games/<game-id>/latest.json`.

The `package-exile.yml` workflow publishes on every push to `main` that touches
`Games/exile/**`, skipping versions that already have a release. A game content update
therefore never requires rebuilding the platform executable.

## 10. Implementation status

| Capability | Status |
|---|---|
| Desktop library and keyboard navigation | Implemented |
| In-app game launch and return | Implemented |
| Platform overlay (resume, settings, leave, quit) | Implemented |
| Fullscreen and aspect-preserving scaling | Implemented |
| Procedural platform visuals, terrain and audio | Implemented |
| Per-game remote catalogue | Implemented |
| `Games/<game-id>/` source packages | Implemented |
| Game archive publishing and SHA-256 verification | Implemented |
| Install / update / reset data / uninstall | Implemented |
| Pending-update detection and release notes | Implemented |
| Platform-version compatibility gating | Implemented |
| Independent game package releases | Implemented |
| Repair (reinstall without a feed change) | Not implemented |
| Delta or incremental updates | Not implemented |
| In-app catalogue refresh from a remote index | Not implemented |
| Per-game control configuration and controller support | Future design work |

This status table is authoritative: planned items must not be presented as current features in the README or release notes.
