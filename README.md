# OMNYX

A single-player platform for playing **story worlds** — one `.exe`, a library of games inside it.

**World #1: Exile** — a pixel-art grid RPG about a mage accused of a crime he slept through.

> One executable. A shelf of worlds. Every world built from the same content format.

*omni* (all) + *x* — one program, every kind of world.

---

## Status

**Phase:** M2 complete — the party. Four companions live on the map, follow independently, earn trust through conversation, and use their instincts on the world. Exile content has not started.

| | |
|---|---|
| Platform name | **Omnyx** |
| Engine | Python 3.12 + pygame-ce |
| Target | Windows `.exe`, single-player, offline |
| First world | **Exile** — 9 arcs, 12–20 hours |
| Resolution | 640×360 internal, ×2 → 1280×720 window |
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
- a generated placeholder atlas and a test village + cottage (`worlds/_template`)
- 37 unit tests, including a scripted door round-trip and the party/mood suite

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

Walk out of the cottage and around the village. Arrows or WASD; no mouse. `E` talks to a companion, asks them to join, or asks them to stay; `Q` holds the party in place.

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
| `--world FOLDER` | play a world other than `worlds/_template` |
| `--map MAP` | start on a specific map |
| `--at X,Y` | start on a specific tile (with `--map`) |
| `--debug` | start with the F3 overlay visible |
| `--selftest FRAMES` | run headless for N frames and exit |
| `--screenshot PATH` | write the final frame (with `--selftest`) |

Build a release: `.\build.ps1` (arrives with M7).

---

## Licence

Private project. All rights reserved until stated otherwise.
