# OMNYX

A single-player platform for playing **story worlds** — one `.exe`, a library of games inside it.

**World #1: Exile** — a pixel-art grid RPG about a mage accused of a crime he slept through.

> One executable. A shelf of worlds. Every world built from the same content format.

*omni* (all) + *x* — one program, every kind of world.

---

## Status

**Phase:** M4 World SDK and M5 Hub + Save are merged. M6 Exile Arc 1 is implemented on PR #5. The current build has grid exploration, party AI, combat, Dreamreach and Tether foundations, plus a data-driven world SDK for dialogue, banter, quests, items, conditional map overlays, validation and world scaffolding.

| | |
|---|---|
| Platform name | **Omnyx** |
| Engine | Python 3.12 + pygame-ce |
| Target | Windows `.exe`, single-player, offline |
| First world | **Exile** — 9 arcs, 12–20 hours |
| Resolution | 640×360 logical canvas, aspect-correct fit to window or fullscreen display |
| Tile size | 32 px, grid-locked keyboard movement |
| Network | none — fully offline until Exile is complete |

What works today:

- grid movement with arrows or WASD, collision, bump and step animation
- camera follow with clamping and centring on small maps
- map loading and validation, pre-rendered ground/decor layers
- doors with fade transitions and a return stack
- four AI companions with independent wander/follow, not a snake trail
- mood meters — trust, warmth, tension — that gate joining and instincts
- `E` to talk, ask to join, or ask to stay; `Q` to hold the party
- five instincts (climb, scent, illusion, force, magic) that mutate map objects
- real-time grid combat: `J`/`Z` staff strike, `K`/`X` cast Emberlight
- four enemy archetypes with chase, windup, leash and health bars, including a boss
- companion auto-combat by stance, downed states, and revival
- mana, spell `opens` tags (Emberlight burns brambles), hitstop, shake and damage numbers
- Dreamreach entry from the cottage bed, one working dream anchor that opens a source-world obstacle on waking, and session-persistent map mutations
- Tether thresholds, nearest-target free autocast, sequential involuntary steps, and queued story hooks for later dialogue/stage systems
- death fade and respawn at the last safe point
- a generated placeholder atlas, four enemy sheets, and a test village + cottage (`worlds/_template`)
- SDK dialogue flow supports conditional lines and choices, branching labels, flag updates, and text tokens (presentation UI still pending)
- SDK quest journal supports arc/condition unlocks, step progression, choice recording, and completion rewards; dialogue, quest, banter, item and overlay data are validated through the world SDK
- Conditional map overlays alter collision, decor and placed objects per save-state snapshot without mutating the cached base map
- First playable story world: **Exile — Arc 1**, with a 60×40 Hollowbrook, four interiors, Dreamreach, dialogue choices, Stage scenes, tutorial combat, Emberlight and two side stories
- Arc 1 objectives are shown in the HUD; the internal `_template` package remains available for development but is hidden from the player hub\n- Offline world hub with optional cover thumbnails, title/blurb, progress summaries, three manual slots and a separate autosave
- Versioned atomic save/load outside the install folder; player resources, party/moods, quests, inventory, flags, visited maps and map mutations persist
- Esc pause menu with Journal, Party, Items, Map and Options pages; Save + Hub and Save + Quit actions
- Automated end-to-end hub → new game → save → return → continue coverage\n- World authoring tools: `python tools/validate.py worlds/_template\npython tools/validate.py worlds/exile --assets` and `python tools/new_world.py "My World"`
- The neutral `_template` showcase includes dialogue, choices, portrait metadata, banter, quests, items and conditional overlays
- Unit tests cover runtime combat and Dreamreach, party/mood behavior, manifest schemas, condition evaluation, dialogue/quest progression, banter selection, map overlays, whole-world validation and world scaffolding

---

## Docs

| File | Covers |
|---|---|
| [docs/DESIGN.md](docs/DESIGN.md) | Premise, tone, cast, the nine arcs, side stories |
| [docs/SYSTEMS.md](docs/SYSTEMS.md) | Movement, party AI, instincts, combat, magic, Nature & the Dreamreach, Tether, Stage mode, flags, save |
| [docs/CONTENT.md](docs/CONTENT.md) | World packages, map/dialogue/quest formats, art pipeline |
| [docs/TECH.md](docs/TECH.md) | Stack, architecture, rendering, packaging, testing |
| [docs/ROADMAP.md](docs/ROADMAP.md) | Milestones, definitions of done, risks |

---

## The one rule

> **The runtime contains zero world-specific code.**

The engine does not know who Ren or Bram is. It knows that a world exists, that it has maps, characters, dialogue and flags. Any world-specific behavior belongs in that world's data files.

This is what separates a platform from a game with a menu bolted on. If the engine ever needs a special case for Exile, the architecture has failed and the fix is in the SDK, not the engine.

---

## Quick start

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python tools\make_art.py
python tools\make_test_world.py
python main.py
```

The app opens the offline world hub. Choose a world with W/S, a manual slot with A/D (slot 4 is the autosave), then press Enter. Press F11 or Alt+Enter to toggle fullscreen; the 16:9 canvas scales to the display without stretching. Press Esc in-game for the pause menu.

Walk out of the cottage and around the village. Arrows or WASD; no mouse. `E` talks to a companion, asks them to join, or asks them to stay; `Q` holds the party in place; `J` strikes with the staff; `K` casts Emberlight. The village has wolves, a wisp, a brambleling and a boss in the north grove.

Run the tests:

```powershell
python -m unittest discover -s tests
```

Headless check (no window, exits on its own):

```powershell
python main.py --selftest 120 --screenshot _frame.png
```

Development flags:

| Flag | Effect |
|---|---|
| `--world FOLDER` | launch a world directly instead of opening the hub |\n| `--slot 1-3` | choose a manual save slot for direct launch |
| `--map MAP` | start on a specific map |
| `--at X,Y` | start on a specific tile (with `--map`) |
| `--debug` | start with the F3 overlay visible |
| `F11` / `Alt+Enter` | toggle fullscreen while preserving the 16:9 canvas |
| `--selftest FRAMES` | run headless for N frames and exit |
| `--screenshot PATH` | write the final frame (with `--selftest`) |

## Windows test builds

Every successful update merged into `main` runs the Windows release workflow. It runs the unit tests, increments the patch version in `VERSION`, builds a standalone Windows executable, and uploads it to the rolling [continuous release](https://github.com/GamerCr4cked/Omnyx/releases/tag/continuous).

Download the newest `Omnyx-X.Y.Z.exe` from that release. Older versioned builds remain available there. Pull requests run tests but do not publish builds; only updates on `main` produce a release.

---

## Licence

Private project. All rights reserved until stated otherwise.
