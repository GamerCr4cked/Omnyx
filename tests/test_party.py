"""M2: companions live on the map, join when asked, and act on instincts."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import pygame

from game.core.paths import WORLDS_DIR
from game.runtime.world_scene import WorldScene
from game.sdk.characters import load_character
from game.sdk.loader import World
from game.sdk.schema import WorldError
from tests.support import FakeApp, boot_pygame


class PartyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        boot_pygame()
        cls.world = World.open(WORLDS_DIR / "_template")

    def make_scene(self) -> WorldScene:
        scene = WorldScene(FakeApp(), self.world)
        scene.on_enter()
        return scene

    def companion(self, scene: WorldScene, character_id: str):
        return next(
            c for c in scene.party.companions
            if c.definition.id == character_id
        )

    def test_four_companions_are_placed_in_the_cottage(self) -> None:
        scene = self.make_scene()
        self.assertEqual(
            {c.definition.id for c in scene.party.companions},
            {"fen", "mira", "ysolde", "bram"},
        )
        self.assertEqual(scene.party.joined, set())
        self.assertEqual((self.companion(scene, "mira").tx, self.companion(scene, "mira").ty), (12, 8))

    def test_character_profiles(self) -> None:
        scene = self.make_scene()
        profiles = scene.party.characters
        self.assertEqual(profiles["fen"].instinct, "scent")
        self.assertEqual(profiles["mira"].instinct, "climb")
        self.assertEqual(profiles["ysolde"].instinct, "illusion")
        self.assertEqual(profiles["bram"].instinct, "force")
        self.assertEqual(profiles["bram"].instinct_range, 2)
        self.assertEqual(profiles["ysolde"].follow_distance, 1)

    def test_ask_to_join_and_stay(self) -> None:
        scene = self.make_scene()
        assert scene.player is not None
        scene.player.place_at(5, 8, "right")
        fen = self.companion(scene, "fen")

        scene.app.input.hit_keys = {pygame.K_e}
        scene.update(1 / 60)
        scene.app.input.hit_keys.clear()

        self.assertTrue(fen.joined)
        self.assertIn("fen", scene.party.joined)
        self.assertIn("Scout joins you", scene.party_message)

        scene.app.input.hit_keys = {pygame.K_e}
        scene.update(1 / 60)
        scene.app.input.hit_keys.clear()

        self.assertFalse(fen.joined)
        self.assertNotIn("fen", scene.party.joined)
        self.assertIn("Scout stays here", scene.party_message)

    def test_joined_companion_paths_to_the_player(self) -> None:
        scene = self.make_scene()
        assert scene.player is not None
        assert scene.game_map is not None
        fen = self.companion(scene, "fen")
        fen.set_joined(True)
        scene.party.joined.add("fen")

        scene.player.place_at(1, 5, "right")
        start = (fen.tx, fen.ty)
        for _ in range(120):
            scene.party.update(1 / 60, scene.player, scene.game_map)

        gap = abs(fen.tx - scene.player.tx) + abs(fen.ty - scene.player.ty)
        self.assertNotEqual((fen.tx, fen.ty), start)
        self.assertLessEqual(gap, fen.definition.follow_distance)

    def test_hold_stops_following_until_released(self) -> None:
        scene = self.make_scene()
        assert scene.player is not None
        assert scene.game_map is not None
        fen = self.companion(scene, "fen")
        fen.set_joined(True)
        scene.party.joined.add("fen")
        scene.player.place_at(1, 5, "right")

        scene.party.toggle_hold()
        for _ in range(60):
            scene.party.update(1 / 60, scene.player, scene.game_map)
        self.assertEqual((fen.tx, fen.ty), (6, 8))

        scene.party.toggle_hold()
        for _ in range(120):
            scene.party.update(1 / 60, scene.player, scene.game_map)
        self.assertNotEqual((fen.tx, fen.ty), (6, 8))

    def test_unjoined_companions_leave_instinct_objects_alone(self) -> None:
        scene = self.make_scene()
        assert scene.player is not None
        assert scene.game_map is not None
        for _ in range(240):
            scene.party.update(1 / 60, scene.player, scene.game_map)
        self.assertEqual(scene.game_map.resolved, set())
        self.assertTrue(scene.game_map.blocked(14, 8))
        self.assertTrue(scene.game_map.blocked(3, 8))

    def test_mira_climbs_and_bram_smashes(self) -> None:
        scene = self.make_scene()
        assert scene.player is not None
        assert scene.game_map is not None
        for character_id in ("mira", "bram"):
            companion = self.companion(scene, character_id)
            companion.set_joined(True)
            scene.party.joined.add(character_id)

        for _ in range(300):
            scene.party.update(1 / 60, scene.player, scene.game_map)

        game_map = scene.game_map
        self.assertIn("ledge_cottage", game_map.resolved)
        self.assertIn("rock_cottage", game_map.resolved)
        self.assertFalse(game_map.blocked(14, 8))
        self.assertFalse(game_map.blocked(3, 8))
        self.assertEqual(
            game_map.decor_overrides[(14, 8)],
            game_map.data.palette.index("fence_broken"),
        )
        self.assertEqual(game_map.decor_overrides[(3, 8)], -1)

    def test_joined_companion_travels_to_the_next_map(self) -> None:
        scene = self.make_scene()
        assert scene.player is not None
        mira = self.companion(scene, "mira")
        mira.set_joined(True)
        scene.party.joined.add("mira")

        scene._enter_map("village", 14, 10, "down")

        self.assertEqual(
            [c.definition.id for c in scene.party.companions], ["mira"]
        )
        moved = self.companion(scene, "mira")
        self.assertTrue(moved.joined)
        gap = abs(moved.tx - scene.player.tx) + abs(moved.ty - scene.player.ty)
        self.assertLessEqual(gap, 2)


class CharacterFileTests(unittest.TestCase):
    def test_unknown_instinct_is_refused(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bad.json"
            path.write_text(
                json.dumps(
                    {
                        "id": "bad",
                        "name": "Bad",
                        "instinct": {"type": "flight"},
                    }
                ),
                encoding="utf-8",
            )
            with self.assertRaisesRegex(WorldError, "unknown instinct"):
                load_character(path)

    def test_mood_defaults_and_overrides(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "moody.json"
            path.write_text(
                json.dumps(
                    {
                        "id": "moody",
                        "name": "Moody",
                        "instinct": {"type": "force", "range": 2, "tags": ["breakable"]},
                        "moods": {"trust": 8, "warmth": {"default": 3, "min": 0, "max": 5}},
                    }
                ),
                encoding="utf-8",
            )
            char = load_character(path)
            self.assertEqual(char.name, "Moody")
            self.assertEqual(char.moods["trust"], (8, 0, 10))
            self.assertEqual(char.moods["warmth"], (3, 0, 5))
            self.assertEqual(char.moods["tension"], (5, 0, 10))  # default filled in

    def test_unknown_mood_refused(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "badmood.json"
            path.write_text(
                json.dumps(
                    {
                        "id": "badmood",
                        "name": "BadMood",
                        "instinct": {"type": "force", "range": 2, "tags": ["breakable"]},
                        "moods": {"jealousy": 5},
                    }
                ),
                encoding="utf-8",
            )
            with self.assertRaisesRegex(WorldError, "unknown mood"):
                load_character(path)


class MoodRuntimeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        boot_pygame()
        cls.world = World.open(WORLDS_DIR / "_template")

    def make_scene(self) -> WorldScene:
        scene = WorldScene(FakeApp(), self.world)
        scene.on_enter()
        return scene

    def companion(self, scene: WorldScene, character_id: str):
        return next(
            c for c in scene.party.companions
            if c.definition.id == character_id
        )

    def test_mood_initialised_from_character_def(self) -> None:
        scene = self.make_scene()
        mira = self.companion(scene, "mira")
        self.assertEqual(mira.mood("trust"), 7)
        self.assertEqual(mira.mood("warmth"), 6)
        self.assertEqual(mira.mood("tension"), 1)

    def test_can_join_requires_trust(self) -> None:
        scene = self.make_scene()
        bram = self.companion(scene, "bram")
        self.assertEqual(bram.mood("trust"), 3)
        self.assertTrue(bram.can_join())
        bram.set_mood("trust", 2)
        self.assertFalse(bram.can_join())

    def test_will_use_instinct_checks_trust_and_tension(self) -> None:
        scene = self.make_scene()
        mira = self.companion(scene, "mira")
        self.assertTrue(mira.will_use_instinct())
        mira.set_mood("trust", 1)
        self.assertFalse(mira.will_use_instinct())
        mira.set_mood("trust", 7)
        mira.set_mood("tension", 8)
        self.assertFalse(mira.will_use_instinct())

    def test_adjust_mood_clamped_to_range(self) -> None:
        scene = self.make_scene()
        fen = self.companion(scene, "fen")
        self.assertEqual(fen.adjust_mood("trust", 5), 10)  # clamped to max
        self.assertEqual(fen.adjust_mood("trust", -15), 0)  # clamped to min

    def test_talking_earns_trust_before_joining(self) -> None:
        scene = self.make_scene()
        bram = self.companion(scene, "bram")
        bram.set_mood("trust", 2)
        scene.player.place_at(3, 9, "right")

        result = scene.party.interact(scene.player)
        self.assertIsNotNone(result)
        companion, action, _message = result
        self.assertEqual(action, "talk")
        self.assertFalse(companion.joined)
        self.assertEqual(companion.mood("trust"), 3)

        # Once the cooldown has passed, the next ask is accepted.
        bram.talk_timer = 0.0
        companion, action, _message = scene.party.interact(scene.player)
        self.assertEqual(action, "join")
        self.assertTrue(companion.joined)

    def test_interaction_label_shows_trust_requirement(self) -> None:
        scene = self.make_scene()
        bram = self.companion(scene, "bram")
        bram.set_mood("trust", 2)
        scene.player.place_at(3, 9, "right")
        label = scene.party.interaction_label(scene.player)
        self.assertIn("Talk to Guardian", label)
        self.assertIn("trust 2/3", label)


if __name__ == "__main__":
    unittest.main()
