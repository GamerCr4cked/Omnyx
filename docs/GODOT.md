# Godot migration

The runtime is moving from Python/pygame to **Godot 4.7.2 + GDScript**. The
Python build stays in `main` and in this branch as the reference implementation
until parity is reached.

## Why Godot

- 2D pixel-art workflow now, real 3D in the same engine later.
- Built-in editor, tilemap, animation, audio, particles and shaders.
- One Windows export pipeline, no custom engine work for the platform shell.
- GDScript keeps the iteration speed of the Python prototype.

## Layout

| Path | Purpose |
|---|---|
| `project.godot` | Godot project at the repository root so it can read `worlds/` and `assets/` directly |
| `src/Main.gd` | bootstrap, map flow, Dream/Tether, saves, stage playback |
| `src/data/` | world, map and save data logic (world-agnostic) |
| `src/world/` | map renderer, player and companion |
| `src/ui/` | HUD and Stage player |
| `assets/shaders/dream.gdshader` | cold-violet dream grading |
| `tests/run_tests.gd` | headless parity tests |
| `.github/workflows/godot-ci.yml` | import, tests, headless boot and a Windows artifact |

## Run locally

```powershell
godot --path . --editor          # first open, generates .godot/
godot --path .                   # play
godot --headless --path . --script res://tests/run_tests.gd
```

## Controls

| Key | Action |
|---|---|
| WASD / arrows | move on the tile grid |
| E | interact, sleep, touch a dream anchor, wake when the anchor already holds |
| Q | wake from a dream |
| Enter / Space | advance a Stage shot |
| F11 | toggle fullscreen |

## Slice scope

- `ren_house` loaded from the existing world JSON.
- Grid movement, collision, camera clamp and pixel-snapped follow.
- Ren sprite sheet and one companion from `world.characters`.
- Dream map (`<map>_dream`), dream shader, one anchor, real-map mutation.
- `opening_dream` Stage scene.
- One JSON save slot under `user://saves/`.
- Companion mood panel.

Combat, the hub, all four save slots and the full story trigger set are the next
slices.

## Deliberate fixes carried into the port

- Dream anchors are only drawn on dream maps, never on the real room.
- The sealed door draws bramble art, so there is something visible to solve.
- An anchor already resolved cannot spend Tether a second time.
- Pressing E on an anchor that is already queued wakes the player instead of
  trapping them beside it.
- Saves happen on map/stage boundaries, not every frame while a Stage is busy.
- HUD columns are reserved so the objective cannot run under the location label.
- The runtime contains no Exile map ids, character names or story flags; the
  entry manifest is an export setting on `Main`.
