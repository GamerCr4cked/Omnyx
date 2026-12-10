# SYSTEMS — OMNYX

Every system the runtime provides to a world. Nothing here knows about Exile.

---

## 1. Movement

Grid-locked, keyboard only.

| Property | Value |
|---|---|
| Tile size | 32 px |
| Step duration | 130 ms (8 frames @ 60 fps) |
| Repeat delay | 220 ms after first step, then one step per 130 ms |
| Directions | 4-way (up, down, left, right) — no diagonals |
| Input | Arrows and WASD, fully interchangeable |

**State of truth:** an actor is always on integer tile `(tx, ty)`. During a step, a visual offset is interpolated between the old and new tile. The tile is updated at the *start* of the step, and the offset animates to zero. This means pathing, collision, triggers and quests can never observe a floating position.

**Facing** is a separate value, set by the direction of the last move, and used by:

- interaction (`E` targets the adjacent companion or the tile in front)
- attack direction
- dialogue portraits and sprite frame selection

**Movement rules**

- A step is refused if the target tile is blocked. The player keeps facing that direction (sprite turns, no movement) — this is the "bump" that makes a world feel solid.
- Door tiles are walkable and fire a transition on arrival.
- Trigger tiles fire on entering.
- Holding two keys uses the most recently pressed axis; no diagonal sliding.
- Movement is locked during dialogue, cutscenes and transitions.

---

## 2. Camera

Follows the controlled actor with a smoothed lag (lerp factor `0.15`), snapped to whole pixels before rendering so pixel art never shimmers.

- Clamped to map bounds. Maps smaller than the viewport are centred.
- Interiors are sized to fit the viewport where possible, so no scrolling inside buildings.
- Optional `camera_lock` per map for scripted sequences.
- Screen shake: small impulse system used on hits and impacts.

---

## 3. Party — independent companions

Companions are **people with their own lives**, not a chain of followers.

- Each companion has a **home tile** where they wait when not joined.
- When not joined, they **wander** a few tiles around their home.
- When **joined** (asked via `E`), they pathfind to the player using BFS and maintain their `follow_distance`.
- If separated by more than 8 tiles (e.g. after a map transition), they **warp** to a free tile near the player.
- Companions never block the player. The player can walk through them.

This replaces the snake-trail approach. It allows companions to exist in the world before joining, and to be left behind when asked to stay.

---

## 4. Companion AI

Companions are **never directly controlled**. They run a small behaviour stack, evaluated each tick:

```
1. Scripted      — cutscene / forced behavior     (highest)
2. Instinct      — automatic world interaction
3. Combat        — strike adjacent enemies
4. Follow        — pathfind to player when joined
5. Idle          — personality flavor / wander    (lowest)
```

Instincts pause while a fight is active, so a companion will not wander off to climb a ledge mid-battle.

### Personality profiles

Each companion declares a profile in its data file; the runtime supplies the generic behavior, the world supplies the character.

| Companion | Follow distance | Combat stance | Current stance effect |
|---|---|---|---|
| Fen | tight (2 tiles) | interceptor | 2 damage; +1 when the enemy is next to Ren |
| Mira | wide (5 tiles) | flanker | 2 damage; +1 when striking from behind |
| Ysolde | behind (1 tile) | support | 1 damage at 2 tiles of reach |
| Bram | ahead (3 tiles) | vanguard | 3 damage; +1 on every strike |

These values live in each character's JSON. The engine only understands the generic behaviors.

### Commands (`E` and `Q`)

`E` is context-sensitive near a companion:

- **Unjoined, trust below the threshold** — Ren talks. Talking raises trust by 1 on a 1-second cooldown; the prompt shows the current value (`trust 2/3`).
- **Unjoined, trust at or above the threshold** — Ren asks them to join.
- **Joined** — Ren asks them to stay. They become unjoined and that tile becomes their new home.

`Q` is the party-wide command:

- **Hold** — companions gather around the player and stop engaging.
- **Engage** — companions are released to act at will.

