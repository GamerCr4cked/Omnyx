# CONTENT — OMNYX

How game content is packaged, authored, validated, and loaded. This document describes the current world SDK contract; the future downloadable game-package manifest is specified separately in `PLATFORM.md`.

Anything written here must work for a world that is not Exile.

**Implementation status (M6 in review):** the SDK validates world manifests and loads maps, characters, enemies, spells, items, dialogue, quests and banter. Shared conditions power dialogue, quests and map overlays. M5 adds persistent save slots, autosave, quest/inventory/flag state and map mutation restoration. M6 adds a generic dialogue presenter, skippable Stage-mode scenes and a first complete Exile world package. The Exile package is content, not engine code: the runtime still reads world IDs, characters, dialogue, maps, stages and quests from data. `tools/validate.py` now validates Stage scenes and referenced visual sets as well as the rest of the world package; `tools/new_world.py` creates a starter package.

---

## 1. A world is a folder

```
worlds/exile/
  world.json              manifest
  characters/             one JSON per character
  enemies/                one JSON per hostile archetype
  maps/                   one JSON per map
  dialogue/               one JSON per conversation (or one-line banter)
  banter/                 optional standalone ambient lines
  quests/                 one JSON per quest or side story
  overlays/               conditional map mutations
  stages/                 parallax sets for Stage-mode scenes
  spells/                 spell definitions
  items/                  item definitions
  audio/                  music and sfx
  assets/                 images (or a shared pack reference)
  cover.png               library tile art
```

For the current offline build, drop the folder into `worlds/` and the local library lists it. No registration step or build tool is required. This is the current bundled-content workflow, not the future remote download/install flow.

---

## 2. `world.json`

```json
{
  "id": "exile",
  "title": "Exile",
  "version": "0.1.0",
  "runtime": "grid2d",
  "author": "",
  "engine": ">=0.1.0",
  "blurb": "A mage is exiled from the only home he remembers.",
  "cover": "cover.png",
  "start_map": "hollowbrook_house",
  "start_x": 5,
  "start_y": 6,
  "start_facing": "down",
  "entry_story": "arc1",
  "characters": ["ren", "fen", "mira", "ysolde", "bram"],
  "playable": "ren",
  "party_start": [],
  "spells_start": ["emberlight"],
  "asset_pack": "default",
  "player_sprite": "ren.png"
}
```

`spells_start` lists the spell ids Ren knows at the start. Each must exist in `spells/`.

`asset_pack` lets a world reuse the engine's built-in placeholder art (`default`) instead of shipping its own. `player_sprite` is resolved inside the world first, then the default pack; it must be a 3-column × 4-row sheet of 32×32 frames in the order down, left, right, up.

`runtime` selects which engine plays the world. **`grid2d` is the only runtime implemented in v1.** The hub is runtime-agnostic — it lists and launches worlds without knowing how they play — so a 3D runtime, a card game runtime, or a visual-novel runtime can be added later without changing the library, the save manager, or the world format.

---

## 3. Condition expressions

The SDK exposes `game.sdk.conditions.evaluate(condition, flags=..., items=..., moods=..., quests=...)`. Missing values and malformed expressions fail closed. Empty conditions match. Supported examples:

```json\n{ "flags": { "exiled": true, "arc": ">1" } }\n{ "items": { "rope": ">=1" } }\n{ "moods": { "bram.trust": ">=3" } }\n{ "quests": { "side_well_witch": "done" } }\n{ "all": [{ "flags": { "exiled": true } }, { "not": { "flags": { "ending": true } } }] }\n```

Values may be literals, numeric comparison strings (`>`, `>=`, `<`, `<=`, `=`, `!=`), or single-operator objects (`eq`, `ne`, `gt`, `gte`, `lt`, `lte`, `in`, `not_in`, `exists`). `all`, `any`, and `not` compose nested expressions. The evaluator is independent of any particular world and is intended to be shared by dialogue, quests, triggers, and map overlays.

---

## 4. Map format

