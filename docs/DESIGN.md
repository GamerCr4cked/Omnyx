# DESIGN — OMNYX

Premise, tone, cast, and the shape of **Exile**.

---

## 0. Confirmed decisions

These are locked unless you say otherwise.

| Decision | Value |
|---|---|
| Platform | **Omnyx** — a hub with a library of worlds |
| World #1 | **Exile** — nine arcs |
| Engine | Python 3.12 + pygame-ce |
| Controls | Keyboard only. Arrows / WASD. No mouse movement |
| Party | AI-controlled only. The player controls Ren alone |
| Ren's identity | Known and ordinary. **No amnesia, no second life, no past-life reveal** |
| Nature | The world's living energy. It **chose Ren**. Not a god, not a religion |
| Ren's gift | He can act on real places from inside a dream about them (`SYSTEMS.md §8`) |
| Nature's voice | **It speaks.** Plainly. It never lies, never threatens, never explains more than it must |
| Ren's cost | He loses **control of himself** as he gives himself to Nature (Tether, `SYSTEMS.md §8`) |
| Combat | Real-time, grid-native: staff strike and spell cast on separate keys |
| Tone | Mixed — warm campfire, cold road |
| Multiplayer | **Out of scope** |
| Studio (world editor) | Long-term plan, phase 8 |

Everything below follows from those.

---

## 1. Vision

A player opens one program and finds a shelf of games. Each is a complete story with its own world, characters and mechanics built on a shared engine. The first one is Exile.

Exile is not a power fantasy about saving the world. It is about **being chosen and accused in the same week** — about losing a home you did nothing to lose, and having to decide what you owe the people who threw you out.

The emotional engine is simple and it holds for the whole game:

> **The party is warm. The world is cold. The road between them is the game.**

Camp is funny and safe. Villages are warm but full of people who might not believe you. The wilderness between them is quiet, strange, and willing to hurt you. That contrast is the identity.

---

## 2. Design pillars

1. **Bring the right person.** The world opens because of who is walking with you, not because of a key you found.
2. **Every spell is a weapon and a key.** Nothing exists purely to open a door.
3. **Companions are characters, not tools.** Their AI behavior *is* their personality.
4. **The world remembers.** NPCs, maps and dialogue change as arcs pass.
5. **Short fights, real stakes.** No grinding required, no damage sponges.
6. **One engine, many worlds.** Anything world-specific lives in that world's data.
7. **Nature is not a friend.** It chose Ren, and it will spend him if that is what the world needs. The party is what keeps him a person.
8. **The player can lose control, on purpose.** When Ren gives too much to Nature, the game takes the controller and he does what it wants.

---

## 3. The story

### Premise

Ren, 19, is the mage of Hollowbrook. Not a mysterious one. He has a house, a workshop, a best friend, and a reputation for fixing what other people's magic broke. Everyone in the village knows exactly who he is. So does he.

Then something older than the village noticed him.

There is an energy in the world called **Nature** — not a god, not a religion, just the living pressure that makes things grow and keeps the ground honest. One night it reached into Ren's sleep and gave him a dream: a black hole, a voice, cosmic light dragging him in.

He woke and dismissed it, because that is what you do with dreams.

By morning the village is outside his door, accusing him of trying to curse Hollowbrook. And the accusation has weight, because something *did* happen that night — the well turned black, the animals panicked, and half the village dreamed something they cannot explain. Ren's dream was not private. It leaked.

Nature had chosen him. It did not ask, and it did not explain.

**The gift:** Ren can now use his dreams to touch real places. Sleep somewhere, and the dream opens onto that place as Nature sees it — and what he does there happens here. He does not know the rules yet. Neither does anyone else, which is most of the problem.

Mira (catgirl, 17) and Fen (wolfboy, 18, his best friend) defend him and are cast out alongside him. Ysolde (elf, 21) slips out of the village with supplies. Bram (superhuman, 37) follows — not out of loyalty, but because he does not trust what four young people with magic will do unsupervised.

**Goal: clear your name.** The party's problem is simple and awful: the village is not lying. Something happened. It just did not happen because of Ren — and he is the only person alive who could prove it.

### Structure

Nine arcs. Each 1–3 hours. Each ends on a hook. Each adds exactly one new system, so the game never feels static and never overwhelms.

Arcs 1–6 are **locked**. Arcs 7–9 are **provisional** — they are the shape I recommend, but the ending has not been decided with you yet, and the docs mark them as such.