Default is Engage. Hold exists for stealth, puzzles, and pulling one enemy at a time.

---

## 5. Mood meters

Each companion carries three mood meters (0–10 default range) that worlds can use to gate interactions and vary behaviour:

| Mood | Purpose |
|---|---|
| **trust** | Willingness to join (threshold 3) and use instincts (threshold 2) |
| **warmth** | Romance / bond progression; used by Tether recovery in camp scenes |
| **tension** | Stress / conflict; high tension (threshold 7) blocks instinct use |

**Runtime effects:**
- `can_join()` → `trust >= 3`
- `will_use_instinct()` → `trust >= 2` AND `tension <= 7`
- Talking to an unready companion grants +1 trust per second; using an instinct grants +1 trust and −1 tension.
- The meters persist across map changes for the whole session and are drawn in a small panel whenever Ren stands next to a companion. The panel marks the join threshold on trust and the ceiling on tension.

Worlds modify moods through dialogue choices, quest outcomes, and camp conversations. The runtime only stores, clamps, and exposes them — it does not decide what changes them. Full persistence arrives with saving in M5.

---

## 6. Instincts

The mechanic that replaces character switching.

An instinct is a rule attached to a companion: *if this obstacle type is within N tiles and this companion is not busy, resolve it.* Handled automatically, with a short scripted animation so the player sees who did it.

| Companion | Instinct | Target |
|---|---|---|
| Mira | climb | `climbable` tagged objects within 3 tiles |
| Fen | scent | `hidden` trails/actors within 5 tiles |
| Ysolde | illusion | `false_wall` / `concealed` within 4 tiles |
| Bram | force | `breakable` within 2 tiles |
| Ren | magic | `magic_seal` / `bramble` in the tile he is facing |

**Rules**

- Instincts never fire during combat, dialogue, or cutscenes.
- Instincts are *visible*: a small icon appears over the companion and they walk to the object.
- If the right companion is absent, the object stays inert — the obstacle is the puzzle.
- Worlds may disable instincts per map (`"instincts": false`).

This is the core of Exile's level design: **which companion you brought is the key.**

---

## 6. Combat

Real-time, grid-native, Zelda-1 lineage.

### Player

- `J` / `Z` — staff strike in the facing direction. Free, 3 damage, 300 ms cooldown.
- `K` / `X` — cast the active spell in the facing direction. Spells cost mana and have their own cooldown.
- Ren starts with 20 HP and 10 mana; mana is restored by resting and, later, potions.
- Melee hits the single tile in front. A spell travels up to its `range`, damaging the first enemy on the line, or resolving the first map object whose tags match its `opens`.
- A wall stops the spell. A hit does not.
- Combat never locks movement: you can move while attacking or casting.

### Companions

- Auto-strike adjacent enemies on their own cadence, without being told.
- Follow their stance from §4:
  - **vanguard** — 3 damage, +1 when striking; 0.85 s cadence.
  - **interceptor** — 2 damage, +1 when the enemy is adjacent to Ren; 0.75 s.
  - **flanker** — 2 damage, +1 when striking from behind; 0.9 s.
  - **support** — 1 damage at 2 tiles of reach; 1.1 s.
- Cannot die permanently. At 0 HP they are **downed**: they kneel, stop acting, and revive after 8 seconds or when the fight ends.
- Downed companions still count as present for instincts and party composition, but will not act.
- Instincts pause while a fight is active and resume when the last enemy disengages or dies.

### Enemies

- Move on the grid, one tile per AI tick.
- Simple state machine: `idle → alert → chase → attack → recover`. A windup ring telegraphs the strike.
- Attacks resolve at the end of the windup; stepping out of reach makes the blow miss.
- Return home after a leash distance, and reset on arrival.
- Health bars appear once damaged. Damage numbers float above the hit and fade.
- Implemented archetypes in `_template`: wolf (8 HP, fast), wisp (5 HP), brambleling (7 HP, heavy hit), and the Bramble Warden boss (26 HP).
- Optional `ranged` variants with tile-travelling projectiles are planned, not implemented.

