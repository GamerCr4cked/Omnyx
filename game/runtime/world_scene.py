"""The grid2d world scene: one map, one player, doors between maps.

This is the only place that knows how a `grid2d` world is played. It learns map
ids from the world it was handed; it never mentions one.
"""

from __future__ import annotations

import pygame

from ..core import log
from ..core.assets import AssetError, SpriteSheet, default_atlas
from ..core.camera import Camera
from ..core.palette import rgb
from ..core.scene import Scene
from ..sdk.loader import World
from ..sdk.schema import MapObject
from ..sdk.spells import load_spells
from .save import SaveError, SaveStore
from ..sdk.quests import QuestJournal
from .story import StoryDirector
from .actors.player import DIRECTION_ROWS, Player
from .actors.companion import MOOD_INSTINCT_TENSION, MOOD_JOIN_TRUST
from .combat.combat import Combat
from .grid import DIRECTIONS, OPPOSITE, TILE
from .map_loader import GameMap
from .map_render import MapRenderer
from .party import Party
from .transitions import Fade

RETURN_STACK_LIMIT = 32
LOCATION_TIME = 3.0
LOCATION_FADE = 0.7
HINT_TIME = 4.5

MOOD_PANEL_W = 156
MOOD_PANEL_H = 56
MOOD_ROWS = (
    ("trust", "TRUST", "gold", MOOD_JOIN_TRUST),
    ("warmth", "WARM", "rose", None),
    ("tension", "TENSE", "ember", MOOD_INSTINCT_TENSION),
)