---

## 4. Cast

### Ren — the mage (player)

19, human. The village mage: a house, a workshop, a best friend, and a reputation for fixing what other people's magic broke. He knows exactly who he is, which is why the accusation is so hard to answer — he cannot explain a night he slept through, and everyone else can.

**Mechanical role:** the only character the player controls. Casts spells; moves on the grid; interacts with the world.

**Nature:** it chose him without asking, and it is not sentimental about what that costs. He is its hands. The party is what keeps him a person.

### Fen — the wolfboy

18, best friend. Loyal to the point of stupidity, blunt, warm, and a terrible liar. He defended Ren before anyone else had finished speaking.

**Instinct:** scent. Reveals hidden trails, hidden people, and what has recently passed through a place.
**AI behavior:** positions himself between Ren and danger. Intercepts. Never wanders.

**Arc:** Fen was on watch the night the dream leaked. He heard something inside Ren's house and did not go in. He has been standing between Ren and danger ever since — which is not loyalty. It is penance.
**Heart:** in love with Ysolde, and completely incapable of being quiet about it.

### Mira — the catgirl

17, the first believer. Brave in a way that looks like recklessness until it matters. She saw something the night of the accusation that nobody else did.

**Instinct:** climbing. Reaches ledges, roofs, windows, and drops ropes for the party. Sees in darkness.
**AI behavior:** wanders wider than the others, gets distracted by anything shining, has to be called back — and always comes back.

**Arc:** Mira saw someone leave Ren's house that night. She has never said who.
**Heart:** she has loved Ren since the morning she stood up for him, and has never once been sure that was wise.

### Ysolde — the elf, "the Grinder"

21. Illusionist and the party's quartermaster. She prepares: buffs before fights, decoys during them, supplies in between. She left Hollowbrook with more than she will admit.

**Instinct:** illusion. Peels away false walls, reveals concealed passages, creates decoys that draw enemies.
**AI behavior:** stays behind Ren, in his shadow. Never engages first. Intervenes exactly when it matters.

**Arc:** Ysolde owed someone a debt, and the thing she carried out of Hollowbrook is a recorded dream. She took it because it was valuable. She kept it because she is afraid of what it means.
**Heart:** she has noticed Fen. She has decided not to. That decision gets harder every arc.

### Bram — the superhuman swordsman

37. No mana. Enormous physical strength and a lifetime of fighting. He hates magic — or says he does.

He is not afraid of the magic. He is afraid of *them*: four people between 17 and 21 with enough power to do something irreversible, laughing at a campfire. He has seen what that looks like afterward.

**Instinct:** force. Smashes cracked stone, bends bars, holds lines. Refuses to stand within a tile of Ren's active spells.
**AI behavior:** charges the nearest enemy before anyone else. Approaches problems at a run. Steps between the party and anything large.

**Arc:** Bram's war is the reason he is here, and the reason Osric is afraid of him.

### Warden Osric — the accuser

The man who stood in front of the crowd and said the words. Not a cackling villain. A man doing a job he believes is necessary, badly, under pressure he cannot explain.

**Arc:** Osric knows about Nature, the wound under Hollowbrook, and the last person it chose. He exiled Ren to stop him — and he is not wrong to be afraid.

### Nature — the voice

Not a god. Not cruel. Nature is the pressure that keeps the world alive, and it has been patient for a very long time.

It speaks plainly, almost like a farmer discussing weather. It never lies, never threatens, and never explains more than it needs to. It calls Ren **the hand**, and it does not mean it as an insult.

> *"You are the hand. The hand does not decide. We do not need you to decide."*

It chose Ren because he might survive what it needs him to do. It is not sentimental. When Ren gives it more of himself, it uses that too, and it will not thank him.

**The test of the whole cast:** Osric is afraid of it. Bram is afraid of it. Mira refuses to be. Ysolde wants to know what it costs. Fen hates it. The game never tells you who is right.

---

## 5. Warmth — the romance thread

Two threads, deliberately different in kind.

- **Mira → Ren.** Player-facing. Slow, careful, and a little dangerous, because her love is built on a belief the story is about to test.
- **Fen → Ysolde.** Background. The player never controls it and mostly just *notices* it.

**Rule: romance never gates the main story.** It changes how the ending feels, never whether you reach it.

### Why these two

Mira believed Ren when nobody else did. That is the foundation — she did not fall for him across a campfire, she fell for him by standing up in a crowd. Which means her love is *evidence*, and the story is about to find out whether the evidence was right.