```json
{
  "id": "hollowbrook",
  "name": "Hollowbrook",
  "type": "town",
  "width": 60,
  "height": 40,
  "tile": 32,
  "music": "audio/hollowbrook.ogg",
  "ambient": "audio/wind.ogg",
  "instincts": true,
  "palette": ["grass", "grass_tall", "dirt", "stone", "water", "tree", "wall", "roof", "door", "fence"],
  "layers": {
    "ground": [ /* width*height ints, row-major */ ],
    "decor":  [ /* width*height ints, -1 for empty */ ],
    "collision": [ /* width*height ints, 1 = blocked */ ]
  },
  "objects": [
    {
      "type": "door", "id": "door_ren_house",
      "x": 18, "y": 12,
      "to_map": "hollowbrook_house", "to_x": 5, "to_y": 6, "facing": "up",
      "transition": "fade"
    },
    {
      "type": "npc", "id": "npc_mira",
      "char": "mira", "x": 22, "y": 19, "facing": "left",
      "dialogue": "mira_gate_1",
      "condition": { "flags": { "arc": "1" } }
    },
    {
      "type": "trigger", "id": "trg_exile",
      "x": 8, "y": 20, "w": 3, "h": 2,
      "on_enter": "cutscene_exile"
    },
    {
      "type": "spawn", "id": "default", "x": 20, "y": 18
    },
    {
      "type": "breakable", "id": "rock_1", "x": 31, "y": 9, "tag": "breakable",
      "removes_collision": true
    }
  ]
}
```

**Layer encoding:** row-major arrays of integers, `-1` meaning empty. Simple and debuggable. If map files ever get large, add an optional RLE variant — the loader should accept both from day one by key name (`layers` vs `layers_rle`).

**Palette:** each map declares its own `palette` list of atlas tile names, and every layer value indexes that list. `decor` may be omitted and defaults to `-1` everywhere. `collision` is strictly `0` or `1`.

**Doors:** a door with `to_map` moves to that map and pushes the current map, door tile and reverse facing onto a return stack. A door without `to_map` pops the return stack — that is how the cottage exit gets back to the village door without duplicating coordinates.

**Object types the runtime must support:**

| Type | Purpose |
|---|---|
| `door` | map transition, with return-stack memory |
| `npc` | a character placed on the map with dialogue |
| `trigger` | fires a script/flag on step |
| `spawn` | named respawn/teleport target |
| `enemy` | a hostile archetype placed on the map (`"enemy": "wolf"`) |
| `breakable` | destroyed by Bram's instinct |
| `climbable` | climbed by Mira's instinct |
| `false_wall` | revealed by Ysolde's instinct |
| `hidden` | revealed by Fen's instinct |
| `seal` | opened by a spell with matching `opens` tag |
| `item` | pickup |
| `sign` | readable text |
| `dream_anchor` | a dream object that can write a change back into the real world |

### Dream maps

A map with `"type": "dream"` is the dream vision of another map, not a new place. It reuses the real map's geometry and adds dream-only objects.

```json
{
  "id": "hollowbrook_dream",
  "type": "dream",
  "of_map": "hollowbrook",
  "palette_override": "dream_cold",
  "anchors": [
    {
      "id": "anc_well_lid",
      "x": 24, "y": 30,
      "real_object": "well_lid",
      "actions": ["open"],
      "cost": 1,
      "permanent": true
    }
  ]
}
```

**Rules enforced by the validator:**

- every `anchor.real_object` must exist on `of_map`
- every `action` must be one of `open`, `reveal`, `repair`, `read`
- `of_map` must be a map the player has visited (checked at runtime, not validation)
- dream maps never contain `door` objects — you leave a dream by waking, not by walking

Worlds may add custom `data` to any object; the runtime passes it through untouched.

**Trigger data.** A `trigger` fires when the player steps on its rectangle. `once_flag` makes it fire a single time; `stage` names a Stage scene to play; `on_enter` is the legacy scene hook. `requires` uses the same flag vocabulary as dialogue conditions (`flags`, `not_flags`, `opened`, `any`) and is checked before the trigger fires, so a scene can wait for a later beat without a second map. Item pickups may carry `set`, a flag dictionary applied when the item is taken.

---

## 5. Character format

```json
{
  "id": "bram",
  "name": "Bram",
  "race": "superhuman",
  "role": "vanguard",
  "age": 37,
  "portrait": "assets/bram_portrait.png",
  "sprite": "assets/bram_sheet.png",
  "health": 14,
  "ai": {
    "follow_distance": 3,
    "stance": "vanguard",
    "avoid_tags": ["ren_spell"],
    "charge_enemies": true
  },
  "instinct": { "type": "force", "range": 2, "tags": ["breakable", "barrier"] },
  "moods": {
    "trust": 5,
    "warmth": { "default": 4, "min": 0, "max": 10 },
    "tension": 3
  },
  "dialogue": { "voice": "gruff", "banter_rate": 0.4 }
}
```

The runtime reads `ai` and `instinct` as generic behaviours. It does not know that Bram is a swordsman — `stance: vanguard` and `instinct.type: force` are what matter. `health` is the companion's combat pool and defaults to 10.

