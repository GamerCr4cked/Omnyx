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

The current build provides:

- Mouse-driven library and game selection.
- Featured game presentation, generated backdrop and fallback cover art.
- Save-slot selection and launch actions.
- In-app scene transitions.
- Shared 640×360 logical rendering canvas.
- Uniform aspect-preserving scaling for windowed and fullscreen display modes.
- F11 and Alt+Enter fullscreen shortcuts.
- Correct pointer mapping through viewport scale and letterbox offsets.
- Procedural UI artwork and terrain micro-textures.
- Automated Windows executable builds published as versioned assets on the rolling `continuous` pre-release.

The current distribution remains offline. The executable bundles the currently available game content from `worlds/`. The library does not yet download games, install remote packages, or update individual games.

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
| Package manager (planned) | Download, verify, install, update, repair and remove game packages |

A game owns its identity, game-specific content, rules, progression, user-facing instructions and its control mapping. The platform must not assume every game is a grid RPG or uses Exile's controls.

## 4. Runtime and game isolation

The shared runtime must remain generic. It must not import game folders or contain hard-coded game IDs, character names, story branches or bespoke rules for Exile.

A game can use a supported runtime (the current implementation is grid2d) and a validated content contract. New reusable capabilities belong in the SDK/runtime; game-specific choices belong in that game's package.

The current repository still uses `worlds/` for the bundled world content. The planned `Games/` source layout is a platform distribution milestone, not a claim about the current directory structure.

## 5. Planned game package format

The planned repository layout is:

```text
Games/
  <game-id>/
    game.json
    maps/
    characters/
    dialogue/
    quests/
    assets/
    ...
```

A package manifest is expected to describe at least:

- Stable game ID and display name.
- Semantic version.
- Short description and cover asset.
- Required Omnyx runtime/API compatibility.
- Entry point or runtime type.
- Package archive location and SHA-256 digest.
- Package content and asset references.

The exact schema must be finalized against the current SDK before package implementation. Do not treat this illustrative layout as an already implemented manifest contract.

## 6. Planned install and update lifecycle

1. Omnyx reads a catalogue containing game metadata and versioned package references.
2. The user selects a game and requests installation.
3. Omnyx downloads the archive to a temporary staging location.
4. The package checksum is verified before extraction.
5. The archive is validated, including path traversal protection and manifest/runtime compatibility.
6. The package is installed atomically into a per-user data directory, separate from the executable.
7. The library reflects the installed version and exposes Play, Update, Repair and Uninstall actions.
8. Updates stage and validate the new version before replacing the old package; saves are preserved.
9. Uninstall removes the game package but should ask before deleting associated save data.

The intended location is under the user's Omnyx application data directory (for example, `%APPDATA%/Omnyx/Games/<game-id>/<version>/`). The exact final path and rollback strategy will be decided during implementation.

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

The app renders to a 640×360 logical canvas. The display layer computes a uniform scale that fits the available window/display, centres the viewport and preserves the 16:9 aspect ratio. Non-16:9 displays may have letterboxing; the image must not be stretched or cropped.

Pointer coordinates must be mapped through the same viewport size and offset used for rendering. Platform UI uses mouse interaction; gameplay controls are owned by each game. F11 and Alt+Enter toggle fullscreen, and the last windowed size is restored when leaving fullscreen.

## 9. Release distinction

The Omnyx continuous release publishes the **platform executable**. It currently bundles the available `worlds/` content. In the future, platform releases and game-package releases/catalogue entries should be independent:

- Omnyx release: application/runtime version.
- Game release: individual game package version.
- Runtime compatibility: declared by each game package.

A game content update should not require rebuilding the entire platform once remote packages are implemented.

## 10. Implementation status

| Capability | Status |
|---|---|
| Desktop library and mouse navigation | Implemented |
| In-app game scene transition | Implemented |
| Fullscreen and fractional viewport scaling | Implemented |
| Procedural platform visuals and terrain textures | Implemented |
| Continuous versioned Windows platform builds | Implemented |
| Per-game remote catalogue | Planned |
| `Games/<game-id>/` source package migration | Planned |
| Game archive publishing and SHA-256 verification | Planned |
| Download/install/update/repair/uninstall | Planned |
| Independent game package releases | Planned |
| Per-game control configuration and controller support | Future design work |

This status table is authoritative: planned items must not be presented as current features in the README or release notes.