Every warm beat with Mira carries a quiet question underneath it: **does she love Ren, or the version of him she defended?**

And now that Nature has put a name on him — *chosen* — the question gets a second half: **can you love a person who is being made into an instrument?** Mira is the only one in the party who insists on loving the boy and not the gift. That is the warmest thing in the game and the saddest.

Fen and Ysolde are opposites by construction. Fen cannot be subtle. Ysolde is nothing but subtle. He says the thing; she deflects it. He gives; she counts. And both carry a secret that would hurt the other — Fen was *given* to Ren by someone he will not name, and Ysolde carried a shard out of Hollowbrook that was never hers.

The tension is not "will they?" It is **"what happens when she learns what he is, and he learns what she did?"**

### How it is shown

The romance is **mostly not in text.** Pixel art is bad at faces and very good at distance. So it lives in placement:

- **Follow distance changes with bond.** Mira starts five tiles back and closes to two. Fen drifts toward Ysolde's side of camp across nine arcs.
- **Camp seating.** Mira begins across the fire and ends beside Ren. Fen and Ysolde begin three seats apart and end sharing a blanket.
- **Sprite-level gestures.** Mira's tail. Fen handing over his coat. Ysolde pretending not to notice.
- **Banter escalation.** At first nobody comments. By Arc 4, Bram is groaning. By Arc 6, he is defending them.

You should be able to feel all of it without a single confession line.

### Tension, not drama

No jealousy. No love triangle. The tension comes from:

1. **Time.** The plot keeps pulling them apart — Mira's family, Ysolde's debt, Fen's origin. Each arc gives them one night and takes the next.
2. **Secrets.** Both couples have one. When it lands, the warmth has to survive it.
3. **The ending.** Arc 9's choice is not only Ren's. If he leaves, Mira has to decide whether she does too.

### Camp

One camp scene per arc. A small map — a fire, tents, five seats. You can speak to anyone; you get **one deep conversation per camp**, with whoever you sit beside. Everyone else gets a short line. What you miss still happens without you.

That single choice is the entire romance system. No meters to grind, no gifts, no correct answers.

It is also the **Tether** recovery mechanic. Warmth is not decoration — talking to your friends is the only thing that keeps Ren in control of himself.

### Per-arc beats

| Arc | Mira → Ren | Fen → Ysolde | What the player sees |
|---|---|---|---|
| 1 | She sits a little closer than she needs to. | He carries her pack unprompted. She says nothing. | Almost nothing. That is the point. |
| 2 | She goes quiet when Ren talks to strangers. | Fen asks Ysolde a question; she answers a different one. | Mira's follow distance shrinks by one tile. |
| 3 | First real conversation — she admits she has never been sure whether she defended Ren or defended what she wanted him to be. | Fen finds her note and tells no one. | Ysolde's camp seat moves a little closer to Fen. |
| 4 | Her family wants her home. Ren is the reason she cannot stay. | Ysolde asks Fen about "before." He changes the subject. | Fen gives her his coat. She keeps it two arcs. |
| 5 | She asks what Ren remembers. Nothing. She says it is all right, and means it less than she wants to. | Ysolde realizes Fen was *given* to Ren, and she is the only one who understands what that means. | Fen sits closer. Ysolde lets him. |
| 6 | They argue about an ending that does not exist yet. | She tells him the shard's truth the night before the siege. | Bram notices both and says the wrong thing, twice. |
| 7 | In the dream, Mira is not quite Mira. Ren has to decide whether that matters. | The dream shows them in a room that never existed. | The player learns what each of them actually wants. |
| 8 | Mira is taken out of the fight. Ren hears the wrong voice in her place. | Ysolde's debt is called in. Fen pays it without asking. | Warmth is withheld on purpose. |
| 9 | The ending choice includes her. | She stays, or she does not. | Payoff. |

### Rules

1. Romance never gates the main story.
2. No love triangle, no jealousy plot, no "wrong" romance choice.
3. The player cannot steer Fen and Ysolde. That is the point.
4. One camp scene per arc, so each one is worth something.
5. Warm, never explicit.
6. Bond changes dialogue, seating and the ending — **not** combat stats.

---

## 6. The arcs

### Arc 1 — Exile
**Status:** LOCKED · **Setting:** Hollowbrook → the road · **Length:** 1–2h
**New systems:** movement, party follow, first spell, combat, dialogue, flags