**Moods** (`trust`, `warmth`, `tension`) are simple integers with optional `min`/`max` overrides. They affect runtime behaviour:
- `trust < 3` → companion refuses to join when asked
- `trust < 2` or `tension > 7` → companion refuses to act on instincts
Worlds modify moods through dialogue, quests, and camp scenes; the runtime only stores and clamps them.

---

## 6. Dialogue format

```json
{
  "id": "mira_gate_1",
  "lines": [
    { "speaker": "osric", "text": "Ren of Hollowbrook. You stand accused of cursing this village." },
    { "speaker": "mira",  "text": "He didn't do anything! I was with him!" },
    {
      "speaker": "ren",
      "text": "Say it to my face, then.",
      "choices": [
        { "text": "I have done nothing.", "goto": "calm" },
        { "text": "Who told you this?",  "goto": "press", "set": { "asked_who": true } }
      ]
    },
    { "label": "calm",  "speaker": "osric", "text": "Then why did the well turn black?" },
    { "label": "press", "speaker": "osric", "text": "That is not your concern. Leave." }
  ]
}
```

**Supported per line:**

| Key | Meaning |
|---|---|
| `speaker` | character id, or `narrator` |
| `text` | body text with tokens |
| `portrait` | override |
| `choices` | branch list |
| `set` | flags to set on display |
| `goto` / `label` | jumps |
| `if` | condition to show/fire |
| `sfx` / `music` | audio cues |
| `shake` / `flash` | camera effects |
| `wait` | pause in ms |

**Tokens:** `{player}`, `{party}`, `{flag:name}`, `{item:name}`, `{if flag:name}…{else}…{end}`. The current SDK dialogue session expands these tokens and evaluates line/choice conditions. It applies each line's `set` flags on entry and a selected choice's `set` flags before following its `goto`. Use load_dialogue(world_path, dialogue_id) to read a validated package file. The presentation layer still needs to render portraits, text, and choice selection.

**Banter** uses the same structure with exactly one line and a top-level `banter: true` flag. The SDK extracts it into the walking-banter pool rather than a dialogue session. An equivalent compact format may be authored as one file in `banter/`; it supports `id`, `text`, `speaker`, `portrait`, `if`, `participants`, `cooldown` and `weight`. `BanterPool.choose(state, tick=..., participants=...)` returns the next eligible line or `None`. Conditions and participant requirements are checked before cooldown-aware weighted selection.

---

## 6a. Stage scene format

Stage scenes live in `stages/<scene-id>.json`. Their shared visual sets live beside them as `stages/<set-id>.json`.

```json
{
  "id": "camp_arc1",
  "mode": "stage",
  "title": "First Night",
  "set": "camp_night",
  "cast": { "mira": "front", "fen": "mid", "ysolde": "mid", "bram": "back" },
  "shots": [
    { "speaker": "mira", "focus": "mira", "camera": "push_in", "text": "Stay here with us tonight." },
    { "speaker": "fen", "focus": "fen", "camera": "hold", "text": "I will take first watch." }
  ],
  "on_complete": {
    "set": { "camp_scene_seen": true, "arc": 2 },
    "party_join": ["fen", "mira", "ysolde", "bram"]
  }
}
```

Cast depth is `back`, `mid`, or `front`. Shots are advanced with Enter and the whole scene can be skipped with Esc; both paths apply the authored completion flags. Camera cues include `hold`, `push_in`, `pull_out`, `pan_left`, `pan_right`, and `drift`. A Stage set may define RGB triplets for `sky`, `far`, `mid`, `ground`, and `foreground`, plus optional set-specific presentation data such as `fire_x`.

## 6b. Story arcs

A story document lives in `story/<id>.json` and is a list of beats with a shared condition evaluator. `world.json` names the entry story (`entry_story`); saves record the active story id and beat index, so a game can hold more than one arc without runtime changes.

```json
{
  "id": "arc1",
  "beats": [ { "id": "out", "title": "Out", "objective": "Leave Hollowbrook.", "complete_if": { "flags": { "exiled": true } } } ],
  "next": {
    "story": "arc2",
    "set": { "arc2_started": true },
    "map": "thornreach_gate", "x": 19, "y": 18, "facing": "up",
    "stage": "thornreach_arrival"
  }
}
```

`next` is optional. When the final beat completes, the runtime fades out, applies `set`, swaps to the named story, moves to `map`/`x`/`y` with `facing`, and plays `stage` if present. Nothing in the runtime knows either story's id.

## 7. Quest and side-story format