class WorldScene(Scene):
    __slots__ = (
        "world", "atlas", "sheet", "camera", "fade",
        "game_map", "renderer", "player", "party", "combat", "spells",
        "return_stack", "safe_point", "respawn_pending",
        "location_timer", "hint_timer", "party_message", "party_message_timer",
        "pending_door", "map_id",
        "_start_map", "_start_x", "_start_y", "_start_facing",
        # Dream / Tether
        "dream_active", "dream_timer", "dream_overlay_timer",
        "dream_return_point", "map_cache",
        "tether_hooks_pending", "autowalk_steps", "autowalk_dir",
        "_save_store", "_save_slot", "_save_data", "_visited_maps", "_playtime",
        "_ready", "_paused", "_pause_index", "_pause_page",
        "quest_journal", "item_defs", "story",
    )

    def __init__(
        self,
        app,
        world: World,
        start_map: str | None = None,
        start_x: int | None = None,
        start_y: int | None = None,
        start_facing: str | None = None,
        save_data: dict | None = None,
        save_store: SaveStore | None = None,
        save_slot: int = 1,
    ) -> None:
        super().__init__(app)
        self.world = world
        self.atlas = default_atlas()

        sprite_path = world.resolve_asset(world.manifest.player_sprite)
        self.sheet = SpriteSheet(sprite_path, TILE, TILE)
        if self.sheet.columns < 3 or self.sheet.rows < 4:
            raise AssetError(
                f"player sheet needs 3 columns and 4 rows: {sprite_path.name}"
            )

        self.camera = Camera(640, 360)
        self.fade = Fade()
        self.game_map: GameMap | None = None
        self.renderer: MapRenderer | None = None
        self.map_cache: dict[str, tuple[GameMap, MapRenderer]] = {}
        self.player: Player | None = None
        self.party = Party(world)
        self.spells = load_spells(world.path, world.manifest.spells_start)
        self.combat = Combat(world, self.spells)
        self.return_stack: list[tuple[str, int, int, str]] = []
        self.safe_point: tuple[str, int, int, str] | None = None
        self.respawn_pending = False
        self.location_timer = 0.0
        self.hint_timer = HINT_TIME
        self.party_message = ""
        self.party_message_timer = 0.0
        self.pending_door: MapObject | None = None
        self.map_id = ""
        self._start_map = start_map
        self._start_x = start_x
        self._start_y = start_y
        self._start_facing = start_facing
        # Dream / Tether
        self.dream_active = False
        self.dream_timer = 0.0
        self.dream_overlay_timer = 0.0
        self.dream_return_point: tuple[str, int, int, str] | None = None
        self.tether_hooks_pending: list[str] = []
        self.autowalk_steps = 0
        self.autowalk_dir = (0, 0)
        self._save_store = save_store or SaveStore()
        self._save_slot = save_slot
        self._save_data = dict(save_data or {})
        for key in ("flags", "items", "moods", "quests", "quest_progress"):
            if not isinstance(self._save_data.get(key), dict):
                self._save_data[key] = {}
        xp = self._save_data.get("xp", 0)
        if not isinstance(xp, int) or isinstance(xp, bool):
            self._save_data["xp"] = 0
        for quest_id, progress in list(self._save_data["quest_progress"].items()):
            if not isinstance(progress, dict):
                self._save_data["quest_progress"].pop(quest_id, None)
                continue
            step = progress.get("step", 0)
            if not isinstance(step, int) or isinstance(step, bool) or step < 0:
                progress["step"] = 0
            choices = progress.get("choices", [])
            if not isinstance(choices, list) or not all(isinstance(item, str) for item in choices):
                progress["choices"] = []
        self.quest_journal = QuestJournal(world.load_quests(), self._save_data)
        self.item_defs = world.load_items()
        self.story = StoryDirector(world, app, self._save_data, self.sheet)
        visited = self._save_data.get("visited_maps", [])
        self._visited_maps = {item for item in visited if isinstance(item, str)} if isinstance(visited, list) else set()
        playtime = self._save_data.get("playtime", 0.0)
        self._playtime = max(0.0, float(playtime)) if isinstance(playtime, (int, float)) else 0.0
        self._ready = False
        self._paused = False
        self._pause_index = 0
        self._pause_page = ""

    # -- lifecycle ------------------------------------------------------------
    def on_enter(self) -> None:
        manifest = self.world.manifest
        saved_map = self._save_data.get("map")
        map_id = self._start_map or (
            saved_map if isinstance(saved_map, str) and saved_map in self.world.map_ids()
            else manifest.start_map
        )

        if self._start_x is not None and self._start_y is not None:
            x, y = self._start_x, self._start_y
        elif map_id == saved_map:
            x = self._save_data.get("x", manifest.start_x)
            y = self._save_data.get("y", manifest.start_y)
            if not isinstance(x, int) or isinstance(x, bool): x = manifest.start_x
            if not isinstance(y, int) or isinstance(y, bool): y = manifest.start_y
        elif map_id == manifest.start_map:
            x, y = manifest.start_x, manifest.start_y
        else:
            x, y = self._map_spawn(map_id)
        facing = self._start_facing or (
            self._save_data.get("facing", manifest.start_facing)
            if map_id == saved_map else
            (manifest.start_facing if map_id == manifest.start_map else "down")
        )
        if facing not in DIRECTION_ROWS:
            facing = "down"

        party_data = self._save_data.get("party", {})
        if isinstance(party_data, dict):
            joined = party_data.get("joined")
            if isinstance(joined, list):
                self.party.joined = {item for item in joined if isinstance(item, str) and item in self.party.characters}
            moods = party_data.get("moods", {})
            if isinstance(moods, dict):
                for character_id, values in moods.items():
                    if character_id in self.party.moods and isinstance(values, dict):
                        for mood in ("trust", "warmth", "tension"):
                            value = values.get(mood)
                            if isinstance(value, int) and not isinstance(value, bool):
                                self.party.moods[character_id][mood] = max(0, min(10, value))
            self.party.hold = bool(party_data.get("hold", False))
        self.quest_journal.state["moods"] = self.party.moods

        stack = self._save_data.get("return_stack", [])
        if isinstance(stack, list):
            for entry in stack[-RETURN_STACK_LIMIT:]:
                if (isinstance(entry, list) and len(entry) == 4
                        and isinstance(entry[0], str) and entry[0] in self.world.map_ids()
                        and all(isinstance(v, int) and not isinstance(v, bool) for v in entry[1:3])
                        and isinstance(entry[3], str) and entry[3] in DIRECTION_ROWS):
                    self.return_stack.append((entry[0], entry[1], entry[2], entry[3]))

        self._enter_map(map_id, x, y, facing)
        if self.player is not None:
            hp = self._save_data.get("hp", self.player.health.maximum)
            mana = self._save_data.get("mana", self.player.max_mana)
            dream = self._save_data.get("dream", self.player.dream.maximum)
            tether = self._save_data.get("tether", self.player.tether.maximum)
            for key, value, maximum in (
                ("hp", hp, self.player.health.maximum),
                ("mana", mana, self.player.max_mana),
                ("dream", dream, self.player.dream.maximum),
                ("tether", tether, self.player.tether.maximum),
            ):
                if not isinstance(value, int) or isinstance(value, bool):
                    value = maximum
                value = max(0, min(maximum, value))
                if key == "hp": self.player.health.hp = max(1, value)
                elif key == "mana": self.player.mana = value
                elif key == "dream": self.player.dream.current = value
                else: self.player.tether.current = value
        self._ready = True
        if self.world.manifest.entry_story and not self.get_flag("intro_seen", False):
            opening = self.world.manifest.raw.get("entry_stage", "opening_dream")
            self.story.start_stage(str(opening))
        self._save_game()

    def _map_spawn(self, map_id: str) -> tuple[int, int]:
        """A sane fallback for a dev jump into a map with no coordinates."""
        data = self.world.load_map(map_id)
        for obj in data.objects_of("spawn"):
            return obj.x, obj.y
        for ty in range(data.height):
            for tx in range(data.width):
                if data.collision[ty * data.width + tx] == 0:
                    return tx, ty
        return 0, 0

    # -- map changes ----------------------------------------------------------
    def _enter_map(self, map_id: str, tx: int, ty: int, facing: str) -> None:
        cached = self.map_cache.get(map_id)
        if cached is None:
            data = self.world.load_map(map_id)
            self._restore_map_state(data, map_id)
            game_map = GameMap(data)
            self._restore_runtime_map_state(game_map, map_id)
            palette_override = "dream_cold" if data.type == "dream" else None
            renderer = MapRenderer(game_map, self.atlas, palette_override)
            self.map_cache[map_id] = (game_map, renderer)
        else:
            game_map, renderer = cached
            data = game_map.data

        if game_map.blocked(tx, ty):
            log.warn("spawn (%d,%d) on '%s' is blocked; searching", tx, ty, map_id)
            tx, ty = self._first_open(game_map)
        tx = max(0, min(game_map.width - 1, tx))
        ty = max(0, min(game_map.height - 1, ty))
        if facing not in DIRECTION_ROWS:
            facing = "down"

        # Dream maps use a dedicated palette and never replace the player's
        # last safe real-world location.
        self.dream_active = data.type == "dream"
        if self.dream_active:
            self.dream_timer = 0.0

        self.map_id = map_id
        self._visited_maps.add(map_id)
        self.game_map = game_map
        self.renderer = renderer
        if self.player is None:
            self.player = Player(tx, ty, facing, self.sheet)
        else:
            self.player.place_at(tx, ty, facing)

        self.party.on_map_enter(self.player, game_map, renderer)
        self.combat.on_map_enter(game_map, renderer, self.player, self.party)
        if map_id == "road" and self.combat.enemies:
            self.set_flag("wolf_tutorial_started", True)
        if map_id == "town_hall":
            self.set_flag("hall_entered", True)
        if not self.dream_active:
            self.safe_point = (map_id, tx, ty, facing)
        self.camera.set_bounds(game_map.pixel_width, game_map.pixel_height)
        self.camera.snap(self.player.centre_x, self.player.centre_y)
        self.location_timer = LOCATION_TIME
        self.pending_door = None
        companions = len(self.party.companions)
        log.info(
            "entered '%s' at (%d,%d) facing %s with %d companion%s",
            map_id, tx, ty, facing, companions, "" if companions == 1 else "s",
        )
        if self._ready:
            self._save_game(autosave=True)

    @staticmethod
    def _first_open(game_map: GameMap) -> tuple[int, int]:
        for ty in range(game_map.height):
            for tx in range(game_map.width):
                if not game_map.blocked(tx, ty):
                    return tx, ty
        return 0, 0

    def _travel(self) -> None:
        self._save_game(autosave=True)
        door = self.pending_door
        self.pending_door = None
        if door is None:
            return

        target = door.door_target
        if target:
            # Remember where we came from so a return door needs no data.
            self.return_stack.append(
                (self.map_id, door.x, door.y, OPPOSITE[self.player.facing])
            )
            if len(self.return_stack) > RETURN_STACK_LIMIT:
                self.return_stack.pop(0)
            self._enter_map(
                target,
                int(door.get("to_x", 0)),
                int(door.get("to_y", 0)),
                door.door_facing,
            )
            return

        if not self.return_stack:
            log.warn("door '%s' has no target and the return stack is empty", door.id)
            return

        map_id, tx, ty, facing = self.return_stack.pop()
        self._enter_map(map_id, tx, ty, facing)

    def _respawn(self) -> None:
        self.respawn_pending = False
        if self.player is None:
            return
        self.player.health.reset()
        self.player.mana = self.player.max_mana
        if self.dream_active:
            self.player.dream_wake()
            self.dream_return_point = None
        if self.safe_point is None:
            manifest = self.world.manifest
            self._enter_map(
                self._start_map or manifest.start_map,
                manifest.start_x,
                manifest.start_y,
                manifest.start_facing,
            )
        else:
            self._enter_map(*self.safe_point)
        self.party_message = "You wake at the last safe place."
        self.party_message_timer = 3.0

    # -- frame ----------------------------------------------------------------
    def update(self, dt: float) -> None:
        if self.player is None or self.game_map is None:
            return
        if self.story.busy:
            self.story.update(dt, self.app.input)
            self.story.take_completed_stage()
            self._sync_story_party()
            self._save_game(autosave=True)
            return
        if self._paused:
            self._update_pause()
            return
        if self.app.input.hit(pygame.K_ESCAPE):
            self._paused = True
            self._pause_page = ""
            return
        self._playtime += dt

        if self.location_timer > 0.0:
            self.location_timer = max(0.0, self.location_timer - dt)
        if self.hint_timer > 0.0:
            self.hint_timer = max(0.0, self.hint_timer - dt)
        if self.party_message_timer > 0.0:
            self.party_message_timer = max(0.0, self.party_message_timer - dt)

        # Dream overlay timer
        if self.dream_overlay_timer > 0.0:
            self.dream_overlay_timer = max(0.0, self.dream_overlay_timer - dt)

        frozen = self.combat.hitstop > 0.0

        # Tether autowalk (hook at 60). It must run after hitstop is known.
        if self.autowalk_steps > 0 and not frozen and not self.fade.busy:
            self._process_autowalk()

        if self.fade.busy:
            if self.fade.advance(dt):
                if self.respawn_pending:
                    self._respawn()
                else:
                    self._travel()
            return

        if not frozen:
            # Sleep interaction on bed/campfire
            if self.app.input.hit(pygame.K_e):
                if self.dream_active:
                    if not self._try_dream_anchor():
                        self.apply_dream_actions()
                else:
                    self._try_sleep()
                    if not self.dream_active and not self.story.busy:
                        handled = self._try_world_interaction()
                        if not handled:
                            result = self.party.interact(self.player)
                            if result is not None:
                                _companion, _action, message = result
                                self.party_message = message
                                self.party_message_timer = 2.2
            if self.app.input.hit(pygame.K_q):
                held = self.party.toggle_hold()
                self.party_message = "Party holds." if held else "Party follows."
                self.party_message_timer = 2.0
            if self.app.input.hit(pygame.K_j, pygame.K_z):
                self.combat.player_attack(self.player, self.party)
            if self.app.input.hit(pygame.K_k, pygame.K_x):
                self.combat.player_cast(self.player, self.party)

            # An involuntary Tether step owns movement until its short sequence ends.
            axis = (0, 0) if self.autowalk_steps > 0 else self.app.input.axis()
            self.player.update(dt, axis, self.game_map)
            self.party.update(
                dt, self.player, self.game_map,
                instincts_enabled=not self.combat.in_combat,
            )
            notice = self.party.take_notice()
            if notice:
                self.party_message = notice
                self.party_message_timer = 2.2

        self.combat.update(dt, self.player, self.party)
        notice = self.combat.take_notice()
        if notice:
            self.party_message = notice
            self.party_message_timer = 2.4
        if (self.map_id == "road" and self.get_flag("wolf_tutorial_started", False)
                and not self.get_flag("wolf_fight_complete", False)
                and not self.combat.enemies):
            self.set_flag("wolf_fight_complete", True)
            self.set_flag("emberlight_granted", True)
            self.party_message = "The path is blocked by bramble. Emberlight may open it."
            self.party_message_timer = 4.0
        self._sync_story_party()
        self.camera.follow(self.player.centre_x, self.player.centre_y, dt)

        if self.combat.player_defeated and not self.respawn_pending and not self.fade.busy:
            self.respawn_pending = True
            self.party_message = "You fall."
            self.party_message_timer = 2.4
            self.fade.begin()

        if not frozen and self.player.consume_arrival():
            self._check_story_triggers(self.player.tx, self.player.ty)
            door = self.game_map.door_at(self.player.tx, self.player.ty)
            if door is not None:
                self.pending_door = door
                self.fade.begin()

    # -- M6 story interaction -------------------------------------------------
    def _front_object(self, kinds: set[str] | None = None):
        if self.player is None or self.game_map is None:
            return None
        dx, dy = DIRECTIONS[self.player.facing]
        tx, ty = self.player.tx + dx, self.player.ty + dy
        obj = self.game_map.object_at(tx, ty)
        if obj is None:
            obj = self.game_map.object_at(self.player.tx, self.player.ty)
        if obj is not None and (kinds is None or obj.type in kinds):
            return obj
        return None

    def _try_world_interaction(self) -> bool:
        obj = self._front_object({"npc", "sign", "item"})
        if obj is None:
            return False
        if obj.type == "npc":
            self._interact_quest_object(obj)
            dialogue_id = str(obj.get("dialogue", ""))
            if dialogue_id:
                self.story.start_dialogue(dialogue_id)
                return self.story.busy
            return False
        if obj.type == "sign":
            if self._interact_quest_object(obj):
                return True
            set_flag = str(obj.get("set_flag", ""))
            if set_flag:
                self.set_flag(set_flag, True)
                if all(self.get_flag(key, False) for key in ("examined_notes", "examined_workbench", "examined_window")):
                    self.set_flag("house_clues_complete", True)
            quest_id = str(obj.get("quest", ""))
            if quest_id and self.start_quest(quest_id):
                self.party_message = f"Quest started: {quest_id.replace('_', ' ').title()}."
                self.party_message_timer = 3.0
                return True
            self.party_message = str(obj.get("text", "Nothing is written here."))
            self.party_message_timer = 3.0
            return True
        if obj.type == "item":
            item_id = str(obj.get("item", ""))
            amount = obj.get("amount", 1)
            if self.give_item(item_id, amount):
                self.game_map.data.objects.remove(obj)
                self.party_message = f"Found {self.item_defs[item_id].name}."
                self.party_message_timer = 2.5
                self._save_game(autosave=True)
            else:
                self.party_message = "You cannot take that."
                self.party_message_timer = 2.0
            return True
        return False

    def _interact_quest_object(self, obj: MapObject) -> bool:
        quest_id = str(obj.get("quest", ""))
        if not quest_id:
            return False
        started = self.start_quest(quest_id)
        set_flags = obj.get("set_flags", {})
        if isinstance(set_flags, dict):
            self.quest_journal.state["flags"].update(set_flags)
        step_id = str(obj.get("quest_step", ""))
        advanced = False
        current = self.quest_journal.current_step(quest_id)
        if step_id and current is not None and current.get("id") == step_id:
            choice = obj.get("quest_choice")
            advanced = self.complete_quest_step(
                quest_id, choice if isinstance(choice, str) else None
            )
        if started or advanced:
            title = str(self.quest_journal.definitions.get(quest_id, {}).get("title", quest_id))
            self.party_message = f"Quest updated: {title}."
            self.party_message_timer = 3.0
            return True
        return False

    def _check_story_triggers(self, tx: int, ty: int) -> None:
        if self.game_map is None:
            return
        for obj in self.game_map.data.objects_of("trigger"):
            if not (obj.x <= tx < obj.x + obj.w and obj.y <= ty < obj.y + obj.h):
                continue
            flag = str(obj.get("once_flag", f"trigger_{obj.id}"))
            if self.get_flag(flag, False):
                continue
            self.set_flag(flag, True)
            changes = obj.get("set", {})
            if isinstance(changes, dict):
                self.quest_journal.state["flags"].update(changes)
            quest_id = obj.get("start_quest", "")
            if isinstance(quest_id, str) and quest_id:
                self.start_quest(quest_id)
            stage_id = str(obj.get("stage", ""))
            dialogue_id = str(obj.get("on_enter", obj.get("dialogue", "")))
            if stage_id:
                self.story.start_stage(stage_id)
            elif dialogue_id:
                self.story.start_dialogue(dialogue_id)
            self._save_game(autosave=True)
            break

    def _sync_story_party(self) -> None:
        party_data = self._save_data.get("party", {})
        joined = party_data.get("joined", []) if isinstance(party_data, dict) else []
        if isinstance(joined, list):
            self.party.joined.update(
                item for item in joined
                if isinstance(item, str) and item in self.party.characters
            )

        if self.get_flag("intro_seen", False) and self.quest_journal.status("arc1_main") == "locked":
            self.start_quest("arc1_main")
        if self.quest_journal.status("arc1_main") == "active":
            step = self.quest_journal.current_step("arc1_main")
            if step is not None:
                step_id = step.get("id")
                ready = (
                    (step_id == "inspect_house" and self.get_flag("house_clues_complete", False))
                    or (step_id == "solve_dream_door" and self.get_flag("dream_action_completed", False))
                    or (step_id == "face_accusation" and self.get_flag("accusation_resolved", False))
                    or (step_id == "survive_wolf" and self.get_flag("wolf_fight_complete", False))
                    or (step_id == "reach_camp" and self.get_flag("camp_scene_seen", False))
                )
                if ready:
                    self.complete_quest_step("arc1_main")

        if (self.get_flag("accusation_resolved", False)
                and not self.get_flag("exile_sequence_seen", False)
                and not self.story.busy):
            self.story.start_stage("exile_sequence")
            return

        if (self.get_flag("exiled", False)
                and not self.get_flag("exile_arrived", False)
                and not self.story.busy):
            self.set_flag("exile_arrived", True)
            self._enter_map("road", 4, 10, "right")
            return

        if (self.get_flag("camp_arrival_seen", False)
                and not self.get_flag("camp_scene_seen", False)
                and not self.story.busy):
            if self.map_id != "camp":
                self._enter_map("camp", 5, 9, "up")
            self.story.start_stage("camp_arc1")
            return

        if self.get_flag("emberlight_granted", False) and "emberlight" not in self.combat.spells:
            from ..sdk.spells import load_spells
            granted = load_spells(self.world.path, ("emberlight",))
            self.combat.spells.update(granted)
            if granted:
                self.combat.cast_spell = granted["emberlight"]

    def _try_sleep(self) -> None:
        """Try to sleep at a bed or campfire."""
        if self.game_map is None or self.player is None:
            return
        # Check for bed object at player position or adjacent
        bed = self.game_map.object_at(self.player.tx, self.player.ty, "bed")
        if bed is None:
            # Check adjacent tiles
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                bed = self.game_map.object_at(self.player.tx + dx, self.player.ty + dy, "bed")
                if bed:
                    break
        if bed is None:
            # Check for campfire
            for dx, dy in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)):
                fire = self.game_map.object_at(self.player.tx + dx, self.player.ty + dy, "campfire")
                if fire:
                    bed = fire
                    break
        if bed:
            self._sleep()

    def _sleep(self) -> None:
        """Rest, then enter this map's authored Dreamreach when one exists."""
        if self.player is None:
            return
        self.player.sleep()
        if self.map_id == "camp":
            self.player.rest()
        dream_map_id = f"{self.map_id}_dream"
        if dream_map_id not in self.world.map_ids():
            self.party_message = "You rest. Dream refilled."
            self.party_message_timer = 2.5
            return

        self.dream_return_point = (
            self.map_id, self.player.tx, self.player.ty, self.player.facing
        )
        self.player.dream_begin(dream_map_id)
        spawn_x, spawn_y = self._map_spawn(dream_map_id)
        self._enter_map(dream_map_id, spawn_x, spawn_y, "down")
        self.party_message = "The familiar room slips into a dream..."
        self.party_message_timer = 3.0

    def _try_dream_anchor(self) -> bool:
        """Queue the dream anchor at its tile or one tile beside the player."""
        if not self.dream_active or self.player is None or self.game_map is None:
            return False
        anchor = self.game_map.object_at(
            self.player.tx, self.player.ty, "dream_anchor"
        )
        if anchor is None:
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                anchor = self.game_map.object_at(
                    self.player.tx + dx, self.player.ty + dy, "dream_anchor"
                )
                if anchor is not None:
                    break
        if anchor is None:
            return False

        action = str(anchor.get("action", "open"))
        cost = int(anchor.get("cost", 1))
        permanent = bool(anchor.get("permanent", True))
        if self.player.dream_queue(anchor.id, action, cost, permanent):
            self.party_message = "A change settles into the dream."
        else:
            self.party_message = "The dream has no strength left for this."
        self.party_message_timer = 2.5
        return True

    def _process_autowalk(self) -> None:
        """Advance the Tether hook one tile at a time without teleporting."""
        if self.autowalk_steps <= 0 or self.player is None or self.game_map is None:
            return
        if self.player.stepping:
            return

        dx, dy = self.autowalk_dir
        target_x = self.player.tx + dx
        target_y = self.player.ty + dy

        if self.game_map.blocked(target_x, target_y):
            self.autowalk_steps = 0
            self.party_message = "The pull meets resistance."
            self.party_message_timer = 2.0
            return

        self.player.start_step(dx, dy)
        self.autowalk_steps -= 1

        if self.autowalk_steps == 0:
            self.party_message = "You feel a tug..."
            self.party_message_timer = 2.0

    def trigger_tether_autowalk(self, direction: tuple[int, int]) -> None:
        """Trigger the autowalk hook (Tether <= 60)."""
        self.autowalk_steps = 2
        self.autowalk_dir = direction
        self.party_message = "Something pulls at you..."
        self.party_message_timer = 2.0

    def take_tether_hooks(self) -> list[str]:
        """Return queued story hooks once, for dialogue/stage runtimes to consume."""
        hooks = list(self.tether_hooks_pending)
        self.tether_hooks_pending.clear()
        return hooks

    def apply_dream_actions(self) -> None:
        """Wake to the source map, then commit the Dreamreach's queued changes."""
        if self.player is None or not self.dream_active or self.dream_return_point is None:
            return
        actions = self.player.dream_wake()
        return_point = self.dream_return_point
        self.dream_return_point = None
        self._enter_map(*return_point)

        if actions:
            assert self.game_map is not None
            self.game_map.apply_dream_actions(actions, self.renderer)
            self.set_flag("dream_action_completed", True)
            self.party_message = "The dream lingers... something has changed."
            self.party_message_timer = 3.0

            # Each accepted dream action spends Tether exactly once on waking.
            for action in actions:
                crossed = self.player.spend_tether(action.cost)
                for hook in crossed:
                    self._trigger_tether_hook(hook)
            self.dream_overlay_timer = 3.0
            self._save_game(autosave=True)
        else:
            self.party_message = "You wake. The room is just as you left it."
            self.party_message_timer = 2.5

    def _trigger_tether_hook(self, hook_name: str) -> None:
        """Trigger a Tether loss-of-control hook."""
        if hook_name == "autowalk":
            # The player walks two tiles in facing direction
            dx, dy = DIRECTIONS[self.player.facing]
            self.trigger_tether_autowalk((dx, dy))
        elif hook_name == "autocast":
            self.combat.autocast_nearest(self.player, self.party)
            self.party_message = "Your hand moves on its own..."
            self.party_message_timer = 2.5
        elif hook_name == "forced_line":
            # M4 dialogue consumes this event and supplies the authored line.
            self.tether_hooks_pending.append(hook_name)
            self.party_message = "Words gather before you can choose them."
            self.party_message_timer = 2.5
        elif hook_name == "possession":
            # M6 stage sequences consume this event; never invent story movement.
            self.tether_hooks_pending.append(hook_name)
            self.party_message = "Something reaches for the reins."
            self.party_message_timer = 3.0
        elif hook_name == "scripted":
            # Scripted loss of control must be authored by the world, not random.
            self.tether_hooks_pending.append(hook_name)
            self.party_message = "Nature waits for a moment it has written."
            self.party_message_timer = 4.0

    def draw(self, canvas: pygame.Surface) -> None:
        canvas.fill(rgb("ink"))
        shake_x, shake_y = self.combat.shake_offset
        cam_x = self.camera.pixel_x + shake_x
        cam_y = self.camera.pixel_y + shake_y
        if self.renderer is not None:
            self.renderer.draw(canvas, cam_x, cam_y)

        actors = list(self.party.actors())
        actors.extend(self.combat.enemies)
        if self.player is not None:
            actors.append(self.player)
        for actor in sorted(actors, key=lambda item: item.sort_y):
            actor.draw(canvas, cam_x, cam_y)

        self.combat.draw_world(canvas, cam_x, cam_y, self.app.font_dim)
        
        # Dream overlay (visual bleed when Tether is low or after Dreamreach)
        if self.dream_overlay_timer > 0.0 and self.renderer is not None:
            intensity = self.dream_overlay_timer / 3.0
            if self.player and self.player.tether.fraction < 0.5:
                intensity *= 2.0 - self.player.tether.fraction * 2
            self.renderer.apply_dream_overlay(canvas, cam_x, cam_y, min(1.0, intensity))
        
        self._draw_location(canvas)
        self._draw_mood_panel(canvas)
        self._draw_objective(canvas)
        self.combat.draw_hud(canvas, self.app.font_dim)
        if self.story.in_stage:
            self.story.draw_stage(canvas)
        elif self.story.dialogue is not None:
            self.story.draw_dialogue(canvas)
        else:
            self.story.draw_transition(canvas)
        self.fade.draw(canvas)
        if self._paused:
            self._draw_pause(canvas)

    # -- M5 persistence and pause menu --------------------------------------
    def on_exit(self) -> None:
        self._save_game()
        self._save_game(autosave=True)

    def _restore_map_state(self, data, map_id: str) -> None:
        """Reapply validated mutable map data captured by the save slot."""
        states = self._save_data.get("map_states", {})
        state = states.get(map_id) if isinstance(states, dict) else None
        if not isinstance(state, dict):
            return
        layers = state.get("layers", {})
        if isinstance(layers, dict):
            for name in ("ground", "decor", "collision"):
                values = layers.get(name)
                valid_values = (
                    isinstance(values, list)
                    and len(values) == data.width * data.height
                    and all(isinstance(v, int) and not isinstance(v, bool) for v in values)
                )
                if valid_values and name == "collision":
                    valid_values = all(v in (0, 1) for v in values)
                elif valid_values:
                    valid_values = all(-1 <= v < len(data.palette) for v in values)
                if valid_values:
                    data.layers[name] = list(values)
        objects = state.get("objects")
        if isinstance(objects, list):
            restored = []
            for item in objects:
                if not isinstance(item, dict):
                    continue
                kind, object_id = item.get("type"), item.get("id")
                x, y = item.get("x"), item.get("y")
                w, h = item.get("w", 1), item.get("h", 1)
                extra = item.get("data", {})
                if (not isinstance(kind, str) or not isinstance(object_id, str)
                        or not all(isinstance(v, int) and not isinstance(v, bool) for v in (x, y, w, h))
                        or not isinstance(extra, dict) or x < 0 or y < 0
                        or w < 1 or h < 1 or x + w > data.width or y + h > data.height):
                    continue
                restored.append(MapObject(kind, object_id, x, y, w, h, dict(extra)))
            data.objects = restored

    def set_flag(self, name: str, value) -> None:
        """Set a world flag; conditions and quest unlocks read this shared store."""
        if not isinstance(name, str) or not name:
            raise ValueError("flag name must be a non-empty string")
        self.quest_journal.state["flags"][name] = value

    def get_flag(self, name: str, default=None):
        return self.quest_journal.state["flags"].get(name, default)

    def give_item(self, item_id: str, amount: int = 1) -> bool:
        """Add a stackable world item. Item counts are keyed by item id."""
        if item_id not in self.item_defs or not isinstance(amount, int) or isinstance(amount, bool) or amount < 1:
            return False
        inventory = self.quest_journal.state["items"]
        current = inventory.get(item_id, 0)
        if not isinstance(current, int) or isinstance(current, bool):
            current = 0
        inventory[item_id] = max(0, current) + amount
        return True

    def remove_item(self, item_id: str, amount: int = 1) -> bool:
        if not isinstance(amount, int) or isinstance(amount, bool) or amount < 1:
            return False
        inventory = self.quest_journal.state["items"]
        count = inventory.get(item_id, 0)
        if not isinstance(count, int) or count < amount:
            return False
        if count == amount:
            inventory.pop(item_id, None)
        else:
            inventory[item_id] = count - amount
        return True

    def start_quest(self, quest_id: str) -> bool:
        return self.quest_journal.start(quest_id)

    def complete_quest_step(self, quest_id: str, choice: str | None = None) -> bool:
        return self.quest_journal.complete_step(quest_id, choice)

    def _restore_runtime_map_state(self, game_map: GameMap, map_id: str) -> None:
        states = self._save_data.get("map_states", {})
        state = states.get(map_id) if isinstance(states, dict) else None
        if not isinstance(state, dict):
            return
        collision = state.get("collision")
        if (isinstance(collision, list)
                and len(collision) == game_map.width * game_map.height
                and all(isinstance(v, int) and not isinstance(v, bool) and v in (0, 1) for v in collision)):
            game_map.collision = bytearray(collision)
        resolved = state.get("resolved", [])
        if isinstance(resolved, list):
            game_map.resolved = {value for value in resolved if isinstance(value, str)}
        overrides = state.get("decor_overrides", [])
        if isinstance(overrides, list):
            for entry in overrides:
                if (isinstance(entry, list) and len(entry) == 3
                        and all(isinstance(v, int) and not isinstance(v, bool) for v in entry)):
                    x, y, value = entry
                    if game_map.in_bounds(x, y) and -1 <= value < len(game_map.data.palette):
                        game_map.decor_overrides[(x, y)] = value

    def save_arc_boundary(self) -> None:
        """Hook for story progression to force an autosave at an arc boundary."""
        self._save_game(autosave=True)

    def _save_game(self, autosave: bool = False) -> None:
        if not self._ready or self.player is None or self.dream_active:
            return
        state = dict(self._save_data)
        state.update({
            "map": self.map_id,
            "x": self.player.tx,
            "y": self.player.ty,
            "facing": self.player.facing,
            "hp": self.player.health.hp,
            "mana": self.player.mana,
            "dream": self.player.dream.current,
            "tether": self.player.tether.current,
            "playtime": round(self._playtime, 2),
            "visited_maps": sorted(self._visited_maps),
            "map_states": {
                key: {
                    "layers": {
                        "ground": list(game_map.data.ground),
                        "decor": list(game_map.data.decor),
                        "collision": list(game_map.collision),
                    },
                    "collision": list(game_map.collision),
                    "resolved": sorted(game_map.resolved),
                    "decor_overrides": [
                        [x, y, value] for (x, y), value in game_map.decor_overrides.items()
                    ],
                    "objects": [
                        {"type": obj.type, "id": obj.id, "x": obj.x, "y": obj.y,
                         "w": obj.w, "h": obj.h, "data": dict(obj.data)}
                        for obj in game_map.data.objects
                    ],
                }
                for key, (game_map, _renderer) in self.map_cache.items()
            },
            "return_stack": [list(entry) for entry in self.return_stack],
            "party": {
                "joined": sorted(self.party.joined),
                "moods": {key: dict(value) for key, value in self.party.moods.items()},
                "hold": self.party.hold,
            },
            "flags": dict(self.quest_journal.state["flags"]),
            "items": dict(self.quest_journal.state["items"]),
            "quests": dict(self.quest_journal.state["quests"]),
            "quest_progress": dict(self.quest_journal.state["quest_progress"]),
            "xp": self.quest_journal.state["xp"],
            "moods": {key: dict(value) for key, value in self.party.moods.items()},
        })
        try:
            target_slot = 0 if autosave else self._save_slot
            self._save_store.save(self.world.manifest.id, target_slot, state)
            self._save_data.clear()
            self._save_data.update(state)
            self.quest_journal.state = self._save_data
        except SaveError as exc:
            log.error("save failed: %s", exc)
            self.party_message = "Save failed. Check available disk space."
            self.party_message_timer = 3.0

    def _update_pause(self) -> None:
        keys = self.app.input
        if keys.hit(pygame.K_ESCAPE):
            if self._pause_page:
                self._pause_page = ""
            else:
                self._paused = False
            return
        if self._pause_page:
            if keys.hit(pygame.K_RETURN, pygame.K_BACKSPACE, pygame.K_e):
                self._pause_page = ""
            return
        entries = ("RESUME", "SAVE + WORLD HUB", "JOURNAL", "PARTY", "ITEMS", "MAP", "OPTIONS", "SAVE + QUIT")
        if keys.hit(pygame.K_UP, pygame.K_w):
            self._pause_index = (self._pause_index - 1) % len(entries)
        if keys.hit(pygame.K_DOWN, pygame.K_s):
            self._pause_index = (self._pause_index + 1) % len(entries)
        if keys.hit(pygame.K_RETURN, pygame.K_KP_ENTER):
            choice = entries[self._pause_index]
            if choice == "RESUME":
                self._paused = False
            elif choice == "SAVE + WORLD HUB":
                self._save_game()
                from ..hub.hub_scene import HubScene
                self.app.set_scene(HubScene(self.app, self._save_store))
            elif choice == "SAVE + QUIT":
                self._save_game()
                self.app.running = False
            else:
                self._pause_page = choice

    def _draw_pause(self, canvas: pygame.Surface) -> None:
        shade = pygame.Surface((640, 360), pygame.SRCALPHA)
        shade.fill((3, 8, 15, 205))
        canvas.blit(shade, (0, 0))

        panel = pygame.Rect(112, 32, 416, 296)
        pygame.draw.rect(canvas, rgb("ink"), panel, border_radius=12)
        pygame.draw.rect(canvas, rgb("line"), panel, 1, border_radius=12)
        pygame.draw.line(canvas, rgb("cyan"), (128, 33), (216, 33), 2)
        self.app.font_big.draw(canvas, "PAUSED", 132, 48)
        self.app.font_dim.draw(canvas, "OMNYX  /  WORLD MENU", 132, 68)
        pygame.draw.line(canvas, rgb("line"), (128, 87), (512, 87), 1)
        pygame.draw.line(canvas, rgb("line"), (286, 96), (286, 304), 1)

        entries = ("RESUME", "SAVE + WORLD HUB", "JOURNAL", "PARTY", "ITEMS", "MAP", "OPTIONS", "SAVE + QUIT")
        for index, label in enumerate(entries):
            y = 99 + index * 25
            rect = pygame.Rect(128, y - 4, 145, 21)
            if index == self._pause_index and not self._pause_page:
                pygame.draw.rect(canvas, rgb("panel_hi"), rect, border_radius=5)
                pygame.draw.rect(canvas, rgb("cyan"), (128, y - 1, 3, 14), border_radius=2)
                colour = "aqua"
            else:
                colour = "bone"
            self.app.font.draw(canvas, label, 139, y + 2)

        if self._pause_page:
            self.app.font_big.draw(canvas, self._pause_page, 307, 101)
            pygame.draw.line(canvas, rgb("cyan"), (307, 123), (365, 123), 2)
            lines: list[str] = []
            if self._pause_page == "JOURNAL":
                quests = self.quest_journal.state["quests"]
                for quest_id, status in quests.items():
                    definition = self.quest_journal.definitions.get(quest_id, {})
                    title = str(definition.get("title", quest_id))
                    lines.append(f"{status.upper()}: {title}")
                    if status == "active":
                        step = self.quest_journal.current_step(quest_id)
                        if step:
                            lines.append("  " + str(step.get("text", step.get("id", ""))))
                if not lines:
                    lines = ["No quests recorded yet."]
            elif self._pause_page == "PARTY":
                lines = [f"{key.upper()}  T{m.get('trust', 0)} W{m.get('warmth', 0)} N{m.get('tension', 0)}"
                         for key, m in self.party.moods.items()]
                lines.insert(0, "JOINED: " + (", ".join(sorted(self.party.joined)) or "NONE"))
            elif self._pause_page == "ITEMS":
                for item_id, count in self.quest_journal.state["items"].items():
                    definition = self.item_defs.get(item_id)
                    lines.append(f"{definition.name if definition else item_id}: {count}")
                if not lines:
                    lines = ["Your inventory is empty."]
            elif self._pause_page == "MAP":
                lines = ["CURRENT: " + self.map_id] + ["VISITED: " + name for name in sorted(self._visited_maps)]
            elif self._pause_page == "OPTIONS":
                lines = [
                    "WASD / ARROWS  MOVE", "J / Z  ATTACK", "K / X  CAST",
                    "E  INTERACT / DREAM", "Q  PARTY HOLD",
                    "F11  FULLSCREEN", "ALT + ENTER  FULLSCREEN",
                ]
            if not lines:
                lines = ["Nothing recorded yet."]
            for index, line in enumerate(lines[:11]):
                self.app.font_dim.draw(canvas, line[:35], 307, 139 + index * 14)
        else:
            self.app.font_big.draw(canvas, "JOURNEY PAUSED", 307, 108)
            self.app.font_dim.draw(canvas, "Your progress is safe.", 307, 132)
            self.app.font_dim.draw(canvas, "Choose an option to", 307, 151)
            self.app.font_dim.draw(canvas, "continue your journey.", 307, 163)
            pygame.draw.circle(canvas, rgb("teal"), (411, 229), 39)
            pygame.draw.circle(canvas, rgb("cyan"), (411, 229), 31, 1)
            pygame.draw.polygon(canvas, rgb("aqua"), [(411, 205), (431, 229), (411, 253), (391, 229)], 2)
            pygame.draw.circle(canvas, rgb("gold"), (411, 229), 5)

        pygame.draw.line(canvas, rgb("line"), (128, 304), (512, 304), 1)
        self.app.font_dim.draw(canvas, "UP / DOWN SELECT     ENTER CONFIRM     ESC BACK", 132, 311)

    def _draw_mood_panel(self, canvas: pygame.Surface) -> None:
        companion = self.party.near
        if companion is None:
            return

        panel = pygame.Surface((MOOD_PANEL_W, MOOD_PANEL_H), pygame.SRCALPHA)
        panel.fill((7, 15, 24, 220))
        pygame.draw.rect(panel, rgb("line"), panel.get_rect(), 1, border_radius=7)
        pygame.draw.line(panel, rgb("cyan"), (7, 1), (53, 1), 1)
        panel.blit(self.app.font_dim.render(companion.definition.name.upper()), (8, 4))

        y = 17
        for key, label, colour, threshold in MOOD_ROWS:
            panel.blit(self.app.font_dim.render(label), (8, y))
            bar_x, bar_w = 58, MOOD_PANEL_W - 83
            pygame.draw.rect(panel, rgb("ink"), (bar_x, y + 2, bar_w, 6), border_radius=3)
            value = companion.mood(key)
            if value > 0:
                fill_w = max(2, (bar_w - 2) * value // 10)
                pygame.draw.rect(panel, rgb(colour), (bar_x + 1, y + 3, fill_w, 4), border_radius=2)
            if threshold is not None:
                tick = bar_x + bar_w * threshold // 10
                pygame.draw.line(panel, rgb("white"), (tick, y + 1), (tick, y + 8))
            panel.blit(self.app.font_dim.render(str(value)), (MOOD_PANEL_W - 17, y))
            y += 12

        canvas.blit(panel, (8, 8))

    def _draw_objective(self, canvas: pygame.Surface) -> None:
        if self.story.busy:
            return
        active = [
            quest_id for quest_id, status in self.quest_journal.state["quests"].items()
            if status == "active"
        ]
        if not active:
            return
        quest_id = "arc1_main" if "arc1_main" in active else active[0]
        step = self.quest_journal.current_step(quest_id)
        if step is None:
            return
        definition = self.quest_journal.definitions.get(quest_id, {})
        title = str(definition.get("title", quest_id)).upper()
        text = str(step.get("text", step.get("id", "")))
        panel = pygame.Surface((310, 38), pygame.SRCALPHA)
        panel.fill((7, 15, 24, 218))
        pygame.draw.rect(panel, rgb("line"), panel.get_rect(), 1, border_radius=6)
        pygame.draw.line(panel, rgb("gold"), (7, 1), (64, 1), 1)
        self.app.font_dim.draw(panel, title[:42], 8, 5)
        self.app.font.draw(panel, text[:48], 8, 20)
        canvas.blit(panel, (8, 76))

    def _draw_location(self, canvas: pygame.Surface) -> None:
        if self.location_timer > 0.0 and self.game_map is not None:
            label = self.app.font.render(self.game_map.data.name)
            width = label.get_width() + 20
            height = 21
            panel = pygame.Surface((width, height), pygame.SRCALPHA)
            panel.fill((11, 10, 16, 165))
            pygame.draw.line(panel, rgb("gold"), (0, height - 1), (width, height - 1))
            panel.blit(label, (10, 6))

            if self.location_timer < LOCATION_FADE:
                panel.set_alpha(int(255 * self.location_timer / LOCATION_FADE))
            canvas.blit(panel, (320 - width // 2, 8))

        if self.hint_timer > 0.0:
            alpha = 255 if self.hint_timer > 0.8 else int(255 * self.hint_timer / 0.8)
            hint = self.app.font_dim.render("WASD move   J attack   K cast   E ask   Q hold")
            pill = pygame.Surface((hint.get_width() + 12, 15), pygame.SRCALPHA)
            pill.fill((11, 10, 16, 145))
            pill.blit(hint, (6, 4))
            pill.set_alpha(alpha)
            canvas.blit(pill, (630 - pill.get_width(), 8))

        if self.party_message_timer > 0.0 and self.party_message:
            label = self.app.font_dim.render(self.party_message)
            pill = pygame.Surface((label.get_width() + 14, 16), pygame.SRCALPHA)
            pill.fill((11, 10, 16, 190))
            pill.blit(label, (7, 4))
            alpha = 255
            if self.party_message_timer < 0.5:
                alpha = int(255 * self.party_message_timer / 0.5)
            pill.set_alpha(alpha)
            canvas.blit(pill, (320 - pill.get_width() // 2, 304))
        elif self.player is not None:
            prompt = self.party.interaction_label(self.player)
            if prompt:
                label = self.app.font_dim.render(prompt)
                pill = pygame.Surface((label.get_width() + 14, 16), pygame.SRCALPHA)
                pill.fill((11, 10, 16, 175))
                pill.blit(label, (7, 4))
                canvas.blit(pill, (320 - pill.get_width() // 2, 304))

    # -- debug ----------------------------------------------------------------
    def debug_lines(self) -> tuple[str, ...]:
        if self.game_map is None or self.player is None:
            return ("MAP -",)
        return (
            f"MAP {self.map_id} {self.game_map.width}X{self.game_map.height}",
            f"TILE {self.player.tx},{self.player.ty} {self.player.facing.upper()}",
            f"CAM {self.camera.pixel_x},{self.camera.pixel_y}",
            f"RETURN {len(self.return_stack)}",
            f"HP {self.player.health.hp}/{self.player.health.maximum} MANA {self.player.mana}",
            f"DREAM {self.player.dream.current}/{self.player.dream.maximum} "
            f"TETHER {self.player.tether.current}/{self.player.tether.maximum}",
            f"HOOKS {len(self.tether_hooks_pending)} AUTOWALK {self.autowalk_steps}",
            f"ENEMIES {len(self.combat.enemies)}",
            *self.party.debug_lines(),
        )