The dream is playable — forty seconds of falling, drifting, and reaching for light. Ren wakes in his own bed. The room is full of things that should be familiar. Then the door.

**Beats**
1. **The dream** — playable, no dialogue, one interactable.
2. **Waking** — Ren's room. Examine three objects; each establishes a piece of his life here.
3. **The door** — the village is outside. Osric makes the accusation in front of everyone.
4. **The defence** — Ren can speak. The crowd does not listen. Mira does.
5. **The exile** — Mira and Fen are cast out with him. The gate closes.
6. **The road** — Ysolde catches up with a pack and a smirk. Bram is already walking behind them.
7. **First camp** — tutorial fight (wolves), first spell learned, first real banter.
8. **Out** — the road to Thornreach. Arc ends.

**Boss:** none (scripted wolf encounter)
**Side stories:** *The Well Witch*, *One Last Look* — both optional, both inside Hollowbrook before the exile
**Hook out:** someone in the village knew the accusation was false.

#### The first camp — Stage scene `camp_arc1`

The first Stage scene in the game, and it has to teach the whole system in three minutes.

**Set:** `camp_night` — fire in the near layer, a broken cart mid, treeline far back, the road they came from receding into the dark.

**Beats**

1. Wide shot, no dialogue for four seconds. Just fire and wind. Let the silence land.
2. Fen tries a joke. It doesn't work. Mira laughs anyway, too loudly, because someone had to.
3. Bram stands at the edge with his back to them, sharpening his sword. He will not sit.
4. Ysolde spreads out what she took from the village and starts inventorying it, like a business meeting. **She had it packed before the exile.** Nobody asks why yet.
5. **First choice: who do you sit beside?** This is the tutorial for the entire camp system.

| Sit with | What you get |
|---|---|
| **Mira** | She admits she doesn't know why she stood up for him. Then: *"I saw something that night. I'll tell you when I'm sure."* |
| **Fen** | He apologises for something he will not name. *"I should have been awake."* |
| **Ysolde** | She asks what the dream felt like — professionally, like taking inventory. She is the only one who treats it as a clue. |
| **Bram** | He doesn't turn around. *"I'm not here for you. I'm here because of you."* Then: *"Can you control it?"* Ren says he doesn't know. *"That's what worries me."* |

6. The other three get one short line each, so nobody is silent.
7. Ren sleeps. The fire dims to the dream palette. **Nature's first line**, quiet and almost kind.
8. Cut to black. Arc title card.

**Why this one matters:** it establishes all four personalities without a single exposition dump, it hides the first real clue (Ysolde was already packed), and it makes the player *choose* warmth instead of receiving it. The bond set here echoes into Arc 9.

---

### Arc 2 — The Seeded Rumor
**Status:** SHIPPED · **Setting:** Thornreach · **Length:** 1–2h
**Implemented:** town hubs, the Sunken Chapel dungeon, the Warden's Hand boss, story handoff, conditional triggers. Mira's climb and shops remain future systems.

Thornreach is four times the size of Hollowbrook and does not care who Ren is. That is the first relief in days. It is also how the party finds the first thread: the accusation did not start in Hollowbrook. It was delivered.

**Beats**
1. Thornreach gates — a town that treats them like customers, not criminals.
2. The party needs money, a roof, and information, in that order.
3. A job leads to the Sunken Chapel beneath the town.
4. Inside: correspondence, coin, and a seal from Hollowbrook's shrine.
5. Confrontation with the agent who carried the rumor in.
6. Thornreach reacts to what the party did.

**Boss:** the Warden's Hand — a hired agent, quick, uses smoke
**Side stories:** *Debt of the Grinder* (intro), *The Cartographer's Fee*, *Bread and Salt*
**Hook out:** the seal belongs to Osric. The agent was never paid to start the rumour — only to make sure it arrived before Ren could explain himself.

---

### Arc 3 — Grinder's Debt
**Status:** LOCKED · **Setting:** the Pale Market, elven ruins · **Length:** 1–2h
**New systems:** illusion, false walls, decoys, party buffs

Ysolde disappears in the night and leaves a note she clearly hated writing. The party follows her into the Pale Market, where debts are paid in memories.

**Beats**
1. Ysolde's note — the party votes on whether to follow her (dialogue choice, no wrong answer).
2. The Pale Market — a town that sells things nobody should be able to buy.
3. The Collector's terms.
4. Ruins beneath the market; illusion puzzles; Ysolde's past in fragments.
5. What she stole: a shard holding a **recording of the dream** — made, not dreamt.
6. The Collector's duel.

