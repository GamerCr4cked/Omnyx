# ROADMAP — OMNYX

Milestones, in order. Each one ends with something that runs.

---

## How this works

- **Each milestone is playable.** Not "done" in the sense of finished — playable in the sense that you can launch it and do something.
- **No milestone starts before the previous one is playable.** This is the rule that keeps a nine-arc game from collapsing into an unfinished engine.
- **Arcs 2–9 are content work**, not engine work. By the time Arc 2 begins, the engine should be frozen except for bug fixes and the one system each arc introduces.

---

## M0 — Scaffold

**Goal:** a window opens and closes cleanly.

- [x] Project folders created per `TECH.md`
- [x] `requirements.txt`, venv, `.gitignore`
- [x] `main.py` boots a 1280×720 window with a 640×360 render surface
- [x] Fixed-timestep loop with `F3` debug overlay
- [x] Palette module and bitmap font
- [x] Git repository initialised

**Done when:** `python main.py` shows a coloured window with an FPS counter.

**Built:** `game/core/{app,loop,input,scene,font,palette,log,rng}.py` and `game/boot_scene.py`. Loop is capped by `Clock.tick(60)` and fed through the fixed-step accumulator. `--selftest N` runs headless, `--screenshot PATH` saves the final canvas, `--debug` starts with F3 on.

**Known cut:** the bitmap font falls back to uppercase for lowercase glyphs. Resolved in M1: the font now carries both cases.

---

## M1 — Runtime core

**Goal:** you can walk around a map.

- [x] Grid math (`tile → world`, `world → tile`)
- [x] Map loader and JSON schema
- [x] Pre-rendered layer rendering
- [x] Camera with follow and clamp
- [x] Player actor: 4-way movement, facing, bump, step animation
- [x] Collision from the collision layer
- [x] Doors with fade transition and return stack
- [x] One test map with a house interior

**Done when:** you can walk out of a house, across a village, and back in.

**Built:** `game/runtime/{grid,map_loader,map_render,transitions,world_scene}.py`, `game/runtime/actors/player.py`, `game/sdk/{manifest,schema,loader}.py`, `game/core/{paths,assets,camera}.py`. `tools/make_art.py` generates the placeholder atlas and Ren's 3×4 sheet deterministically; `tools/make_test_world.py` generates `worlds/_template` (a 36×24 village and an 18×11 cottage). Doors choose their target explicitly, or pop the return stack when `to_map` is absent. Movement: 130 ms per step, 220 ms before held-direction repeat, 90 ms bump; the tile updates at the start of the step. `--map`, `--at`, `--selftest` and `--screenshot` support checking any map without playing to it.

**Known cuts:** placeholder art only; one player actor; no NPCs, triggers or dialogue yet; the camera snaps on map entry and follows immediately thereafter.

**Tests:** 20 unit tests cover grid math, camera clamping, manifest/map validation, door targets, runtime isolation, movement/bump/repeat, and a scripted walk from the village into the cottage and back.

---

## M2 — The party

**Goal:** it feels like a group, not a character with followers.

- [x] Companion actor with per-character animation
- [x] Behaviour stack: follow → instinct (combat in M3)
- [x] The four personality profiles (Fen, Mira, Ysolde, Bram)
- [x] Instinct system: climb, scent, illusion, force, magic
- [x] Visual instinct feedback (icon, walk to object, animation)
- [x] `Q` hold/engage command
- [x] `E` ask to join/stay with mood-gated trust
- [x] Mood meters (trust, warmth, tension) affecting behaviour

**Done when:** four companions follow into a house, and Mira automatically climbs a ledge while Bram smashes a rock in the same room.

**Built:** `game/runtime/party.py`, `game/runtime/actors/{actor,companion}.py`, `game/runtime/{pathfind,instincts}.py`, `game/sdk/characters.py`. Companions are ordinary actors placed by map data at authored home tiles. Unjoined, they wander around home; joined, they BFS-pathfind to Ren and warp only when the gap exceeds 8 tiles. `E` talks, asks to join, or asks to stay; trust gates the join and talking raises trust on a short cooldown. `Q` holds the party. Moods (`trust`, `warmth`, `tension`) are authored per character, drawn in a panel when Ren is near, and persist across map changes for the session. Instincts match object tags, walk the companion to the target, play a hop, then clear collision and swap in the object's `becomes` tile. `tools/make_art.py` now generates five 3×4 character sheets and five instinct icons; `_template` places all four companions and includes a breakable rock and a climbable fence.