### Feel rules

- 250 ms invulnerability after being hit, with a flash.
- Knockback of 1 tile, and it obeys collision and never interrupts an in-flight step.
- Hits produce: camera shake, 60 ms hitstop, and a floating damage number.
- Fights should last 5–15 seconds for trash, 30–90 for bosses.

### Death

Ren at 0 HP → fade to black → respawn at the last safe point (last door entered or map entry) with full HP and mana. No game over screen. The XP toll arrives with progression. The world is unkind, not punitive.

---

## 7. Magic

The rule: **every spell is a weapon and a key.**

A spell declares both a combat effect and a world interaction. The engine provides the vocabulary; the world chooses the combinations.

| Field | Meaning |
|---|---|
| `damage` | combat damage, `0` if utility |
| `range` | tiles |
| `element` | fire, force, light, mind, etc. |
| `mana` | cost |
| `cooldown` | seconds |
| `opens` | list of map tags it can resolve (`bramble`, `magic_seal`, `dark`) |
| `projectile` | travel behaviour; currently a cosmetic bolt |

A world lists its starting spells in `world.json` as `spells_start`. The runtime loads those files, shows the active spell in the HUD, and never hard-codes a spell name.

**Exile's planned spell list (grows by arc):**

| Spell | Arc | Combat | Opens |
|---|---|---|---|
| Emberlight | 1 | 4 damage, 2 tiles | bramble, dark |
| Ward | 2 | damage shield | magic seals |
| Sparkstep | 3 | short blink that damages what it passes | gaps, chasms |
| Lantern | 4 | reveals invisible enemies | darkness zones |
| Unmake | 7 | heavy single-target | dream geometry |

**Implemented:** Emberlight — 4 damage, 2 mana, 0.75 s cooldown, range 2, `opens: ["bramble", "dark"]`. Casting it at the test-world bramble clears the tile and its collision.

Ren learns spells from arc rewards and optional side stories. Spells are permanent.

---

## 8. Nature and the Dreamreach

**Nature** is the world's living pressure — the thing that makes things grow and keeps the ground honest. It is not a god, a church, or a voice with opinions. It wants the world to keep living, and it is not sentimental about how.

**The Dreamreach** is its gift to Ren: the ability to act on a real place from inside a dream about it.

### The loop

1. Ren sleeps — at a bed, a shrine, or a campfire.
2. The dream opens onto that place **as Nature sees it**: same grid, same layout, wrong light, and objects that are *more true* than their waking versions.
3. Dream-actions on **anchors** are queued, not applied immediately.
4. He wakes. The queue is applied. The place has changed.

### Rules that keep it a puzzle

- **He must have seen the place awake.** You cannot Dreamreach into a room you have never entered.
- **Only anchors respond.** An anchor is a map object tagged `dream_anchor`. Everything else in the dream is scenery, information, or a lie.
- **The dream is not a faithful copy.** It shows the place as it *was* or as it *should be*. A rubble wall in reality may stand whole in the dream. Never assume the dream is telling the truth.
- **Dream is a resource.** Two or three dream-actions per sleep, separate from mana, refilled only by resting. Spend it on travel and you lose the ability to spend it on truth.
- **Irreversible changes are announced** before they happen. The player is never cheated.

### The four uses

| Use | Example |
|---|---|
| **Open** | A door sealed in reality is open in the dream. Open it there, and it is open here. |
| **Reveal** | Walk through a dream wall and learn what is behind it in the real room. |
| **Repair** | A bridge whole in the dream can be "remembered" into stepping stones when he wakes. |
| **Read** | The dream shows what happened here, and who has been here before. This is how the story is delivered. |

### The cost — the Tether

Two resources, deliberately different:

| | **Dream** | **Tether** |
|---|---|---|
| What it is | fuel for Dreamreach | how much of Ren is still Ren |
| Refills | by sleeping | by resting **with the party** |
| Spent by | every dream action | leaning on Nature |

Tether starts at 100 and falls as Ren gives himself to Nature. It recovers at camp, by talking to people, by being *known*. The party is mechanically what keeps Ren himself.