**Boss:** the Collector — an illusionist who fights with the party's own reflections
**Side stories:** *What the Market Sells*, *A Name for a Name*
**Hook out:** the shard holds the same dream, recorded **forty years ago**. Ren is not the first person Nature has chosen.

---

### Arc 4 — Nine Lives
**Status:** LOCKED · **Setting:** Ferrow, Mira's home village · **Length:** 1–2h
**New systems:** darkness, cat-sight, night sections

Mira has not been home in two years. The party arrives to find Ferrow afraid of the dark in a way that has nothing to do with the sun going down.

**Beats**
1. Ferrow at dusk — a village that locks its doors early.
2. Mira's family; the reason she left.
3. Night falls. The party splits (mechanically: Ren and Mira only).
4. Cat-sight sequences — the world rendered as heat and sound.
5. The bell tower.
6. Mira finally says what she saw that night: **a figure in Warden's colours leaving Ren's house.**

**Boss:** the thing in the bell tower
**Side stories:** *The Cat Who Came Back*, *Nine Names*
**Hook out:** the figure did not walk away from the well. It walked toward it.

---

### Arc 5 — What the Wolf Remembers
**Status:** LOCKED · **Setting:** the Deepwood · **Length:** 1–2h
**New systems:** scent trails, hidden NPCs, tracking

Fen has been quiet since Ferrow. He was on watch the night the dream leaked, and he has never told anyone what he heard.

**Beats**
1. Fen leads without being asked. Nobody comments. That is the problem.
2. The Deepwood — paths that only exist when Fen is close.
3. Scent trails reveal the party has been followed for weeks.
4. A hermit who knew Fen before Hollowbrook, and remembers that night.
5. Fen's confession: something went into Ren's house, and Fen did not follow it in. He has been making up for it ever since.
6. The Wild Mother.

**Boss:** the Wild Mother — a beast carrying something that smells of Osric
**Side stories:** *The Hunter's Debt*, *A Boy and a Boy*
**Hook out:** whatever entered Ren's house was carrying a shard. Fen has been able to smell it for six arcs and said nothing.

---

### Arc 6 — The Weight of a Sword
**Status:** LOCKED · **Setting:** Thornfield, Bram's old battlefield · **Length:** 2–3h
**New systems:** barriers, sieges, Bram's trust

Bram has been carrying something since Arc 1 and the party finally walks into it. Thornfield is where his company died — and where a company of young mages killed a town by accident. Bram was the one who had to walk through the aftermath.

**Beats**
1. Bram stops walking. For the first time, he asks the party to go around something.
2. They go through anyway, because he is outvoted and he does not get a vote.
3. Thornfield — a field that has not grown anything in twelve years.
4. Bram's old commander, now a warlord, holding the town.
5. Siege sequence — the party defends a gate they did not choose.
6. Bram's trust is earned or not, depending on what the player did across six arcs.

**Boss:** Bram's old commander
**Side stories:** *Twelve Years*, *The Sword He Left Behind* (payoff)
**Hook out:** Osric commanded the mage company. Osric has been afraid ever since.

---

### Arc 7 — The Dreamer
**Status:** PROVISIONAL · **Setting:** the dream · **Length:** 1–2h
**New systems:** dream traversal, reality-bending puzzles

Ren stops running from the dream and walks into it.

**Shape:** Ren stops avoiding the dream and goes in on purpose, deeper than a single place. It opens onto the **wound** — a place that is not a place, and the one thing Nature has never been able to look at directly.

For the first time Nature speaks to him properly, and it is not what he expected. It is patient, plain, and it does not lie. It calls him the hand. It tells him what it wants, and it does not ask.

The dream also shows him the forty-year-old memory: the last person Nature chose, and what Osric did to them.

**Boss:** the thing the wound keeps — a construct Osric left behind
**Hook out:** Nature has been waiting for Ren to be strong enough to survive what Osric did to the last one.

*(Provisional — final shape to be decided with you.)*

---

### Arc 8 — Osric's Reckoning
**Status:** PROVISIONAL · **Setting:** Hollowbrook's edge · **Length:** 2–3h
**New systems:** counter-magic, siege

The truth of the accusation, and of Hollowbrook itself.

**Shape:** the truth of the dream, and of Osric.