**Known cuts:** moods reset on relaunch — saving is M5, so only the session is persistent. Nothing but talking and instinct use changes a mood until the dialogue runtime lands in M4. Placeholder art only; no combat, damage or enemies yet.

**Tests:** 37 unit tests total; 17 new party/mood tests cover placement, character profiles, independent following, warp separation, join/stay and the trust gate, mood clamping and thresholds, and instinct resolution.

---

## M3 — Combat and magic

**Goal:** fights are short, readable, and fun.

- [x] Player attack + cast, facing-based, cooldown
- [x] Enemy base with `idle → alert → chase → attack → recover`
- [x] Companion auto-combat per stance
- [x] Health, damage, knockback, invulnerability, hitstop
- [x] Downed state and revival
- [x] Mana and spell system with `opens` tags
- [x] First three enemies + one boss archetype
- [x] Dream resource, pending-change queue, and one working anchor
- [ ] Tether resource and the graded loss-of-control hooks
- [x] Death → respawn at safe point

**Done when:** a wolf pack can kill you, and you can kill it back.

**Built — slice 1 (2026-12-09):** `game/runtime/combat/{health,combat}.py` and `game/runtime/actors/enemy.py`. Ren has 20 HP and 10 mana, a 3-damage staff strike on `J`/`Z` (300 ms), and Emberlight on `K`/`X` (4 damage, 2 mana, range 2, 0.75 s, opens `bramble`/`dark`). Four enemy archetypes — wolf, wisp, brambleling, and the Bramble Warden boss — live in `_template/enemies`; six are placed in the village. Enemies wind up, telegraph, chase with BFS, leash home, and drop damage numbers and hitstop on contact. Companions auto-strike by stance, go down at 0 HP, and revive after 8 seconds or when the fight ends. Death fades to the last door and restores HP and mana. `tools/make_art.py` generates four enemy sheets and a bramble tile; `tools/make_test_world.py` generates the enemy placements and `spells_start`.

**M3 follow-up (2026-12-09):** Dream/Tether resources now reject invalid spending and nested Dreamreach entry; Tether threshold lookup returns the nearest lower threshold. Dream-anchor resolution is guarded, permanent anchors cannot be reused, and bridge repair clears collision. The 60-point hook now walks one tile at a time without teleporting or accepting movement input mid-step. The 40-point hook casts the selected spell at the nearest in-range enemy without spending mana. Lower thresholds enqueue typed story hooks for M4 dialogue and M6 Stage sequences to consume.

**Known cuts:** only the template cottage has a Dreamreach map and one working anchor; broader anchor action types and authoring validation need more coverage. The 20/10/0 Tether hooks are event hand-offs, not complete dialogue or Stage sequences; M3 remains in progress. No XP, no sound, no ranged enemies; damage numbers and shake are always on. Spells are cast-only from the HUD — no spell switching menu yet. HUD does not auto-hide. Mana does not regenerate, and companion HP is restored on map entry; both wait for the rest/saving systems.

**Tests:** 69 unit tests total; 12 new tests cover the Dreamreach round-trip, Dream/Tether invariants, anchor mutation, free nearest-target autocast, and sequential Tether autowalk. The existing 20 combat tests still cover attack/cooldown/miss, knockback collision, invulnerability, down/revive, mana and range, bramble opening (including no double-resolve), enemy notice/chase/return, companion auto-strike/revival, and death/respawn.

---

## M4 — World SDK

**Goal:** the platform can load a world it has never seen.

