# TECH — OMNYX

Stack, architecture, rendering, packaging.

---

## 1. Stack

| Item | Choice | Why |
|---|---|---|
| Language | Python 3.12 | Already installed, fast to iterate |
| Engine | `pygame-ce` | Maintained pygame fork, better scaling and performance |
| Platform | Windows 10/11 | Target; the code stays portable anyway |
| Packaging | PyInstaller | Produces a real `.exe` |
| Art generation | Pillow | Deterministic placeholder tilesets and sprites |
| Tuning/animation | JSON | No build step between authoring and playing |

`requirements.txt`:

```
pygame-ce>=2.5
pillow>=10.0
```

No other runtime dependencies. Keep it that way. No networking library is imported anywhere in v0.1 — the game is fully offline until the deferred world library lands (`ROADMAP.md`, Deferred).

---

## 2. Display

| Property | Value |
|---|---|
| Internal resolution | 640×360 |
| Default window | 1280×720; minimum 960×540 |
| Tile size | 32 px → 20×11.25 tiles visible |
| Frame rate | 60 FPS, fixed timestep |
| Fullscreen | F11 / Alt+Enter; aspect-preserving fractional fit with letterboxing as needed |

Render everything to a 640×360 logical surface. Fit that surface to the available window/display using one uniform scale (fractional scales are allowed). Centre the viewport and letterbox when the display aspect ratio differs from 16:9; never stretch or crop the logical canvas. Pointer coordinates must use the same viewport size and offset. The windowed dimensions are remembered when toggling fullscreen.

---

## 3. Architecture

Four layers. Dependency only flows downward.

```
+--------------------------------------------------+
|  HUB          library, profiles, settings         |  <- pygame scenes
+--------------------------------------------------+
|  RUNTIME      scenes, actors, combat, ui, save    |  <- knows no world
+--------------------------------------------------+
|  SDK          world loading, validation, types    |  <- the platform API
+--------------------------------------------------+
|  WORLDS       data on disk (maps, dialogue, ...)  |  <- content
+--------------------------------------------------+
```

**The rule that must survive contact with reality:** nothing in `game/runtime` or below may import from `worlds/`. Enforced by a unit test that greps the runtime tree for the string `exile` and for any world id.

### File structure

```
Omnyx/
  main.py                  entry point; boots the hub
  requirements.txt
  build.ps1
  omnyx.spec               PyInstaller spec

  game/
    core/
      app.py               application shell, scene stack
      loop.py              fixed-step loop
      input.py             key state, buffered presses
      paths.py             project/data directories
      camera.py            follow, clamp, centre small maps
      scene.py             base scene class
      assets.py            atlas and sprite-sheet loading
      audio.py
      palette.py
      rng.py
      logging.py

    hub/
      hub_scene.py         library UI
      world_tile.py
      profiles.py

    runtime/
      world_state.py       flags, inventory, party, time (M5)
      map_loader.py
      map_render.py        pre-rendered layer surfaces
      grid.py              tile math, collision
      actors/
        actor.py           shared tile placement, stepping, drawing
        player.py          movement, HP/mana, attack/cast animation
        companion.py       wander, follow, instinct state machine, moods, combat
        enemy.py           enemy state machine, windup, health bar
      party.py             current cast, join/stay/talk, mood state
      pathfind.py          BFS path to a tile or object
      instincts.py         tag matching and object resolution
      combat/
        health.py          HP, invulnerability, downed and revival
        combat.py          damage, knockback, hitstop, spells, auto-combat
      ui/                  (M4)
      transitions.py
      save.py              (M5)
      script.py            cutscene/trigger runner (M4)

    sdk/
      manifest.py          world.json parsing
      schema.py            dataclasses + defaults
      characters.py        character sheets + mood definitions
      enemies.py           enemy definition loading
      spells.py            spell definition loading
      validate.py          the contract from CONTENT.md
      loader.py            world -> runtime objects
      conditions.py        flag expression evaluator

  worlds/
    exile/                 World #1
    _template/             a minimal world used by tests

  assets/
    shared/                fonts, ui, default placeholder art
    default_atlas/         generated tiles and sprites

  tools/
    make_art.py
    validate.py
    new_world.py           scaffolds a world folder
    map_editor.py          (phase 8)

  tests/
    support.py              headless pygame fixture
    test_grid.py            grid math + camera
    test_maps.py            manifest, layers, doors, bad input
    test_movement.py        stepping, bump, repeat, door round-trip
    test_party.py           companions, instincts, moods, join/stay
    test_combat.py          enemies, damage, spells, death/respawn
    test_runtime_isolation.py
    test_save.py            (M5)
    test_conditions.py      (M4)
```