### What losing control looks like

As Tether falls, the game takes things away in graded steps:

| Tether | Effect |
|---|---|
| 60 | After a Dreamreach, Ren walks two tiles on his own. Input locked for 1 s. |
| 40 | A spell casts itself at the nearest enemy. No mana, no choice. |
| 20 | Dialogue choices vanish for one line. Ren says something he did not choose. |
| 10 | Short sequences where Nature moves Ren entirely and the player watches. |
| 0 | A scripted story event. Nature uses him. Never random, always written. |

**The player is never killed by losing control. They are made to watch.** That is worse, and it is the point.

Recovery is always available — one camp scene, one side story, one night spent with the party. *Nature's grip is only as strong as Ren's loneliness.*

### The visual bleed

Below half Tether, the waking world keeps a faint dream overlay for a few seconds after any Dreamreach. Below a quarter, companions occasionally appear to him as dream-versions of themselves — slightly wrong, slightly too calm.

Neither effect is dangerous. Both are unsettling, which is the point.

### Runtime requirements

- `dream` map type with a palette/shader overlay
- `dream_anchor` objects linked to a real object, with an allowed-action list
- a `dream` resource on the player, refilled by resting
- a pending-change queue applied on waking, so nothing mutates mid-dream
- re-entry mutation hooks for unstable tiles

### Current M3 implementation

The first template implementation uses a paired-map convention:

- A waking map named `<map_id>` may have a sibling `<map_id>_dream` map with type `dream`.
- Sleeping at a bed or campfire enters that sibling map when it exists. A map without a sibling still restores the Dream resource but does not start a Dreamreach.
- Put a `dream_anchor` with the same id in both maps. On the waking map, set `real_object` to the id of the object that the anchor controls. On the dream map, set `action`, `cost`, and optional `permanent`.
- Press `E` beside a dream anchor to queue its action. Press `E` away from an anchor to wake and apply the queue to the waking map.
- The runtime caches loaded maps for the current session, so a resolved source-world object stays changed when the player returns to it. Persistent saves are still M5.

The template currently demonstrates one `open` action in `cottage_dream`, linked to `rock_cottage`. This is a vertical slice, not the complete Dreamreach authoring system: `reveal`, `repair`, `read`, allowed-action validation, and richer dream layouts still need implementation and tests.

---

## 9. Cinematic scenes — "Stage mode"

Important story dialogue does not happen in the top-down grid. It opens into a **Stage scene**: a composed, parallax-lit, 2.5D conversation that reads as depth without a 3D engine.

The camp is the flagship use. The party sits, the camera drifts, and the game is briefly a small film.

### How it looks

- The camera drops to a low, angled view of the set.
- The set is built from **3–5 parallax layers**: back wall or sky, midground, floor, foreground silhouettes.
- Characters stand in **depth slots** — `back`, `mid`, `front` — and scale by integer factors only (1×, 2×, 3×) so pixel art never blurs.
- The speaker is lit; everyone else is darkened and slightly desaturated. That single effect is the whole depth of field.
- A slow camera drift follows whoever is speaking.
- Light particles (embers, dust, rain) sit on a layer between midground and foreground.
- Vignette plus a two-colour grade carry the mood.

### How it is directed

Scenes are data, not code:

```json
{
  "id": "camp_arc1",
  "mode": "stage",
  "set": "camp_night",
  "cast": { "mira": "front", "fen": "mid", "ysolde": "mid", "bram": "back" },
  "shots": [
    { "line": "mira_01", "focus": "mira", "camera": "push_in", "time": 1.2 },
    { "line": "fen_01",  "focus": "fen",  "camera": "hold" },
    { "line": "ren_01",  "focus": "ren",  "camera": "pan_left", "time": 0.8 }
  ]
}
```

**Camera verbs:** `hold`, `push_in`, `pull_out`, `pan_left`, `pan_right`, `drift`, `shake`, `fade`, `rack_focus`
**Character verbs:** `enter`, `exit`, `turn`, `sit`, `emote`, `step_in`