**M4 complete (2026-12-09):** the SDK validates manifests and loads maps, characters, enemies, spells, items, dialogue, quests, banter and overlays. The condition evaluator is shared by dialogue, quests and overlays. Dialogue carries portrait metadata and supports choices, branches, flags and tokens; banter has participant/condition/cooldown selection; quests track unlocks, step conditions, choices and rewards; overlays return save-state-specific map copies. `tools/validate.py` performs whole-world validation and cross-reference checks, while `tools/new_world.py` scaffolds a fresh package. The neutral `_template` exercises these features. Presentation screens and persistent save integration are M5/runtime work.

- [x] `world.json` manifest parsing and validation
- [x] Condition/flag evaluator (generic flags, items, moods, quests; nested all/any/not and fail-closed operators)
- [x] Dialogue runtime with portraits, choices, tokens
- [x] Banter system (dialogue-authored and standalone entries, condition/participant/cooldown selection)
- [x] Quest and side-story runtime (unlock conditions, steps, choices, rewards, side-story dependency validation)
- [x] Map mutation overlays (collision, decor and object add/remove, applied to isolated map copies)
- [x] `tools/validate.py`
- [x] `tools/new_world.py`
- [x] Neutral `_template` showcase world that exercises every SDK feature without Exile story content

**Done — 2026-12-09:** `_template` passes the whole-world validator and its SDK showcase tests; its dialogue, quests, banter and item data are neutral sample content. The platform can now create and structurally validate a new world package.

---

## M5 — Hub and saving

**Goal:** it is a platform, not a program.

- [x] Hub scene with world library tiles
- [x] Cover art support, title, blurb, map/playtime progress display
- [x] Three manual slots plus a separate autosave per world
- [x] Save/load with atomic writes, versioning and v0 → v1 migration
- [x] Autosave on map changes and Dreamreach mutations; arc-boundary hook
- [x] `Esc` menu with journal, party, items, map and options pages
- [x] Persistent player, party, quest, inventory, flag and map-mutation state

**Done:** launch → choose world and slot → play → save → return to hub/quit → relaunch → continue. Verified by the automated hub-flow and persistence tests.

---

## M6 — Exile, Arc 1

**Goal:** the first hour is genuinely good.

- [x] Opening dream sequence and playable Dreamreach puzzle
- [x] Ren's house, three examinable objects
- [x] The accusation scene with dialogue and one meaningful choice
- [x] Exile sequence and data-authored party formation
- [x] Hollowbrook village map (60×40) with 4 interiors
- [x] The road and first camp
- [x] Stage mode renderer, `camp_night` set, directed camp scene
- [x] Tutorial wolf fight
- [x] Emberlight granted; first bramble opened
- [x] First Dreamreach puzzle — open one door from inside the dream
- [x] Two playable side stories: *The Well Witch*, *One Last Look*
- [x] Arc 1 flags recorded for later arcs
- [x] Active objective displayed in the world HUD

**Done:** automated coverage validates the Exile package, story branches, Dreamreach puzzle, tutorial combat reward, side-story interactions and hub-independent play flow. No manual in-game playtest was performed.

---

## M7 — Arc 1 polish and first exe

**Goal:** something you can hand to someone.

- [ ] All placeholder art regenerated and consistent
- [ ] Ambient audio and SFX pass
- [ ] Balance pass on combat and XP
- [ ] Playtest notes actioned
- [ ] PyInstaller onedir build
- [ ] Icon
- [ ] README for players

**Done when:** `Omnyx.exe` runs on a clean Windows machine and Arc 1 is completable.

---

## M8 — Arcs 2–6

**Goal:** the locked half of the story exists.

Repeat per arc:

- [ ] Map set (hub + dungeon + interiors)
- [ ] Character arc beats and dialogue
- [ ] New system from `DESIGN.md`
- [ ] Boss
- [ ] 3–5 side stories
- [ ] Map mutations for previously visited locations
- [ ] Dreamreach sequence wherever the arc's story uses it
- [ ] Arc-opening and closing Stage scenes
- [ ] Validate + playtest

**Order:** 2 → 3 → 4 → 5 → 6, in that order, because each arc reveals information the next one needs.

**Done when:** the party reaches Thornfield and Bram's arc resolves.

---

## M9 — Arcs 7–9