```json
{
  "id": "side_well_witch",
  "title": "The Well Witch",
  "type": "side",
  "giver": "npc_marra",
  "unlocks": { "after_arc": 1, "before_arc": 2 },
  "requires": { "flags": { "exiled": true } },
  "map": "hollowbrook",
  "steps": [
    { "id": "hear_rumor",  "text": "Ask Marra about the well." },
    { "id": "meet_child",  "text": "Find who is down there.",
      "condition": { "flags": { "hear_rumor": true } } },
    { "id": "fetch_rope",  "text": "Bring a rope from the shop." },
    { "id": "resolve",     "text": "Decide what to do about it.",
      "choices": ["tell_marra", "keep_secret"] }
  ],
  "reward": { "xp": 40, "flags": { "well_resolved": true } }
}
```

Side stories **must not** be required by any main-story condition. This is enforced by the SDK validator.

Use `load_quests(world_path)` to read all quest definitions in stable filename order; malformed files and mismatched ids are rejected. `QuestJournal` then tracks availability, active steps, choices, completion flags, and XP in a save-friendly state mapping.

---

## 8. Map mutation

Maps change between arcs. Rather than duplicating a whole map, a world declares overlays:

```json
{
  "map": "hollowbrook",
  "overlays": [
    {
      "id": "post_exile",
      "when": { "flags": { "arc": ">1" } },
      "collision": [ { "x": 8, "y": 20, "w": 2, "h": 3, "value": 1 } ],
      "decor": [ { "x": 14, "y": 9, "tile": "rubble" } ],
      "objects_add": [ { "type": "npc", "char": "osric", "x": 20, "y": 16 } ],
      "objects_remove": ["npc_mira"]
    }
  ]
}
```

Store each overlay set in `overlays/<file>.json`; the top-level `map` selects its target. Overlays are applied in declaration order when `World.load_map(map_id, state)` is called. Conditions use the same flag, item, mood and quest evaluator as dialogue. The returned map is a copy; the cached base map is never modified. Collision rectangles use `x`, `y`, optional `w`/`h` (default 1), and `value` (0 or 1). Decor edits use `x`, `y` and a tile name already in the map palette. `objects_add` and `objects_remove` update placed objects.

This is how the world is allowed to visibly heal, burn, or rebuild without doubling the map count.

---

## 9. Spells, enemies and items

Items live in `items/<id>.json`:

```json
{
  "id": "rope",
  "name": "Rope",
  "stack_size": 5,
  "kind": "tool",
  "consumable": false,
  "description": "A sturdy length of rope."
}
```

The SDK validates the id, display name, stack size, kind and consumable flag, then exposes definitions through `World.load_items()`. Runtime inventory and item effects are consumed by later progression/save work.

Spells live in `spells/` and are listed for Ren in `world.json` under `spells_start`.

```json
{
  "id": "emberlight",
  "name": "Emberlight",
  "element": "fire",
  "mana": 2,
  "cooldown": 0.75,
  "damage": 4,
  "range": 2,
  "projectile": true,
  "opens": ["bramble", "dark"],
  "description": "A small flame. Burns away what has grown over the road."
}
```

- `cooldown` is in seconds. `range` is in tiles.
- `opens` is a list of map tags. A spell stops on the first object whose `tag` or `tags` intersect that list, then applies the object's mutation.
- `projectile` currently draws a travelling bolt; it does not change hit resolution.

Enemies live in `enemies/`, one file per archetype. A map places them with `{"type": "enemy", "enemy": "wolf", "x": 20, "y": 14}`.

```json
{
  "id": "wolf",
  "name": "Wolf",
  "sprite": "wolf.png",
  "health": 8,
  "damage": 2,
  "speed": 0.34,
  "aggro": 5,
  "range": 1,
  "windup": 0.22,
  "recover": 0.5,
  "leash": 10,
  "xp": 2
}
```

`speed` is seconds between tiles, `aggro` and `leash` are tiles, `windup` and `recover` are seconds. `xp` is carried for the progression pass but not yet awarded. Bosses are ordinary enemies with `"tags": ["boss"]`.

Items follow the same pattern: id, name, stack size, use effect, description. Key items are non-consumable and flag-gated.

---

## 10. Stage sets

A **stage set** is a folder of parallax layers plus slot metadata. Used by Stage-mode scenes (`SYSTEMS.md §9`).

```
stages/camp_night/
  set.json
  back.png
  mid.png
  floor.png
  fore.png
  light.png
```