---

## 4. Rendering

**Map layers are pre-rendered.** On map load, `ground` and `decor` are blitted once into a single surface the size of the map (60×40 tiles = 1920×1280 px, trivial for a GPU-backed surface). Each frame, the camera blits one viewport-sized rectangle from it.

- `collision` is never drawn.
- Actors and objects are drawn on top, sorted by `y`.
- Interiors render a black surround outside their bounds.
- Weather/lighting overlays (post-launch) go on a separate transparent layer.

**Sprite animation** is driven by an explicit clock, not frame count, so 60 fps and 144 Hz monitors behave identically.

**Stage mode** is a separate renderer on the same surface: parallax layers, depth-scaled sprites (integer only), light particles, grade and vignette. It shares the palette and the 640×360 target and nothing else. It is a camera and a compositor, not a second game.

**Fonts:** gameplay retains the crisp bitmap font. Desktop-facing library UI uses an antialiased system-font wrapper (Segoe UI where available) for readable labels and larger desktop-style typography.

---

## 5. Update loop

```
poll input
  |
update world state (fixed 1/60 step, repeat if behind)
  |  player input + movement -> party commands -> companions -> combat -> camera -> triggers
  |
render (uncapped within vsync)
```

- Fixed accumulation loop with a max of 5 catch-up steps to avoid spiral-of-death.
- Movement, AI and combat all tick at 60 Hz; animations interpolate.
- Input is edge-triggered where it matters (`E`, attack, cast) and held-state where it does not (movement).
- Hitstop freezes movement, AI and combat for 60 ms after a hit; the effects layer (floaters, bolts, shake) keeps ticking.

---

## 6. Save format

```json
{
  "version": 1,
  "world": "exile",
  "saved_at": "2026-12-07T21:00:00",
  "playtime": 4830,
  "map": "hollowbrook",
  "x": 20, "y": 18, "facing": "down",
  "flags": { "exiled": true, "arc": 2, "bram_trust": 3 },
  "items": { "rope": 2, "shard_memory_1": 1 },
  "party": { "ren": { "hp": 80, "spells": ["emberlight"] }, "bram": { "moods": { "trust": 3, "warmth": 2, "tension": 5 } } },
  "quests": { "side_well_witch": { "state": "done" } },
  "visited_maps": ["hollowbrook", "hollowbrook_house"]
}
```

- Written to `%APPDATA%/Omnyx/saves/<world>/slot_<n>.json`.
- Atomic write (temp file + replace) so a crash cannot corrupt a save.
- `version` drives a migration table; loading an older save runs migrations in order.

---

## 7. Performance targets

| Target | Budget |
|---|---|
| Frame time | < 6 ms at 640×360 with 4 companions, 8 enemies, 1 map |
| Map load | < 150 ms |
| Save | < 20 ms |
| Memory | < 250 MB |
| Cold start | < 2.5 s (onedir) |

Measured with a debug overlay (`F3`): frame time, entity count, map name, memory.

If a target is missed, the first lever is always fewer per-frame allocations — reuse vectors, avoid constructing tuples in hot loops.

---

## 8. Packaging

**Development:** run from source.

**Continuous Windows test release:** GitHub Actions runs the test suite on every push to `main`, then builds a standalone PyInstaller one-file executable for convenient testing. The executable includes `worlds/` and `assets/`; PyInstaller's `_MEIPASS` directory is used to resolve those bundled resources. Player saves remain in `%APPDATA%/Omnyx` and are not stored beside the executable.

