from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import pygame

from game.core.paths import WORLDS_DIR
from game.runtime.save import SaveStore
from game.runtime.world_scene import WorldScene
from game.sdk.loader import World
from game.sdk.validation import validate_world
from game.runtime.story import StoryDirector
from tests.support import FakeApp, boot_pygame


class ExileArcOneTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        boot_pygame()
        cls.path = WORLDS_DIR / "exile"
        cls.world = World.open(cls.path)

    def test_exile_world_validates_with_assets(self):
        report = validate_world(self.path, check_assets=True)
        self.assertTrue(report.ok, "\n".join(report.errors))
        self.assertEqual(report.world_id, "exile")
        self.assertGreaterEqual(report.map_count, 8)
        self.assertGreaterEqual(report.quest_count, 3)
        self.assertGreaterEqual(report.dialogue_count, 5)
        self.assertGreaterEqual(report.stage_count, 4)

    def test_hollowbrook_is_sixty_by_forty_and_has_four_interiors(self):
        village = self.world.load_map("hollowbrook")
        self.assertEqual((village.width, village.height), (60, 40))
        targets = {
            obj.get("to_map") for obj in village.objects_of("door")
        }
        self.assertTrue({"ren_house", "workshop", "town_hall", "general_store"} <= targets)

    def test_intro_stage_starts_and_unlocks_arc_quest(self):
        with tempfile.TemporaryDirectory() as folder:
            app = FakeApp()
            scene = WorldScene(app, self.world, save_store=SaveStore(Path(folder)))
            scene.on_enter()
            self.assertEqual(scene.story.stage_id, "opening_dream")
            scene.story.update(0.7, app.input)  # Stage camera settles in.
            for _ in range(4):
                app.input.hit_keys = {pygame.K_RETURN}
                scene.story.update(1 / 60, app.input)
                app.input.hit_keys.clear()
            scene.story.update(0.7, app.input)  # Fade out of Stage mode.
            scene.story.update(0.7, app.input)  # Reveal the grid again.
            self.assertFalse(scene.story.busy)
            scene._sync_story_party()
            self.assertTrue(scene.get_flag("intro_seen"))
            self.assertEqual(scene.quest_journal.status("arc1_main"), "active")

    def test_dream_anchor_opens_the_real_house_door(self):
        with tempfile.TemporaryDirectory() as folder:
            app = FakeApp()
            scene = WorldScene(app, self.world, save_store=SaveStore(Path(folder)))
            scene.on_enter()
            scene.story.finish_stage()
            scene.story.update(0.7, app.input)
            scene._sync_story_party()
            for key in ("examined_notes", "examined_workbench", "examined_window"):
                scene.set_flag(key, True)
            scene.set_flag("house_clues_complete", True)
            scene._sync_story_party()
            self.assertEqual(scene.quest_journal.current_step("arc1_main")["id"], "solve_dream_door")
            scene._sleep()
            self.assertEqual(scene.map_id, "ren_house_dream")
            self.assertTrue(scene.dream_active)
            scene.player.place_at(13, 6, "right")
            self.assertTrue(scene._try_dream_anchor())
            scene.apply_dream_actions()
            self.assertEqual(scene.map_id, "ren_house")
            self.assertFalse(scene.game_map.blocked(14, 6))
            self.assertTrue(scene.get_flag("dream_action_completed"))
            scene._sync_story_party()
            self.assertEqual(scene.quest_journal.current_step("arc1_main")["id"], "face_accusation")

    def test_wolf_victory_grants_emberlight_and_opens_road_bramble(self):
        with tempfile.TemporaryDirectory() as folder:
            app = FakeApp()
            scene = WorldScene(app, self.world, save_store=SaveStore(Path(folder)))
            scene.on_enter()
            scene.story.finish_stage()
            scene.story.update(0.7, app.input)
            scene._enter_map("road", 4, 10, "right")
            self.assertTrue(scene.combat.enemies)
            scene.combat.enemies.clear()
            scene.update(1 / 60)
            self.assertTrue(scene.get_flag("emberlight_granted"))
            self.assertIn("emberlight", scene.combat.spells)
            scene.player.place_at(22, 10, "right")
            self.assertTrue(scene.combat.player_cast(scene.player, scene.party))
            self.assertFalse(scene.game_map.blocked(23, 10))

    def test_well_witch_side_story_can_be_started_and_completed_from_objects(self):
        with tempfile.TemporaryDirectory() as folder:
            scene = WorldScene(FakeApp(), self.world, save_store=SaveStore(Path(folder)))
            scene.on_enter()
            scene.story.finish_stage()
            scene._sync_story_party()
            scene.set_flag("exiled", True)
            scene.set_flag("arc", 2)
            village = self.world.load_map("hollowbrook")
            marra = next(obj for obj in village.objects if obj.id == "marra_well")
            well = next(obj for obj in village.objects if obj.id == "village_well")
            echo = next(obj for obj in village.objects if obj.id == "well_echo")
            choice = next(obj for obj in village.objects if obj.id == "well_tell")
            self.assertTrue(scene._interact_quest_object(marra))
            self.assertEqual(scene.quest_journal.current_step("side_well_witch")["id"], "find_echo")
            self.assertTrue(scene._interact_quest_object(well))
            self.assertTrue(scene._interact_quest_object(echo))
            self.assertTrue(scene._interact_quest_object(choice))
            self.assertEqual(scene.quest_journal.status("side_well_witch"), "done")
            self.assertTrue(scene.get_flag("well_witch_resolved"))

    def test_one_last_look_side_story_can_be_completed_with_a_choice(self):
        with tempfile.TemporaryDirectory() as folder:
            scene = WorldScene(FakeApp(), self.world, save_store=SaveStore(Path(folder)))
            scene.on_enter()
            scene.story.finish_stage()
            scene.set_flag("exiled", True)
            scene.set_flag("arc", 2)
            village = self.world.load_map("hollowbrook")
            workshop = self.world.load_map("workshop")
            return_home = next(obj for obj in village.objects if obj.id == "mira_return")
            visit = next(obj for obj in workshop.objects if obj.id == "mira_workshop_memory")
            note = next(obj for obj in workshop.objects if obj.id == "mira_last_note")
            choice = next(obj for obj in workshop.objects if obj.id == "mira_take_note")
            self.assertTrue(scene._interact_quest_object(return_home))
            self.assertTrue(scene._interact_quest_object(visit))
            self.assertTrue(scene._interact_quest_object(note))
            self.assertTrue(scene._interact_quest_object(choice))
            self.assertEqual(scene.quest_journal.status("one_last_look"), "done")
            self.assertEqual(
                scene.quest_journal.state["quest_progress"]["one_last_look"]["choices"],
                ["take_note"],
            )

    def test_stage_renderer_keeps_last_shot_visible_during_fade_out(self):
        app = FakeApp()

        class StubFont:
            def draw(self, canvas, text, x, y):
                pass

            def measure(self, text):
                return (len(text) * 6, 10)

        # Stage rendering uses the same font interface as the real App.
        app.font = StubFont()
        app.font_big = StubFont()
        app.font_dim = StubFont()

        class DrawFont:
            def draw(self, canvas, text, x, y):
                return None

            def measure(self, text):
                return (len(text) * 7, 12)

        app.font = app.font_big = app.font_dim = DrawFont()
        director = StoryDirector(
            self.world, app,
            {"flags": {}, "items": {}, "moods": {}, "quests": {}},
            None,
        )
        director.stage = {
            "id": "render_guard",
            "title": "Render guard",
            "shots": [{"speaker": "narrator", "text": "Final shot."}],
            "cast": {},
        }
        director.stage_id = "render_guard"
        director.shot_index = 1  # update() sets this while the final fade-out runs.
        director.stage_transition = "out"
        director.draw_stage(pygame.Surface((640, 360)))

        # Malformed/empty stage data must also fail closed rather than crash.
        director.stage["shots"] = []
        director.draw_stage(pygame.Surface((640, 360)))

    def test_accusation_choices_set_story_flags(self):
        state = {"flags": {}, "items": {}, "moods": {}, "quests": {}}
        director = StoryDirector(self.world, FakeApp(), state, None)
        self.assertTrue(director.start_dialogue("accusation"))
        keys = FakeApp().input
        # Advance the opening statements until the choice line.
        while director.dialogue.current and not director.dialogue.current.choices:
            keys.hit_keys = {pygame.K_RETURN}
            director.update(1 / 60, keys)
            keys.hit_keys.clear()
        self.assertTrue(director.dialogue.current.choices)
        keys.hit_keys = {pygame.K_DOWN}
        director.update(1 / 60, keys)
        keys.hit_keys.clear()
        keys.hit_keys = {pygame.K_RETURN}
        director.update(1 / 60, keys)
        keys.hit_keys.clear()
        while director.dialogue is not None:
            keys.hit_keys = {pygame.K_RETURN}
            director.update(1 / 60, keys)
            keys.hit_keys.clear()
        self.assertEqual(state["flags"]["accusation_response"], "question")
        self.assertTrue(state["flags"]["accusation_resolved"])


if __name__ == "__main__":
    unittest.main()