### When Stage mode is used

| Scene | Mode |
|---|---|
| Walking dialogue and banter | in-world bubble |
| Ordinary NPC talk | portrait box, grid view |
| Camp conversations | **Stage** |
| Arc opening and closing scenes | **Stage** |
| Boss introductions | **Stage** |
| Nature's dreams | **Stage**, with the dream palette |

### Transition

The current Stage-mode boundary uses a 700 ms dark transition in and a 700 ms reveal back to the grid. The layered set then uses small integer camera offsets for push, pull, pan and drift cues. A later visual pass can replace the dark transition with the full grid-camera lift/push described in the target presentation. Leaving reverses it.

### Constraints

- Stage scenes contain no gameplay — dialogue and acting only.
- Integer pixel scaling only. No rotation, no free zoom.
- A Stage scene must be completable with `Enter` alone.
- Every Stage scene is skippable with `Esc`; skips are recorded.

---

## 10. Dialogue

Data-driven, with portraits, typewriter text, and choices.

- Speakers reference character IDs; portraits are pulled from the character's asset folder.
- Text supports inline tokens: `{player}`, `{party}`, `{flag:x}`, `{if flag:x}`.
- Typewriter speed is configurable; `Enter` completes the line, a second press advances.
- Choices can set flags, grant items, or jump to labels.
- **Banter** is a lightweight variant: a one-line bubble that fires while walking, queued and rate-limited so it never spams.

---

## 11. Flags and quests

A single global store, per save slot.

- `flags` — booleans and integers keyed by string (`exiled`, `bram_trust`, `arc`).
- `items` — inventory counts, keyed by item id.
- `party` — current roster and per-companion trust values.
- Quests read flags for state; the journal displays active and completed entries.

The engine exposes `set_flag`, `get_flag`, `inc_flag`, and condition evaluation on any dialogue node, quest step, map object, or world transition.

---

## 12. Save

- Three manual slots plus one independent autosave per world.
- Manual slots are selected in the hub; the autosave is available as a fourth launch choice.
- Autosave fires after map transitions and Dreamreach mutations. Story progression can call the arc-boundary save hook.
- Save data includes world id, map id, player tile + facing, HP/mana, Dream/Tether, flags, inventory, party roster/moods, quest state, playtime, return stack, visited maps and mutated map snapshots.
- Saves live under `%APPDATA%/Omnyx/saves/<world-id>/` on Windows, outside the install directory.
- Format: JSON, version 1, written to a same-directory temporary file and atomically replaced. Loads reject mismatched worlds and unsupported versions; explicit migrations are applied in order.
- Inventory capacity is stack-based rather than a fixed grid: counts are keyed by item id and each item definition's `stack_size` is the per-stack limit.

---

## 13. UI

**In-game HUD** (minimal by design):

- HP bar and mana bar, bottom-left, auto-hides out of combat
- Dream and Tether as a paired arc above the HP bar — Tether stays visually quiet until it drops below 60
- Party status: small portrait row showing HP and downed state
- Active spell indicator
- Interaction prompt when facing an interactable

**Current M3 HUD:** HP and mana bars sit bottom-left, with the active spell and its mana cost beside them. Interaction, party and combat messages share one line above the bars. Dream/Tether arcs, the portrait row and out-of-combat hiding arrive with later slices.

**Menus** (menu key, currently `Esc` or `Tab`):

- Journal — active quests, completed quests, story recap
- Party — character sheets, trust levels, spell list
- Items — inventory and key items
- Map — current map with visited tiles revealed
- Save / Load / Options

**Options:** the M5 page currently provides the control reference. Configurable text speed, screen scale, fullscreen, damage numbers, screen shake and volume controls remain in the later polish/settings pass.

---

## 14. Post-launch systems (explicitly not in the plan)

- Day/night cycle with lighting
- Weather
- NPC daily schedules
- Festivals and recurring events
- Repeatable jobs
- Multiplayer

These are the first things to add *after* all nine arcs exist, not before.