The workflow increments the patch component of `VERSION` for each successful main build and publishes the versioned executable to the rolling `continuous` pre-release. Pull requests run tests but do not publish releases. The release keeps older versioned executables so a previous build can still be downloaded.

A one-file build starts more slowly because it extracts its bundled resources to a temporary directory. This is accepted for the first downloadable test build; a portable onedir ZIP can be added later if startup time or antivirus false positives become a problem.

**Bundle:** `worlds/`, `assets/`, and the runtime are embedded in the one-file executable. Player save data stays outside the installation so updates do not overwrite progress.

**Current distribution is offline.** The desktop library is local and the current executable bundles the available content from `worlds/`. There is no in-app game downloader, remote catalogue, telemetry or game-package updater in the current build. See `PLATFORM.md` for the intended platform/game separation and the planned package lifecycle.

**Planned: downloadable game packages.** The future catalogue/package manager is a platform feature, not an Exile-only feature. Its design requirements are:

- static read-only catalogue over HTTPS
- data-only world zips, SHA-256 verified before extraction
- installs to `%APPDATA%/Omnyx/worlds`, never to the program folder
- no downloaded executables and no client auto-update
- the folder-drop path keeps working, so offline play is never reduced

**Icon:** generated from the Ren sprite, 256×256 `.ico`.

---

## 9. Testing

- **Unit:** grid math, camera clamping, manifest/map validation, condition evaluation, save round-trip, validator rules.
- **Party:** independent placement, join/stay/talk trust gate, mood clamping and instinct thresholds, pathfinding, and instinct resolution against map objects.
- **Isolation:** a test that fails if `game/runtime/**` contains a world id, character name, or other world-specific string.
- **Door round-trip:** a scripted walk from the village into the cottage and back, asserting the return stack and landing tiles.
- **Smoke:** boot the `_template` world, walk 20 tiles, enter a door, save, reload, verify state (save part arrives in M5).
- **World validation:** `tools/validate.py` runs on every world and is part of the build.
- No automated UI testing. Manual playtest checklist per milestone instead.

---

## 10. Risks

| Risk | Likelihood | Mitigation |
|---|---|---|
| Nine arcs is more content than expected | High | Arc 1 must be genuinely good before Arc 2 starts; side stories absorb extra ideas |
| Procedural art looks bad | Medium | Palette discipline; replace atlas with real art if it becomes the bottleneck |
| Companion AI feels dumb | High | Behaviour stack is small and tunable from JSON; playtest early, in Milestone 2 |
| Instincts trivialise level design | Medium | Instincts are range-limited and visible; puzzles gate *which* companion is present |
| Studio (world editor) balloons | High | It is last, and it is optional |
| Python performance ceiling | Low | Grid RPG at 640×360 is far below the ceiling; profile before optimising |

---

## 11. Definition of done for v0.1

- Hub launches, lists `exile` and `_template`
- Exile Arc 1 playable start to finish
- Four companions follow correctly and use instincts
- Combat, dialogue, save/load all functional
- `tools/validate.py` passes
- `Omnyx.exe` runs on a clean Windows machine
\n\n## 12. Platform UI and display assets\n\nThe Omnyx library is a mouse-driven desktop interface, not a keyboard-only console menu. It presents the platform identity, game cards, featured-game artwork, save slots and status information. The backdrop and fallback cover are generated procedurally with pygame primitives, avoiding remote image dependencies. Ground rendering adds deterministic micro-textures to terrain and built surfaces (including grass, dirt, paths, sand, water, stone and wood). These are presentation features; they do not add game-specific logic to the shared runtime.\n\nThe application uses a 640×360 logical canvas. `fit_viewport()` computes the fitted render size, centred offset and uniform scale. Fullscreen toggles use F11 or Alt+Enter. Mouse positions are converted using the exact fitted viewport dimensions and offsets so hit-testing stays aligned at fractional scales.\n