**Goal:** finish the story.

**This milestone begins with a design decision:** the ending has not been chosen. Before any of Arc 7 is built, we pick:

1. What the wound under Hollowbrook actually is
2. What Osric did forty years ago to the last person Nature chose
3. Which of the three endings ship — and whether all three do
4. What the bond values change about the final choice

Then the arcs are built to that decision, so nothing has to be rewritten.

- [ ] Ending decided and written down
- [ ] Arc 7 — the dream
- [ ] Arc 8 — Osric
- [ ] Arc 9 — homecoming, all three endings implemented
- [ ] Full-game balance pass
- [ ] Full-story continuity pass (every reveal checked against earlier arcs)

**Done when:** the last arc ends, and the credits can roll.

---

## M10 — A second world

**Goal:** prove the platform.

- [ ] A small world, 30–60 minutes, a different genre
- [ ] Built only from SDK features
- [ ] No engine changes permitted
- [ ] Ships in the hub next to Exile

**Done when:** the second world was made without touching `game/runtime/`.

If that requires engine changes, the SDK is wrong and we fix the SDK, not the world.

---

## M11 — Studio (optional, long-term)

A built-in world editor: paint tiles, place objects, write dialogue, test-play, export a folder.

- [ ] Tile painting
- [ ] Collision painting
- [ ] Object placement
- [ ] Dialogue editor
- [ ] Playtest button
- [ ] Export to `worlds/`

This is the largest single milestone and is explicitly allowed to be cut.

---

## M12 — Release

- [ ] Performance pass against `TECH.md` budgets
- [ ] Save migration tested from every prior version
- [ ] Accessibility: text speed, shake and flash toggles, colour-blind safety on HP bars
- [ ] Portable zip + installer
- [ ] Trailer/itch page if desired

---

## Deferred — remote world library

**Not part of v0.1, and not part of Exile's build.** Exile ships complete first; only then does the library become remote.

The rule until that day: **every build is fully offline.** No network calls, no update checks, no telemetry, no remote catalogue. `worlds/` is read from disk and nothing else.

When the downloadable game library is implemented:

- a static, read-only catalogue fetched over HTTPS
- data-only world zips, hash-verified (SHA-256) before install
- installed to `%APPDATA%/Omnyx/worlds`, never into the program folder
- no downloaded executables, no client auto-update, no accounts
- the library is opt-in; offline play keeps working unchanged

This keeps the first release a single-player `.exe` that cannot be broken by a server going down.

---

## Current position

```
M0  Scaffold            [x] done 2026-12-08
M1  Runtime core        [x] done 2026-12-08
M2  Party               [x] done 2026-12-09
M3  Combat              [~] combat slice + Tether hooks in progress 2026-12-09
M4  SDK                 [~] condition evaluator foundation 2026-12-09
M5  Hub + save          [ ]
M6  Arc 1               [ ]
M7  Polish + exe        [ ]
M8  Arcs 2-6            [ ]
M9  Arcs 7-9            [ ]
M10 Second world        [ ]
M11 Studio              [ ]
M12 Release             [ ]
```

---

## Open questions to settle before they block work

| Question | Blocks | Settle by |
|---|---|---|
| Ending: what is under Hollowbrook? | M9 | before M8 starts |
| Does the player name Ren, or is he fixed? | M6 | before M6 |
| Inventory scope — how many item slots? | M5 | **Settled:** stack-based item counts keyed by item id; each ItemDef controls stack size, no fixed grid capacity. |
| Can companions be permanently lost? | M8 | before M8 |
| Difficulty options? | M7 | before M7 |

None of these block M0–M4.
\n\n## Platform polish and distribution notes\n\nThe desktop library, mouse-driven selection, in-app launch transition, procedural UI art, terrain micro-textures, F11/Alt+Enter fullscreen and fractional aspect-preserving viewport scaling are implemented. The current app release is the platform executable and still bundles the available `worlds/` content. The next platform distribution work is the `Games/` package migration and remote catalogue described in `docs/PLATFORM.md`; do not mark those package-manager capabilities complete until install/update/uninstall tests pass.\n