Beneath Hollowbrook there is a wound — a place where the land was opened generations ago and never healed. Nature has been pressing on it ever since. Osric has spent his whole life keeping it shut, because opening it will not save Hollowbrook. It will end it.

Forty years ago, Nature chose someone else to open it. Osric stopped that person, and he is not proud of how.

Nature chose Ren because Ren is the first mage in Hollowbrook in living memory who might survive the attempt. Osric saw the dream leak and understood immediately. He cannot fight Nature. So he did the only thing left to a frightened man: he told the village the truth in the shape of a lie, and let them exile the one person who could ask the right question.

**Boss:** Osric
**Hook out:** Osric is the villain. He is also right. Both things are true, and the game does not resolve the contradiction for you.

*(Provisional — final shape to be decided with you.)*

---

### Arc 9 — Homecoming
**Status:** PROVISIONAL · **Setting:** Hollowbrook · **Length:** 2–3h
**New systems:** none — everything combined

The party returns to the village that threw them out.

**Shape:** a final confrontation, a party that has to choose, and an ending that is a decision rather than a cutscene. Three candidates:

- **Open it** — Ren does what Nature asks. The wound heals, the land comes back, and Hollowbrook is lost — a village built on top of a wound cannot survive the cure. Ren becomes something less human, and Nature stops needing to ask.
- **Hold it** — Ren keeps the door shut, as Osric did. The village lives. Nature goes quiet. The gift dies inside him, and so does a part of him that was never really his.
- **Wake them** — Ren uses the Dreamreach on the whole village at once, so every person alive in Hollowbrook sees the wound and the choice with their own eyes. It costs more Dream than he has ever spent, and it needs the party to hold him together while he does it. Then the village decides, and Ren does not.

*(Provisional — to be decided with you before Arc 7 is built.)*

---

## 7. Side stories

Side stories are small self-contained experiences, 10–30 minutes, unlocked by arc progress. They never gate the main story. They use only existing systems.

Format:

| Field | Meaning |
|---|---|
| `id` | unique key |
| `title` | shown in the journal |
| `unlocks_after_arc` / `locks_after_arc` | visibility window |
| `requires_flags` | prerequisites |
| `map` | where it happens |
| `steps` | ordered objectives |
| `reward` | xp, item, spell, or a change to the world |

**Catalog (planned, growing):**

| Side story | Arc window | Hook |
|---|---|---|
| The Well Witch | 1–2 | Hollowbrook's well is "haunted." It is a child. |
| One Last Look | 1 | Say goodbye to one person before the exile. |
| Debt of the Grinder | 2–3 | Ysolde owes someone a favour she cannot pay. |
| The Cartographer's Fee | 2–4 | A map that is wrong on purpose. |
| Bread and Salt | 2–5 | A Thornreach baker remembers Ren from a market visit, and is the first stranger to treat him as innocent. |
| What the Market Sells | 3–4 | A stall that trades in things you have not lost yet. |
| A Name for a Name | 3–5 | An elf who gave up her name and wants it back. |
| The Cat Who Came Back | 4–6 | A cat in Ferrow that follows the party for a week. |
| Nine Names | 4–5 | Mira's family has a secret in the attic. |
| The Hunter's Debt | 5–6 | Someone in the Deepwood is owed a kill. |
| A Boy and a Boy | 5–7 | Fen's childhood, from Fen's side. |
| Twelve Years | 6–7 | A Thornfield widow wants to know what happened. |
| The Sword He Left Behind | 1 & 6 | A grave with Bram's name on it. Twice. |

---

## 8. Glossary

| Term | Meaning |
|---|---|
| **World** | A self-contained game inside Omnyx. Exile is one. |
| **Arc** | A chapter of a world's story. Exile has nine. |
| **Instinct** | A companion's automatic world interaction when near the right obstacle |
| **Dream map** | A map type that renders a real place as Nature sees it |
| **Flag** | A persistent boolean/number that records what the player has done |
| **Nature** | The world's living energy. It chose Ren, and it does not negotiate |
| **Dreamreach** | Ren's gift: acting on a real place from inside a dream about it |
| **Anchor** | A dream object that can write a change back into the real world |
| **Dream (resource)** | The fuel for Dreamreach; refills only by sleeping |
| **Shard** | A memory-object. In Exile, a recorded dream — **made**, not dreamt. Some are forty years old |
| **Grinder** | Ysolde's role: illusions, preparation, and party support |