```json
{
  "id": "camp_night",
  "size": [640, 360],
  "layers": [
    { "file": "back.png",  "scroll": 0.15 },
    { "file": "mid.png",   "scroll": 0.45 },
    { "file": "floor.png", "scroll": 1.00 },
    { "file": "fore.png",  "scroll": 1.40 }
  ],
  "light":   { "colour": "#FFB56B", "intensity": 0.4 },
  "grade":   "warm_night",
  "particles": "embers",
  "slots":   { "back": 0.72, "mid": 0.86, "front": 1.00 }
}
```

| Field | Meaning |
|---|---|
| `layers[].scroll` | parallax multiplier — below 1 sits further back, above 1 is foreground |
| `slots` | vertical position (0 = top, 1 = bottom) for each depth slot |
| `light` | key-light tint and strength |
| `grade` | named colour grade from the palette |
| `particles` | optional ambient particle layer |

**Scale per slot:** `back` 1×, `mid` 2×, `front` 3×. Integer only.

**Validator rules:**

- every `file` must exist and share the same `size`
- `slots` must contain exactly `back`, `mid`, `front`
- `grade` must be defined in the palette
- a stage set referenced by any scene must exist

Stage sets are world content. The engine ships three generic ones (`_empty`, `_interior`, `_exterior`) so a new world can make Stage scenes before it has art.

---

## 10. Art pipeline

All placeholder art is **generated**, not drawn by hand, by `tools/make_art.py`.

- A single palette module defines every colour. Nothing outside the palette.
- Tiles are 32×32, drawn procedurally with dithering and 2–3 colours per material.
- The default atlas is an 8-column grid of 32×32 cells. `atlas.json` records `tile`, `columns`, `rows` and a name → index map:

```json
{
  "tile": 32,
  "columns": 8,
  "rows": 4,
  "tiles": { "grass": 0, "grass_tall": 1, "path": 3 }
}
```

- `ren.png` is a 3×4 sheet (three walk frames × four facings) of 32×32 frames, described by `ren.json`. Frame 1 is the passing pose; 0 and 2 are the contact poses.
- Everything is deterministic; regenerate at any time and get byte-identical results.
- `tools/make_test_world.py` builds `worlds/_template` from the same atlas, so the art and the map cannot drift apart.

**Why generated:** the world can be fully playable before a single art asset is bought, and real art can replace the atlas without touching code.

**Replacing art:** an atlas is addressed by name, not index. A world can ship its own `assets/atlas.png` + `atlas.json` with the same tile names and the engine will use it. Hand-drawn art only has to honour the 32 px grid and the frame layout.

**Style targets:**
- Exterior: desaturated, cool, heavy shadow, 2–3 tones per material
- Interior: warm amber light, higher contrast, visible floor detail
- Characters: target 1.5 tiles tall (48 px) with feet anchored to the bottom of the tile; the current placeholder Ren is 32×32 while animation and collision are proven, then grows within the same frame box

---

## 11. Authoring conventions

- Every id is `snake_case`, prefixed by type when ambiguous (`npc_mira`, `door_house`, `trg_exile`).
- Maps are authored at a size that suits their role: towns 50–80 wide, interiors 10–20, dungeons 40–60.
- Every map has at least one `spawn` named `default`.
- Every door has a corresponding door back. The SDK validator checks for orphan doors.
- Dialogue ids are `speaker_context_#` (`osric_gate_1`).
- Flags are namespaced by arc when they are arc-local (`arc3_collector_met`).

---

## 12. Validation

Run the validator explicitly:

```powershell
python tools/validate.py worlds/_template
python tools/validate.py worlds/my-world --assets
```

The validator checks manifest fields and safe ids, start-map existence and walkable start coordinates, map layers and object bounds, door targets, character/enemy/spell/item definitions, dialogue labels and choices, quest steps and rewards, side-story dependency rules, banter entries, overlay targets and mutations, and references from placed objects to characters, enemies, items and dialogue. `--assets` additionally resolves the cover, player sprite, character sprites and enemy sprites against the world and shared art packs.

Create a starter package with:

```powershell
python tools/new_world.py "My World"
python tools/validate.py worlds/my-world
```

The creator refuses to overwrite an existing world folder. Passing validation confirms structural and cross-reference validity, not that a complete story or presentation UI has been authored.
\n\n---\n\n## Platform distribution boundary\n\nThe schemas in this document describe the current world-content package loaded by the SDK. They do not yet define a downloadable Omnyx game archive or its catalogue metadata. The future platform package manifest must add stable game identity, versioning, runtime compatibility, catalogue metadata and archive integrity information. See `PLATFORM.md` for the planned package lifecycle. Until that work is implemented, content is loaded from the repository's `worlds/` directory and bundled into the Omnyx Windows executable.\n