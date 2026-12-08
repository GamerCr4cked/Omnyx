# OMNYX

A single-player platform for playing **story worlds** — one `.exe`, a library of games inside it.

**World #1: Exile** — a pixel-art grid RPG about a mage accused of a crime he slept through.

> One executable. A shelf of worlds. Every world built from the same content format.

*omni* (all) + *x* — one program, every kind of world.

---

## Status

**Phase:** Documentation. Planning is complete; no code written yet.

| | |
|---|---|
| Platform name | **Omnyx** |
| Engine | Python 3.12 + pygame-ce |
| Target | Windows `.exe`, single-player, offline |
| First world | **Exile** — 9 arcs, 12–20 hours |
| Resolution | 640×360 internal, ×2 → 1280×720 window |
| Tile size | 32 px, grid-locked keyboard movement |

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

## Quick start (once code exists)

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

Build a release:

```powershell
.\build.ps1
```

Headless check (no window, exits on its own):

```powershell
python main.py --selftest 120 --screenshot _frame.png
```

Other flags: `--debug` starts with the F3 overlay visible.

---

## Licence

Private project. All rights reserved until stated otherwise.
